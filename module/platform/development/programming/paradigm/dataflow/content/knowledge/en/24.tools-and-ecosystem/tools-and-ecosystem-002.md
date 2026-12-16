# Flow-Based Programming and Component-Port Processing

A data processing program often consists of multiple independent steps: receiving data, validating, transforming, enriching, classifying, joining results, and sending them to a destination. If all steps are written inside one large function, processing logic, execution order, and data transfer easily become tangled. Flow-based programming (FBP) solves this by modeling the program as a **network of components connected via ports and connections**.

Each component performs a single responsibility, receives information packets through input ports, processes them, and emits packets through output ports. Connections transport packets between components and typically have bounded buffers. The network defines how components are wired together; components can be reused across many different networks.

This lesson belongs to the **Tools and Ecosystem** chapter of the **DATAFLOW_PROGRAMMING** module. It explains the FBP model, networks/components/ports/packets, buffered connections, concurrent execution, fan-in/fan-out, flow control, errors, and lifecycle. The ecosystem section places Node-RED, Apache NiFi, NoFlo, Spring Integration, Apache Camel, and Akka/Pekko Streams in their proper usage categories. At the end, a Java 17 example uses bounded queues to connect a source, filter, and sink into a concurrently executing network.

## 1. What Is Flow-Based Programming?

Flow-based programming is a way of designing programs from independent processing components and data-carrying connections between them. Instead of describing a program as a chain of function calls, we describe:
- **Component:** a processing unit with a specific responsibility.
- **Port:** a component's point for receiving or emitting data.
- **Information packet (IP):** the unit of data moving through the network.
- **Connection:** a path carrying packets from an output port to an input port, usually buffered.
- **Network:** the configuration of component instances and connections that forms an application.

Example order pipeline:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> R["Risk check"]
    R --> D["Route"]
    D --> A["Approved sink"]
    D --> X["Rejected sink"]
~~~

Each block can be developed and tested independently. The network decides which component connects to which, which port data flows through, and how much buffer capacity exists.

### 1.1. Why Is It Called Flow-Based?

The focus of the program is the flow of packets between components. A component does not need to know who the next component is; it only knows the input ports and output ports provided by the network.

Example:
- Component `ValidateOrder` receives `Order` and emits `ValidOrder` or `ValidationError`.
- Component `EnrichCustomer` receives `ValidOrder` and looks up customer information.
- Component `RouteByRisk` selects the appropriate output port.
- Component `PersistOrder` writes data to storage.

The network can replace `PersistOrder` with a different sink without rewriting validation or enrichment logic, as long as the port contracts remain compatible.

### 1.2. The Network Describes Structure; Components Describe Behavior

Separating these two aspects reduces coupling:
- Components define packet processing behavior.
- The network defines topology, wiring, configuration, and deployment.
- The runtime manages starting, connecting, scheduling, and stopping components.

A component should not locate or call another component directly. If component A calls component B directly, the network loses its coordination role and components become harder to reuse.

## 2. Four Core Concepts

### 2.1. Component

A component is an independent processing unit. A well-designed component typically:
- Has a single, clearly named responsibility.
- Receives data through input ports.
- Emits results through output ports.
- Does not depend on the names or locations of other components.
- Has clear configuration and lifecycle.
- Can be tested with input packets and expected output packets.

For example, a `FilterByStatus` component only decides whether a packet satisfies a condition. It should not simultaneously open a database connection, send emails, and write audit logs if those behaviors have separate lifecycles and failure modes.

A component can be stateless or stateful. If stateful, specify whether state belongs to an instance, a key, or the entire network; checkpointing and state recovery must also be clear.

### 2.2. Port

A port is a component's data interface.

- Input ports receive packets.
- Output ports emit packets.
- Ports have names, data types, and contracts.
- A component can have multiple input and output ports.

~~~mermaid
flowchart LR
    I1(("orders")) --> C["Order validator"]
    I2(("policy")) --> C
    C --> O1(("accepted"))
    C --> O2(("rejected"))
~~~

Port names should convey business meaning such as `orders`, `policy`, `accepted`, and `rejected`. Names like `input1` or `output2` are only useful in generated code or tiny examples.

### 2.3. Information Packet

A packet is the unit of data transferred over a connection. It can be:
- A record.
- An event.
- A message.
- A batch.
- A control message such as an end-of-stream or checkpoint marker.

Do not confuse a packet with a connection. The packet is the moving data; the connection is the mechanism that transports and temporarily buffers packets.

A packet should have a contract covering:
- Payload schema and version.
- Event ID / correlation ID.
- Key / partition.
- Timestamp and time domain.
- Metadata / headers.
- Maximum size.
- Error or control type.

If a component modifies the payload, specify which metadata is preserved, changed, or added.

### 2.4. Connection and Buffer

A connection links a source component's output port to a target component's input port. In classic FBP, a connection usually has a bounded FIFO buffer so sending and receiving components are decoupled in time.

~~~mermaid
flowchart LR
    P["Producer component"] --> OP(("output port"))
    OP --> Q[["Bounded FIFO buffer"]]
    Q --> IP(("input port"))
    IP --> C["Consumer component"]
~~~

Buffering decouples the instantaneous processing speeds of producer and consumer:
- If the producer is faster, packets can wait in the buffer.
- If the consumer is faster, the consumer waits for the next packet.
- When the buffer is full, the producer must wait or apply the defined policy.
- When the buffer is empty, the consumer waits for data.

Buffering eliminates the need for a component to synchronously call the next component. It also establishes an explicit limit on how much data waits in memory.

## 3. How the Network Executes

An FBP runtime typically instantiates components, wires ports, and launches the processing tasks. Depending on the runtime, each component may run on its own thread, a worker pool, or a shared scheduler.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant Q as Connection buffer
    participant F as Filter
    participant Q2 as Output buffer
    participant K as Sink

    S->>Q: put(packet)
    Q->>F: take(packet)
    F->>Q2: put(packet if valid)
    Q2->>K: take(packet)
    K->>K: process and write result
~~~

The key point is that the network expresses dependencies through data. The producer does not need to know which thread the consumer runs on. The consumer does not need to know whether the packet came from an API, a file, or another component.

### 3.1. Temporal Decoupling

Two components connected through a buffer do not need to execute at the exact same moment:
- The producer can emit a packet earlier.
- The consumer can receive the packet later.
- The buffer holds the packet across that timing gap.

This is a form of temporal decoupling. It absorbs short bursts, though it does not increase long-term throughput if the consumer is persistently slower than the producer.

### 3.2. Scheduling and Concurrency

The runtime must decide:
- Which components run.
- How many components run concurrently.
- Whether a component waiting for input occupies a worker.
- When an output buffer is full, whether the producer blocks or suspends.
- When a component fails, whether the network continues, restarts, or stops.

One runtime might use a blocking thread per component; another might use an event loop or cooperative scheduling. The network model does not force every implementation to share the same scheduling strategy.

### 3.3. Avoid Relying on Unguaranteed Ordering

If two branches run concurrently, their completion order can vary with load and scheduling. If business logic requires ordering:
- Specify the ordering scope: global, per-partition, or per-key.
- Attach sequence numbers or versions if needed.
- Use merge/join operators with explicit rules.
- Do not rely on accidental thread timing.

## 4. Fan-Out, Fan-In, and Stream Composition Patterns

### 4.1. Fan-Out: One Source, Multiple Branches

One output can send packets to multiple branches:
- Send copies to audit and analytics.
- Route data by type.
- Split one record into multiple records.
- Send notifications to multiple systems.

~~~mermaid
flowchart LR
    S["Source"] --> R["Router"]
    R --> A["Audit"]
    R --> B["Analytics"]
    R --> C["Notification"]
~~~

Define the fan-out semantics:
- Is each packet broadcast to all branches or routed to only one branch?
- Does each branch have its own buffer?
- If one branch is slow, are other branches blocked?
- If one branch fails, does it retry independently or fail the entire network?
- Is packet dropping acceptable on an optional branch?

Broadcasting to multiple branches increases packet counts and memory usage proportionally to the number of branches. If one required branch is slow, the network may experience backpressure driven by that branch.

### 4.2. Fan-In: Multiple Sources, One Branch

Fan-in combines multiple input streams into one component:
- Merging events from multiple partitions.
- Combining primary data and reference data.
- Joining an order with a customer profile.
- Aggregating results from multiple workers.

Distinguish between:
- **Merge:** forwards packets from multiple inputs under a policy, without necessarily combining payloads.
- **Join:** combines related packets by key/time.
- **Aggregate:** accumulates multiple packets into a summarized result.

A fast input can starve a slow input without a fairness policy. Joins may retain state while waiting for matching packets; you must bound state and define timeouts/late data handling.

### 4.3. Split, Route, and Filter

| Composition | Behavior | Example |
| --- | --- | --- |
| Filter | Drops packets failing a condition | Keep only valid orders |
| Split | One packet produces multiple packets | Split an order into order lines |
| Route | Chooses one output based on a condition | Send high-risk orders to review |
| Broadcast | Sends a packet to multiple outputs | Audit and analytics |
| Merge | Combines multiple streams | Collect events from multiple sources |
| Join | Pairs records by key/time | Order + customer |
| Aggregate | Accumulates by key/window | Daily total revenue |

Operator names may vary across tools, but their semantics must be defined in the port/network contract.

## 5. Cycles and Feedback Loops

An FBP network does not have to be strictly a DAG. A buffered connection can form a feedback loop:

~~~mermaid
flowchart LR
    I["Input"] --> P["Process"]
    P --> D["Decision"]
    D -->|retry| Q["Delay / retry queue"]
    Q --> P
    D -->|success| O["Output"]
~~~

Feedback is useful for retries, control loops, and iterative processing. However, cycles require termination rules:
- Maximum retry count.
- Deadline or TTL.
- Termination condition.
- Backoff.
- Duplicate handling.
- Full-queue policy.

If a cycle only emits packets without a termination condition, the network can run forever. If components in a cycle wait for packets from another port that can never be produced, the graph can deadlock.

### 5.1. Deadlocks in a Network

Deadlocks can occur when:
- Component A holds a resource while waiting for a packet from B.
- Component B holds a resource while waiting for a packet from A.
- A full buffer on one edge prevents a producer from emitting a packet needed to drain another edge.
- A join waits for all inputs while upstream is blocked by a cycle buffer.

Ways to reduce risk:
- Do not hold locks/transactions while waiting indefinitely for input.
- Bound cycles and specify initial/control packets if required by the runtime.
- Test graphs with small buffer sizes.
- Apply timeouts and cancellation to external operations.
- Monitor queue occupancy and wait times per port.

## 6. Flow Control and Backpressure

A bounded buffer creates a throttling point. When the consumer is slow and the buffer fills up, the producer cannot continue writing without applying a policy.

| Policy | Behavior When Buffer Is Full | When Appropriate |
| --- | --- | --- |
| Block producer | Producer waits until space opens | Packets must be kept and blocking is acceptable |
| Suspend/yield | Runtime suspends the producer | Runtime supports cooperative scheduling |
| Reject | Rejects new packets | Caller can retry or report overload |
| Drop newest | Discards the newest incoming packet | Newer data is less critical |
| Drop oldest | Discards the oldest buffered packet | Latest state is preferred |
| Spill to disk | Moves buffered data to storage | Long bursts must be absorbed and I/O is acceptable |
| Throttle | Slows the producer rate | Source rate can be controlled |

No single policy fits all data. Dropping is safe only when the contract permits packet loss. For orders, payments, or ledgers, you must preserve data, reject cleanly, or persist durably.

### 6.1. A Bounded Buffer Is Not End-to-End Backpressure

A bounded queue can block a local producer. However, if an external source keeps pushing into an unbounded queue upstream of the network, memory will still grow.

End-to-end backpressure must propagate backward to the data generator or a controllable boundary:
- Pause/resume the source.
- Propagate demand.
- Throttle poll rate.
- Cap in-flight requests.
- Reject early under overload.

Reactive Streams defines a demand protocol via subscription/request so a publisher knows how many elements a subscriber can accept. A `BlockingQueue` applies backpressure simply by blocking at `put`; it is simpler and may occupy a thread.

### 6.2. Choosing Buffer Size

If the buffer is too small:
- The producer blocks frequently.
- Short bursts introduce latency spikes.
- Throughput may drop due to context switching.

If the buffer is too large:
- Many packets are held in memory.
- Queueing latency increases.
- Overload is masked longer.
- Restarts may require draining/replaying a large backlog.

An initial estimate is:

\[
bufferCapacity \approx arrivalRate \times burstDuration
\]

For example, if a source can emit 500 packets/second and needs to absorb a 2-second burst, an initial buffer size around 1,000 packets can be tested. This is only a starting point; load test, bound bytes, and measure latency.

### 6.3. Counting Packets Alone Is Not Enough

Packets vary in size. A buffer of 1,000 packets might use a few MB if each packet is small, or many GB if packets carry large payloads. Bound all of the following:
- Packet count.
- Total bytes.
- Maximum size per packet.
- Number of in-flight packets outside the queue.

## 7. Data Contracts Between Ports

A port is a component's public interface. Its contract should document:
- Name and direction.
- Schema/type and version.
- Required/optional/null semantics.
- Units/precision.
- Event ID, business key, and partition.
- Timestamp/time domain.
- Ordering guarantees.
- Cardinality/fan-out.
- Error channel.
- Delivery/retry semantics.
- Buffer capacity and flow-control behavior.

For example, input port `orders` receives `OrderEvent v2`, requiring `eventId`, `orderId`, and `eventTime`; output port `accepted` emits `AcceptedOrder v1`. If an output changes `amount` from minor currency units to decimal major units, that is a semantic change requiring migration/versioning even if the field name stays the same.

### 7.1. Port Compatibility

When connecting an output port to an input port, the graph builder should check:
1. Are types/schemas compatible?
2. Are required fields provided?
3. Do units, precision, and null semantics match?
4. Are keys/partitions and timestamps preserved?
5. Do ordering/delivery guarantees satisfy the consumer?
6. Are cardinality and fan-out appropriate?
7. Is the error output wired or handled?
8. Do buffer/flow-control policies handle the expected load?

If they are not yet compatible, introduce an explicit adapter such as schema mapping, repartitioning, timestamp assignment, or deduplication. Do not silently cast or drop metadata.

## 8. Error Handling and Recovery

Distinguish between data errors and execution errors.

A **data error** is a packet violating the contract or business rules:
- Missing required field.
- Invalid format.
- Out-of-range value.
- Unsupported schema version.

Such packets can be routed to an error port, quarantine, or DLQ for later handling.

An **execution error** occurs when a component or dependency cannot continue:
- Database unavailable.
- Corrupted state.
- Out of memory.
- Executor shut down.
- Unrecoverable network resource failure.

Depending on requirements, the runtime can retry the component, restart part of the network, or stop the entire graph.

### 8.1. Error Port

An error packet should retain enough diagnostic context:
- Original event ID or reference.
- Component/port where the error occurred.
- Error code/category.
- Attempt count.
- Timestamp.
- Correlation ID.
- Payload stripped of sensitive data.

Never send secrets, tokens, or raw sensitive payloads into logs or DLQs.

### 8.2. Retries and Idempotency

Retries can replay a packet. If a component writes to a database or calls a payment API, side effects must be idempotent or use a stable deduplication key. A retry policy needs:
- Maximum attempt count.
- Backoff and jitter.
- Deadline.
- Transient vs. permanent error classification.
- Preserved event identity.
- Protection against retry storms.

Do not infinitely retry a packet with an invalid schema; it belongs in quarantine or a dead-letter queue.

### 8.3. Durability and Replay

FBP describes how components connect and exchange packets; durability and checkpointing do not appear automatically just because a network has buffers. Recovering from a process crash requires source replay, durable queues, state checkpoints, and sink idempotency/transactions as needed.

Specify clearly:
- Which packets have been ACKed.
- Which offsets/sequences have been committed.
- Whether buffers are persisted.
- Whether component state is checkpointed.
- Where replay resumes from.
- Whether side effects can be repeated.

## 9. Component and Network Lifecycle

A component typically has a lifecycle:
1. **Configure:** receive configuration and port bindings.
2. **Initialize:** allocate local resources.
3. **Start:** begin accepting packets.
4. **Process:** continuously process packets.
5. **Stop:** stop accepting new packets and drain/cancel per policy.
6. **Close:** release resources owned by the component.

The network lifecycle must coordinate:
- Initializing dependencies in order.
- Starting sources and consumers properly to avoid producers filling buffers with no active consumer.
- Monitoring component health.
- Propagating cancellation/shutdown.
- Waiting for components to finish.
- Closing executors, clients, and connections according to ownership.

A component using a shared HTTP client only borrows that client; the application/container owns and closes it. The component must close each request's response body after reading it.

### 9.1. Graceful Shutdown

When stopping the network:
- Stop accepting new inputs.
- Stop generating new retries/fan-outs.
- Allow queued packets to finish within a grace period.
- Persist checkpoints/offsets if supported by the runtime.
- Cancel remaining operations once the deadline expires.
- Close resources owned by the network/components.
- Shut down runtime executors.

If the process is killed abruptly, cleanup callbacks are not guaranteed to run. Durable queues, leases/TTLs, and startup recovery must handle orphaned resources.

## 10. Observing and Operating a Network

A network requires observability at both the flow and component levels.

Useful metrics:
- Packets in/out per port.
- Queue depth and queue bytes.
- Queue wait time.
- Component processing latency.
- Input/output rates.
- Rejected/dropped packets.
- Retry/DLQ counts.
- Active components/workers.
- Resource usage and connection pools.
- Checkpoint age/restore duration if applicable.

~~~mermaid
flowchart TD
    N["Network metrics"] --> P["Per-port throughput"]
    N --> Q["Queue depth / bytes"]
    N --> L["Processing latency"]
    N --> E["Error / retry / DLQ"]
    N --> R["Resource usage"]
    P --> A["Capacity and bottleneck analysis"]
    Q --> A
    L --> A
    E --> A
    R --> A
~~~

Use a correlation ID or event ID in logs and traces to follow a packet across multiple components. Avoid using per-packet unique IDs as high-cardinality metric labels.

## 11. Ecosystem of Tools and Frameworks

Tools may all represent processing flows yet differ in goals, runtimes, and semantics. Do not treat them all as the same FBP engine.

### 11.1. Node-RED

Node-RED is a visual flow-programming environment based on nodes and wires, commonly used to connect APIs, devices, events, and services. Users wire nodes via the editor, configure message flows, and deploy to a Node.js runtime.

Appropriate when:
- Building API/IoT integrations or event-driven automation.
- Wanting visual inspection and editing of flows.
- Integration teams need to iterate quickly on logic.

Points to watch:
- Manage credentials and editor access permissions.
- Control flow versions/exports.
- Define message handling when nodes are slow or fail.
- Track context/state and persistence.

### 11.2. Apache NiFi

Apache NiFi focuses on dataflow automation: ingesting, routing, transforming, buffering, and moving data between systems. Flows are built from processors, connections, relationships, and process groups.

Appropriate when:
- Ingesting data from many sources.
- Routing and transforming files/messages.
- Needing flow management, queues, provenance, and pipeline operations.
- Wanting configurable backpressure thresholds and prioritization on connections.

Points to watch:
- Queues can accumulate data; configure thresholds and retention.
- Choose processors according to throughput and resource profile.
- Operate clusters, security policies, and provenance storage properly.

### 11.3. NoFlo

NoFlo is a JavaScript runtime built on flow-based programming principles. A network is defined from components with ports wired into a graph. It stays close to classic FBP and is useful for learning how to separate components from networks.

Appropriate when:
- Building JavaScript networks using components and ports.
- Expressing logic as a graph.
- Experimenting with FBP architecture and component reuse.

Verify compatibility with your project's runtime/dependencies and operational requirements before choosing it for a production system.

### 11.4. Spring Integration

Spring Integration provides an integration flow model for Java/Spring applications using messages, channels, endpoints, transformers, routers, filters, and aggregators.

Appropriate when:
- The application already uses Spring.
- Connecting message brokers, files, HTTP, and services.
- Defining integration flows in Java/configuration.
- Combining message channels with enterprise integration patterns.

It shares many ideas with FBP, though runtime semantics depend on specific channels, executors, endpoints, and configurations.

### 11.5. Apache Camel

Apache Camel is a system integration framework based on routes and enterprise integration patterns. Routes describe messages moving through endpoints, processors, filters, splitters, aggregators, and error handlers.

Appropriate when:
- Connecting diverse protocols and systems.
- Using a route DSL to describe message flows.
- Needing enterprise integration patterns and a rich component ecosystem.

Camel is a route-based integration/routing framework; do not assume every route shares the exact semantics of an FBP component network or Reactive Streams demand.

### 11.6. Akka Streams and Apache Pekko Streams

Akka Streams and Apache Pekko Streams build stream graphs with sources, flows, and sinks. They are based on Reactive Streams semantics, providing materialization and backpressure across stages.

Appropriate when:
- Processing continuous streams.
- Requiring end-to-end demand regulation.
- Composing asynchronous graphs with buffers, throttling, maps, merges, and broadcasts.
- Controlling materialized resources and stream lifecycles.

This is a graph-based stream processing ecosystem close to FBP in stage wiring, while providing an explicit demand/backpressure protocol. When choosing an implementation, consider current runtimes, versions, licenses, and deployment ecosystems.

### 11.7. Quick Comparison

| Tool/Framework | Primary Model | Notable Use Cases |
| --- | --- | --- |
| Node-RED | Visual node/wire flows | IoT, API integration, automation |
| Apache NiFi | Processor/connection dataflow | Ingestion, routing, data movement |
| NoFlo | JavaScript FBP components/networks | FBP architecture and component reuse |
| Spring Integration | Message channels/endpoints/flows | Java/Spring integration |
| Apache Camel | Routes and integration patterns | Protocol/system integration |
| Akka/Pekko Streams | Reactive stream graphs | Async stream processing, backpressure |

### 11.8. Choosing Tools by Requirement

Start from system requirements:
- Need a visual interface to operate flows? Consider Node-RED or NiFi.
- Need ingestion, routing, and provenance? Consider NiFi.
- Need explicit FBP components/networks in JavaScript? Consider NoFlo.
- Building a Spring application? Consider Spring Integration.
- Need to connect many protocols using route patterns? Consider Camel.
- Need stream graphs with demand/backpressure? Consider Akka/Pekko Streams.

Beyond features, evaluate:
- Team skills.
- Integration with existing systems.
- Throughput, latency, and memory.
- Failure/retry semantics.
- Security and secret management.
- Observability and debugging.
- Deployment, scaling, and upgrades.
- License, support, and community.

## 12. Java 17: Building a Small Network with Bounded BlockingQueues

This example simulates FBP using three concurrently running components:
- `Source` emits integers.
- `EvenFilter` forwards only even numbers.
- `Sink` receives and prints results.

Each connection is a bounded `ArrayBlockingQueue`. An `END` packet signals end-of-stream. When a queue is full, `put()` blocks the producer; when empty, `take()` blocks the consumer. This is a simple form of flow control via blocking queues.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;
import java.util.function.Predicate;

public final class FlowBasedNetwork {
    enum Kind {
        DATA,
        END
    }

    record Packet<T>(Kind kind, T value) {
        Packet {
            Objects.requireNonNull(kind);
            if (kind == Kind.DATA) {
                Objects.requireNonNull(value);
            } else if (value != null) {
                throw new IllegalArgumentException(
                    "END packet cannot carry a value"
                );
            }
        }

        static <T> Packet<T> data(T value) {
            return new Packet<>(Kind.DATA, value);
        }

        static <T> Packet<T> end() {
            return new Packet<>(Kind.END, null);
        }
    }

    interface Component {
        void run() throws InterruptedException;
    }

    static final class Source implements Component {
        private final BlockingQueue<Packet<Integer>> output;
        private final int count;

        Source(BlockingQueue<Packet<Integer>> output, int count) {
            this.output = Objects.requireNonNull(output);
            this.count = count;
        }

        @Override
        public void run() throws InterruptedException {
            for (int value = 1; value <= count; value++) {
                output.put(Packet.data(value));
            }
            output.put(Packet.end());
        }
    }

    static final class EvenFilter implements Component {
        private final BlockingQueue<Packet<Integer>> input;
        private final BlockingQueue<Packet<Integer>> output;
        private final Predicate<Integer> predicate;

        EvenFilter(
                BlockingQueue<Packet<Integer>> input,
                BlockingQueue<Packet<Integer>> output,
                Predicate<Integer> predicate) {
            this.input = Objects.requireNonNull(input);
            this.output = Objects.requireNonNull(output);
            this.predicate = Objects.requireNonNull(predicate);
        }

        @Override
        public void run() throws InterruptedException {
            while (true) {
                Packet<Integer> packet = input.take();

                if (packet.kind() == Kind.END) {
                    output.put(Packet.end());
                    return;
                }

                if (predicate.test(packet.value())) {
                    output.put(packet);
                }
            }
        }
    }

    static final class Sink implements Component {
        private final BlockingQueue<Packet<Integer>> input;
        private final Consumer<Integer> consumer;

        Sink(
                BlockingQueue<Packet<Integer>> input,
                Consumer<Integer> consumer) {
            this.input = Objects.requireNonNull(input);
            this.consumer = Objects.requireNonNull(consumer);
        }

        @Override
        public void run() throws InterruptedException {
            while (true) {
                Packet<Integer> packet = input.take();

                if (packet.kind() == Kind.END) {
                    return;
                }

                consumer.accept(packet.value());
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Packet<Integer>> sourceToFilter =
            new ArrayBlockingQueue<>(4);

        BlockingQueue<Packet<Integer>> filterToSink =
            new ArrayBlockingQueue<>(4);

        List<Component> network = List.of(
            new Source(sourceToFilter, 20),
            new EvenFilter(sourceToFilter, filterToSink, value -> value % 2 == 0),
            new Sink(filterToSink, value -> System.out.println("received=" + value))
        );

        ExecutorService workers = Executors.newFixedThreadPool(network.size());
        CompletionService<Void> completion =
            new ExecutorCompletionService<>(workers);
        List<Future<Void>> tasks = new ArrayList<>();

        try {
            for (Component component : network) {
                tasks.add(completion.submit(() -> {
                    component.run();
                    return null;
                }));
            }

            for (int i = 0; i < network.size(); i++) {
                completion.take().get();
            }
        } catch (ExecutionException error) {
            tasks.forEach(task -> task.cancel(true));
            workers.shutdownNow();
            throw new IllegalStateException(
                "A network component failed",
                error.getCause()
            );
        } catch (InterruptedException error) {
            tasks.forEach(task -> task.cancel(true));
            workers.shutdownNow();
            Thread.currentThread().interrupt();
            throw error;
        } finally {
            workers.shutdown();
            try {
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    workers.shutdownNow();
                }
            } catch (InterruptedException error) {
                workers.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
~~~

### 12.1. Reading the Network

`Source`, `EvenFilter`, and `Sink` only know the queues corresponding to their ports. They do not call one another directly. The network creates two connections and starts the three components.

`Source` emits packets into the first queue. `EvenFilter` reads packets, evaluates the predicate, and forwards valid packets to the second queue. `Sink` receives and processes packets. The `END` packet passes through the filter to tell the sink to stop.

### 12.2. Why Is the Queue Capacity 4?

A small capacity makes flow control easy to observe:
- If the filter processes slowly, the first queue can fill up.
- When the queue is full, `Source.put()` must wait.
- When the sink is slow, the second queue fills up and the filter must wait.
- Once the consumer reads a packet, the producer resumes.

In a real system, capacity must be chosen based on packet size, bursts, throughput, and latency. This example counts packets and does not yet bound bytes.

### 12.3. This Example Is Not Yet a Production Runtime

The code snippet illustrates network structure and blocking buffers. A production runtime also needs:
- A typed port registry and connection validation.
- Component configuration/schema validation.
- Error ports, retries, and dead-lettering.
- Cancellation tokens and deadlines.
- Metrics for queue depth, byte size, and processing latency.
- Durable sources/queues/checkpoints if replay is needed.
- Resource ownership management and graceful shutdown.
- Fan-out/fan-in and fairness policies.

`END` is a control packet for a single connection. With multiple producers or multiple partitions, you must specify the number of control packets, merge rules, and overall network termination conditions; do not use a single sentinel if it could stop a consumer before other producers finish emitting.

## 13. Testing Networks and Components

Testing individual components:
- Valid packets yield expected outputs.
- Invalid packets follow the proper error path.
- Components do not mutate immutable payloads outside the contract.
- Components terminate properly upon receiving control packets.
- Resources are closed on both success and failure.

Testing the network:
- Correct port wiring.
- Schema/type compatibility.
- Producer faster than consumer.
- Full and empty buffer behavior.
- One branch failing in a fan-out.
- Fan-in with inputs arriving at different rates.
- Cycles with termination conditions.
- Cancellation when a component hangs.
- Retries without duplicate side effects.
- Restarts/replay from checkpoints if supported by the runtime.

Do not check only the final output. Inspect queue occupancy, rejected/dropped packets, and component state on failures.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Component calls another component directly | Coupling and poor reusability | Communicate via ports/connections |
| Ports lack schema contracts | Mismatched types or units | Declare types, versions, and semantics |
| Unbounded queues | Heap grows when consumer slows down | Bounded buffers and admission control |
| Treating a bounded queue as end-to-end backpressure | External sources can still accumulate data | Propagate demand/pause/throttle to source |
| Undefined fan-out semantics | Unexpected packet loss or duplication | Explicitly choose broadcast, route, or split |
| Unbounded join state | Memory grows with skewed inputs | Keys/windows/timeouts and state retention |
| Cycle without termination condition | Network runs indefinitely | Retry limits, TTLs, and termination rules |
| Retrying non-idempotent packets | Repeated side effects | Event IDs and dedupe/transactions |
| Single sentinel for multiple producers | Consumer stops prematurely | Per-producer/partition end markers or completion barrier |
| Closing a shared client in a borrowing component | Other components fail | Application/container retains ownership |
| Not observing queues | Bottlenecks hidden until overload | Queue depth, bytes, wait, and latency metrics |
| Treating FBP buffers as durable logs | Packets lost on process crash | Dedicated durable queues/checkpoints/replay |

## 15. Self-Practice Exercises

**Exercise 1 — Distinguish Component and Network.**

An address-normalization component is used in two applications with different topologies. Which parts should be reused?

*Hint:* Reuse the component and its port contracts; each network defines its own connections and topology.

**Exercise 2 — Design Ports.**

A `RiskCheck` component needs to receive orders and policies, and emit approved or rejected packets. Define its input/output ports and minimal schemas.

*Hint:* Two inputs `orders`, `policy`; two outputs `approved`, `rejected`; preserve event ID, order ID, timestamp, and error code.

**Exercise 3 — Buffer Sizing.**

A producer emits 200 packets/second and must absorb a 3-second burst. Roughly how many packets should the initial buffer hold?

*Hint:* 200 × 3 = 600 packets, then load test and check the byte budget.

**Exercise 4 — Backpressure.**

One branch's queue is full, yet the source continues receiving messages. Why is a bounded queue alone insufficient?

*Hint:* Flow control must propagate back to the source or ingestion boundary; if an upstream queue is unbounded, memory still grows.

**Exercise 5 — Fan-Out.**

A packet must be sent to both audit and analytics. Analytics becomes slow. Which policies must be decided?

*Hint:* Separate buffers, required vs. optional branches, block/reject/drop/spill behavior, and per-branch error handling.

**Exercise 6 — Cycles.**

A network retries packets when an API fails. What conditions prevent infinite retries?

*Hint:* Attempt limits, deadlines, exponential backoff, transient error classification, and DLQ.

**Exercise 7 — Tool Selection.**

A team needs to ingest files, route, transform, and track provenance via an operational UI. Which tool should be evaluated first?

*Hint:* Apache NiFi fits dataflow automation and provenance; still verify throughput, security, and deployment.

**Exercise 8 — FBP and Reactive Streams.**

A pipeline must process a continuous stream with demand propagated backward across stages. What should be considered when choosing Akka/Pekko Streams over a network using `BlockingQueue`?

*Hint:* Reactive Streams provides a demand/backpressure protocol; `BlockingQueue` blocks threads at edges and does not automatically propagate demand across all sources.

## Conclusion

Flow-based programming models an application as a network of components connected through ports and connections. Packets travel through buffers, decoupling components in time and enabling concurrent execution. The network defines topology; components focus on single responsibilities and can be reused.

For a stable network, establish clear port/packet contracts, bounded buffers, fan-in/fan-out policies, flow control, error/retry handling, lifecycle management, and observability. Bounded queues provide only local blocking flow control; end-to-end backpressure must propagate to sources or use a demand protocol like Reactive Streams. When choosing tools, base decisions on integration type, operational requirements, durability, throughput, and actual semantics rather than just a visual graph UI.
