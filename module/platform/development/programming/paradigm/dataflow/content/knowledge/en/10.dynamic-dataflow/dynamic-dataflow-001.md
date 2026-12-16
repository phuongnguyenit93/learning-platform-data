# Data-Dependent Production and Consumption Rates

> **Key idea:** In Dynamic Dataflow (*DDF*), the number of tokens a process consumes or produces in each firing can depend on **data values and runtime state**. Therefore, a graph can keep the same shape while the amount of data flowing through each edge changes with every input. The runtime must decide which nodes are eligible to execute, while the system must control buffers, rate, errors, and resources.

This lesson belongs to the **Dynamic Dataflow** chapter of the **DATAFLOW_PROGRAMMING** module. It connects the dataflow model to pipeline design, stream merging, scheduling, backpressure, distributed processing, and implementations in Java or Reactive Streams. The focus is on distinguishing **average rate** from **per-firing token count**, and understanding the impact when data volume is determined by input content.

## 1. Why do processing rates depend on data?

Consider a service that reads documents and splits them into chunks for indexing. A short document might produce 2 chunks, a long document 80 chunks, and a document with no relevant content 0 chunks.

~~~text
Document A (short)         → 2 Chunk
Document B (long)          → 80 Chunk
Document C (not relevant)  → 0 Chunk
~~~

Another example is a parser reading packets with a length field. The parser must read the header first, and only then knows how many payload tokens to fetch. The number of consumed tokens is also data-dependent.

These two situations represent two forms of variation:

- **Dynamic production rate:** a single firing can emit 0, 1, or many tokens.
- **Dynamic consumption rate:** a single firing may need to read a varying number of tokens depending on the header, structure, or data conditions.

In Synchronous Dataflow (SDF), token rates per firing are fixed. In DDF, rates may only be determined when the runtime inspects the data. Consequently, scheduling and buffer estimation become more complex.

~~~mermaid
flowchart LR
    I["Document stream"] --> V["Validate document"]
    V --> S["Content-based split"]
    S -->|"0..N Chunk tokens"| E["Embed / Index"]
    E --> O["Index"]
~~~

### Learning Objectives

After this lesson, you will be able to:

1. Explain data-dependent production rate and consumption rate.
2. Distinguish DDF from SDF and CSDF.
3. Describe the firing conditions of an actor with dynamic token rates.
4. Analyze the impact of data expansion, bursty data, and slow consumers on queues.
5. Choose appropriate scheduling, resource-bounding, and backpressure strategies.
6. Implement a 0..N transformation using Java Stream or Project Reactor.

## 2. Token Rate: Production and Consumption Rates

In a dataflow graph, an edge carries tokens from the output of a source actor to the input of a destination actor.

- **Production rate:** the number of tokens an actor emits on a port in one firing.
- **Consumption rate:** the number of tokens an actor takes from a port in one firing.
- **Firing:** a single execution of an actor according to a firing rule.
- **Backlog:** the number of tokens that have been produced but not yet consumed.

In a simple static model, rates are declared as constants. For example, actor A emits 2 tokens per firing and actor B consumes 3 tokens per firing. Balance equations can be solved to find the relative execution counts.

In DDF, we can write generally:

\[
p_j = p_j(x, s, r), \qquad c_i = c_i(x, s, r)
\]

where:

- \(x\) is the available data.
- \(s\) is the actor's internal state.
- \(r\) is the selected rule/firing.
- \(p_j\) is the number of tokens emitted on output port \(j\).
- \(c_i\) is the number of tokens consumed on input port \(i\).

These functions are not necessarily constants. One execution might consume 1 token, the next might consume 12 tokens; one firing might emit 0 results, the next might emit 40 results.

### 2.1. Distinguishing per-firing rate from time-based throughput

Two concepts are often confused:

- **Per-firing token rate** indicates how many tokens an actor consumes/emits in a single execution.
- **Throughput** indicates how many tokens or records the system processes per unit of time.

For example, the `splitDocument` actor receives one document at a time and can emit 2 to 80 chunks. If the source receives 10 documents/second, the output throughput depends on document length and content. You cannot take an average number and assume every time interval carries the same amount of tokens.

Suppose in one minute, 600 documents generate a total of 12,000 chunks. Average throughput is 200 chunks/second. However, if 100 large documents arrive together, a short interval can produce thousands of chunks and cause a sudden spike in queue depth.

## 3. Two Forms of Dynamism: Variable Consumption and Variable Production

### 3.1. Data-dependent token production

An actor receives one token, then emits a number of tokens depending on its content:

~~~mermaid
flowchart TD
    A["One Document"] --> B["Analyze content"]
    B --> C{"Number of chunks?"}
    C -->|"0"| Z["Emit no tokens"]
    C -->|"1"| O["Emit 1 Chunk"]
    C -->|"N"| M["Emit N Chunks"]
~~~

Examples:

- `filter`: emits 0 tokens if the condition is not met, or 1 token if met.
- `flatMap`: emits 0..N elements from a single input.
- `split`: divides text, images, or files into a number of parts depending on size.
- `decompress`: a compressed block can expand into a large amount of data.
- `expandGraph`: one node can spawn many subtasks depending on input structure.

This is a common form of dynamism in event processing and ETL.

### 3.2. Data-dependent token consumption

An actor may need to read a header first to determine the number of payload tokens:

~~~text
Process PacketParser:
    header = read(input)
    length = decodeLength(header)

    if length > MAX_PAYLOAD:
        write(errorOutput, InvalidLength)
    else:
        payload = readExactly(input, length)
        write(packetOutput, Packet(header, payload))
~~~

If `length = 4`, the actor consumes 5 tokens in total: one header and four payload tokens. If `length = 100`, the actor consumes 101 tokens. The amount to read is only known after decoding the header.

An actor with dynamic consumption must handle the case where not enough tokens are available yet. For example, the header states a payload length of 100 tokens, but the channel only has 20 tokens; the actor must wait for more data or handle timeout/end-of-stream according to contract. If the header is corrupted or declares an excessively large length, a bound is needed to avoid infinite waiting or excessive memory retention.

### 3.3. Both production and consumption can be dynamic

A parser might read a variable-length record and emit multiple sub-events. An image-processing actor might read a variable number of tiles depending on image dimensions, then produce a number of detected regions depending on content.

Therefore, when reviewing a DDF actor, you must inspect **each input port and each output port**, rather than writing a single overall rate for the entire actor.

## 4. Firing Conditions of a Dynamic Actor

In the dataflow model, an actor can run when its input conditions and business conditions are satisfied.

A firing rule can be described as:

~~~text
Rule R:
    guard(data, state) == true
    and enough tokens are available for the required read operations
    → consume tokens
    → execute computation
    → produce output tokens
~~~

Components:

- **Guard:** the condition for selecting a rule, which can be based on tokens, state, or configuration.
- **Input availability:** the tokens required by the rule must be ready.
- **Consumption pattern:** the number of tokens and ports to read from.
- **Computation:** the actor's sequential computation.
- **Production pattern:** the number of tokens written to the output ports.

Example of a message-classifying actor with two rules:

~~~text
Rule R1:
    guard = header.type == "TEXT"
    consume = 1 header + length payload tokens
    produce = 1 TextMessage

Rule R2:
    guard = header.type == "IMAGE"
    consume = 1 header + length payload tokens
    produce = N ImageTile
~~~

The runtime needs to read enough of the header to know which rule is selected. Only then does it know how many payload tokens are needed and the shape of the output. This differs from a static schedule where firing counts and rates are known in advance.

**Note:** DDF is a family of models, not a single protocol. Frameworks may define firing, guards, token matching, and handling of unavailable inputs differently. When using a specific runtime, rely on that runtime's actual contract.

## 5. How Does DDF Differ from SDF and CSDF?

| Property | SDF | CSDF | DDF |
| --- | --- | --- | --- |
| Production/consumption per firing | Fixed | Varies by phase in a known cycle | Can depend on runtime data/state |
| Can a static repetition vector be derived? | Usually yes if the graph is feasible | Can be analyzed by phase cycle | Usually no single fixed vector for all inputs |
| Scheduling | Can be determined ahead of time | Can be determined cyclically | Runtime decides based on data and readiness |
| Buffer analysis | Can be analyzed from schedule and assumptions | Can be analyzed from phase patterns | Harder; requires bounds, estimation, or dynamic analysis |
| Example | Fixed-ratio sample filter | Encoder with repeating phases | Variable-length parser, content-based split |

CSDF still has variation, but the variation pattern is known in advance and repeats cyclically. DDF allows rates to change based on data values that the runtime does not know before receiving the tokens.

Examples:

- CSDF: an actor emits 1 token in phase A, 2 tokens in phase B, then repeats A-B-A-B.
- DDF: an actor reads the `count` field from an input token; if `count=1` it emits one result, if `count=100` it emits one hundred results.

Do not see a "changing rate" and immediately conclude it is DDF; ask **whether the change can be described by a fixed cycle or depends on actual data values?**

## 6. Example: Calculating Backlog When Rates Vary

In real systems, rates often vary over time. Let:

- \(A(t, \Delta)\): number of tokens arriving at the queue in the interval from \(t\) to \(t+\Delta\).
- \(C(t, \Delta)\): number of tokens the consumer takes from the queue in the same interval.
- \(Q(t)\): number of waiting tokens at time \(t\).

Assuming no drops and no queue capacity limit, this can be approximated as:

\[
Q(t+\Delta) = \max(0,\ Q(t) + A(t,\Delta) - C(t,\Delta)).
\]

For example, the queue initially has 100 tokens. In one second, dynamic actors emit 900 more tokens and the consumer processes 700 tokens:

\[
Q(t+1) = 100 + 900 - 700 = 300.
\]

The queue grows by 200 tokens. If this persists, the backlog grows over time.

### 6.1. Average rate is not enough to size buffers

Suppose a producer emits an average of 500 tokens/second and a consumer processes an average of 600 tokens/second. On average, the consumer is faster. However, the producer might emit a burst of 5,000 tokens in one second and remain silent for 9 seconds. If the buffer holds only 1,000 tokens, the system can still overflow even though the consumer's average throughput is higher.

To size a buffer, consider:

- Maximum emission rate or burst envelope.
- Duration the consumer may be paused or slowed down.
- Maximum tokens generated by a single firing.
- Time needed for the consumer to drain the backlog after a burst.
- Actual memory per token, including object overhead and metadata.

### 6.2. Data expansion creates traffic amplification

A source receives 200 events/second. Each event creates 5 tokens on average, but some large events create 100 tokens.

- Average throughput at factor 5: around 1,000 tokens/second.
- If 20 large events arrive in the same short interval, this group alone can generate 2,000 tokens.
- A consumer processing 1,200 tokens/second will experience growing backlog during the burst.

When designing, measure the distribution of output count per input: average, high percentiles (p95/p99), and the maximum allowed value. Monitoring only the average can mask overload cases.

## 7. Scheduling in Dynamic Dataflow

In SDF, the scheduler can use fixed rates to precompute a schedule. In DDF, the runtime usually has to observe tokens and guards to determine which actors are currently eligible.

A dynamic scheduler might loop as follows:

1. Monitor channels and actor states.
2. Identify which rules have true guards.
3. Check that enough tokens exist for that rule.
4. Enqueue ready firings into the scheduling queue.
5. Run the actor on an available worker with resources.
6. When the actor consumes/emits tokens, update state and check dependent actors.

~~~mermaid
flowchart TD
    A["Token or state changes"] --> B["Evaluate guards"]
    B --> C{"Enough tokens and conditions?"}
    C -->|"No"| W["Wait for more data"]
    C -->|"Yes"| S["Enqueue firing in scheduler"]
    S --> R["Execute actor"]
    R --> U["Update queues and state"]
    U --> A
~~~

A graph may have multiple actors ready at the same time. The scheduler must choose an execution order based on priority, fairness, deadlines, data locality, or resource limits.

### 7.1. Fairness and starvation

If the scheduler always prioritizes a high-volume branch, a smaller branch may be delayed for a long time. This is the risk of **starvation**.

Some policies:

- Round-robin among ready actors.
- Weighted fair scheduling by weight.
- Limiting consecutive firings of a single actor.
- Prioritizing by deadline or business criticality.
- Limiting concurrency per resource group.

Fairness helps prevent starvation, but does not by itself guarantee deadlines. An actor that eventually runs may still miss its SLA.

### 7.2. Dynamic rates and deadlock

DDF can have an actor waiting for a number of tokens determined by a previously read token. If the actor reads a header declaring a payload of length 100, but the source ends after 20 tokens, the actor can wait forever without an end-of-stream signal or timeout.

With feedback loops, multiple actors can wait on data produced by one another. Distinguish between:

- Not enough data yet, while the source can still emit.
- The source has ended, so no more tokens can arrive.
- Deadlock caused by actors waiting on each other.
- An actor not being selected by the scheduler despite being ready.

Initial tokens, termination conditions, timeouts, or error rules suited to the business domain are required.

## 8. Backpressure and Resource Bounds

When one actor can emit many tokens from a single input, the output rate can be much higher than the input rate. For example:

~~~text
Source: 100 Order/s
flatMap: average 20 Line/Order
Output: 2,000 Line/s
Consumer: 1,000 Line/s
~~~

Without throttling or queue limits, the backlog tends to grow by roughly 1,000 lines/second under steady-rate assumptions.

**Backpressure** allows downstream to signal its capacity to accept data so upstream adjusts how much data it sends. In Reactive Streams, `Subscription.request(n)` expresses the number of additional elements permitted by demand, not a rate of `n` elements per second.

Measures to combine:

- **Concurrency limits:** do not spawn unbounded subtasks per token.
- **Bounded prefetch:** fetch only an appropriate amount of data ahead of time.
- **Bounded queues:** limit the number of waiting tokens.
- **Sampling or load shedding:** drop excess data if business rules allow.
- **Spill-to-disk:** offload backlog to external storage when appropriate.
- **Scale consumers:** add workers when resources and independence allow.
- **Admission control:** reject or delay new inputs once thresholds are reached.

If an external source is push-only and cannot be slowed down, internal backpressure alone cannot stop the source from emitting. The adapter must explicitly define buffering, dropping, retrying, durable queuing, or overload signaling.

## 9. Java and Reactive Streams: Expanding One Input into Many Outputs

### 9.1. Java Stream.flatMap

Java 17 example: each order has a varying number of product lines.

~~~java
import java.util.List;

public class DynamicExpansionDemo {
    record Order(long id, List<String> items) {}
    record Line(long orderId, String item) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(1, List.of("A", "B")),
            new Order(2, List.of()),
            new Order(3, List.of("C", "D", "E"))
        );

        List<Line> lines = orders.stream()
            .flatMap(order -> order.items().stream()
                .map(item -> new Line(order.id(), item)))
            .toList();

        lines.forEach(System.out::println);
    }
}
~~~

Each `Order` produces 0..N `Line` items. `flatMap` flattens the sub-streams into a single result stream. The Java Stream in this example is finite and sequential; it illustrates a data-dependent production rate, not a general DDF runtime with dynamic actor scheduling.

### 9.2. Project Reactor Flux.flatMap

In Reactor, an element can be mapped to an inner Publisher:

~~~java
import reactor.core.publisher.Flux;
import java.util.List;

record Order(long id, List<String> items) {}
record Line(long orderId, String item) {}

Flux<Order> orders = Flux.just(
    new Order(1, List.of("A", "B")),
    new Order(2, List.of()),
    new Order(3, List.of("C", "D", "E"))
);

Flux<Line> lines = orders.flatMap(order ->
    Flux.fromIterable(order.items())
        .map(item -> new Line(order.id(), item)),
    8,   // maximum number of inner Publishers processed concurrently
    16   // prefetch per inner Publisher per Reactor contract
);
~~~

The number of output `Line` items depends on each order's item count. `flatMap` allows inner Publishers to execute concurrently and results may interleave. The concurrency and prefetch parameters help control load partially, but do not replace bounding maximum output size, memory, or external push sources.

If per-order grouping order must be preserved, consider `flatMapSequential` or `concatMap`, with trade-offs in buffering, concurrency, and latency.

### 9.3. An actor reading token count from a header

Pseudocode example for dynamic consumption:

~~~text
Process VariableLengthParser:
    header = read(input)
    length = header.payloadLength

    if length < 0 or length > MAX_LENGTH:
        write(error, InvalidHeader)
    else:
        payload = readExactly(input, length)
        write(output, Packet(header.id, payload))
~~~

The actor consumes `1 + length` input tokens and emits one Packet token. `length` is only known after reading the header. The runtime or implementation must ensure `readExactly` can wait for more tokens, detect end-of-stream, and handle timeouts.

## 10. Ordering, Correlated Data, and State

When a single input generates multiple outputs, information must be retained so downstream knows which entity the tokens belong to.

Example:

~~~text
Order 10 → Line(10,A), Line(10,B)
Order 11 → Line(11,C)
~~~

If branches execute concurrently, outputs can interleave:

~~~text
Line(10,A), Line(11,C), Line(10,B)
~~~

If downstream needs to aggregate by order, each token must carry `orderId` or an appropriate correlation key. Do not rely on token position to infer grouping when branches can execute asynchronously.

For keyed data, you can partition by `orderId` so events for the same order are processed in the same group. However, keyed partitioning alone does not guarantee end-to-end ordering if downstream further splits tasks and emits results as they complete.

Design questions to answer:

- Does ordering need to be preserved within the same key?
- Do we need to know when a group has emitted all its tokens?
- Does a group have an expected element count or a dedicated completion signal?
- Does pending state have a TTL or a cap on the number of keys?
- How are duplicate or late tokens handled?

## 11. Determinism and Analysis Limits

Data-dependent rates do not automatically make results non-deterministic. If actors are deterministic, rule selection conditions are unambiguous, and input order is defined, the same input data can produce the same output stream.

However, DDF is usually harder to analyze statically than SDF:

- There is no single fixed repetition vector for all inputs when firing counts and rates depend on data.
- Buffer requirements can depend on input content and distribution.
- Completion order of concurrent actors can vary.
- General properties such as boundedness, termination, or deadlock freedom can be undecidable if actors are expressive enough to simulate general computation.

The problem can be made more tractable by imposing bounds:

| Bound | Effect |
| --- | --- |
| Maximum output tokens per input | Establishes an upper bound on expansion |
| Maximum payload length | Bounds consumption and memory |
| Maximum input size | Narrows the analysis domain |
| Fixed number of actors and edges | Bounds graph structure |
| Finite buffers with explicit overflow policies | Defines behavior under overload |
| Timeouts and termination conditions | Prevents infinite waiting when data is missing |
| Fair scheduler | Reduces starvation risk |

These are design assumptions that must be verified at runtime and in testing. An upper bound is only valid within the stated input scope and contract.

## 12. Design Workflow for Dynamic-Rate Actors

Before implementing, specify:

1. **Input token types:** what data does the actor receive? Does it have a header, length, key, or version?
2. **Firing selection rules:** what guards determine the processing branch?
3. **Consumption:** how many tokens are needed from each port? When is the count known?
4. **Production:** can it emit 0..N tokens? What is the upper bound N?
5. **Waiting conditions:** when tokens are missing, wait, time out, or report an error?
6. **State:** what does the actor retain across firings? Is state bounded?
7. **Resources:** how are concurrency, queues, memory, CPU, and I/O bounded?
8. **Ordering and correlation:** do tokens need sequence numbers or correlation keys?
9. **Errors and cancellation:** if one firing fails, how does it affect related tokens and tasks?
10. **Observability:** how are production rate, consumption rate, queue depth, latency, and tokens per firing measured?

An actor with a clear contract helps the scheduler, downstream, and operators understand the impact of variable data.

## 13. Practice Exercise: Variable-Length Packet Parser

**Problem:** A FIFO channel carries tokens with the structure:

~~~text
[Header(length=2), byte1, byte2,
 Header(length=4), byte1, byte2, byte3, byte4,
 Header(length=0)]
~~~

The parser reads a header, then reads the exact number of declared bytes and emits a `Packet`. The last header has length 0.

Answer the following:

1. How many tokens does each firing of the parser consume?
2. How many total input tokens are in the example?
3. How many Packets does the parser emit?
4. If a header declares `length=100` but only 20 bytes remain before the source completes, how should the actor handle it?
5. Why is `MAX_LENGTH` necessary?
6. If multiple parsers concurrently process packets from multiple connections, what information is needed to avoid mixing bytes across connections?

<details>
<summary>Solution hints</summary>

- First firing consumes 1 header + 2 bytes = 3 tokens.
- Second firing consumes 1 header + 4 bytes = 5 tokens.
- Third firing consumes 1 header + 0 bytes = 1 token.
- Total of 9 input tokens and 3 output Packets, where the last packet has an empty payload.
- If payload bytes are missing when the source has completed, it cannot wait forever; emit an error/truncated status per contract.
- `MAX_LENGTH` bounds memory, wait time, and exposure to abnormal declared lengths.
- `connectionId`/`streamId` or a dedicated channel per connection is needed to preserve data boundaries.

</details>

### Self-Check Questions

1. **How does DDF differ from SDF?** Token rates can depend on runtime data/state rather than being fixed per firing.
2. **Is CSDF considered DDF?** Not necessarily; CSDF has rate patterns that vary according to a known cycle.
3. **Can an actor emit 0 tokens?** Yes, for example a filter dropping an event.
4. **Why is average rate not enough to size a buffer?** Bursts and per-input output distributions can cause queue depth spikes.
5. **Does backpressure limit the number of tokens per firing?** No; it coordinates demand between stages, while bounding expansion requires a separate contract.
6. **Why are correlation keys needed?** Because tokens from multiple firings/branches can interleave and must be matched to the right entity.

## 14. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Dynamic Dataflow (DDF)** | Model where production/consumption rates depend on runtime data or state |
| **Production rate** | Number of tokens emitted on a port in one firing |
| **Consumption rate** | Number of tokens taken from a port in one firing |
| **Firing** | One execution of an actor according to a firing rule |
| **Guard** | Condition selecting a firing/rule |
| **Variable-rate actor** | Actor whose input/output token counts vary |
| **Backlog** | Tokens waiting to be consumed |
| **Burst** | Rapid arrival of data within a short interval |
| **Backpressure** | Throttling data emission according to receiving capacity |
| **Correlation key** | Key associating tokens belonging to the same entity/business unit |
| **Boundedness** | Property that token counts or memory have a finite upper bound |
| **Fairness** | Policy preventing starvation of continuously eligible actors |

## 15. Conclusion

In dynamic dataflow, token production and consumption rates can depend on input content, actor state, and the selected firing rule. One document might generate two or eighty chunks; a parser might read a header and then consume a varying number of bytes based on a length field. Therefore, rates and readiness conditions are only fully determined when the runtime observes the data.

DDF enables modeling flexible pipelines, but increases difficulty in scheduling, buffer analysis, backlog control, deadlock handling, and resource management. Good design sets bounds on expansion and payloads, and specifies guards, timeouts, correlation keys, concurrency, backpressure, and error policies. When those contracts are explicit, the system can handle variable data while maintaining observability and operability.
