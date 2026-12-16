# Replicating Data to Multiple Processing Branches

## Learning Objectives

After this lesson, the learner can:

- Explain **replicating data to multiple branches** (*fan-out, broadcast, multicast*) in the dataflow programming model, and distinguish it from distributing each element to a single worker.
- Distinguish **logical value replication** from **physical memory copying**; state conditions for safely sharing data across branches.
- Design graphs with multiple independent consumers, determining when **fan-in/join** is required and when branches can complete separately.
- Analyze emission ordering, parallelism, determinism, error handling, retries, and side effects when one record is sent to multiple branches.
- Explain the impact of a **slow consumer branch** on buffers, throughput, backpressure, and recoverability.
- Implement a fan-out example with Java `CompletableFuture` and use `Flow.Publisher`/`SubmissionPublisher` to illustrate Reactive Streams multicast.
- Propose correlation ID rules, system observability, and testing when fan-out runs across multiple threads or multiple machines.

In **Dataflow Programming**, a node can produce data for one or more downstream nodes. When the same element must pass through multiple processing operations, we design **fan-out**: from a single input stream, data is sent to branches with different purposes. For example, an order-created event might simultaneously undergo fraud checking, pricing calculation, and operational statistics.

Replicating data is a transformation of **stream shape and recipient count**. It affects scheduling and coordination. However, this **does not automatically mean the program must copy every byte**, run each branch on its own thread, or guarantee all branches succeeded. Those decisions belong to the data contract and execution model.

## 1. From One Output to Multiple Branches

Consider an event:

```json
{
  "eventId": "evt-801",
  "orderId": "O-801",
  "amountCents": 125000,
  "status": "CREATED"
}
```

An order system can use this same event across three branches:

```mermaid
flowchart LR
    SOURCE["Source: OrderCreated"] --> FAN["Fan-out"]
    FAN --> FRAUD["Risk Assessment"]
    FAN --> METRICS["Update Statistics"]
    FAN --> AUDIT["Write Audit Log"]
    FRAUD --> R["Risk Result"]
    METRICS --> M["Statistics Result"]
    AUDIT --> A["Audit Log Ack"]
```

The `Risk Assessment` branch reads order details to determine suspicion level; `Update Statistics` counts new orders; `Write Audit Log` persists the event. All three are **supplied with information from the same source event**. Any branch needing results from another branch must have an explicit dependency edge; otherwise, they can process independently as runtime capabilities allow.

Logically, fan-out can be described as:

\[
\operatorname{fanOut}(x) \rightarrow (x_A,x_B,\ldots,x_N)
\]

In a pure broadcast case, every \(x_i\) carries the **same logical value** as \(x\); each branch then transforms that value on its own. Edges may carry a token `(eventId, payload)` or a reference to the payload, depending on the execution mechanism.

### 1.1. Three Patterns Often Confused

| Processing Pattern | Recipient Rule | Example | Does the Same Element Reach Every Branch? |
| --- | --- | --- | --- |
| **Broadcast / multicast** | Send to every consumer in the selected set | One event to analytics, audit, and risk | Yes, per system scope and subscription/delivery rules |
| **Partition / load balancing** | Each element is assigned to one partition/worker in a group | Partition orders by `hash(orderId)` | No, each element typically goes to one processing unit in the group |
| **Conditional routing / demultiplex** | Send only to branches matching conditions | Rejected orders to error branch, valid orders onward | No, may go to only one branch |

**Example:** three workers in the same *consumer group* reading a topic to share load is not equivalent to three independent consumer groups each receiving a copy of an event in a fan-out model. In some message brokers, **each group maintains its own consumption offset** while workers within a group balance work among themselves. Check the broker's specific contract and configuration rather than relying on the running worker count.

## 2. Fan-Out in a Dataflow Graph

At node `F`, there is one input and three outgoing edges:

```mermaid
flowchart LR
    IN["Token (T, value)"] --> F{"Fan-out F"}
    F -->|"Keep tag T"| A["Operator A"]
    F -->|"Keep tag T"| B["Operator B"]
    F -->|"Keep tag T"| C["Operator C"]
```

Node `F` has **out-degree = 3**, meaning three output edges. What matters is not just the edge count, but also **data emission semantics**:

1. **Who receives it?** A set of subscribers, wired graph ports, or a list of branches computed from config?
2. **What value is received?** The full original payload, a projected subset (*projection*), or a copy?
3. **When is it considered emitted?** Enqueued, sent over the network, received by subscriber, or completed by the branch?
4. **Which branch may mutate it?** All branches read-only, one branch holds exclusive ownership, or must copies be made to mutate?
5. **What if one branch fails?** Do other branches continue, fail together, or require rollback/compensation?

Correctness must be defined on **each output edge**. The pure data model allows emitting `(T, value)` to branches, whereas whether tokens reach all branches and are processed once depends on delivery mechanisms and recovery capabilities.

### 2.1. Execution Instances and Correlation

Suppose two orders `O-801` and `O-802` pass through branches concurrently. If branches have different latencies, results may arrive as follows:

```text
Risk:     (O-802, LOW)        (O-801, HIGH)
Price:    (O-801, 125000)     (O-802, 89000)
```

If downstream needs to join price and risk, it must use a **correlation key** such as `(orderId, version)` or `requestId` to identify results belonging to the **same computation instance**, rather than pairing by arrival position or time. When an order has multiple versions, using `orderId` alone can mistakenly join results from two different updates.

```mermaid
flowchart LR
    SRC["Order (id, version)"] --> F["Fan-out: keep tag"]
    F --> PRICE["Calculate Price"]
    F --> RISK["Score Risk"]
    PRICE --> JOIN["Join by matching tag"]
    RISK --> JOIN
    JOIN --> DECIDE["Decision"]
```

If branches process completely independently, **no join is needed** at the end. A join is only needed when a subsequent decision or calculation genuinely depends on results from multiple branches.

## 3. Logical Replication Does Not Mean Physical Copying

An event can be delivered to three branches by creating **three references to the same immutable object** or **three separate copies of its contents**.

```mermaid
flowchart TB
    ORIG["Original Payload"]
    ORIG --> SHARE["Share: three branches read same snapshot"]
    ORIG --> COPY["Copy: each branch has independent copy"]
    SHARE --> SA["Reader A"]
    SHARE --> SB["Reader B"]
    SHARE --> SC["Reader C"]
    COPY --> CA["Buffer A"]
    COPY --> CB["Buffer B"]
    COPY --> CC["Buffer C"]
```

| Strategy | Suitable Conditions | Benefits | Risks/Costs |
| --- | --- | --- | --- |
| **Share immutable object** | All branches read-only, snapshot truly never mutates | Minimal copying, saves memory | Retains references longer; must still control lifetime |
| **Defensive copy per branch** | Branch mutates payload or external library might mutate it | Branch isolation, easy reasoning | CPU, memory bandwidth, allocation/GC |
| **Copy-on-write** | Many reading branches, few writing branches | Copies only when mutation is needed | Must detect sharing and detach before writing |
| **Ownership transfer** | Only one remaining branch may use/modify | Enables in-place processing | Other branches can no longer use original buffer |
| **Ref-counted / leased buffer** | Large payloads, manual lifecycle management | Reduces allocations, controlled sharing | Leaks, double-release, use-after-release |

### 3.1. Aliasing Example in Java

```java
byte[] bytes = {10, 20, 30};
byte[] branchA = bytes;
byte[] branchB = bytes;

branchA[0] = 99;
System.out.println(branchB[0]); // 99
```

Both variables reference the **same array**. If branch A modifies `bytes` while B reads it, B may see old or new data depending on execution order and synchronization. In a multithreaded model, this can be a **data race**, making results unpredictable.

Simple solution when one branch needs to mutate:

```java
byte[] immutableInputSnapshot = bytes.clone();
byte[] writableForA = immutableInputSnapshot.clone();

// Branch B reads snapshot and does not write to it.
// Branch A may only mutate writableForA.
```

To treat it as an immutable snapshot, **no party may write** to `immutableInputSnapshot` during reading. If the payload is nested, `clone()` or `List.copyOf()` typically creates a **shallow** copy and does not necessarily isolate mutable elements inside.

### 3.2. Immutable Records Simplify Fan-Out

With Java 17:

```java
import java.util.List;
import java.util.Objects;

record Order(String id, List<Long> itemPricesCents, int riskScore) {
    Order {
        Objects.requireNonNull(id);
        itemPricesCents = List.copyOf(itemPricesCents);
    }
}
```

`Order` contains `String`, `int`, and an immutable list of `Long`s; `List.copyOf` prevents callers from adding/removing elements via the retained list and snapshots the list structure at construction time. Branches can read the same `Order` without making copies each time.

**Note:** `record` does not automatically make referenced inner objects immutable. If a field holds `byte[]` or `List<MutableItem>`, design wrappers, defensive copies, or a dedicated read-only ownership contract.

### 3.3. Estimating Copy Cost

Suppose a source produces **1,000 frames/second**, each **16 KiB**. If every frame is copied three times so three branches own three fresh payloads, allocation bandwidth due to copies is:

\[
1000 \times 3 \times 16\ \mathrm{KiB/s}
= 46{,}875\ \mathrm{MiB/s}
\]

Meanwhile, incoming original payload traffic is only about \(15{,}625\ \mathrm{MiB/s}\). These numbers exclude wrappers, metadata, allocator overhead, and memory access costs. One cannot immediately conclude sharing is always faster than copying: sharing can prolong buffer retention, increase cache contention, or require synchronization. **Choose for correctness contracts first, then measure performance under realistic load.**

## 4. Scheduling Branches and Handling Results

Fan-out exposes **independent computations**. Once input data is ready, operators A/B/C can be scheduled by the runtime on different threads or executed sequentially on one thread.

```mermaid
sequenceDiagram
    participant S as Source
    participant F as Fan-out
    participant A as Branch A
    participant B as Branch B
    participant C as Branch C
    S->>F: Event T
    par
        F->>A: (T, payload)
        A-->>F: Complete A
    and
        F->>B: (T, payload)
        B-->>F: Complete B
    and
        F->>C: (T, payload)
        C-->>F: Complete C
    end
```

The diagram represents **potential execution overlap**, without guaranteeing completion order. If A takes 8 ms, B takes 20 ms, and C takes 5 ms, the ideal minimum time from when all three start until all three finish is at least:

\[
\max(8,20,5)=20\ \mathrm{ms}
\]

Running the three branches sequentially, ignoring overhead, takes \(8+20+5=33\ \mathrm{ms}\). In real systems, I/O, scheduling, queues, worker counts, and resource contention can alter the difference.

### 4.1. Not Every Branch Has to Wait for the Others

For instance, business logic may need only `Price` and `Risk` to approve an order, while `Analytics` records independently:

```mermaid
flowchart LR
    IN["Order"] --> F["Fan-out"]
    F --> P["Price"]
    F --> R["Risk"]
    F --> A["Analytics"]
    P --> J["Mandatory Join"]
    R --> J
    J --> OUT["Decision"]
    A --> ASINK["Independent analytics sink"]
```

Two different **completion criteria** can be defined:

- **Business decision completion:** when `Price` and `Risk` supply compatible results; no need to wait for analytics if the contract allows.
- **Full workflow completion:** when both the decision branches and analytics branch have completed and sinks have acknowledged per chosen guarantees.

If analytics is a mandatory audit requirement, it must not be treated as "unimportant" just because it sits on a side branch. Required status, timeouts, and error policies must derive from business requirements.

### 4.2. Common Coordination Patterns

| Mechanism | Completion Condition | Suitable For |
| --- | --- | --- |
| **Wait-all / join** | All mandatory branches yield a result | Decisions requiring complete data |
| **Wait-any / race** | One branch completes per predefined criteria | Redundant sources, picking a qualifying result |
| **Quorum** | Sufficient number of valid results arrive | Certain algorithms or voting systems |
| **Fire-and-observe** | Dispatch branch and track separately | Telemetry that does not block business path |
| **Conditional merge** | Wait only for the selected branch | Conditional routing |

**Be careful with race:** picking the value from whichever branch "finishes first" can make outputs depend on scheduling. Also avoid using a join requiring **all branches** when only one branch of an `if/else` fires; the unchosen branch will emit no token.

### 4.3. Fan-In Needs a Join Key

Fan-out followed by fan-in is not merely connecting edges:

```text
Order O-801 -> Price(O-801, 125000)
Order O-802 -> Price(O-802, 89000)

Order O-802 -> Risk(O-802, LOW)
Order O-801 -> Risk(O-801, HIGH)
```

A join node must match `Price(O-801)` with `Risk(O-801)`, even if `Risk(O-802)` arrives first. You can use tags `(requestId, iteration)` or business keys `(orderId, version)`. If a branch can emit **multiple** tokens for the same tag, specify matching rules adding `elementIndex`, windows, or completion conditions.

## 5. Java 17: Fan-Out One Order with `CompletableFuture`

The runnable example below creates three branches reading the same immutable `Order` object: computing subtotal, assessing risk, and counting line items. The first two branches are joined to produce a decision; the stats branch remains independent.

```java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FanOutFutureDemo {
    record Order(String orderId, List<Long> pricesCents, int riskScore) {
        Order {
            Objects.requireNonNull(orderId);
            pricesCents = List.copyOf(pricesCents);
        }
    }

    record Decision(String orderId, long subtotalCents, boolean approved) {}

    static long subtotal(Order order) {
        long result = 0;
        for (long cents : order.pricesCents()) {
            if (cents < 0) {
                throw new IllegalArgumentException("Negative price");
            }
            result = Math.addExact(result, cents);
        }
        return result;
    }

    static boolean acceptableRisk(Order order) {
        return order.riskScore() >= 0 && order.riskScore() < 50;
    }

    static int countItems(Order order) {
        return order.pricesCents().size();
    }

    public static void main(String[] args) {
        Order order = new Order("O-801", List.of(25_000L, 50_000L), 18);
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            // Same Order is read by three branches without mutation.
            CompletableFuture<Long> price = CompletableFuture.supplyAsync(
                () -> subtotal(order), executor
            );
            CompletableFuture<Boolean> risk = CompletableFuture.supplyAsync(
                () -> acceptableRisk(order), executor
            );
            CompletableFuture<Integer> stats = CompletableFuture.supplyAsync(
                () -> countItems(order), executor
            );

            CompletableFuture<Decision> decision = price.thenCombine(
                risk,
                (amount, safe) -> new Decision(order.orderId(), amount, safe)
            );

            // Waiting for both logical results here only to display the full demo.
            CompletableFuture.allOf(decision, stats).join();
            System.out.println(decision.join());
            System.out.println("Item count = " + stats.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Save as `FanOutFutureDemo.java` and run with JDK 17 or later:

```bash
javac FanOutFutureDemo.java
java FanOutFutureDemo
```

Expected output:

```text
Decision[orderId=O-801, subtotalCents=75000, approved=true]
Item count = 2
```

Explanation:

1. `Order` is the shared input value; each `supplyAsync` initiates an independent computation branch.
2. The processing functions are **pure** and read-only on `Order`, so execution order across the three branches does not affect the result.
3. `price.thenCombine(risk, ...)` expresses exactly one **fan-in** dependency. If only `Decision` is needed, the program need not wait for `stats`.
4. `CompletableFuture.allOf(...)` in this example only aligns completion time to print both outputs; it **does not automatically cancel other branches** when one branch fails.
5. If one calculation throws an exception, its future completes exceptionally; dependent branches may fail as well. Production systems need timeout, retry, or error-return policies per business requirements.

**Limitations:** `CompletableFuture` represents the asynchronous result of a task; it does not provide a backpressure-enabled publisher for unbounded elements. Creating a future per event without bounding in-flight work can exhaust threads, memory, or I/O resources.

## 6. Reactive Streams: Broadcasting an Event Sequence

For continuously arriving events, think in terms of **multiple subscribers receiving elements over time**, rather than a fixed per-request DAG of futures.

In the Reactive Streams protocol and `java.util.concurrent.Flow` interfaces:

- `Publisher<T>` is the source emitting elements.
- `Subscriber<T>` subscribes to receive elements.
- `Subscription` manages the subscription relationship, allowing the subscriber to call `request(n)` and `cancel()`.
- `onNext` delivers an element; `onError`/`onComplete` signal termination per contract.

**A `Publisher` does not automatically have broadcast semantics.** Depending on the implementation, data may be sent to multiple subscribers, only one subscriber, or late subscribers may see only elements emitted after subscribing. Read the contract of the **specific publisher**. Java's `SubmissionPublisher` is an example supporting asynchronous delivery to **currently registered subscribers**, with an internal buffer and demand mechanism.

### 6.1. Multicast Example with `SubmissionPublisher`

The Java 17 example below registers two subscribers and then emits two events. Each subscriber requests **one element per turn**, requesting the next only after handling the current one. `CountDownLatch` ensures `main` exits only after both receive the completion signal.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class BroadcastFlowDemo {
    record Event(String id, String type) {}

    static final class EventSubscriber implements Flow.Subscriber<Event> {
        private final String name;
        private final CountDownLatch done;
        private Flow.Subscription subscription;

        EventSubscriber(String name, CountDownLatch done) {
            this.name = name;
            this.done = done;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Event item) {
            System.out.println(name + " receives " + item.id());
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println(name + " error: " + error);
            done.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println(name + " completed");
            done.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch done = new CountDownLatch(2);

        try {
            try (SubmissionPublisher<Event> publisher =
                     new SubmissionPublisher<>(executor, 8)) {
                publisher.subscribe(new EventSubscriber("analytics", done));
                publisher.subscribe(new EventSubscriber("audit", done));

                publisher.submit(new Event("E-01", "CREATED"));
                publisher.submit(new Event("E-02", "PAID"));
            } // close(): sends completion signal, callbacks run asynchronously

            done.await();
        } finally {
            executor.shutdown();
        }
    }
}
```

Run:

```bash
javac BroadcastFlowDemo.java
java BroadcastFlowDemo
```

**Output:** both subscribers receive `E-01` and `E-02` in this example, and each then reports completion. Printed lines from `analytics` and `audit` may interleave differently because callbacks run asynchronously.

Important details to get right:

- `submit(item)` distributes the element to currently subscribed subscribers per `SubmissionPublisher` mechanics; it **does not mean all `onNext` callbacks have finished** when `submit` returns.
- Buffers are bounded; `submit` **may block** when a subscriber consumes too slowly. `offer` enables custom policies when space is insufficient, including handling dropped items; that choice must match data-loss requirements.
- `request(1)` bounds each subscriber's demand. Publishers and intermediate operators must obey the protocol; calling `request(1)` **does not automatically make a database-writing sink idempotent**.
- A subscriber registering late does not automatically receive past emitted history. To replay, a system with appropriate storage/replay capabilities is required.
- The example prints via `System.out` for illustration; when branches perform real I/O, handle timeouts, error states, and resource cleanup.

### 6.2. When Does Broadcast Become a Bottleneck?

If every subscriber must receive full data and data is held in a bounded buffer, the **slowest subscriber** can fill the buffer, forcing upstream to slow down or wait. Simply adding subscribers does not increase overall pipeline throughput.

```mermaid
flowchart LR
    SOURCE["1000 events/s"] --> FAN["Broadcast"]
    FAN --> FAST["A: 1200 events/s"]
    FAN --> SLOW["B: 600 events/s"]
    FAN --> MID["C: 900 events/s"]
    SLOW -.->|"Buffer full / low demand"| FAN
    FAN -.->|"Throttle upstream"| SOURCE
```

Suppose the source tries to emit **1,000 events/second**, while branch B completes only **600 events/second**, with no throttling and no dropping. Branch B's backlog grows on average by:

\[
(1000-600)\times30 = 12\,000
\]

messages after 30 seconds, assuming steady rates. If each event has an independent 2 KiB payload, that backlog's payloads alone occupy roughly **23.4 MiB**, excluding queue structures and metadata.

A bounded-buffer system cannot absorb this rate mismatch forever. It must block/throttle upstream, durably store the backlog, scale up the slow branch, or apply a permitted drop/reduction policy. Each choice changes guarantees on latency and data loss.

## 7. Designing Backpressure for Multiple Branches

Backpressure is the mechanism by which downstream signals intake capacity so upstream does not over-emit. With fan-out, there are multiple downstreams, so a **demand aggregation rule** must be defined.

| Strategy | How It Works | Consequence |
| --- | --- | --- |
| **Wait for slowest branch** | Emit only when every mandatory branch can accept | Preserves full data, but slow branch lowers overall throughput |
| **Bounded per-branch queues** | Emitter pushes into each queue if space permits | Short-term isolation; still needs explicit policy when one queue fills |
| **Decouple via durable log/broker** | Source writes once to log; consumers read independently | Slow branch can lag in offset, but system must manage retention and lag |
| **Drop/coalesce on eligible branches** | Drop old items or retain only latest snapshot | Increases load tolerance at cost of dropped events; only if contract allows |
| **Concurrency limits** | Cap in-flight tasks per branch | Controls resource usage, may raise wait latency |

For example, **displayed temperature telemetry** might need only the latest value in some contexts; a **transaction history** branch typically must never drop events like that. Classify branches by **mandatory status**, acceptable latency, and retention guarantees.

### 7.1. Fan-Out with a Broker: Decoupling Processing Paces

```mermaid
flowchart LR
    P["Producer"] --> LOG["Durable topic/log"]
    LOG --> CGA["Consumer group A: analytics"]
    LOG --> CGB["Consumer group B: audit"]
    LOG --> CGC["Consumer group C: risk"]
```

In this topology, each processing group can read at its own pace if the storage system and configuration support it. A slow branch can incur **consumer lag** without immediately blocking the producer; however, the backlog must still be stored somewhere, and retention/storage capacity is finite.

Within each group, multiple workers often divide work. Therefore, distinguish **cross-group replication** from **intra-group load balancing**.

### 7.2. Who Holds Memory When a Branch Is Slow?

If three branches read from the same pooled buffer, the underlying memory may have to stay alive until **all three complete**. A slow branch B can prolong lifetime, exhausting the pool even after A and C finish.

```mermaid
flowchart LR
    BUF["Owned Buffer"] --> A["Branch A completes"]
    BUF --> B["Branch B still processing"]
    BUF --> C["Branch C completes"]
    A -.-> RELEASE["Release when all consumers finish"]
    B -.-> RELEASE
    C -.-> RELEASE
```

Use reference counting/leases, make a separate copy for the slow branch, or offload to durable storage. **Never return a buffer to the pool after only one branch completes** if other branches may still read that memory. `CompletableFuture.allOf` covers only the futures passed to it; if a branch spawns unawaited detached work, lifetime may still not have ended.

## 8. Side Effects, Per-Branch Failures, and Delivery Guarantees

Fan-out often leads to **different sinks**. If risk succeeds while audit fails, the system may end up in a state of "order approved without audit log". Define a **success contract** instead of assuming fan-out is atomic.

### 8.1. Strategies When One Branch Fails

| Business Contract | Handling Failing Branch | Consequence |
| --- | --- | --- |
| **All mandatory** | Fail entire workflow, retry/recover per branch | Must avoid re-running side effects that already succeeded |
| **Main mandatory, side best-effort** | Return main result, log failure and monitor side branch | Telemetry or auxiliary data may be missing |
| **Independent processing** | Each branch has its own state and retries | No simple single "whole-graph succeeded" outcome |
| **Compensation (saga)** | Execute compensating steps when a side effect cannot complete | Complex; compensation does not always restore exact prior state |

For critical data, a solid approach is writing the **source event to a reliable log/outbox** and letting independent consumers process it. When a consumer fails, it can re-read from the appropriate position. This does not automatically provide **exactly-once effect**; sinks still need idempotency keys and replay contracts.

### 8.2. Emitting Multiple Copies Is Not Safe Re-Execution

Suppose an `OrderApproved(eventId=EV-44)` event is emitted to two branches:

```text
Branch A: persist order status
Branch B: send confirmation email
```

If the system replays the same event after an incident, each branch may see `EV-44` again. Common policies:

- **At-most-once:** do not redeliver on uncertainty; messages may be lost.
- **At-least-once:** may redeliver to improve completion likelihood; each consumer must handle duplicates.
- **Exactly-once effect within defined scope:** requires combining state persistence, transactions/checkpoints, idempotency keys, and sink contracts; cannot be inferred from fan-out alone.

For example, the email branch can use key `(eventId, "confirmation-email")` to prevent duplicate sends per service policy. The database branch can use a unique constraint on `eventId` or conditional updates. **Two independent branches have two separate commit points**; unifying business state requires explicit modeling.

### 8.3. Delivery Order and Completion Order

Even when two branches receive the exact same sequence `E1, E2`, they can complete in different orders:

```text
Branch A completes: E1, E2
Branch B completes: E2, E1
```

This happens if branch B executes multiple items in parallel, an I/O call for `E1` is slow, or a retry occurs. If business logic requires strict ordering by `accountId` or `orderId`, define **keyed partitioning, sequence/epoch numbers**, and resequencing or per-key serialization. Never treat completion order as a natural property of broadcast.

## 9. Scheduling and Determinism of Replication

If each branch applies a pure function to an immutable snapshot, for example:

\[
A(x)=2x,\quad B(x)=x+5,\quad C(x)=x^2
\]

with `x=3`, we always get the three logical values `A=6`, `B=8`, `C=9`. The runtime may run C before A, B before C, or in parallel. The **result set** is deterministic, whereas **completion order** may be nondeterministic.

If downstream expects a list ordered as `[A,B,C]`, **enforce that order** when collecting, rather than appending results in callback completion order.

For stateful branches, determinism requires extra conditions: initial state, per-key event order, rule versions, late-data handling, and replay policy. An aggregation branch summing `double` across multiple workers can also show minor discrepancies if grouping changes due to floating-point rounding.

### 9.1. What Fan-Out Does Not Guarantee Automatically

- **Not automatically parallel:** multiple output edges do not mean each branch gets its own thread.
- **Not automatically deep-copied:** branches might reference the same mutable object.
- **Not automatically durable broadcast:** late subscribers may miss earlier elements.
- **Not automatically completion-ordered:** each branch has its own speed and schedule.
- **Not automatically exactly-once:** retries/replays can create duplicates and repeated side effects.
- **Not automatically memory-bounded:** a slow branch can back up queues and hold buffers for a long time.

All of these must be addressed explicitly in runtime design, operator contracts, or business policy.

## 10. Distributed Fan-Out Design

When branches run on multiple machines, each event must cross the network or a storage/transport layer. Costs of **serialization**, payload size, compression, partitioning, and recipient count can outweigh JVM object allocation costs.

Possible designs include:

1. Put large shared data in an object store and pass **identifier + version/hash** to branches; consumers fetch data when needed.
2. Write the event to a **durable log**, letting multiple consumer groups read independently.
3. Send small payloads directly over RPC/message bus to all branches, when low latency is needed and delivery scope is well defined.
4. Send only a **projection** of the event to each branch to avoid propagating unneeded fields or sensitive data.

| Question | How to Decide |
| --- | --- |
| How large is the payload? | Measure bytes/s and copy/serialization bandwidth per fan-out |
| Must branches receive full historical data? | Use replay, retention, or a suitable durable log |
| Do branches share the same throughput? | Decouple paces via queues/logs and monitor consumer lag |
| Does data evolve across versions? | Pass `eventId`, `schemaVersion`, `entityVersion`, correlation key |
| Can branches re-run? | Design idempotency and checkpoints/retries per sink |
| What are privacy/access boundaries? | Provide only required fields per branch and enforce read permissions |

**An important boundary:** if the source emits successfully to A and fails before emitting to B, the system can suffer **partial fan-out**. Sequential direct sends across services are not inherently atomic. Use a log/outbox/transaction as supported by the platform or a stateful retry workflow to handle this case.

## 11. Observing and Testing Fan-Out

Good operations require knowing **which event is in which branch**. Use `eventId`, `orderId`, `traceId`, and `version` as correlation metadata in logs/traces; for metrics, avoid putting unique IDs in labels that cause cardinality explosion.

| Metric / Observation | Question Answered |
| --- | --- |
| `events_in_total` | How many events has the source produced? |
| `events_dispatched_total{branch}` | How many dispatches went to each branch? |
| `events_completed_total{branch,status}` | How many succeeded/failed per branch? |
| `in_flight{branch}` | How many elements are currently processing/waiting? |
| `queue_depth{branch}` | Which branch is accumulating a backlog? |
| `processing_latency_seconds{branch}` | What is the latency per branch? |
| `consumer_lag{branch}` | How far behind is a branch using a durable log? |
| `retries_total{branch}` | Are there abnormal retries or sustained recurring errors? |

**Note on metric names:** the table shows illustrative design names; real names must follow your instrumentation system. `events_dispatched_total` usually measures **enqueued into delivery channel**, not **committed by sink**; track those milestones separately.

### 11.1. Meaningful Test Suite

1. **All branches receive:** one input element produces all specified logical emissions, even when branches run at skewed times.
2. **Data isolation:** branch A cannot mutate payload and alter values branch B reads.
3. **Tag-based join:** when results arrive out of order, join still matches the right request/version.
4. **Slow branch:** buffers and in-flight tasks stay bounded when B runs slower than the source.
5. **Failing branch:** clearly verify whether failure blocks business outcomes or is recorded separately without losing succeeded branches' state.
6. **Redelivery:** replaying the same `eventId` produces no erroneous side effects on sinks requiring idempotency.
7. **Restart:** pending tokens and offsets/checkpoints recover or compensate per policy.
8. **Cancellation or timeout:** cancelled branches do not hold buffers/leases forever; other branches still follow the contract.

## 12. Hands-On Exercises

### Exercise 1: Broadcast or Load Balancing?

A system receives 600 orders/second. Requirements:

1. Every order must go to **risk**, **analytics**, and **audit**.
2. Each branch has three identical workers to increase throughput.

Draw the logical diagram and identify which parts are **broadcast** and which are **partition/load balancing**. Why can't you simply put all nine workers in one consumer group and expect all three services to see every order?

### Exercise 2: Share or Copy?

A source sends a 2 MiB `byte[]` to two branches. Branch A computes a checksum; branch B modifies the image in place. Can both branches run concurrently on the same `byte[]`? State two correct implementations, one of which still allows concurrent execution.

### Exercise 3: Joining Out-of-Order Results

Node `Price` emits sequentially:

```text
(O-11, 90000), (O-12, 50000)
```

Node `Risk` emits:

```text
(O-12, OK), (O-11, REVIEW)
```

If joining by `orderId`, write the two results. If joining by **arrival order**, what errors can arise?

### Exercise 4: Speed Mismatch and Memory

A source broadcasts **900 events/second** to two branches; branch A handles 1,100 events/second, while B handles only 600 events/second. Each event has a 4 KiB payload. Assuming steady rates, branch B drops nothing, and there is no backpressure for 20 seconds:

1. Roughly how many elements does B's backlog grow by?
2. Roughly how many MiB of payload are queued at B, excluding overhead?
3. Propose three design options for long-term operation and the trade-offs of each.

### Exercise 5: Single-Branch Failure

A `PaymentSettled` event is broadcast to branch A (database update) and branch B (send email). A commits, B hits a network error. The system replays the entire event.

1. Why might A write duplicate effects if unprotected?
2. Where must idempotency keys be placed?
3. If business rules allow delayed emails, must payment confirmation block until the email succeeds?

### Reference Answers

- **Exercise 1:** Broadcast one event to three distinct business groups; within each group, three workers balance load by partition/key. If all nine workers are in one consumer group, each message is usually processed by only one unit in the group, failing to guarantee every business function sees every event.
- **Exercise 2:** Do not let branch B mutate the array while A reads the same data. You can (a) copy the payload for B and keep the original for A to read concurrently, or (b) let A complete and then transfer exclusive ownership of the original buffer to B, accepting a sequential schedule between the two operations.
- **Exercise 3:** Correct join: `(O-11, 90000, REVIEW)` and `(O-12, 50000, OK)`. Joining by arrival order can pair `Price(O-11)` with `Risk(O-12)` and vice versa, producing wrong decisions.
- **Exercise 4:** B accumulates `(900-600)×20 = 6,000` elements, equal to `6,000×4 KiB ≈ 23.44 MiB` of payload. Options: (a) throttle source to B's pace, reducing overall throughput; (b) scale up B's capacity, consuming more resources; (c) use a durable log to decouple paces, requiring retention and consumer-lag management. Merely increasing RAM buffers does not solve a sustained rate mismatch.
- **Exercise 5:** A can re-apply the same effect if using unchecked inserts or increments. Use a stable transaction/event key for A and an email key such as `(eventId, notificationType)` for B, ensuring safe repeat handling within each sink's scope. If email may be asynchronous, confirm payment after mandatory steps commit and durably enqueue the email job, retrying B independently.

## Summary

**Fan-out** delivers the same logical data to multiple branches so independent operations can share common information. Proper design requires distinguishing **broadcast from load balancing**, **logical replication from memory copying**, **independent branches from branches needing fan-in**, and **message emission from side-effect completion**. When scaling to multiple elements, subscribers, or machines, establish rules for tags/correlation, ownership, queue bounds, backpressure, recovery, and idempotency. These principles apply equally from a single-request `CompletableFuture` DAG to Reactive Streams pipelines and distributed dataflow systems.
