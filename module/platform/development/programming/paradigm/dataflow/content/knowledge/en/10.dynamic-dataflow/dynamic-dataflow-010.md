# Trading Off Flexibility and Predictability

> **Key idea:** Dynamic Dataflow (*DDF*) allows consumed token counts, emitted token counts, and processing branches to depend on actual runtime data. This flexibility helps model parsers, routers, data-expanding pipelines, and diverse event processing. In exchange, the runtime must schedule work dynamically as data arrives, and predicting memory, throughput, latency, and completion time beforehand becomes harder. Uncertainty can be reduced by setting **explicit bounds on inputs, output counts, state, concurrency, and wait times**.

This lesson belongs to the **Dynamic Dataflow** chapter of the **DATAFLOW_PROGRAMMING** module. It connects DDF to pipeline design, stream merging, scheduling, backpressure, distributed processing, and implementations in Java or Reactive Streams. The focus is understanding the **trade-off between expressiveness and predictability**, and keeping flexibility within controllable resource limits.

## 1. Same Graph, Different Degrees of Predictability

Consider a pipeline that reads documents, splits them into chunks, generates embeddings, and writes to an index:

~~~mermaid
flowchart LR
    I["Document"] --> P["Parse"]
    P --> S["Split"]
    S --> E["Embed"]
    E --> W["Write index"]
~~~

If every document always contains exactly 10 fixed-size chunks and every step has bounded execution cost, required tokens and resources can be estimated fairly accurately.

However, if documents have arbitrary lengths, the parser can skip invalid sections, splitting yields anywhere from 0 to thousands of chunks, and embedding time varies with chunk size, the exact same graph exhibits diverse behaviors:

- Empty documents may emit zero chunks.
- Short documents generate few chunks and finish quickly.
- Long documents generate many chunks, consuming heavy memory and time.
- Unusual inputs can trigger bursts or force the parser to wait for more data.
- A single large input can spawn many embedding tasks, exhausting connections or workers if left unbounded.

**A graph describes data dependencies, yet does not automatically provide upper bounds on data volume or runtime.** To predict resources, you must add contracts for individual actors and the overall pipeline.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why data-dependent rates increase flexibility while complicating static scheduling and resource estimation.
2. Distinguish result determinism from predictability of time, memory, and throughput.
3. Distinguish **guaranteed upper bounds** from **statistical averages or percentiles**.
4. Design bounds on inputs, production/consumption rates, state, concurrency, and processing time.
5. Choose static, dynamic, or hybrid models based on real requirements.
6. Use Java and Reactive Streams to implement bounded dynamic flows with clear overload policies.

## 2. Two Goals That Often Pull Design Decisions Apart

**Flexibility** is the ability for a program to adapt to runtime data and state:

- One input can yield 0..N outputs.
- Actors pick branches based on headers or content.
- The number of tokens to read is known only after reading an earlier token.
- Pipelines can spawn subtasks, route by key, or filter out irrelevant records.

**Predictability** is the ability to answer beforehand—or within stated confidence—questions such as:

- At most how many tokens does each firing consume/emit?
- How much memory does the largest queue need?
- How many tasks run concurrently?
- At most how long can one input take?
- Will the system meet deadlines under the committed workload?
- Under overload, will the system wait, reject, drop, or spill to storage?

These two goals are not strictly opposites. A system can preserve dynamic branching while enforcing caps on input size and output counts. Problems arise when **flexibility is unbounded**, leaving no basis to prove maximum resource consumption.

| Design choice | Increases flexibility | Increases predictability |
| --- | --- | --- |
| Output token count | Allow 0..N by content, large N | Declare max N per firing |
| Input size | Accept arbitrary payloads | Cap bytes, record count, or depth |
| Processing branches | Data-driven guards and routes | Finite branch set, explicit conditions |
| Concurrency | Spawn many branches as data arrives | Cap concurrent tasks |
| Queues | Enlarge buffers to absorb bursts | Finite buffers and explicit full-queue policy |
| Wait times | Wait for sufficient data indefinitely | Timeouts and end-of-stream rules |
| State | Retain extensive history/keys | TTLs, quotas, and state count limits |

## 3. Fixed Rates, Periodic Rates, and Data-Dependent Rates

Three models are commonly compared side by side:

| Model | Per-firing rate | Known beforehand | Consequence |
| --- | --- | --- | --- |
| **SDF** | Fixed per port | Production/consumption rates | Can build repetition vector and analyze schedules/buffers under assumptions |
| **CSDF** | Varies by phase in a known cycle | Rate pattern and phase order | Can be analyzed per phase cycle |
| **DDF** | Depends on tokens, state, or selected rule | May be partially known; actual rate resolved at runtime | Runtime must evaluate guards and data conditions |

Examples:

- SDF: every firing reads 4 samples and emits 4 samples.
- CSDF: phase A emits 1 token, phase B emits 3 tokens, repeating A-B.
- DDF: reads `count` from a token; value 2 emits 2 results, value 500 emits 500 results.

**DDF is not inherently unpredictable.** If `count` always lies between 0 and 500, 500 can serve as the upper bound on outputs per firing. That bound alone may not predict exact latency, yet it already bounds memory and concurrency.

Conversely, an actor with a low average rate and no upper bound can still encounter one huge input that overwhelms the system.

## 4. Determinism Differs from Predictability

Separate at least four distinct properties:

1. **Determinism:** given the same inputs and assumptions, produces the same semantic result.
2. **Resource boundedness:** token counts, memory, tasks, or connections stay within finite limits.
3. **Timing predictability:** latency bounds or deadlines can be established under stated assumptions.
4. **Statistical predictability:** distributions, averages, or percentiles derived from observed workloads.

An actor can be deterministic yet emit huge token counts depending on input. A pipeline can have finite buffers yet miss deadlines because external service latency is unbounded. A system with low measured p99 latency can still hit an extreme outlier that runs far slower.

For example, a parser deterministically processes any payload according to content, yet a payload might reach 2 GB. Output remains deterministic; memory and time requirements fail on a RAM-constrained machine unless streamed or size-capped.

**Determinism is not proof of boundedness or timing.** Analyze each property separately.

## 5. Why Do Data-Dependent Rates Complicate Scheduling?

In an SDF graph, the scheduler uses fixed rates to decide which firings run and balance tokens across edges.

In DDF, the runtime must typically:

1. Receive enough data to evaluate guards.
2. Select a rule/firing based on values or state.
3. Determine which input ports to read and how many tokens are needed.
4. Wait until sufficient data arrives.
5. Execute the actor, consume tokens, and emit the actual output count.
6. Update state and re-evaluate other actors.

~~~mermaid
flowchart TD
    I["Token arrives"] --> G["Evaluate guard"]
    G --> R{"Which rule matches?"}
    R -->|"R1"| A["Check data A"]
    R -->|"R2"| B["Check data B"]
    A --> W{"Enough tokens?"}
    B --> W
    W -->|"No"| H["Wait for more data"]
    H --> W
    W -->|"Yes"| F["Execute firing"]
    F --> U["Update queues and state"]
    U --> I
~~~

When the required token count is known only after reading a header, the runtime cannot schedule the full firing before the header arrives. If an actor can emit many subtasks, the scheduler must also decide how many subtasks run simultaneously.

Orchestration overhead is part of system cost too. Many tiny actors, complex guards, or individual queues can add high overhead relative to actual computation.

## 6. Resource Prediction: Upper Bounds Matter More Than Averages

### 6.1. Outputs per input

Suppose a source emits `N` documents. Document `i` spawns `k_i` chunks. Total chunks:

\[
M = \sum_{i=1}^{N} k_i.
\]

If `0 \le k_i \le K_{\max}`, we have the bound:

\[
M \le N K_{\max}.
\]

For example, 1,000 documents with at most 80 chunks each:

\[
M \le 1,000 \times 80 = 80,000\ \text{chunks}.
\]

This bounds total chunks in the hypothetical batch, not simultaneous RAM usage. If the pipeline emits and consumes incrementally, queued tokens may be much smaller. If all results are buffered before processing, memory scales with all 80,000 chunks.

### 6.2. Edge backlog

Let:

- `A(t,\Delta)` be tokens arriving at the queue during the interval.
- `C(t,\Delta)` be tokens taken by the consumer.
- `Q(t)` be the initial backlog.

Without drops or queue limits:

\[
Q(t+\Delta) = \max(0,\ Q(t) + A(t,\Delta) - C(t,\Delta)).
\]

If the producer emits 2,000 tokens/s and the consumer handles 1,500 tokens/s, backlog grows by roughly 500 tokens/s while rates stay constant.

If this mismatch persists indefinitely, no finite buffer suffices forever. The system must increase consumer capacity, throttle sources, restrict admission, drop per policy, or revise rate contracts.

### 6.3. Burst bounds and recovery time

Averages do not capture bursts. A producer averaging 500 tokens/s might emit 5,000 tokens in 1 second. Even a 1,000 tokens/s consumer needs enough buffer to absorb the burst or a throttling mechanism.

To size buffers, know:

- Maximum burst within an interval.
- How long the consumer can pause.
- Time needed to drain backlog after a burst.
- Actual size per token, including object overhead.
- Other queues and actor internal state.

Upper bounds may be conservative, yet they ground capacity sizing in evidence.

## 7. Bounding Actors While Keeping Flexibility

You do not need to convert an entire pipeline into SDF. You can keep dynamic branching while placing contracts on individual actors.

An actor contract should state:

| Element | Contract example |
| --- | --- |
| Input size | Max payload 2 MiB |
| Consumption | Read 1 header, then 0..65,536 bytes |
| Production | Emit at most 100 chunks per document |
| Fan-out | At most 8 subtasks per input |
| State | Max 10,000 active keys, 15-minute TTL |
| Concurrency | Max 32 concurrent firings |
| Time limit | 3-second timeout on service calls |
| Queue | Max 2,000 tokens; apply backpressure or report overload when full |
| Error | Invalid payloads emit structured errors, never hang forever |

These limits alone do not guarantee the entire system is bounded. Sum memory across queues, running tasks, downstream buffers, actor state, and data captured in closures/futures.

### 7.1. Bounding payloads and expansion

If a document could generate unbounded chunks, enforce `MAX_CHUNKS_PER_DOCUMENT` or a byte/length cap. When exceeded, pick explicit business behavior:

- Reject the document.
- Split into batches and process incrementally.
- Emit partial results.
- Route to a dedicated heavy-processing queue.
- Truncate per published policy.

Never silently truncate data if complete results are required.

### 7.2. Bounding state

Actors may retain state per `customerId`, `orderId`, or session. Unbounded key growth exhausts memory even when queues stay nearly empty.

Specify:
- Maximum key count.
- TTL/eviction rules.
- Group completion conditions.
- State recovery after failure.
- Handling of late or duplicate events.

## 8. Keeping a Hybrid Structure: Static Regions and Dynamic Regions

Practical designs combine regions with different properties:

~~~mermaid
flowchart LR
    I["Input"] --> S["SDF: decode fixed blocks"]
    S --> D["DDF: classify content"]
    D -->|"branch A"| A["Dynamic processing A"]
    D -->|"branch B"| B["Dynamic processing B"]
    A --> N["Normalize output"]
    B --> N
    N --> T["SDF: fixed-size output batches"]
~~~

Example:

- Decode headers and check fixed-structure blocks.
- Classify content using dynamic guards.
- Expand content into 0..N events.
- Normalize events into bounded-size batches.
- Feed into aggregation steps with defined rates and windows.

This keeps flexibility where data truly drives decisions, while establishing controllable boundaries before and after dynamic regions.

Principles:

1. Use SDF/CSDF where rates are steady and predictable scheduling/buffering is needed.
2. Use DDF for data-dependent branching or expansion.
3. Normalize dynamic outputs into bounded schemas and batches.
4. Preserve correlation keys to join data accurately.
5. Place quotas and timeouts at boundaries between regions.
6. Measure queues and rates to tune capacity against real workloads.

## 9. Choosing by Required Level of Guarantee

Not every system needs the same degree of predictability:

| Requirement | Appropriate approach |
| --- | --- |
| Average throughput sufficient for dashboards | Track averages and percentiles, add suitable buffers |
| Never exceed RAM limits | Enforce upper bounds on queues, payloads, state, and concurrency |
| Zero data loss under overload | Backpressure if sources support it, or durable queues and retry policies |
| Hard deadlines | Require WCET/time bounds, suitable schedulers, and resource isolation; percentiles are insufficient |
| Arbitrary-size inputs | Incremental streaming, quotas, time limits, and oversized-input handling |
| Data-dependent branching | Dynamic scheduling, clear guards, and bounded fan-out |
| Deterministic, testable results | Pure actors, defined input ordering, avoid schedule-dependent side effects |
| Pre-run static verification | Restrict model to SDF/CSDF or a verifiable subclass |

### 9.1. Hard bounds vs. statistics

Distinguish clearly:

- **Hard bound:** guaranteed upper limit provided stated assumptions hold.
- **Average:** observed mean over a dataset.
- **Percentile:** e.g., p99 means 99% of sampled measurements fell below the threshold in the observed set.
- **Forecast:** historical projection with error margins and workload dependence.

If an SLA mandates never exceeding 100 ms, observing `p99 = 80 ms` does not prove compliance. If a dashboard merely needs generally fast responses, p95/p99 serves as a useful operational metric.

## 10. Java: flatMap with Bounded Expansion and Concurrency

This Java 17 example uses `Stream.flatMap` to expand each document into chunks. The code caps chunk count before emitting into the result stream:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class BoundedExpansion {
    record Document(String id, String text) {}
    record Chunk(String documentId, int index, String text) {}

    static final int MAX_CHUNKS = 100;
    static final int CHUNK_SIZE = 1_000;

    static List<Chunk> split(Document document) {
        String text = document.text();
        int count = (text.length() + CHUNK_SIZE - 1) / CHUNK_SIZE;

        if (count > MAX_CHUNKS) {
            throw new IllegalArgumentException("Document is too large");
        }

        return IntStream.range(0, count)
            .mapToObj(i -> {
                int start = i * CHUNK_SIZE;
                int end = Math.min(start + CHUNK_SIZE, text.length());
                return new Chunk(
                    document.id(), i, text.substring(start, end));
            })
            .toList();
    }

    public static void main(String[] args) {
        List<Document> documents = List.of(
            new Document("D1", "A".repeat(2_500)),
            new Document("D2", ""),
            new Document("D3", "B".repeat(4_100))
        );

        List<Chunk> chunks = documents.stream()
            .flatMap(document -> split(document).stream())
            .toList();

        chunks.forEach(System.out::println);
    }
}
~~~

Contract of this example:

- Each chunk has at most 1,000 characters.
- Each document emits at most 100 chunks.
- Empty documents emit 0 chunks.
- Oversized documents are rejected.

This is a finite, sequential stream; it demonstrates bounded expansion rather than a general DDF scheduler. Furthermore, `split` materializes a sub-list before flattening, so temporary memory still scales with one document's chunk count. To stream large documents incrementally, emit chunks lazily rather than materializing the full list.

## 11. Reactive Streams: Bounding Concurrency and Demand

In Project Reactor, concurrent inner Publishers can be capped using `flatMap` overloads:

~~~java
import reactor.core.publisher.Flux;

record Document(String id, String text) {}
record Chunk(String documentId, int index, String text) {}

Flux<Document> documents = obtainDocuments();

Flux<Chunk> chunks = documents.flatMap(
    document -> splitAsFlux(document),
    8,   // max inner Publishers subscribed concurrently
    16   // prefetch per inner Publisher per Reactor contract
);
~~~

`obtainDocuments` and `splitAsFlux` are application-defined functions. The example highlights two limits:

- **Concurrency = 8:** caps simultaneously active inner Publishers in this operator.
- **Prefetch = 16:** tunes lookahead demand from each inner Publisher per Reactor's implementation.

Neither number limits the total chunks produced by one document. `splitAsFlux` still needs input size checks, chunk limits, or controlled incremental emission.

In Reactive Streams, `Subscription.request(n)` expresses demand as **item count**, not items/second. When an external source is push-only and cannot slow down, adapters need finite buffers, sampling, dropping, durable queues, or overload rejection.

## 12. Handling Overload While Preserving Data Contracts

Once queues hit capacity, the system must execute a defined policy. No single option suits every business case.

| Policy | Appropriate when | Trade-off |
| --- | --- | --- |
| Backpressure | Source can slow down | Increases upstream latency |
| Reject/admission control | New requests can be refused | Clients must retry or handle errors |
| Drop newest | Latest items are optional | Loses newest elements |
| Drop oldest | Only recent state matters | Loses history |
| Sampling | Telemetry/dashboards tolerate fewer samples | Not every event is retained |
| Durable queue | Data must survive slow consumers | Higher I/O, storage, and operational cost |
| Spill-to-disk | Heavy bursts requiring data retention | Extra latency and storage cost |
| Scale out | Work can be partitioned independently | Higher cost, coordination, and network load |

The policy must appear in the system contract. Dashboards may use drop-oldest to keep current status fresh; payment processing usually must never silently drop transactions.

## 13. Observing to Verify Predictions

Pre-run analysis must be checked against runtime metrics. Key measurements:

- **Expansion factor:** output tokens divided by input tokens.
- **Per-edge rates:** tokens arriving and consumed per second.
- **Queue depth / high-water mark:** current backlog and observed peak.
- **Active firings / concurrency:** running actors or inner tasks.
- **Payload size distribution:** mean, p95, p99, and max sizes.
- **Processing latency:** per-actor and end-to-end durations.
- **Blocked time:** time waiting on inputs, queues, or resources.
- **Drops / rejections / retries:** volume discarded, refused, or re-executed.
- **State cardinality:** active keys and retained state size.

Never look solely at averages. A pipeline with a mean expansion factor of 3 yet a p99 of 200 can suffer severe bursts on special document batches.

Testing should cover tiny inputs, maximum supported inputs, malformed payloads, bursts, slow consumers, full queues, timeouts, and retries. Soak tests expose creeping backlogs or state growth, though they do not prove every possible input stays within bounds.

## 14. Process for Selecting the Right Level of Flexibility

1. **Characterize data variation:** which branches vary, which token counts depend on content, and how bursts occur?
2. **Bound the input domain:** cap bytes, record counts, nesting depth, key counts, and processing time.
3. **Bound each actor:** min/max consumption, production, fan-out, and state.
4. **Pick execution models:** SDF/CSDF for steady regions; DDF for dynamic regions; task DAGs for finite jobs; streaming/reactive for continuous flows.
5. **Choose scheduler and concurrency:** define fairness, priority, deadlines, and worker caps.
6. **Size queues/buffers:** use burst envelopes, minimum consumer rates, and outage durations.
7. **Define overload and errors:** backpressure, reject, drop, retry, timeout, cancellation.
8. **Measure and refine:** compare design bounds against p95/p99, high-water marks, and production traffic.

Tag every conclusion clearly as **proven under assumptions**, **statistically estimated**, or **observed in testing**. Those three evidence levels do not substitute for one another.

## 15. Practice Exercise: Choosing Contracts for a Document Analysis Pipeline

**Problem:** A system receives at most 300 documents/minute. Each document spawns between 0 and 200 chunks. Each chunk calls an external embedding service. The embedding service steadily processes 400 chunks/second, yet can go unavailable for up to 2 seconds during brief maintenance. The pipeline has a 2 GiB RAM budget.

Design:

1. Limits on document size and chunks per document.
2. Concurrency cap for embedding calls.
3. Calculation of maximum backlog during a 2-second service pause.
4. Full-queue policy.
5. Distinction between hard-bound requirements and statistical forecasts.
6. Runtime metrics to monitor.

<details>
<summary>Solution hints</summary>

The maximum document input rate is 5 documents/second. If every document hits the 200-chunk cap, the contractual peak expansion rate is:

\[
5 \times 200 = 1000\ \text{chunks/s}.
\]

During a 2-second service outage, if the source keeps emitting at this upper bound, backlog can grow by at most:

\[
1000 \times 2 = 2000\ \text{chunks}.
\]

This figure is a bound only under the stated rate and outage assumptions; you must add existing queue contents, in-flight tasks, chunk sizes, metadata, and buffers in other layers. When the service recovers at 400 chunks/s while the source keeps feeding 1,000 chunks/s, backlog still grows by 600 chunks/s. Thus, larger buffers alone cannot solve sustained mismatch.

The design needs payload and expansion caps, concurrency capped by connections/CPU/RAM, bounded queues, and admission/backpressure or durable queue policies. If the source cannot be throttled, reject or persist durably per contract. Hard bounds must derive from committed input caps and max outage duration; historical p95/p99 figures are statistical metrics only.

Monitor expansion factor, incoming/outgoing rates, queue high-water marks, active requests, latency, errors, rejections/retries, memory, and backlog recovery time.

</details>

### Self-Check Questions

1. **Do data-dependent rates always make results non-deterministic?** No; actors remain deterministic if rules and inputs are deterministic.
2. **Is average rate enough to prove RAM never exceeds limits?** No; burst bounds, payloads, queues, and state must be included.
3. **Can DDF have a production-rate upper bound?** Yes, when contracts cap outputs per firing.
4. **Does a concurrency limit bound total expansion of one input?** No; output count or input size limits are also needed.
5. **Is p99 latency a hard deadline guarantee?** No; it is a percentile over an observed sample set.
6. **When should you use a hybrid model?** When most of a pipeline has steady rates while a few steps require data-dependent branching or expansion.

## 16. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Dynamic Dataflow (DDF)** | Model where rates or branches depend on runtime data/state |
| **Flexibility** | Ability to express branching and variable token counts |
| **Predictability** | Ability to forecast or prove behavior within stated assumptions |
| **Hard bound** | Upper bound guaranteed under specified assumptions |
| **Statistical percentile** | Statistical threshold such as p95/p99 over observed samples |
| **Production/consumption rate** | Tokens emitted/consumed in a single firing |
| **Burst envelope** | Bound describing data volume arriving within an interval |
| **Boundedness** | Property that token counts or resources have finite limits |
| **Concurrency limit** | Cap on simultaneously active tasks/branches |
| **Backpressure** | Throttling emission according to downstream demand |
| **Admission control** | Accepting, delaying, or rejecting inputs based on capacity |
| **Hybrid dataflow** | Combining static and dynamic processing regions in one pipeline |

## 17. Conclusion

DDF increases modeling expressiveness for variable data by letting consumed token counts, emitted token counts, and processing branches depend on actual data. In return, the runtime must schedule dynamically and designers struggle to predict resources without caps on inputs, expansion, state, queues, and processing times.

**Flexibility does not require sacrificing control.** You can keep dynamic branching while enforcing upper bounds, concurrency limits, buffer management, timeouts, and overload policies; you can also pair SDF/CSDF regions with DDF regions. Distinguish proven bounds from statistical metrics, then pick guarantee levels matching the system's RAM, throughput, latency, and deadline requirements.
