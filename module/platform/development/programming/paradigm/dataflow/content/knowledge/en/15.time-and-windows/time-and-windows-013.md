# Impact of Idle or Slow Sources on Graph-Wide Progress

## 1. Why Can One Slow Source Stall the Entire Graph?

In **Dataflow Programming**, multiple branches can process independently and later converge at a join, aggregation, or window operator. One branch may ingest data continuously while another emits very few events or temporarily emits none. Even if workers on the first branch run smoothly, the portion of the graph downstream of the convergence point may have to wait for the remaining branch.

For instance, a transaction-analytics pipeline consumes two streams: payment events and shipping events. The payment stream is emitting data up to 10:15, whereas the shipping stream has only confirmed progress up to 10:02. If an aggregation requires both streams and uses event time, the system cannot simply assume intervals after 10:02 are complete. A late-arriving shipping event could still belong to a window waiting to close.

An **idle** source emits no records for some period. A **slow** source still emits records or watermarks yet progresses behind other sources. Both conditions can reduce throughput, delay watermarks, prolong join/window state retention, and slow down checkpoint completion.

This lesson belongs to the **Time and Windows** chapter of the **DATAFLOW_PROGRAMMING** module. We analyze how a single input's progress affects the entire graph, how watermarks aggregate across multiple inputs, how to detect idle/slow sources, and what decisions apply when a source resumes.

After this lesson, you can:

1. Distinguish idle, slow, stalled, and completed sources.
2. Explain why the watermark at a merge point is typically bounded by the slowest active input.
3. Design idle detection with heartbeats, timeouts, and hysteresis.
4. Evaluate the consequences of excluding idle inputs from watermark calculation.
5. Handle late events when a source resumes activity.
6. Distinguish upstream slowness from downstream backpressure.
7. Observe source lag, watermark lag, queues, state, and checkpoints to pinpoint bottlenecks.

## 2. Three Time Concepts to Distinguish

A stream pipeline typically observes at least three time notions:

| Time type | Meaning | Example |
|---|---|---|
| Event time | When the event occurred in the business world | Sensor measures at 10:04 |
| Ingestion time | When the system received the event | Gateway receives at 10:05 |
| Processing time | When a worker processes the event | Operator processes at 10:06 |

A slow source can widen the gap between event time and processing time. A source replaying historical data can emit old event times alongside current ingestion/processing times. If a pipeline relies solely on processing time, it may close windows by machine wall-clock time and fail to reflect when events actually occurred.

### 2.1. Watermarks Represent Event-Time Progress

A watermark \(W\) is a progress signal indicating the runtime can treat events with event times before a given point as sufficiently arrived under the source's assumptions. This is a contract-based progress commitment, not absolute proof that an older event will never appear.

For time window \([T,T+\Delta)\), many engines emit primary results when the watermark reaches or passes window end \(T+\Delta\). With allowed lateness configured, the engine can keep retaining state longer to accept late events and update results. Exact firing timing, cleanup, and late-event representation depend on the engine.

Watermarks are typically derived from event timestamps, source sequences, heartbeats, or latency-estimation policies. A source emitting no records does not automatically advance its watermark. If the generator only updates watermarks upon receiving records, a silent source can freeze the watermark indefinitely.

### 2.2. Watermarks Differ from Source Offsets and Processing Progress

A source may have finished reading all currently available records while its watermark remains unchanged because event-time completeness has not been proven. Conversely, a watermark can advance with no new records if the source emits standalone heartbeats/watermarks.

Track separately:

- **Offset/sequence:** how far the source has read?
- **Event-time watermark:** up to which event time has the source committed progress?
- **Processing progress:** how many records or tasks have workers processed?
- **Output progress:** how far has the sink committed?
- **Checkpoint progress:** up to what point have state and input positions been saved consistently?

Never rely on a single "lag" metric to conclude the whole graph is slow.

## 3. How Do Idle, Slow, Stalled, and Completed Differ?

| Source status | Symptom | Interpretation |
|---|---|---|
| Active | Records or watermarks advancing steadily | Source is making progress |
| Idle | No records for a defined duration | May be normal or temporarily paused |
| Slow | Progressing yet slower than expected or other sources | Potential bottleneck |
| Stalled | No records, heartbeats, or watermarks beyond threshold | Possible connection failure or hung source |
| Completed | Source signaled end per protocol | No new data expected per contract |
| Failed | Source reported an error or lost ability to continue | Needs retry, failover, or error handling |

**Idle does not mean failed.** A sensor may emit only when temperature changes; a commerce stream may have no orders overnight. Treating every quiet period as an error causes false alerts and unnecessary reconnects.

**Slow does not mean idle.** A partition emitting one record per minute is still active, yet its watermark may lag far behind other partitions. If it is a required input to a join or window, it can still stall downstream progress.

**Completed differs from idle.** A completed source can be dropped from progress calculations per graph semantics, rather than being temporarily paused. When a completed source cannot emit again, the runtime should stop waiting for further events from it.

## 4. Why Does a Slow Input Hold Back a Merge Point's Watermark?

When an operator consumes multiple inputs, its output watermark is typically based on the smallest watermark among active inputs:

\[
W_{out}=\min(W_1,W_2,\ldots,W_n)
\]

This formula expresses the standard rule for multi-input operators. Some runtimes compute per channel or partition, adding idle states and watermark alignment rules; verify your engine's exact semantics.

Suppose two inputs:

- Input A has watermark 10:15.
- Input B has watermark 10:02.

While both are active:

\[
W_{out}=\min(10{:}15,10{:}02)=10{:}02
\]

Even though A has reached 10:15, the operator cannot conclude windows up to 10:15 are complete because B has only committed up to 10:02.

```mermaid
flowchart LR
    A["Input A<br/>watermark 10:15"] --> J["Two-input operator<br/>output watermark = min"]
    B["Input B<br/>watermark 10:02"] --> J
    J --> O["Downstream<br/>watermark 10:02"]
```

If B stops emitting records yet remains considered active, B's watermark can freeze and hold back everything downstream. This is a **watermark stall** caused by a slow/idle input.

### 4.1. Example of Retained Windows

Suppose an operator aggregates 5-minute windows:

- Window 10:00–10:05.
- Input A has emitted watermark 10:12.
- Input B remains at watermark 10:01.

The output watermark stays at 10:01, so the operator cannot close window 10:00–10:05 under watermark rules. Window state remains retained to accept events from B.

Only when B reaches 10:05 can the output watermark reach 10:05 and emit the window's primary result. If B progresses very slowly, state for many windows accumulates concurrently and consumes memory.

### 4.2. A Slow Partition Can Stall an Entire Source

A logical source can span multiple partitions. If the operator combines watermarks via the minimum across active partitions, one stuck partition holds back the entire source's watermark.

For example, partition 0 has reached 10:20 and partition 1 is at 10:18, yet partition 2 is only at 10:03. The combined watermark stays pinned at 10:03. Monitor progress at the partition/key level, not merely at the connector level.

## 5. Idle Detection: When Is an Input Considered Idle?

Idle detection identifies when an input has made no progress for long enough that the runtime temporarily excludes it from watermark computation or a specific coordination policy.

A common approach uses a timeout:

\[
idle \iff now-lastActivity \geq T_{idle}
\]

where `lastActivity` can be the timestamp of the last received record, heartbeat, or watermark per contract. Never rely solely on one thread's processing clock when the source has independent heartbeats.

### 5.1. Choosing the Right Activity Signal

| Signal | Advantages | Limitations |
|---|---|---|
| Record arrival | Easy to measure, reflects real data | Valid sources with sparse events appear idle |
| Heartbeat | Decouples liveness from business traffic | Heartbeat alone does not prove event time progressed |
| Watermark advance | Shows event-time progress | Generators may not emit watermarks without records |
| Sequence/offset advance | Shows the source is reading data | Does not directly imply event-time completeness |
| Health probe | Detects live connections/processes | Source may be alive while upstream data is stuck |

A source can send steady heartbeats while its watermark stalls due to delayed data or bad timestamps. Conversely, a source can be silent on business records while emitting watermarks certifying no events older than a mark remain.

### 5.2. Timeouts Must Fit Source Characteristics

If `T_idle` is too short, temporarily quiet sources flap into idle repeatedly. If too long, watermark stalls persist and windows stay open long.

Base the timeout on:

- Normal event frequency and natural quiet gaps.
- Heartbeat intervals.
- Network latency and reconnect durations.
- Source SLAs.
- Allowed lateness and the business impact of late events.
- Memory cost of retaining window/join state while waiting.

Hysteresis can help: require multiple signals or a stable interval before transitioning to idle, with separate rules for returning to active. This prevents flapping on bursty sources.

### 5.3. Idleness Is a Semantic Decision, Not Just a Timer

Before excluding an input from watermark calculation, ask:

- Is this input mandatory for every result?
- Does the source guarantee heartbeats or watermarks when no records exist?
- Can events arrive late after the source goes idle?
- If late events arrive, can old results be updated or must they go to a side output?
- Will marking idle close windows early and break business semantics?

If a branch is optional enrichment, a timeout lets you emit results with available data. If a branch carries mandatory payment confirmations, marking it idle cannot turn an unpaid order into a paid one.

## 6. What Happens When an Idle Source Resumes?

Once the runtime temporarily excludes an idle input from watermark computation, the downstream watermark can advance faster. If that source resumes and emits events with event times older than the already emitted watermark, those events may be classified as **late events**.

Example:

1. Input A has watermark 10:15.
2. Input B stalls at 10:02 and is marked idle.
3. Output watermark jumps from 10:02 to 10:15.
4. B resumes and sends an event with event time 10:04.
5. Event 10:04 arrives after the watermark has already passed that mark; the corresponding window may have already emitted its main result.

```mermaid
sequenceDiagram
    participant A as Input A
    participant B as Input B
    participant O as Window operator
    A->>O: Watermark 10:15
    B->>O: Watermark 10:02
    Note over O: Output watermark = 10:02
    Note over B,O: B becomes idle
    O->>O: Advance output watermark to 10:15
    B->>O: Resume with event time 10:04
    Note over O: Event is late relative to current watermark
```

### 6.1. Late-Event Handling Policies

| Policy | Behavior | When suitable |
|---|---|---|
| Drop | Discard overly late events | Best-effort data, with drop metrics |
| Side output / DLQ | Separate late events for dedicated handling | Auditing or backfill needed |
| Allowed lateness | Retain window state for an extra duration | Updated results are acceptable |
| Update/retraction | Emit corrections for previously sent results | Sink supports updates or compensation |
| Rebuild/replay | Reprocess affected data range | Exact results needed and replay source exists |

Allowed lateness does not guarantee accepting every event forever. Once state retention expires, events can still be dropped or routed separately per engine settings.

### 6.2. Watermarks Must Not Move Backward

Output watermarks are typically kept monotonic. When B resumes with a watermark lower than the output watermark already emitted, the operator cannot simply roll back the watermark without breaking downstream progress contracts.

Thus, older events from B may arrive after windows have closed. If a source frequently pauses and resumes with historical data, design heartbeats/watermarks, idle timeouts, and late-event policies together. Turning on idle detection without defining late-event handling is an incomplete design.

### 6.3. Distinguishing Idle Sources from Completed Sources

A completed source will send no further data per contract. An idle source may resume. If the runtime uses the same state for both, it will not know whether a returning source should rejoin watermark calculation or be rejected because the graph finished.

State models should clearly distinguish `ACTIVE`, `IDLE`, `COMPLETED`, and `FAILED`, along with valid state transitions.

## 7. How Do Slow Sources Affect Joins and State?

A multi-input join usually retains records from one side until a matching record arrives from the other side or a timeout/window condition allows concluding there is no match.

Example:

```text
Payments:   P1  P2  P3  P4  P5  P6
Shipments:  S1      S2
Join state: pending payment/shipment matches accumulate
```

If the shipment source lags, payment records sit in state awaiting matches. For keyed joins without retention bounds, state can grow indefinitely.

Common consequences:

- Join state grows as one-sided records await counterparts.
- Window state stays uncleaned because the watermark is pinned.
- Event-time timers fail to fire on schedule.
- Downstream output stalls even while one input processes quickly.
- Checkpoints must persist larger state, lengthening snapshot times.

### 7.1. Slowness on Required vs. Optional Inputs

For joins requiring both inputs, a slow input directly caps progress. For optional enrichment, the system can time out and emit results marked with missing enrichment, explicitly flagging status such as `ENRICHMENT_MISSING` rather than assuming data exists.

Never apply one uniform timeout across all joins. Timeouts must reflect business meaning—for example, waiting up to 30 minutes for shipping confirmation may make sense in operational reporting yet be inappropriate for payment settlement decisions.

### 7.2. State Retention and Cleanup

State needs a cleanup policy based on watermarks, processing-time TTL, or business timeouts. Each carries trade-offs:

- Watermark-based cleanup aligns with event-time completeness yet can be held back by slow inputs.
- Processing-time TTL evicts state in wall-clock time yet may delete state before historical events arrive.
- Business timeouts follow domain rules, requiring exact definition and dedicated monitoring.

TTL does not automatically solve correctness. Evicting join state too early leaves late counterparts with nothing to match against.

## 8. Do Slow Sources Cause Backpressure?

Distinguish the direction of slowness:

- **Slow source:** upstream emits data slowly; downstream workers may sit idle waiting for input.
- **Slow operator/sink:** downstream cannot keep up; upstream queues grow and backpressure propagates toward producers.
- **Watermark stall:** event-time progress is pinned by one non-advancing input.
- **State pressure:** pending join/window state grows and degrades memory/throughput.

Backpressure normally propagates from capacity-constrained downstream toward upstream. A slow source by itself does not necessarily create backpressure; it can starve downstream. However, if another input keeps feeding fast into a merge waiting on the slow source, queues/state on the fast branch can fill up, forcing the runtime to throttle that branch.

```mermaid
flowchart LR
    F[Fast source] --> Q[Bounded input queue]
    S[Slow source] --> J[Join / window]
    Q --> J
    J --> D[Slow downstream sink]
    D -. Backpressure .-> J
    J -. Backpressure .-> F
```

### 8.1. Bounded Queues and Full-Buffer Behavior

If the fast branch keeps emitting while the join waits on the slow branch, buffers must be bounded. When full, the runtime can:

- Pause reading from the source/partition if the protocol supports it.
- Reduce upstream demand or concurrency.
- Spill state/buffers to storage if the engine supports it.
- Reject or drop data if permitted by contract.
- Fail fast if safe continuation cannot be guaranteed.

Unbounded queues merely delay failures by consuming memory. For transactional data, silent dropping is usually unacceptable.

### 8.2. Watermark Alignment

Some runtimes support watermark alignment to prevent one input from running too far ahead of another. The runtime temporarily throttles fast sources when watermark skew exceeds a threshold, avoiding excessive state accumulation at merge operators.

Alignment cuts memory pressure at the cost of slowing fast sources. Configure alignment groups, maximum skew, and idle-partition handling per engine semantics.

## 9. How Slow Sources Affect Checkpointing and Recovery

Checkpointing a multi-input graph must persist input progress alongside operator state at a consistent boundary. When one input lags, checkpoint durations can grow because:

- Checkpoint barriers or markers arrive at inputs at different times.
- Operators wait for all inputs to participate in checkpoint alignment per engine mechanics.
- Join/window state is larger because watermarks have not cleaned it up.
- Source connectors take time committing offsets or snapshots.
- Sinks are slow committing transactions or outputs.

An input emitting zero records does not automatically stall checkpoints. A source connector can forward barriers even without business records; behavior depends on the protocol and runtime. Observe barrier alignment time, snapshot duration, and source checkpoint completion instead of guessing from record counts.

### 9.1. Aligned vs. Unaligned Checkpoints

With aligned checkpoints, multi-input operators may wait for barriers from all inputs before snapshotting state; early data from one input buffers while waiting on others.

Unaligned checkpoints can snapshot in-flight channel data to cut alignment wait times under certain backpressure conditions. In exchange, checkpoints grow larger because they include in-flight data. This is a runtime implementation choice, not a fix for watermark stalls or a substitute for replay contracts.

### 9.2. Measuring Actual Recovery Time

A slow source can lengthen checkpoints and push recovery points further back. On restart, the system may have to replay more data. Measure:
- Checkpoint interval and duration.
- Alignment duration per operator/input.
- State and channel bytes snapshotted.
- Source offsets/sequences at checkpoint.
- Recovery duration and replayed record count.
- Sink commit latency.

RPO/RTO targets must account for input lag and state recovery duration, not just worker startup time.

## 10. Strategies to Keep Graph-Wide Progress Moving

No single technique fits every idle/slow source. Choose based on input semantics.

### 10.1. Emit Heartbeats or Watermarks Without Records

If a source can certify that event time has progressed even without business events, heartbeats/watermarks let downstream keep closing windows. Heartbeats should advance watermarks only when the source has grounds to guarantee no older events remain.

Never synthesize watermarks arbitrarily from wall-clock time if events can arrive arbitrarily late. Doing so closes windows prematurely and turns valid events into late events.

### 10.2. Mark Idle at Input or Partition Level

Use configurable idle timeouts, observe idle/active states, and exclude only confirmed idle inputs from watermark aggregation. When an input resumes, update its state and apply the late-event policy.

For multi-partition sources, mark idleness at the partition level. One low-traffic partition should not exclude the whole source while sibling partitions remain active, unless connector semantics dictate otherwise.

### 10.3. Separate Mandatory and Optional Branches

If a source only supplies enrichment, set a timeout and emit results tagged with missing data. If a source is mandatory for the calculation, wait, fail, or switch to a backup source with an equivalent contract.

Separating these dependencies prevents a slow enrichment API from stalling all transactional outputs while preserving critical business invariants.

### 10.4. Bound State and Buffers

Set limits on:
- Pending match records per key.
- Retention duration for unmatched records.
- Window sizes and allowed lateness.
- Queue capacity in records/bytes.
- In-flight requests to sources/sinks.
- Replay/backfill rates.

When limits are hit, emit metrics and apply the published policy. Never silently discard state without recording the gap.

### 10.5. Partitioning and Load Balancing

If only one partition lags due to hot keys or skew, adding global workers may not help. Identify:
- Which partitions have high lag.
- Which keys generate excessive events or expensive work.
- Which workers hold large state.
- Whether partitioning can change while preserving ordering.
- Whether hot keys can be isolated or read/write workloads separated.

Never split a stateful key across multiple partitions if doing so breaks ordering or creates conflicting concurrent updates.

## 11. Observing Progress End-to-End from Source to Sink

To locate bottlenecks accurately, observe across layers. Keep metric label cardinality bounded; use logs/tracing for specific IDs.

| Metric | Question answered |
|---|---|
| `source_records_in_total{source,partition}` | How many records is the source emitting? |
| `source_last_record_age_seconds{source,partition}` | How long since the last record arrived? |
| `source_heartbeat_age_seconds{source}` | Are heartbeats still arriving? |
| `source_offset_lag{source,partition}` | How far behind log head is the consumer? |
| `source_watermark_timestamp{source,partition}` | How far has the input's event time progressed? |
| `operator_input_watermark{operator,input}` | Which input is holding back the watermark? |
| `operator_output_watermark{operator}` | How is the downstream watermark advancing? |
| `operator_busy_seconds{operator}` | Is the operator keeping workers busy? |
| `operator_backpressure_seconds{operator}` | How long is the operator throttled by downstream? |
| `operator_state_bytes{operator}` | How large has join/window state grown? |
| `input_queue_bytes{operator,input}` | How much data is buffering on the fast branch? |
| `checkpoint_alignment_seconds{operator}` | How long does barrier alignment take? |
| `sink_commit_seconds{sink}` | Is sink commit the bottleneck? |
| `late_records_total{operator,reason}` | How many events are classified as late? |

### 11.1. Quick Diagnostic Indicators

| Observation | Likely cause to check |
|---|---|
| Low source record rate, normal heartbeats | Source is naturally quiet |
| Both record rate and heartbeats drop | Connection or source may be hung |
| Normal record rate, frozen watermark | Timestamps, watermark generator, or event-time disorder |
| One partition watermark much lower | Partition lag, hot key, or delayed data |
| One input watermark low, output watermark equals it | That input is holding back operator progress |
| Input queue growing, operator not busy | Operator waiting on another input or scheduler not dispatching |
| High operator busy time, growing queue | Compute-bound operator or insufficient concurrency |
| High backpressure from sink | Downstream capacity throttling upstream |
| State bytes growing and watermark stalled | Window/join state not cleaning up |
| Late events spike after input becomes active | Revisit idle detection / allowed lateness |

### 11.2. Do Not Look Only at Aggregate Throughput

Graph-wide throughput can stay high while one partition or tenant starves. Monitor latency percentiles, oldest event age, inter-input watermark skew, and per-key/partition state.

A useful dashboard places source offset lag, last activity, watermarks, input queues, operator state, checkpoints, and sink commits side by side to trace progress flow.

## 12. Java 17: Simulating Watermarks with Idle Inputs

The example below simulates an operator receiving watermarks from multiple inputs. The output watermark is the minimum across active inputs and never moves backward relative to previously emitted watermarks. When B is marked idle, B's watermark stops holding back the merged input. When B resumes with an older watermark, output stays monotonic; events with event times earlier than the current mark may become late events.

```java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public class WatermarkProgressDemo {
    record InputProgress(
        String name,
        Instant watermark,
        boolean idle
    ) {}

    static Optional<Instant> nextGlobalWatermark(
        List<InputProgress> inputs,
        Optional<Instant> previousOutput
    ) {
        Optional<Instant> minimumActive = inputs.stream()
            .filter(input -> !input.idle())
            .map(InputProgress::watermark)
            .min(Instant::compareTo);

        if (minimumActive.isEmpty()) {
            // No active input can currently advance event-time progress.
            return previousOutput;
        }

        Instant candidate = minimumActive.get();
        if (previousOutput.isPresent()
                && candidate.isBefore(previousOutput.get())) {
            return previousOutput;
        }
        return Optional.of(candidate);
    }

    static void printProgress(
        String label,
        List<InputProgress> inputs,
        Optional<Instant> previous
    ) {
        Optional<Instant> next = nextGlobalWatermark(inputs, previous);
        System.out.println(label + ": " + next.orElse(null));
    }

    public static void main(String[] args) {
        Instant ten02 = Instant.parse("2026-12-06T10:02:00Z");
        Instant ten04 = Instant.parse("2026-12-06T10:04:00Z");
        Instant ten10 = Instant.parse("2026-12-06T10:10:00Z");

        List<InputProgress> bothActive = List.of(
            new InputProgress("A", ten10, false),
            new InputProgress("B", ten02, false)
        );

        Optional<Instant> output = nextGlobalWatermark(
            bothActive, Optional.empty());
        System.out.println("Both active: " + output.orElse(null));
        // 10:02 - B is the slowest active input.

        List<InputProgress> bIdle = List.of(
            new InputProgress("A", ten10, false),
            new InputProgress("B", ten02, true)
        );

        output = nextGlobalWatermark(bIdle, output);
        System.out.println("B idle: " + output.orElse(null));
        // 10:10 - B no longer holds the active-input minimum.

        List<InputProgress> bResumed = List.of(
            new InputProgress("A", ten10, false),
            new InputProgress("B", ten04, false)
        );

        output = nextGlobalWatermark(bResumed, output);
        System.out.println("B resumed: " + output.orElse(null));
        // Still 10:10 - an emitted watermark does not move backwards.

        Instant resumedEventTime = Instant.parse("2026-12-06T10:04:00Z");
        boolean late = output.isPresent()
            && resumedEventTime.isBefore(output.get());
        System.out.println("Event at 10:04 is late: " + late);
    }
}
```

Save as **WatermarkProgressDemo.java**, compile with **javac WatermarkProgressDemo.java**, and run **java WatermarkProgressDemo** on JDK 17 or newer.

### 12.1. Limitations of the Simulation

- The example uses one watermark per input; real runtimes may manage watermarks per channel, partition, or split.
- Idle state is passed manually; production needs a detector based on records, heartbeats, watermarks, or health signals.
- When all inputs are idle, the example retains the previous watermark. Some engines define dedicated semantics when no active inputs remain.
- Late events are detected solely by comparing event time to current watermark. Real firing, allowed lateness, and cleanup rules depend on the window operator.
- The example does not simulate checkpoints, backpressure, queues, or join state.

## 13. Workflow for Investigating a Slow Graph

### Step 1 — Identify Which Progress Is Stalled

Inspect source offsets, event-time watermarks, task processing, output commits, and checkpoints. Never conclude "the graph is slow" from throughput alone.

### Step 2 — Find Which Input Is Holding Back the Watermark

At each multi-input operator, compare every input watermark against the output watermark. Locate the partition with the lowest watermark and classify it as active, idle, slow, or completed.

### Step 3 — Check Activity and Health

Compare last record age, heartbeat age, connection status, source lag, and sequences. Distinguish naturally quiet sources from hung sources.

### Step 4 — Inspect Queues and State

If the fast branch is buffering data, measure queue bytes, unmatched join records, window state, and state TTL. Check memory bounds and spilling.

### Step 5 — Determine Backpressure Direction

Locate operators/sinks applying backpressure and trace upstream. Distinguish workers waiting on input from workers blocked by downstream.

### Step 6 — Check Checkpointing/Recovery

Measure barrier alignment, snapshot duration, source offsets, and sink commits. Determine whether large state or one slow input is prolonging checkpoints.

### Step 7 — Choose a Progress Policy

Choose heartbeats/watermarks, idle detection, allowed lateness, timeouts, source failover, queue bounds, or branch isolation per semantics. Evaluate late-event and correctness impacts before changing settings.

### Step 8 — Verify After Tuning

Monitor watermark skew, late records, state size, queues, output latency, and checkpoint duration. Compare across matching workloads and time windows.

## 14. Testing Idle/Slow Sources and Graph-Wide Progress

| Scenario | Setup | What to prove |
|---|---|---|
| Naturally quiet input | No events yet heartbeats continue | No false source-failure alerts |
| Idle holding back watermark | One input active yet watermark stalls | Identify the input holding output watermark |
| Slow partition | One partition lags behind | Dashboard pinpoints exact partition |
| Mark idle | Exclude idle input from calculation | Output watermark advances per active inputs |
| Resume after idle | Input returns with older event times | Late events handled per policy |
| Monotonic watermark | Resuming input has lower watermark | Output watermark stays monotonic |
| All inputs idle | Zero active inputs | No synthetic fake progress created |
| Slow required join input | Counterpart has not arrived | State/timeout matches contract |
| Slow optional enrichment | Enrichment misses timeout | Output flags missing data explicitly |
| Full queue | Fast branch outpaces slow branch | Backpressure/overflow policy engages |
| Slow sink | Downstream commits slowly | Backpressure distinguished from slow source |
| Checkpoint alignment | Barriers arrive skewed across inputs | Alignment duration and buffered state observable |
| Completed source | Input finishes per contract | Runtime stops waiting indefinitely for heartbeats |
| Late events after cleanup | Events arrive past allowed lateness | Dropped/side-output/rebuilt per policy |

### 14.1. Invariants to Verify

- Output watermarks never move backward.
- Idle inputs are excluded only per policy with observable status.
- Sources are never marked completed merely because they temporarily emit no records.
- Late events are counted and handled per contract.
- Queues and state have explicit bounds or spill mechanisms.
- Join/enrichment timeouts never violate business invariants.
- Watermarks never advance faster than actual source guarantees.
- Checkpoints persist state and input progress consistently.

## 15. Common Operational Mistakes

**Treating zero records as source failure.** A source can be healthy yet sparse; heartbeats or idle semantics are needed.

**Treating heartbeats as watermarks.** Heartbeats prove liveness, not necessarily event-time completeness.

**Looking only at aggregate source watermarks.** One slow partition can be masked by averages or aggregated metrics.

**Marking idle too early.** Watermarks jump ahead and historical events turn into late events.

**Marking idle too late.** Window/join state sits around long, delaying outputs and cleanup.

**Assuming slow sources always cause backpressure.** Slow sources starve downstream; backpressure usually originates from insufficient downstream capacity.

**Substituting processing-time TTL for event-time semantics without evaluation.** State may be evicted before valid counterparts arrive.

**Adding workers to fix a hot partition.** When the bottleneck is a single key or single source, adding general workers may not help.

**Using watermark alignment without measuring trade-offs.** Throttling fast sources lowers state pressure yet slows ingestion rates.

**Leaving resume behavior undefined.** Inputs returning with older data need clear late-event policies and state recovery.

## 16. Practice Exercise: Diagnosing a Slow Source in a Multi-Input Pipeline

### Context

A graph ingests three sources:
- `orders`: emits events continuously.
- `payments`: emits per transaction, occasionally quiet for several minutes.
- `shipping`: updates slower and can send historical events after reconnecting.

The graph joins by `orderId`, then aggregates 5-minute windows by event time.

### Requirements

Design how to preserve progress without breaking transaction correctness:

1. Identify which inputs are mandatory for financial outcomes and which are enrichment.
2. Define heartbeat and watermark contracts per source.
3. Set idle timeouts matching normal quiet periods.
4. Specify when a partition is marked idle and resume conditions.
5. Choose allowed lateness / side output for late shipping events.
6. Bound unmatched join state and queues.
7. Define business timeouts for enrichment; never infer payment status automatically.
8. Measure watermark skew, source lag, last activity, state size, and late-event rates.
9. Test source disconnects, resumes, partition lag, and slow sinks.
10. Compare outputs before/after tuning using event IDs and business invariants.

### Acceptance Criteria

- Valid quiet sources do not trigger failure alerts merely for emitting no records.
- Truly hung inputs are caught via heartbeat/health timeouts.
- Output watermarks advance strictly per active-input contracts.
- When marking idle, the system logs the decision and monitors post-resume late events.
- Mandatory payments are never replaced by assuming "no data means completed."
- Join/window state and queues stay bounded.
- Slow-sink backpressure is distinguished from waiting on inputs.
- Checkpointing/recovery preserves state and source positions accurately.

## 17. Pre-Deployment Checklist for Idle Detection

1. **Source semantics:** does the source emit continuously, on events, or in batches?
2. **Activity signal:** are records, heartbeats, watermarks, or sequences used to detect liveness?
3. **Idle timeout:** what are normal quiet durations and network latencies?
4. **Watermark contract:** what can the source guarantee when no records arrive?
5. **Aggregation:** does the operator take min watermark per input, channel, or partition?
6. **Resume:** how are inputs returning with older watermarks/event times handled?
7. **Late data:** allowed lateness, side outputs, corrections, or replay?
8. **Join state:** how long are unmatched records kept and what are the capacity bounds?
9. **Backpressure:** where does backpressure actually originate and which queues can fill?
10. **Checkpoints:** are alignment, state size, and recovery duration measured?
11. **Observability:** are watermark skew, oldest event age, source activity, and late-event metrics tracked?
12. **Correctness:** which inputs are mandatory vs. optional; do timeouts preserve business invariants?

Idle or slow sources impact graph-wide progress because many operators wait for data or event-time commitments from all required inputs. Minimum watermarks protect window correctness, yet one silent input can pin watermarks and state indefinitely. Idle detection unlocks progress, though it can turn resuming events into late events. Design activity signals, watermark contracts, late-event policies, state/queue bounds, and checkpoint observability together to balance progress against correctness.
