# Monitoring Watermarks, Windows, and State Size

> **Key idea:** In a streaming pipeline, the watermark represents the system's estimated event-time progress, windows define the scope of data to retain, and state holds information needed by subsequent events. When the watermark stalls, late events spike, or state balloons, looking only at overall throughput is rarely enough to pinpoint the cause. You must simultaneously monitor per-source progress, backlog, event age, windows/panes, active keys and windows, timers, state backends, and worker resources. These signals distinguish a slow source, hot keys, misconfigured triggers, overly long allowed lateness, uncleaned state, or a congested sink.

This lesson belongs to the **Debugging and Observability** chapter of the **DATAFLOW_PROGRAMMING** module. It connects the dataflow model with operating distributed pipelines: sources emit events, watermarks track event-time progress, windows group data, triggers emit panes, and state retains per-key/window information. The emphasis is on understanding what metrics to track, interpreting relationships among watermarks, backlogs, and event age, estimating state size, identifying hot keys, and building an investigation workflow when latency or memory rises.

## 1. Why Monitor Watermarks, Windows, and State Together?

A streaming pipeline may continue receiving events steadily while sink outputs are already minutes stale. Another pipeline may emit outputs on time while state grows continuously until workers run out of memory.

Three concepts interact directly:

- **Watermark:** estimated event-time progress observed by the source/runner.
- **Window:** scope of events grouped together for computation and output emission.
- **State:** temporary data retained per key/window to support aggregations, joins, deduplication, or timers.

~~~mermaid
flowchart LR
    S["Source events"] --> W["Watermark progress"]
    S --> B["Window assignment"]
    W --> T["Trigger / lateness"]
    B --> T
    T --> P["Pane output"]
    B --> ST["Keyed / window state"]
    T --> ST
    ST --> C["Cleanup"]
    P --> K["Sink"]
~~~

If the watermark lags, windows hold state longer and late panes fire delayed. If key cardinality increases, state grows even while the watermark advances. If triggers fire too often, the sink slows down and backlogs rise. Inspecting these signals on the same timeline is therefore essential.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish watermark lag, source backlog, and event age.
2. Track watermarks by source, partition, and stage.
3. Understand how windows, panes, triggers, and allowed lateness affect state.
4. Estimate state size, active keys/windows, and timer counts.
5. Identify hot keys, state growth, and abnormal cleanup behavior.
6. Combine Beam Metrics with native runner metrics.
7. Design dashboards, alerts, and investigation workflows.
8. Distinguish bottlenecks in sources, processing, state backends, and sinks.

## 2. Event Time, Processing Time, and Watermark

Three time concepts must be distinguished when reading dashboards:

| Concept | Meaning | Operational Question |
| --- | --- | --- |
| **Event time** | When the event occurred according to its timestamp | What point in time does the data describe? |
| **Processing time** | When the worker executes processing | When did the worker process the event? |
| **Watermark** | Estimated event-time progress of the source/runner | Up to what event time does the system believe data has arrived? |

The watermark is not a wall clock and does not necessarily equal the timestamp of the latest event received. A source may receive an event timestamped 10:10 while the watermark stays at 10:04 because older events might still arrive.

### 2.1. Watermark Lag

An approximate way to express watermark lag:

\[
WatermarkLag = WallClockNow - Watermark
\]

Ensure compared timestamps share the same timezone and sufficiently synchronized clocks. This operational signal shows how far behind current time the watermark lags; it does not prove events were lost.

Example:
- Current wall clock: 10:20.
- Watermark: 10:15.
- Watermark lag: roughly 5 minutes.

If watermark lag increases continuously, locate which source/partition or stage is holding the watermark back.

### 2.2. Event Age Differs from Watermark Lag

Event age can be measured as:

\[
EventAge = ProcessingTime - EventTimestamp
\]

Event age tells how old a specific event is when processed. Watermark lag reflects event-time progress of the stream. The two metrics can diverge:

- High watermark lag with low event age for fresh events: the source may hold the watermark conservatively due to a quiet partition or missing older timestamps.
- Low watermark lag with high event age: a batch of old events may be replaying or a producer may be sending bad timestamps.
- Both high: likely source backlog, slow consumer, or upstream disruption.

Do not substitute the maximum observed event timestamp for the watermark.

## 3. Source Backlog and Watermark Progress

Backlog is data waiting to be read from the source or waiting to be processed. Watermark is an event-time progress signal. A source can have a huge backlog while its watermark still advances, or a tiny backlog while its watermark stalls because a partition stops advancing progress.

Metrics to inspect per source:
- Input rate and output/read rate.
- Backlog count or backlog bytes.
- Age of the oldest waiting message.
- Current watermark.
- Active/idle partition count.
- Read/committed offsets or sequences.
- Source errors, retries, and throttling.

~~~mermaid
flowchart TD
    A["Source dashboard"] --> B{"Backlog growing?"}
    B -->|Yes| C{"Read rate low?"}
    C -->|Yes| D["Check source quota, partitions, network"]
    C -->|No| E["Check downstream backpressure"]
    B -->|No| F{"Watermark stalled?"}
    F -->|Yes| G["Check idle partitions / timestamps / watermark policy"]
    F -->|No| H["Check stage and sink latency"]
~~~

### 3.1. Multiple Partitions and Slow Watermarks

In some runners/sources, the downstream watermark is bounded by the slowest input. A partition emitting no events or failing to advance its watermark can stall progress for the whole stage.

When investigating:
1. Compare watermarks per partition if exposed by the source/runner.
2. Locate partitions with abnormal backlog or message age.
3. Check whether the partition is genuinely idle or disconnected.
4. Review the source's watermark policy and idle timeout.
5. Check whether event timestamps lie in the future or are excessively old.
6. Verify whether the watermark resumes advancing once the partition becomes active.

Do not mark a partition idle just to make the watermark jump forward if that partition may still emit older events. Doing so increases late data and alters business results.

## 4. Watermarks Across Multiple Inputs and Stages

When a transform depends on multiple `PCollection`s, downstream progress is typically constrained by the slowest input per semantics and runner implementation.

For example, a join receives:
- Transaction stream with watermark 10:18.
- Exchange-rate stream with watermark 10:12.

The downstream watermark may advance only near 10:12 because it must still wait for exchange-rate data covering older event times.

When downstream watermarks lag:
- Inspect each input's watermark.
- Identify which input holds progress back.
- Check source backlogs, idle partitions, and timestamps.
- Check whether transforms buffer events or timers for long durations.
- Inspect runner stage boundaries and shuffles.

Do not inspect only the final pipeline watermark. Comparing watermarks at the source, after windows/groups, and before the sink pinpoints where progress stalls.

## 5. How Windows and Allowed Lateness Affect State

Windows determine which group an event belongs to. With keyed aggregations, state is typically tied to key and window. Allowed lateness keeps state alive after the watermark passes the window end to accept late events.

An approximate model for active state cells:

\[
ActiveStateCells \approx ActiveKeys \times ActiveWindowsPerKey
\]

This is a simplified estimate; actual footprint also depends on state descriptors, session merges, timers, side inputs, and how the runner stores state.

Factors that prolong or grow state:
- Long window durations.
- Large allowed lateness.
- Triggers firing multiple panes while retaining accumulators.
- Rapid influx of new keys.
- Session windows repeatedly extending/merging.
- Slow watermarks.
- Cleanup timers not firing as expected.

### 5.1. Window Duration and Concurrent Window Count

A 5-minute fixed window generally holds fewer concurrent windows than a 24-hour fixed window at the same key arrival rate. Sliding windows place each event into multiple overlapping windows, multiplying state cells by the number of windows each event joins.

Session windows can merge when new events bridge nearby sessions. An active key can keep a session open much longer than anticipated.

### 5.2. Allowed Lateness Is Not a General-Purpose TTL

Allowed lateness specifies the acceptance horizon for late events relative to window end and watermark. It does not automatically bound every other kind of state in the pipeline.

State used for deduplication, joins, or caching has its own lifecycle. Define explicit cleanup/TTL per state type rather than assuming tuning allowed lateness cleans up everything.

## 6. Panes and Triggers Can Inflate State and Sink Load

A window may emit early, on-time, and late panes. If triggers fire too frequently:
- The sink receives more outputs.
- State must be retained and updated across firings.
- Checkpointing or persistence overhead grows.
- Downstream consumers can become overloaded.

Accumulating panes emit cumulative snapshots. Discarding panes emit only deltas since the last firing. If the sink misunderstands these semantics, results may be double-counted or incorrectly overwritten.

Monitor:
- Panes emitted per window.
- Early/on-time/late firing counts.
- Late event counts.
- Output rate relative to input rate.
- Sink write latency and duplicates/retractions.
- State retention after firing.

If pane counts spike abruptly, inspect triggers, processing-time timers, and event bursts before scaling sink capacity.

## 7. Key Metrics to Track

| Group | Metric | Meaning |
| --- | --- | --- |
| Source | Input rate, backlog count/bytes | Ingestion pace and waiting data |
| Source | Oldest message age | Age of longest-waiting data |
| Time | Source/stage watermark | Event-time progress |
| Time | Watermark lag | Gap from wall clock |
| Time | Event age p50/p95/p99 | Freshness of events when processed |
| Window | Active windows, pane count | Window count and firing frequency |
| Late data | Late event / too-late count | Volume of delayed events |
| State | Active keys, state entries | Logical state scale |
| State | Estimated state bytes | Approximate state storage |
| State | Pending timers | Scheduled timers awaiting firing |
| Runtime | Heap, GC, CPU, worker memory | Resource pressure |
| State backend | Read/write latency, checkpoint bytes | State I/O cost |
| Sink | Write latency, throughput, retries | Output consumption capacity |

Not every runner exposes the same metric names or granularity. Use Beam Metrics for application-defined metrics and native runner dashboards for watermarks, backlogs, workers, checkpoints, and state backends.

## 8. Measuring Event Age with Beam Metrics

Beam Metrics record counters, distributions, and gauges for business logic. The example below measures event age when a `DoFn` processes an event.

~~~java
public class MeasureEventAgeFn extends DoFn<OrderEvent, OrderEvent> {
    private static final Distribution EVENT_AGE_MS =
        Metrics.distribution("orders", "event_age_ms");

    private static final Counter VERY_OLD_EVENTS =
        Metrics.counter("orders", "very_old_events");

    @ProcessElement
    public void process(
        @Element OrderEvent event,
        @Timestamp Instant eventTimestamp,
        OutputReceiver<OrderEvent> output
    ) {
        long ageMs = Math.max(
            0L,
            Instant.now().toEpochMilli() - eventTimestamp.getMillis()
        );

        EVENT_AGE_MS.update(ageMs);

        if (ageMs > 60_000L) {
            VERY_OLD_EVENTS.inc();
        }

        output.output(event);
    }
}
~~~

This metric measures event age at the moment the `DoFn` runs—not watermark lag and not the exact window definition of late events. If worker clocks skew or event timestamps are malformed, the difference can be negative or distorted; the example clamps negative values to 0 to keep the distribution clean, while still warranting a dedicated counter for future timestamps.

### 8.1. Custom Metrics Must Avoid High Cardinality

Do not create a metric name or label per order ID, user ID, or key. Millions of metric series will overload the monitoring backend.

Prefer:
- Bounded-value dimensions such as stage, region, event type.
- Distributions for latencies and sizes.
- Counters for event/error/drop counts.
- Gauges for well-defined snapshots.
- Structured logs or traces to inspect a specific key.
- Top-N keys from sampling or diagnostic jobs rather than unbounded metric labels.

## 9. Tracking Watermarks with Runner Tools

Beam Metrics do not expose a single portable API to query the current watermark of any `PCollection` across all runners. Watermarks and backlogs are typically surfaced through runner-native or source-connector metrics.

Examples of where to observe them:
- Google Cloud Dataflow: job graph, system lag, data freshness, backlog, and worker metrics depending on job/connector type.
- Apache Flink: Web UI, operator watermarks, backpressure, busy/idle time, checkpoints, and state backend metrics.
- Apache Spark Structured Streaming: query progress, input rows, processing rate, event-time progress, and state operator metrics.
- Prometheus/Grafana: aggregated exporter metrics or instrumented custom metrics.

Metric names and visibility vary across versions and connectors. During migrations, verify that dashboards actually display metrics for the active runner.

### 9.1. Source Watermark and Stage Watermark

Inspect at least:
1. Source watermark.
2. Watermark after expensive transforms.
3. Watermark before the sink or window output.
4. Backlog and processing latency at the same timestamps.

If the source watermark stalls, investigate ingestion. If the source watermark advances while a stage watermark stalls, inspect transforms, shuffles, or sibling inputs. If the stage watermark advances while sink freshness lags, inspect output buffers and the sink.

## 10. Estimating State Size

State size can be viewed at two layers:

- **Logical state:** number of keys, windows, entries, timers, and retained business payload sizes.
- **Physical state:** actual bytes in the backend, checkpoints, local caches, serialization overhead, indexes, and metadata.

Not all Beam runners expose portable metrics for exact state bytes per key/window. Nor does a `DoFn` have a generic API to enumerate all state across all keys. Use runner-native metrics for physical state and custom metrics to estimate logical state.

An approximate model:

\[
EstimatedStateBytes \approx EntryCount \times AverageSerializedEntryBytes
\]

When state holds multiple structures:
\[
EstimatedStateBytes \approx \sum_i EntryCount_i \times AverageSerializedBytes_i
\]

This is an approximation excluding full backend indexing, timer metadata, checkpoint overhead, and replication.

### 10.1. Measuring Logical State

You can instrument:
- Active entities/keys per observation window.
- Items added to/removed from state.
- Accumulator entry counts.
- Timers created and deleted.
- Estimated payload sizes.
- State residence duration.
- Open session counts.

If exact active keys cannot be counted across distributed execution, use sampling or partition-level aggregate counters and clearly state error bounds. Never use a static `HashSet` inside a `DoFn` to simulate a global key set.

### 10.2. Measuring Physical State

Depending on the runner/backend, inspect:
- Total state bytes or checkpoint bytes.
- State read/write latency.
- Number of state entries if exposed.
- RocksDB/local disk usage if using a RocksDB backend.
- Checkpoint duration and failures.
- Restore time.
- Compaction or spill activity.
- Worker memory and disk pressure.

Do not compare raw state bytes across two different runners when serialization, compression, and metadata differ. Compare trends within the same configuration or normalize per event/key.

## 11. Active Keys, Cardinality, and Hot Keys

Key cardinality is the number of distinct keys observed within a scope. With keyed state, each key may retain state across multiple windows.

Rising cardinality may stem from:
- New users or devices.
- Malformed keys embedding timestamps or UUIDs.
- Uncanonicalized keys.
- Deduplication keys with overly long TTLs.
- Join keys expanding unexpectedly.
- Error events mapping to null/default keys or random keys.

A hot key is a key receiving far more events than others. It can overload a single partition/worker even when overall job throughput looks modest.

Monitor:
- Key counts over time.
- Top keys by event rate.
- Max/median event count per key.
- State bytes or entry counts per partition.
- Processing time and backlog per key-group/partition.
- Skew across workers.

Do not place every key into metric labels. Use sampled logs, traces, top-K aggregations, or bounded diagnostic side outputs.

## 12. Detecting Uncleaned State

Symptoms:
- Active state entries grow despite steady input rates.
- State bytes fail to drop after the watermark passes the cleanup horizon.
- Pending timers climb continuously.
- Old windows retain data past policy limits.
- Heap/disk/checkpoint sizes grow across cycles.
- Restarts/restores take progressively longer.

Possible causes:
- Watermark is not advancing.
- Allowed lateness is overly long.
- Global windows or sessions lack proper lifecycles.
- Timers are never deleted.
- Key cardinality is growing.
- State updates append continuously instead of overwriting.
- Cleanup logic is never triggered under runner semantics.
- Side inputs/caches retain objects outside windowed state.

### 12.1. Distinguishing Intentional Retention from Leaks

Growing state is not automatically a leak. If active keys or active windows grow proportionally, the system may simply be handling higher load.

Compare:
- Input rate vs. distinct key rate.
- Active windows vs. watermark.
- State bytes per key/window.
- Timer counts.
- State age distribution.
- Cleanup rate.
- Backlog and event age.

A helpful metric is state bytes per active key or per million events. If this ratio climbs steadily under comparable workloads, investigate state storage logic or serialization.

## 13. Watermark Stalled: Investigation Workflow

When the watermark stops advancing:
1. Determine whether the watermark stalled at the source, a stage, or job-wide.
2. Compare watermarks per partition/input.
3. Inspect source backlog and oldest message age.
4. Check for idle or disconnected partitions.
5. Check for future timestamps, wrong timestamp units, or out-of-order bursts.
6. Look for long-running, blocking transforms or slow external calls.
7. Check shuffles, worker saturation, and checkpoints.
8. Check multi-input downstream operators for one slower branch.
9. Verify watermark policy and idle timeout settings.
10. Verify watermark recovery after mitigating the root cause.

Do not fix this by forcing the watermark ahead before understanding consequences. Advancing the watermark prematurely can mark valid events as too late.

## 14. Late Events Spiking: Investigation Workflow

When late events or late panes increase:
- Check event age p95/p99.
- Compare event times against source watermarks.
- Inspect producer retries, network delays, and broker backlogs.
- Check partition skew or quiet partitions.
- Review triggers and allowed lateness.
- Verify timestamp assignment and timezones.
- Check whether replays/backfills preserve historical timestamps.
- Check whether the sink supports pane updates and deduplication.

Increased late events may mean the watermark moved ahead of arriving data, or producers emitted older events or replays. Do not reflexively increase allowed lateness: that retains state longer and increases memory pressure.

## 15. State Size Growing: Investigation Workflow

When state bytes or checkpoint sizes rise:
1. Compare input rate, distinct key rate, and active window count.
2. Check state bytes per key/window.
3. Look for key skew and anomalous keys.
4. Check allowed lateness and watermark progress.
5. Check timer counts and cleanup rates.
6. Check whether state overwrites, appends, or keeps history.
7. Inspect join fan-out and unmatched record counts.
8. Check session merging and window overlap.
9. Check whether coders/serialization inflate payloads.
10. Inspect caches, side inputs, and objects outside managed state.
11. Inspect checkpoints, compaction, and restore behavior.
12. Test state reductions in a staging environment and verify business outputs.

Never delete production state solely to relieve memory without knowing which invariants that state protects. Changing TTLs or state schemas requires a migration and replay/reconciliation plan.

## 16. Joins and State Growth

Streaming joins typically buffer records from one side to match against the other side. If one input stalls or stops emitting matching keys, state accumulates.

Track:
- Pending unmatched records per side.
- Join match rate.
- State bytes per key/window.
- Age of oldest waiting record.
- Late join count.
- TTL/cleanup count.
- Key skew and join fan-out.

If one side stops emitting, downstream watermarks can lag and join state persists longer. If keys never match, TTLs or window bounds must limit wait duration.

Do not set a TTL so short that valid matches are lost. Base TTL on both sources' SLAs and event-time lateness.

## 17. Organize Dashboards Around Questions

An effective dashboard answers operational questions:

| Panel | Question |
| --- | --- |
| Source rate/backlog | Is the producer outpacing reading? |
| Watermark per source/stage | Where is event-time progress stuck? |
| Watermark lag/event age | How stale are results? |
| Late/too-late events | Are events arriving after watermark or cleanup? |
| Active windows/panes | Are triggers/windows emitting excessive output? |
| Active keys/state entries | Are cardinality and logical state growing? |
| State bytes/checkpoints | Is physical state bloating? |
| Timers/cleanup | Is expired state being freed? |
| Worker CPU/memory/GC | Are workers saturated? |
| Sink latency/backlog | Is output being consumed fast enough? |
| Hot keys/skew | Is load concentrated on specific keys? |

Maintain both an overview dashboard and drill-downs by source, stage, key-group/partition, and sink. Align time ranges when comparing metrics; avoid panels with mismatched aggregation windows that mislead analysis.

## 18. Trend-Based and Multi-Signal Alerts

Alerts tied to single absolute thresholds easily create noise. A 30-second watermark lag may be normal for one source yet critical for a pipeline with a 5-second freshness SLO.

Recommended rules:
- Watermark lag exceeds SLO across multiple consecutive windows.
- Watermark fails to advance over an interval while inputs continue arriving.
- Backlog and oldest message age rise together.
- Late event ratio spikes above baseline.
- State bytes climb continuously while active keys/windows remain steady.
- Pending timers rise while cleanup rate stays near zero.
- Checkpoint duration or failures climb.
- Sink latency and output backlog rise simultaneously.
- Worker memory/GC cross safety thresholds.
- One partition or key-group diverges sharply from the median.

Alerts should include:
- Explicit metric and dimensions.
- Threshold, sustained duration, and severity.
- Links to dashboards/runbooks.
- Initial triage steps and owner.
- Auto-recovery or escalation conditions.

## 19. Example: Instrumenting Event Age and Late Panes

The example below records event age and processed event counts. Event age is a freshness signal; to count late panes, add a pane-aware `DoFn` using `PaneInfo` per your Beam version's API.

~~~java
public class ObservePaymentsFn extends DoFn<PaymentEvent, PaymentEvent> {
    private static final Counter PROCESSED =
        Metrics.counter("payments", "processed");

    private static final Distribution EVENT_AGE =
        Metrics.distribution("payments", "event_age_ms");

    private static final Counter FUTURE_TIMESTAMP =
        Metrics.counter("payments", "future_timestamp");

    @ProcessElement
    public void process(
        @Element PaymentEvent event,
        @Timestamp Instant eventTimestamp,
        OutputReceiver<PaymentEvent> output
    ) {
        long age = Instant.now().toEpochMilli()
            - eventTimestamp.getMillis();

        if (age < 0) {
            FUTURE_TIMESTAMP.inc();
        } else {
            EVENT_AGE.update(age);
        }

        PROCESSED.inc();
        output.output(event);
    }
}
~~~

These metrics do not replace runner watermark metrics. They measure freshness and timestamp quality at the `DoFn` boundary. Watermark progress, backlog, state backend bytes, and checkpoints must come from the corresponding runner/source metrics.

## 20. Example: Estimating Logical State per Key

An aggregate can record active entries and estimated serialized sizes whenever state changes. This illustrates instrumentation; metric updates must stay synchronized with actual state add/remove logic.

~~~java
private static final Counter ACTIVE_ENTRIES_ADDED =
    Metrics.counter("state", "entries_added");

private static final Distribution ENTRY_BYTES =
    Metrics.distribution("state", "estimated_entry_bytes");

void recordStateInsert(byte[] encodedKey, byte[] encodedValue) {
    ACTIVE_ENTRIES_ADDED.inc();
    ENTRY_BYTES.update(encodedKey.length + encodedValue.length);
}
~~~

An add-only counter is not an active entry count without a corresponding decrement on cleanup. In production, track both inserts/deletes or use gauges/snapshots from an authoritative source. Never sum an ever-increasing counter and label it current state size.

For distributed state, per-key metrics can be hard to aggregate accurately. Pick a bounded-cardinality measurement strategy and clearly mark whether numbers are estimates or exact counts.

## 21. Scenario: Slow Watermark and Growing State

A pipeline ingests payment events from 24 partitions:
- Overall input rate is steady.
- Backlog grows on a single partition.
- Stage-wide watermark stalls.
- Late panes rise.
- State bytes grow.
- Worker memory has not hit its limit yet.

A sound investigation sequence:
1. Identify the high-backlog partition with abnormal oldest message age.
2. Check source read rate, throttling, and connectivity.
3. Inspect the partition for outlier timestamps or replayed events.
4. Confirm whether watermark policy waits on that partition.
5. Measure active windows/keys held back because the watermark has not crossed the cleanup horizon.
6. Inspect late panes and allowed lateness.
7. Restore source throughput or isolate the faulty partition.
8. Monitor watermark resumption, state cleanup, and memory reduction over time.

Do not immediately increase allowed lateness or worker memory. If the cause is a single stalled partition, those changes only prolong the problem and waste resources.

## 22. Runbook for Abnormal State or Watermarks

When paged, collect:
- Job ID, runner/SDK version, and deployment revision.
- When the anomaly began.
- Affected sources/partitions and stages.
- Watermark, backlog, event age, and input rate.
- Active windows/keys, state bytes, timers, and checkpoints.
- Worker CPU, heap, GC, disk, and network.
- Sink latency, retries, and output freshness.
- Recent changes to schemas, keys, windows, triggers, or allowed lateness.

Then:
1. Identify the primary symptom: watermark stall, late events, state growth, or sink lag.
2. Compare against baselines for the same time window and load.
3. Pinpoint diverging stages/partitions/key-groups.
4. Inspect configuration and input data changes.
5. Select reversible mitigation actions.
6. Never drop state or skip events without business approval.
7. Monitor recovery via watermarks, backlogs, state cleanup, and output freshness.
8. Document root cause and alert threshold refinements.

## 23. Common Mistakes

### 23.1. Equating the Watermark with Current Wall Clock

The watermark estimates event-time progress, not wall-clock time.

### 23.2. Substituting Event Age for Watermark Lag

Event age measures one event; watermark lag measures stream progress.

### 23.3. Watching Only the End-of-Pipeline Watermark

Misses which source or stage is holding progress back. Drill down per input and operator.

### 23.4. Increasing Allowed Lateness When Late Events Rise

This retains state longer and can spike memory. Find the source of delays first.

### 23.5. Treating a Cumulative Counter as Current State Size

Requires tracking inserts/deletes, snapshots, or authoritative backend metrics. A monotonically growing counter is not active state.

### 23.6. Putting Key IDs in Metric Labels

Monitoring cardinality will explode. Use sampling, logs, and top-K analysis instead.

### 23.7. Assuming Every Runner Exposes Identical Metrics

Metric names, granularity, and semantics depend on runner, connector, and version.

### 23.8. Deleting State to Relieve Memory Pressure

Can break invariants, deduplication, or join correctness. Understand ownership and lifecycle before cleaning up.

## 24. Designing Observability for Streaming State

1. **Define freshness SLOs:** how stale outputs are allowed to be.
2. **Define watermark targets:** per relevant source/stage.
3. **Instrument event age:** measure p50/p95/p99 and anomalous timestamps.
4. **Track backlogs:** counts, bytes, and oldest message age.
5. **Track windows:** active windows, pane counts, late/too-late rates.
6. **Track state:** active keys, entries, estimated bytes, and timers.
7. **Track backends:** checkpoints, state read/write latency, disk, and restores.
8. **Track skew:** top keys/partitions and load distribution.
9. **Track sinks:** latency, throughput, retries, and output age.
10. **Build dashboards:** aligned timelines with clear drill-downs.
11. **Configure alerts:** multi-signal conditions against baselines.
12. **Write runbooks:** symptoms, queries, diagnostic steps, and rollbacks.
13. **Test overload scenarios:** slow sources, late bursts, hot keys, and sink outages.
14. **Reconcile data:** completeness, duplicates, and post-recovery replays.

## 25. Hands-On Exercise: Investigating Stalled Watermark and Growing State

A pipeline aggregates store revenue over 10-minute fixed windows with 30-minute allowed lateness. After a deployment:
- Input rate stays nearly constant.
- Watermark lag jumps from 20 seconds to 8 minutes.
- One source partition shows growing backlog.
- Late event ratio triples.
- State backend bytes increase by 60%.
- Pending timers rise.
- Sink latency remains unchanged.

Answer:

1. Which signal shows the issue starts at the source?
2. Why can a single partition stall the stage's watermark?
3. How can growing state relate to the watermark and allowed lateness?
4. Which metrics distinguish state growth from active keys vs. window retention?
5. What might rising pending timers indicate?
6. Why would increasing allowed lateness make matters worse?
7. How do you distinguish hot keys from uniform cardinality growth?
8. Which metrics prove the source has recovered?
9. When should state bytes begin decreasing?
10. Which checks are required before deleting or modifying state?

<details>
<summary>Solution Hints</summary>

Growing backlog on one partition while system-wide input rate stays steady points to investigating that source partition: read rate, oldest message age, throttling, network, and timestamps. If downstream watermarks depend on the slowest input, a stalled partition holds back the stage watermark. A slow watermark keeps older windows and associated state alive longer; 30-minute allowed lateness widens that retention horizon.

Compare active keys, active windows, state bytes per key/window, timer counts, and cleanup rates. Cardinality growth raises key counts broadly; hot keys create strong skew between top keys/partitions and the median. Rising pending timers suggest many active windows/keys or cleanup timers not firing. Do not raise allowed lateness before resolving source lag. Source recovery shows when read rates catch up, backlog/oldest age drop, and the watermark advances steadily. State bytes decline once the watermark crosses the cleanup horizon and cleanup/checkpoints complete. Before deleting state, verify invariants, dedup/join requirements, replay paths, snapshots/backups, and reconciliation procedures.

</details>

### Self-Check Questions

1. **What is watermark lag?** The difference between wall clock and watermark, used to observe event-time progress.
2. **How does event age differ from watermark lag?** Event age measures a single event's age; watermark lag measures stream progress.
3. **Why can one partition hold back a watermark?** Downstream progress may be bounded by the slowest input.
4. **How does allowed lateness impact state?** It keeps window state longer to accept late events.
5. **What does approximate `ActiveStateCells` depend on?** Active keys and active windows per key.
6. **Does Beam offer a portable API to read exact state bytes across all runners?** No; use runner-native metrics alongside application-level estimates.
7. **Why avoid placing keys in metric labels?** Metric cardinality can grow unboundedly.
8. **Is increasing state bytes always a leak?** No; compare against active keys/windows, inputs, and lifecycle.
9. **When does a watermark stall require source investigation?** When source backlog, partition lag, or abnormal timestamps appear simultaneously.
10. **Why not increase allowed lateness immediately when late events spike?** Because it retains state longer without addressing why events arrive late.

## 26. Key Terms

| Term | Meaning |
| --- | --- |
| **Watermark** | Estimated event-time progress |
| **Watermark lag** | Difference between wall clock and watermark |
| **Event age** | Age of an event at processing time |
| **Backlog** | Source data not yet read or processed |
| **Window** | Scope of grouped events |
| **Pane** | A single trigger emission of a window's result |
| **Allowed lateness** | Grace period for late events after window end |
| **Active key** | Key currently holding data/state to process |
| **Cardinality** | Count of distinct key values |
| **Hot key** | Key receiving disproportionately high load |
| **State entry** | A logical element held in state |
| **State backend** | Runner's state storage engine |
| **Pending timer** | Registered timer not yet fired |
| **Checkpoint** | Saved progress and state for recovery |
| **State cleanup** | Releasing state whose lifecycle ended |
| **Freshness SLO** | Target recency for emitted outputs |
| **Event-time progress** | Rate of advancement in event-time processing |

## 27. Conclusion

Watermarks, windows, and state form an interconnected dependency chain in streaming dataflows. A slow watermark prolongs window and state lifetimes; rising cardinality or hot keys bloat state even when watermarks progress; aggressive triggers or slow sinks build backlogs and hurt freshness. Looking at any single metric in isolation is rarely sufficient.

Track watermarks by source and stage alongside backlog and event age; monitor active windows, panes, late events, key cardinality, state bytes, timers, and cleanup; combine Beam Metrics for application logic with native runner metrics for watermarks and state backends. During investigations, locate where progress stalls, determine whether state grows due to keys, windows, or lifecycles, and apply verified changes. Well-designed dashboards and runbooks catch saturation early, prevent unsafe state deletion, and keep outputs meeting freshness and completeness SLOs.
