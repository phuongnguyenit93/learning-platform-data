# Simulating a Process Network with Queues and Investigating Deadlocks

In a process network, each process (or actor) executes a sequence of operations on tokens and exchanges data through FIFO channels. A process may have to wait when no token is available to read. With bounded-capacity channels, a process may also have to wait when a queue is full and cannot accept more tokens yet.

These two situations lead to two important kinds of deadlocks:

- **Read deadlock:** processes wait for tokens from one another, yet none can produce the first token. A feedback loop with no initial tokens is a classic example.
- **Bounded-buffer deadlock:** processes block each other's progress because they try to write to full queues before reading data that another process needs consumed.

This project builds a Java 17 simulator to model processes, FIFO channels, a scheduler, and a wait-for graph. You will run experiments with empty queues, queues with initial tokens, unbounded queues, and bounded-capacity queues; from there you identify deadlock conditions and evaluate ways to resolve them.

## 1. Project Objectives

After completing this project, you can:

1. Model a process network using actors and FIFO channels.
2. Distinguish a blocking read from a blocking write.
3. Explain the role of initial tokens in a feedback cycle.
4. Simulate a bounded buffer and observe the impact of capacity.
5. Build a deterministic scheduler to run each executable step.
6. Construct a wait-for graph and detect wait cycles.
7. Distinguish a deadlock from a process simply waiting on external input data.
8. Compare the effects of changing topology, operation order, initial tokens, and queue capacity.

**Deliverables:** simulator code, logs from the experiments, wait-for graphs for at least two deadlock cases, and a short report explaining root causes and remedies.

## 2. Background and Model

A process network consists of:

- **Process:** an execution unit with state and an operation program.
- **Token:** data passed between processes.
- **Channel:** a FIFO queue connecting a producer to a consumer.
- **Scheduler:** picks a process and lets it execute its next step.
- **Wait-for graph:** a graph describing which process is waiting on which process to release a condition.

In the ideal Kahn Process Network (KPN) model, channels are unbounded FIFOs: reads block when a channel is empty, while writes never block because the channel can always accept more tokens. Processes can be modeled as deterministic functions over input sequences.

When implemented with bounded queues, writes can also block when a channel is full. This is an important change in semantics: finite capacity can introduce additional deadlocks due to circular wait, even when the graph can run with unbounded channels.

### 2.1. Two Blocking Conditions

| Operation | Condition to execute | When unmet |
| --- | --- | --- |
| Read(channel) | Channel has at least one token | Process waits for producer |
| Write(channel, token) | Channel has an empty slot | Process waits for consumer |

FIFO queues ensure tokens are read in the order they were written. Capacity is the maximum number of tokens a queue holds at one time. An initial token is a token already present in a channel before the scheduler starts.

### 2.2. Wait-for Graph

With a single-producer, single-consumer model per channel:

- A process blocked reading an empty channel waits on that channel's producer.
- A process blocked writing a full channel waits on that channel's consumer.

Example:

```mermaid
flowchart LR
    A["Process A"] -->|"waits for token"| B["Process B"]
    B -->|"waits for token"| A
```

When no operation can run and the wait-for graph has a cycle, the system is in a circular-wait deadlock. If there is no cycle yet processes remain blocked, check whether a producer has finished, an external source has not emitted data yet, or a channel is misconfigured; do not automatically conclude every stalled state is a circular deadlock.

## 3. Scope and Technical Requirements

- JDK 17 or higher.
- No external libraries required.
- Logical-step simulation; do not use real threads or **Thread.sleep()** to determine ordering.
- Each process has a finite program of operations.
- Each channel in the simulator has one producer and one consumer so wait-for edges are unambiguous.
- FIFO channels have finite or unbounded capacity.
- The scheduler runs round-robin in declared process order.
- Each time a process successfully executes an operation, the scheduler records one step of progress.

Logical-step simulation makes experiments repeatable: the same topology, initial tokens, and process order produce the exact same trace. This is an educational model for analyzing blocking conditions; it does not replace benchmarks or schedulers of a real distributed runtime.

## 4. Designing the Experiments

You will build five groups of scenarios and run seven variants to compare topology, initial tokens, queue capacity, and operation ordering.

### Experiment A — Linear Pipeline Operating Normally

```mermaid
flowchart LR
    S["Source"] -->|"FIFO, capacity 2"| M["Transform"]
    M -->|"FIFO, capacity 2"| K["Sink"]
```

Source emits three tokens 1, 2, 3. Transform reads each token, adds 10, and sends the result. Sink reads three output tokens. Expected results are 11, 12, 13.

The queues have capacity 2 so the scheduler must coordinate producer and consumer. If a queue is full, source waits; once transform reads a token, source can continue.

### Experiment B — Feedback Cycle Without Initial Tokens

```mermaid
flowchart LR
    A["A"] -->|"A to B: empty"| B["B"]
    B -->|"B to A: empty"| A
```

Programs:

- A: read channel B→A, then write a token to A→B.
- B: read channel A→B, then write a token to B→A.

Both processes block on read over empty channels. Neither process can reach its write operation. The wait-for graph contains the cycle A→B→A.

### Experiment C — Adding an Initial Token to Break the Initial Deadlock

Keep the topology of Experiment B, but add one initial token to channel B→A. A can read that token and send a token to A→B; B reads the new token and continues the cycle. With finite programs in the simulator, A also reads the token B sends back to complete its iteration.

An initial token is not a speedup trick. It changes the starting state of the feedback graph and allows one process to perform the first firing.

### Experiment D — Bounded-Buffer Deadlock

Both channels A→B and B→A have capacity 1 and already contain one initial token each. Both A and B attempt to write before reading:

```mermaid
flowchart LR
    A["A: write A to B"] -->|"queue A to B is full"| B["B"]
    B -->|"queue B to A is full"| A
```

A cannot write to A→B because the queue is full; it needs B to read to free a slot. B cannot write to B→A because the queue is full; it needs A to read. Both are stuck at write operations and thus cannot drain the queue the other needs. This is a circular wait caused by bounded buffers.

### Experiment E — Comparing Capacity and Operation Ordering

Keep the initial data and send-before-receive programs unchanged:

- With unbounded channels, writes do not block and both processes can proceed to their reads.
- With capacity 2, each queue holds one token so there is still a slot for writing; the program can make progress.
- With capacity 1, both queues are full, creating a deadlock.

Next, try changing the order to receive-before-send at capacity 1. Reading the initial token frees a slot before writing, thereby avoiding circular wait in this schedule.

These outcomes depend directly on topology and operation programs. Increasing capacity is not a universal fix; it only resolves a deadlock if the new capacity suffices for the schedule and introduces no other wait cycle.

## 5. Simulator Design

### 5.1. Operation

The simulator supports four operations:

| Operation | Meaning |
| --- | --- |
| Send(channel, value) | Write a fixed token into the channel |
| Receive(channel) | Read the head token from the queue and save it into lastValue |
| Add(delta) | Add delta to the token just read |
| SendLast(channel) | Write lastValue into the channel |

Add and SendLast allow building transform pipelines. In deadlock experiments, Send and Receive suffice to create blocking scenarios.

### 5.2. Process State

Each process holds its name, list of operations, program counter pointing to the next operation, last token value read, and current blocked state if any.

A process finishes when its program counter passes the last operation. A process never skips past a blocked operation.

### 5.3. Channel

A channel holds its name, capacity, FIFO queue, producer name, and consumer name. The offer operation fails when the queue is full; poll returns no value when the queue is empty. Unbounded channels use the UNBOUNDED constant.

### 5.4. Scheduler

The scheduler iterates processes round-robin:

1. Skip finished processes.
2. Try the current operation of the process.
3. If the operation succeeds, advance the program counter and record trace output.
4. If the operation blocks, keep the program counter unchanged and record the reason.
5. Repeat while at least one operation makes progress.
6. If no operation makes progress, build the wait-for graph and check for cycles.

If all processes finish, the status is COMPLETED. If no progress is made and the wait-for graph has a cycle, the status is DEADLOCK_CYCLE. If there is no cycle, the status is STALLED_NO_CYCLE to prompt checking external sources or missing dependencies. A step limit catches non-terminating programs or runaway schedulers.

## 6. Complete Java 17 Code

Create ProcessNetworkDeadlockLab.java with the following content:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class ProcessNetworkDeadlockLab {
    static final int UNBOUNDED = Integer.MAX_VALUE;

    sealed interface Operation
            permits Send, Receive, Add, SendLast {}

    record Send(Channel channel, int value) implements Operation {}
    record Receive(Channel channel) implements Operation {}
    record Add(int delta) implements Operation {}
    record SendLast(Channel channel) implements Operation {}

    enum BlockKind {
        SEND_FULL,
        RECEIVE_EMPTY
    }

    record Blocked(BlockKind kind, Channel channel) {
        String description() {
            return kind + " channel=" + channel.name;
        }

        String dependency() {
            return kind == BlockKind.SEND_FULL
                    ? channel.consumer
                    : channel.producer;
        }
    }

    static final class Channel {
        private final String name;
        private final int capacity;
        private final String producer;
        private final String consumer;
        private final ArrayDeque<Integer> tokens = new ArrayDeque<>();

        Channel(
                String name,
                int capacity,
                String producer,
                String consumer,
                List<Integer> initialTokens) {
            if (capacity <= 0) {
                throw new IllegalArgumentException(
                        "Capacity must be positive or UNBOUNDED");
            }
            if (capacity != UNBOUNDED
                    && initialTokens.size() > capacity) {
                throw new IllegalArgumentException(
                        "Initial tokens exceed channel capacity");
            }
            this.name = Objects.requireNonNull(name);
            this.capacity = capacity;
            this.producer = Objects.requireNonNull(producer);
            this.consumer = Objects.requireNonNull(consumer);
            this.tokens.addAll(initialTokens);
        }

        boolean offer(int token) {
            if (capacity != UNBOUNDED && tokens.size() >= capacity) {
                return false;
            }
            tokens.addLast(token);
            return true;
        }

        Integer poll() {
            return tokens.pollFirst();
        }

        String snapshot() {
            String limit = capacity == UNBOUNDED
                    ? "unbounded"
                    : Integer.toString(capacity);
            return name + " size=" + tokens.size()
                    + "/" + limit + " tokens=" + tokens;
        }
    }

    static final class ProcessNode {
        private final String name;
        private final List<Operation> program;
        private int pc;
        private int lastValue;
        private Blocked blocked;

        ProcessNode(String name, List<Operation> program) {
            this.name = Objects.requireNonNull(name);
            this.program = List.copyOf(program);
        }

        boolean isDone() {
            return pc >= program.size();
        }

        boolean step(List<String> trace) {
            blocked = null;
            if (isDone()) {
                return false;
            }

            Operation operation = program.get(pc);
            if (operation instanceof Send send) {
                return send(send.channel(), send.value(), trace);
            }
            if (operation instanceof Receive receive) {
                Integer value = receive.channel().poll();
                if (value == null) {
                    blocked = new Blocked(
                            BlockKind.RECEIVE_EMPTY, receive.channel());
                    return false;
                }
                lastValue = value;
                trace.add(name + " RECEIVE " + receive.channel().name
                        + " token=" + value);
                pc++;
                return true;
            }
            if (operation instanceof Add add) {
                lastValue = Math.addExact(lastValue, add.delta());
                trace.add(name + " ADD " + add.delta()
                        + " result=" + lastValue);
                pc++;
                return true;
            }
            if (operation instanceof SendLast sendLast) {
                return send(sendLast.channel(), lastValue, trace);
            }
            throw new IllegalStateException(
                    "Unknown operation: " + operation);
        }

        private boolean send(
                Channel channel,
                int value,
                List<String> trace) {
            if (!channel.offer(value)) {
                blocked = new Blocked(BlockKind.SEND_FULL, channel);
                return false;
            }
            trace.add(name + " SEND " + channel.name + " token=" + value);
            pc++;
            return true;
        }

        String blockedDescription() {
            return blocked == null ? "not blocked" : blocked.description();
        }
    }

    enum Status {
        COMPLETED,
        DEADLOCK_CYCLE,
        STALLED_NO_CYCLE,
        STEP_LIMIT
    }

    record RunReport(
            Status status,
            int successfulSteps,
            List<String> trace,
            List<String> waitForEdges,
            List<String> blockedProcesses,
            List<String> channelStates) {}

    static final class ProcessNetwork {
        private final List<Channel> channels;
        private final List<ProcessNode> processes;
        private final Map<String, ProcessNode> byName =
                new LinkedHashMap<>();

        ProcessNetwork(
                List<Channel> channels,
                List<ProcessNode> processes) {
            this.channels = List.copyOf(channels);
            this.processes = List.copyOf(processes);
            for (ProcessNode process : processes) {
                if (byName.put(process.name, process) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate process name: " + process.name);
                }
            }
        }

        RunReport run(int maxSuccessfulSteps) {
            if (maxSuccessfulSteps <= 0) {
                throw new IllegalArgumentException(
                        "maxSuccessfulSteps must be positive");
            }

            List<String> trace = new ArrayList<>();
            int steps = 0;

            while (true) {
                if (allDone()) {
                    return report(Status.COMPLETED, steps, trace, Map.of());
                }
                if (steps >= maxSuccessfulSteps) {
                    return report(Status.STEP_LIMIT, steps, trace, Map.of());
                }

                boolean madeProgress = false;
                for (ProcessNode process : processes) {
                    if (steps >= maxSuccessfulSteps) {
                        break;
                    }
                    if (process.step(trace)) {
                        steps++;
                        madeProgress = true;
                    }
                }

                if (allDone()) {
                    return report(Status.COMPLETED, steps, trace, Map.of());
                }

                if (!madeProgress) {
                    Map<String, Set<String>> waitFor = buildWaitForGraph();
                    Status status = hasCycle(waitFor)
                            ? Status.DEADLOCK_CYCLE
                            : Status.STALLED_NO_CYCLE;
                    return report(status, steps, trace, waitFor);
                }
            }
        }

        private boolean allDone() {
            for (ProcessNode process : processes) {
                if (!process.isDone()) {
                    return false;
                }
            }
            return true;
        }

        private Map<String, Set<String>> buildWaitForGraph() {
            Map<String, Set<String>> graph = new LinkedHashMap<>();
            for (ProcessNode process : processes) {
                if (!process.isDone()) {
                    graph.put(process.name, new LinkedHashSet<>());
                }
            }

            for (ProcessNode process : processes) {
                if (process.isDone() || process.blocked == null) {
                    continue;
                }
                String dependency = process.blocked.dependency();
                ProcessNode target = byName.get(dependency);
                if (target != null && !target.isDone()) {
                    graph.get(process.name).add(dependency);
                }
            }
            return graph;
        }

        private RunReport report(
                Status status,
                int steps,
                List<String> trace,
                Map<String, Set<String>> waitFor) {
            List<String> edges = new ArrayList<>();
            for (Map.Entry<String, Set<String>> entry : waitFor.entrySet()) {
                for (String target : entry.getValue()) {
                    edges.add(entry.getKey() + " -> " + target);
                }
            }

            List<String> blocked = new ArrayList<>();
            for (ProcessNode process : processes) {
                if (!process.isDone()) {
                    blocked.add(
                            process.name + ": " + process.blockedDescription());
                }
            }

            List<String> channelStates = new ArrayList<>();
            for (Channel channel : channels) {
                channelStates.add(channel.snapshot());
            }

            return new RunReport(
                    status,
                    steps,
                    List.copyOf(trace),
                    List.copyOf(edges),
                    List.copyOf(blocked),
                    List.copyOf(channelStates));
        }
    }

    static boolean hasCycle(Map<String, Set<String>> graph) {
        Set<String> visiting = new HashSet<>();
        Set<String> visited = new HashSet<>();
        for (String node : graph.keySet()) {
            if (visit(node, graph, visiting, visited)) {
                return true;
            }
        }
        return false;
    }

    private static boolean visit(
            String node,
            Map<String, Set<String>> graph,
            Set<String> visiting,
            Set<String> visited) {
        if (visiting.contains(node)) {
            return true;
        }
        if (visited.contains(node)) {
            return false;
        }

        visiting.add(node);
        for (String next : graph.getOrDefault(node, Set.of())) {
            if (visit(next, graph, visiting, visited)) {
                return true;
            }
        }
        visiting.remove(node);
        visited.add(node);
        return false;
    }

    static void printReport(String title, RunReport report) {
        System.out.println();
        System.out.println("=== " + title + " ===");
        for (String line : report.trace()) {
            System.out.println("TRACE " + line);
        }
        System.out.println(
                "STATUS=" + report.status()
                        + " successfulSteps=" + report.successfulSteps());
        for (String edge : report.waitForEdges()) {
            System.out.println("WAIT_FOR " + edge);
        }
        for (String process : report.blockedProcesses()) {
            System.out.println("BLOCKED " + process);
        }
        for (String channel : report.channelStates()) {
            System.out.println("CHANNEL " + channel);
        }
    }

    static ProcessNetwork linearPipeline() {
        Channel input =
                new Channel("source-to-map", 2, "Source", "Map", List.of());
        Channel output =
                new Channel("map-to-sink", 2, "Map", "Sink", List.of());

        ProcessNode source = new ProcessNode(
                "Source",
                List.of(
                        new Send(input, 1),
                        new Send(input, 2),
                        new Send(input, 3)));

        ProcessNode transform = new ProcessNode(
                "Map",
                List.of(
                        new Receive(input), new Add(10), new SendLast(output),
                        new Receive(input), new Add(10), new SendLast(output),
                        new Receive(input), new Add(10), new SendLast(output)));

        ProcessNode sink = new ProcessNode(
                "Sink",
                List.of(
                        new Receive(output),
                        new Receive(output),
                        new Receive(output)));

        return new ProcessNetwork(
                List.of(input, output),
                List.of(source, transform, sink));
    }

    static ProcessNetwork emptyFeedbackCycle() {
        Channel ab =
                new Channel("A-to-B", UNBOUNDED, "A", "B", List.of());
        Channel ba =
                new Channel("B-to-A", UNBOUNDED, "B", "A", List.of());

        ProcessNode a = new ProcessNode(
                "A",
                List.of(new Receive(ba), new Send(ab, 2)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(new Receive(ab), new Send(ba, 3)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    static ProcessNetwork seededFeedbackCycle() {
        Channel ab =
                new Channel("A-to-B", UNBOUNDED, "A", "B", List.of());
        Channel ba =
                new Channel("B-to-A", UNBOUNDED, "B", "A", List.of(1));

        ProcessNode a = new ProcessNode(
                "A",
                List.of(
                        new Receive(ba),
                        new Send(ab, 2),
                        new Receive(ba)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(new Receive(ab), new Send(ba, 3)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    static ProcessNetwork sendBeforeReceiveCycle(int capacity) {
        Channel ab =
                new Channel("A-to-B", capacity, "A", "B", List.of(10));
        Channel ba =
                new Channel("B-to-A", capacity, "B", "A", List.of(20));

        ProcessNode a = new ProcessNode(
                "A",
                List.of(
                        new Send(ab, 101),
                        new Receive(ba),
                        new Receive(ba)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(
                        new Send(ba, 201),
                        new Receive(ab),
                        new Receive(ab)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    static ProcessNetwork receiveBeforeSendCycle() {
        Channel ab =
                new Channel("A-to-B", 1, "A", "B", List.of(10));
        Channel ba =
                new Channel("B-to-A", 1, "B", "A", List.of(20));

        ProcessNode a = new ProcessNode(
                "A",
                List.of(
                        new Receive(ba),
                        new Send(ab, 101),
                        new Receive(ba)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(
                        new Receive(ab),
                        new Send(ba, 201),
                        new Receive(ab)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    public static void main(String[] args) {
        printReport(
                "A - Linear pipeline",
                linearPipeline().run(100));
        printReport(
                "B - Empty feedback cycle",
                emptyFeedbackCycle().run(100));
        printReport(
                "C - Feedback cycle with initial token",
                seededFeedbackCycle().run(100));
        printReport(
                "D1 - Send-before-receive, unbounded channels",
                sendBeforeReceiveCycle(UNBOUNDED).run(100));
        printReport(
                "D2 - Send-before-receive, capacity one",
                sendBeforeReceiveCycle(1).run(100));
        printReport(
                "E - Receive-before-send, capacity one",
                receiveBeforeSendCycle().run(100));
        printReport(
                "F - Send-before-receive, capacity two",
                sendBeforeReceiveCycle(2).run(100));
    }
}
```

Compile and run:

```text
javac ProcessNetworkDeadlockLab.java
java ProcessNetworkDeadlockLab
```

## 7. Expected Results and How to Read the Trace

Execution time is not used to determine deadlock; outcomes depend on queue state and executable operations.

| Experiment | Expected result | Reason |
| --- | --- | --- |
| A — Linear pipeline | COMPLETED | Consumer drains input queues in turn |
| B — Empty feedback cycle | DEADLOCK_CYCLE | A and B both block reading for the first token |
| C — Seeded feedback cycle | COMPLETED | Initial token lets A start |
| D1 — Unbounded channels | COMPLETED | Sends do not block when queues are unbounded |
| D2 — Capacity one | DEADLOCK_CYCLE | Both queues are full, both processes block on send |
| E — Receive before send | COMPLETED | Reads free slots before writes |
| F — Capacity two | COMPLETED | Each queue has one free slot for the first send |

### 7.1. Linear Pipeline Output

The receive lines at the sink must show:

```text
TRACE Sink RECEIVE map-to-sink token=11
TRACE Sink RECEIVE map-to-sink token=12
TRACE Sink RECEIVE map-to-sink token=13
STATUS=COMPLETED successfulSteps=...
```

Process names in logs are case-sensitive as declared in the program. Queues should be empty at the end.

### 7.2. Empty Feedback Cycle

Expected wait-for graph:

```text
STATUS=DEADLOCK_CYCLE successfulSteps=0
WAIT_FOR A -> B
WAIT_FOR B -> A
BLOCKED A: RECEIVE_EMPTY channel=B-to-A
BLOCKED B: RECEIVE_EMPTY channel=A-to-B
```

No operation makes progress. Since both processes are waiting on the respective channel's producer, the cycle A→B→A proves circular wait in this model.

### 7.3. Bounded-Buffer Deadlock

With capacity 1 and each queue already containing one initial token:

```text
STATUS=DEADLOCK_CYCLE successfulSteps=0
WAIT_FOR A -> B
WAIT_FOR B -> A
BLOCKED A: SEND_FULL channel=A-to-B
BLOCKED B: SEND_FULL channel=B-to-A
```

The difference compared to the empty feedback cycle is that both processes are blocked trying to write to full queues. Neither consumer can drain its queue because its program is also stuck at a write.

### 7.4. Comparing Capacity and Operation Ordering

In experiment D1, unbounded queues let both sends complete before the reads. D2 has capacity 1 and full queues so neither send succeeds. E reorders to read first, freeing a slot before sending. F keeps send-before-receive but increases capacity to 2, enough for the initial token plus the new token.

Approaches E and F resolve the deadlock for this specific experiment program. In real systems, every cycle and queue state must be analyzed; merely raising capacity can shift a deadlock elsewhere or increase memory usage.

## 8. Analysis and Practice Questions

### Exercise 1 — Identify Deadlock Conditions

For experiment B, draw the wait-for graph from the final state. Explain why the scheduler cannot simply pick another process to continue.

**Hint:** both A and B are at Receive; the corresponding queues are empty; no operations after Receive can run yet.

### Exercise 2 — Initial Tokens

Try placing the initial token on A→B instead of B→A. Does the current program complete? Explain based on which process can read first and which still waits.

**Hint:** check the channel direction of the first Receive operation; the initial token must sit on the channel the first process needs to read.

### Exercise 3 — Capacity

Run send-before-receive with capacities 1, 2, and 3. Record queue states before the scheduler stops. Why is capacity 2 sufficient for the example, yet one cannot conclude all feedback graphs only need capacity 2?

**Hint:** capacity must be based on maximum occupancy of the specific schedule and topology.

### Exercise 4 — Changing Order

Try switching one process to receive-before-send while keeping the other send-before-receive. Observe whether one process can free a queue so the other can proceed.

**Hint:** examine each queue and each program counter, not just the topology.

### Exercise 5 — Without a Cycle

Create an empty channel whose producer is outside the network, and have a consumer wait to read it. The simulator will return STALLED_NO_CYCLE. How does this state differ from a circular deadlock? In a real runtime, could an external source send data later?

**Hint:** the wait-for graph has no cycle; the dependency may lie outside the modeled set of processes.

### Exercise 6 — Multiple Consumers

Extend a channel to support multiple consumers. When a write blocks, which consumer must the producer wait on to free a slot? Determine the condition for adding wait-for graph edges without creating false dependencies.

**Hint:** the current model assumes one consumer; multi-consumer requires defining queue policy and slot-release conditions.

### Exercise 7 — Bounded Queues in a Pipeline

Reduce both queue capacities in experiment A to 1. Does the pipeline deadlock? Why do bounded queues not necessarily cause deadlock?

**Hint:** the producer and consumer have operation orders that allow the consumer to receive tokens and free slots.

## 9. Extending the Simulator

After completing the core, pick one or more directions:

1. **Multi-producer/multi-consumer:** channels have multiple owners and the wait-for graph has multiple edges.
2. **Infinite-loop processes:** add loops or an instruction pointer returning to the top of the program; requires a step limit and repeated-state detection.
3. **Typed tokens:** replace integers with records containing event ID, timestamp, and payload.
4. **Byte-based capacity:** bound queues by total payload size instead of token count.
5. **Fairness:** measure how often processes run and detect scheduler starvation.
6. **Timeouts:** an operation waiting past a deadline times out or transitions to a recovery path.
7. **Resource waits:** include connection pools or semaphores in the wait-for graph to study deadlocks between queues and resources.
8. **Trace visualization:** export traces as Mermaid or JSON to watch tokens move through the graph.

When extending, keep three layers separate: operation semantics, scheduling policy, and deadlock detection logic. Do not mix all three into one large loop because it becomes hard to tell whether a bug lies in the queue, scheduler, or detector.

## 10. Evaluation Criteria

| Category | Weight | Evidence |
| --- | ---: | --- |
| Process and FIFO channel model | 20% | Correct send/receive semantics, capacity, and initial tokens |
| Scheduler | 20% | Round-robin, advances program counter only on successful operations |
| Deadlock detection | 20% | Wait-for graph and cycle detection |
| Experiments | 20% | Covers pipeline, empty cycle, seeded cycle, and bounded-buffer cases |
| Analysis | 15% | Explains root causes and distinguishes deadlock from stalled dependency |
| Code quality and report | 5% | Readable code, reproducible logs, evidence-based conclusions |

## 11. Completion Checklist

- [ ] FIFO channels preserve token order.
- [ ] Finite capacity blocks writes when the queue is full.
- [ ] Reads block when the queue is empty.
- [ ] Initial tokens are loaded before the scheduler starts.
- [ ] Processes do not advance program counters when an operation blocks.
- [ ] Scheduler stops when no operation makes progress.
- [ ] Wait-for graph distinguishes blocked reads from blocked writes.
- [ ] Detector recognizes the A→B→A cycle.
- [ ] STALLED_NO_CYCLE is distinguished from DEADLOCK_CYCLE.
- [ ] Linear pipeline produces outputs 11, 12, 13.
- [ ] Empty feedback cycle deadlocks.
- [ ] Initial token breaks the initial deadlock in the seeded experiment.
- [ ] Bounded queue with capacity 1 reproduces circular wait.
- [ ] Unbounded queues and alternative schedules provide comparison results.
- [ ] Report states limitations of the single-producer/single-consumer model.

## 12. Summary

A process network makes progress when current operations have their preconditions satisfied: reads need tokens, writes need slots. In feedback graphs, initial tokens can allow the first process to execute and start the cycle. With bounded queues, a process can block on write; if all processes wait on consumers that are themselves blocked on other writes, the wait-for graph forms a cycle and the network deadlocks.

The project simulated these conditions with FIFO channels, a logical-step scheduler, and a wait-for graph. Results show that deadlock depends on topology, initial tokens, capacity, and operation order. When designing real runtimes, analyze token availability, buffer occupancy, scheduler fairness, external dependencies, and shared resources together.
