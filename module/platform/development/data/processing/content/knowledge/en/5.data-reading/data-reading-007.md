# Handling End-of-Source, Interruption, and No-Data Conditions

In **DATA_PROCESSING**, reading data is the starting point of a pipeline covering normalization, filtering, transformation, grouping, joining, and aggregation. However, a read operation returning **no records** can mean several distinct things: a file has ended, an API temporarily has no results, a connection dropped, a partition is idle, or a source genuinely has zero records for the reporting period.

Confusing these cases easily causes a pipeline to **stop too early**, **hang forever**, **duplicate reads during recovery**, **publish incomplete results**, or **fail an empty yet valid batch**. This lesson in the **Data Reading** chapter establishes an explicit read contract applicable to Java Collections and Stream API programs, batch jobs, streaming, and distributed systems.

## 1. Three Core Situations and Distinct States to Separate

### End of source: a valid termination signal was received

**End of source** (*end of stream*, or EOF in appropriate contexts) means that according to **the source contract**, no further data belongs to the current read scope.

Examples: finishing an **immutable** CSV file; exhausting a snapshot query result set; a paginated API returning `hasMore=false`; a bounded stream confirming all input partitions have ended.

Key caveat: **ending a connection, cursor, or current read pass does not automatically mean business data has ended forever**. `read() == -1` on a socket signals the peer closed that connection's byte stream; the service may still have data after reconnecting. Conversely, `readLine() == null` on a snapshot file is usually sufficient to conclude the file has ended.

### Interrupted source: an access problem occurred or processing was halted

An **interrupted source** can stem from network errors, timeouts, rate limiting, an unavailable broker, temporary loss of credentials, worker restarts, or operator-requested cancellation.

Distinguish:

- **Retryable transient errors**: connection timeout, HTTP 503, temporarily unavailable broker, rate-limited requests with a retry policy.
- **Errors requiring halt and intervention**: schema mismatch, invalid credentials, unparseable data, revoked permissions, expired offsets; retry only if policy and root cause allow it.
- **Intentional cancellation**: task cancellation, shutdown, expired deadline. This is a distinct control state and must never be counted as success or EOF.

Interruptions can occur **after reading part of the data** and **before checkpoint/commit**; this is the primary hazard on restart.

### No data available: a valid read with no records yet

**No data available** (*idle*) means the read operation succeeded yet **returned zero records at this moment**. Examples include polling a broker with no new messages, an API returning an empty list at check time, or an IoT source sending no samples for several minutes.

For streaming, this state is normal and **does not prove the source has ended**. For bounded batch jobs, an empty input set is sometimes a **valid completed outcome**, such as a daily report on a day with zero transactions.

Also distinguish two kinds of "empty":

- **Empty at source**: zero input records were read.
- **Empty after processing**: records were read, yet all were filtered out by conditions or routed to error branches. Never infer "source had no data" solely because output count is zero.

### Quick decision table

| Observed signal | Correct interpretation | Default action |
|---|---|---|
| One or more records received | Data available for processing | Validate → transform → write output → checkpoint |
| Successful poll, temporarily zero records | Source is empty/idle | Preserve state, wait per policy, continue polling |
| Bounded source sends clear terminal signal | Committed data scope exhausted | Flush pending data, commit, mark complete |
| Timeout / HTTP 503 / transient network drop | Read path disrupted | Classify, bounded retry with backoff, resume from checkpoint |
| Unrecoverable error per policy | Cannot continue safely | Log error, alert, fail or quarantine data |
| Cancel / shutdown requested | Pipeline ordered to stop | Stop ingestion, drain or roll back in-flight work per contract |

**Principle:** The read API must let callers distinguish **data present**, **no data yet**, **finished**, and **interrupted**. Never return the exact same `null` or empty list for all cases.

## 2. Reading Termination Signals Correctly per Source Type

Different sources do not share one universal EOF definition:

| Source | Signal to understand | What NOT to assume |
|---|---|---|
| Snapshot file via `BufferedReader.readLine()` | Returning `null` means EOF for the opened stream | An empty line `""` is not EOF |
| `InputStream.read()` | Returning `-1` means end of bytes on that stream | `0` is not EOF; buffer reads with length 0 can return `0` |
| JDBC `ResultSet.next()` | Returning `false` means the result cursor is exhausted | The database table will never receive new rows in the future |
| Paginated API | Ends only when **the API contract** confirms completion (e.g., `nextPageToken == null` or `hasMore == false`) | A page with `items=[]` is not necessarily the last page |
| HTTP polling | `204 No Content` or `200 []` merely means no content in this call | Does not mean the service will have no future data |
| Broker/queue polling | Empty batch or poll timeout means "no messages returned yet" | Does not mean the topic/queue is permanently empty |
| Socket/TCP stream | `-1` or connection close signals the end of this connection's stream | Does not mean the business source closed or all events arrived |
| Distributed bounded stream | Completion markers **per partition** plus full-source confirmation | One empty/closed partition does not mean all partitions finished |

**Note on actively appended files:** for an immutable snapshot file, EOF is normal termination; for a continuously "tailed" file, hitting EOF at one instant only means no further bytes exist **yet**. You need file-growth waiting, rotation/truncation detection, or a proper streaming mechanism. Never use a "read until `null` and exit" loop if the requirement is tailing a live file.

**Note on pagination:** an API can return an empty page alongside a valid continuation token due to server-side filtering, concurrent mutations, or pagination layout. Stopping merely on `items.isEmpty()` drops subsequent pages.

## 3. Defining a Stateful Read Contract

Before writing processing logic, specify the source **mode**:

- **Bounded**: a finite dataset fixed at a point in time or snapshot. Can receive a completion signal and transition to `COMPLETED`.
- **Unbounded**: a continuous source, such as order events on a broker. There is no "permanently finished" on an empty poll.
- **Hybrid / micro-batch**: each run has a finite scope while the overall pipeline runs continuously. An empty run can complete; the pipeline moves to the next run.

An illustrative state model:

```mermaid
flowchart TD
    A[Initialize source and checkpoint] --> B[Read or poll]
    B --> C{Read outcome}
    C -->|DATA| D[Validate, filter, transform, join, aggregate]
    D --> E[Write and commit output]
    E --> F[Checkpoint input]
    F --> B
    C -->|NO_DATA| G[Track idle state and backoff]
    G --> B
    C -->|INTERRUPTED| H{Recoverable?}
    H -->|Yes| I[Bounded retry with backoff]
    I --> B
    H -->|No| J[FAIL and alert]
    C -->|Contract END| K[Flush and confirm pending data]
    K --> L[Final commit and complete]
    C -->|CANCEL| M[Close resources, record cancelled state]
```

In practice, a read may return **data + progress token**; output writes and checkpoints are not always atomic. With multi-partition sources, track progress per partition. In stateful/windowed systems, a terminal signal may also trigger final window flushing without skipping uncommitted data.

### Minimum contract

| Property | Design questions |
|---|---|
| Read scope | Which snapshot, topic/partition, starting offset, or timestamp? |
| Bounded/unbounded | Can it ever terminate, and who confirms termination? |
| Result protocol | How does the API distinguish `DATA`, `NO_DATA`, `END`, and `ERROR`? |
| Checkpoint/cursor | Where is position stored, and when may processing be acknowledged? |
| No-data behavior | How soon to poll again; are heartbeats/health checks needed? |
| Error policy | Which error codes are transient vs. permanent; retry limits and durations? |
| Deadline | By when must a batch finish; what latency must a stream maintain? |
| Output/consistency | What output is emitted on empty data; how does replay deduplicate? |
| Resource budget | Limits on connections, RAM, queues, concurrency, and state storage? |

## 4. Batch: Valid EOF Does Not Mean a Failed Batch

For a job reading a file or finite query result, the typical sequence is:

1. **Open snapshot/source**; record run ID, cutoff, and data version if needed.
2. **Read until terminal signal**; validate, normalize, filter, and transform. Distinguish malformed records from blank lines.
3. **Reconcile counts**: count lines/records read, valid records, filtered records, rejected records, and written records.
4. **Write and commit outputs**; confirm joins/aggregations completed.
5. **Mark the job succeeded** once input truly terminates and output satisfies the contract, even if total records equal 0.

Batch termination condition table:

| Situation | Recommended status | Action |
|---|---|---|
| Empty file, valid file, report accepts "no activity" | `COMPLETED_EMPTY` or `COMPLETED` with count 0 | Write manifest/`count=0`, do not fabricate synthetic data |
| 500-line file where all rows are validly filtered out | `COMPLETED`, input=500/output=0 | Record filtered count and reasons explicitly |
| Source disconnects at 70% | `FAILED/RETRYING` | Resume from checkpoint or re-read per policy |
| Read finished yet sink uncommitted | Not yet `COMPLETED` | Retry/roll back sink writes or recover idempotently |
| Expected scheduled file missing | Per contract: wait, alert, or fail | Never treat "file missing" as "valid empty file" |

### Java 17 example: reading a finite file and distinguishing blank lines from EOF

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Consumer;

public final class FiniteFileReader {
    record Counts(long linesRead, long skipped, long accepted) {}

    static Counts readSnapshot(Path path, Consumer<String> accept)
            throws IOException {
        long linesRead = 0;
        long skipped = 0;
        long accepted = 0;

        try (BufferedReader reader = Files.newBufferedReader(
                path, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                linesRead++;
                if (line.isBlank() || line.startsWith("#")) {
                    skipped++;
                    continue;
                }
                // Demo: record is a non-blank line; real code parses/validates.
                accept.accept(line);
                accepted++;
            }
        }  // Closes file even on error.
        return new Counts(linesRead, skipped, accepted);
    }

    public static void main(String[] args) throws IOException {
        Counts counts = readSnapshot(
                Path.of("orders.txt"),
                line -> System.out.println("accepted: " + line));

        System.out.printf(
                "linesRead=%d skipped=%d accepted=%d%n",
                counts.linesRead(), counts.skipped(), counts.accepted());
    }
}
```

Interpreting results:

- **0-byte file** → `linesRead=0`, `accepted=0`, valid completion.
- File with three blank lines → `linesRead=3`, `skipped=3`, `accepted=0`, valid completion.
- File with records → `accepted > 0` after processing.
- I/O error mid-read → throws `IOException`; never returns `Counts` pretending completion.

`BufferedReader.readLine()` returns `null` at EOF; a blank line returns `""`. The example uses simple line text, **not a standard CSV parser** (CSV allows commas/line breaks inside quoted fields). For real CSVs, use a compliant parser library. If the consumer writes externally and fails, job-level commit/idempotency policies are required; this snippet does not handle output transactions.

### Using the Java Stream API to read files

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class ReadLinesWithStream {
    static List<String> readNonBlankLines(Path path) throws IOException {
        try (Stream<String> lines =
                     Files.lines(path, StandardCharsets.UTF_8)) {
            return lines
                    .filter(line -> !line.isBlank())
                    .map(String::trim)
                    .toList();
        }
    }
}
```

`Files.lines` returns a lazy stream that must be closed with `try-with-resources`. `toList()` **materializes all results in RAM**; for large files, write in chunks or use a bounded consumer/collector. An empty `List.of().stream().findAny()` or `count() == 0` reflects only **the post-filter pipeline result**, not distinguishing "empty file" from "all lines filtered out."

## 5. Streaming: An Empty Poll Is Not EOF

In streaming systems, a source may emit zero events for many minutes while remaining healthy. If a pipeline exits upon seeing an empty `poll()`, it misses subsequent events. If it loops immediately with zero delay, it causes a **busy loop**, burning CPU and request quotas.

For continuous sources:

- Maintain a valid connection/consumer, polling per source contract.
- Use **backoff or long polling** to avoid tight spinning when idle.
- Maintain separate **heartbeat / liveness** checks, because "no records" alone neither proves health nor failure.
- Preserve **offsets, cursors, and sequence numbers** during idle periods; never advance checkpoints past processed records.
- Support controlled shutdown when requested.
- Emit metrics distinguishing **genuinely idle source** from **stalled consumer**.

An API returning `200 OK` with `items=[]` may simply wait a few seconds before polling again; `503` requires error-policy retries, respecting `Retry-After` if present; only an explicit `finished=true` signal transitions to completion if defined by contract.

### Explicit outcome-typed read API in Java 17

The example below models explicit outcomes. Real source adapters (queues, APIs, brokers) map their native responses onto these outcomes. This is an **integration skeleton**, not a specific broker client library.

```java
import java.io.IOException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.function.BooleanSupplier;

public final class SourceReadLoop {
    record Event(String id, Instant occurredAt, long value) {}

    sealed interface ReadOutcome
            permits Records, NoData, TemporaryFailure, SourceFinished {}

    record Records(List<Event> items, String checkpoint)
            implements ReadOutcome {
        Records {
            items = List.copyOf(items);
            Objects.requireNonNull(checkpoint);
        }
    }

    record NoData(Duration retryAfter) implements ReadOutcome {
        NoData {
            Objects.requireNonNull(retryAfter);
        }
    }

    record TemporaryFailure(String reason) implements ReadOutcome {}

    record SourceFinished() implements ReadOutcome {}

    interface Reader extends AutoCloseable {
        ReadOutcome poll() throws IOException;

        // Token here confirms input progress has been processed.
        void commit(String checkpoint) throws IOException;

        @Override
        void close() throws IOException;
    }

    interface Sink {
        // Must be safe when the same batch replays after a crash.
        void writeIdempotently(List<Event> items) throws IOException;
    }

    static void run(Reader reader, Sink sink, BooleanSupplier running)
            throws IOException, InterruptedException {

        int consecutiveFailures = 0;
        try (reader) {
            while (running.getAsBoolean()) {
                ReadOutcome outcome = reader.poll();

                if (outcome instanceof Records data) {
                    sink.writeIdempotently(data.items());
                    // Checkpoint only after output write succeeds.
                    reader.commit(data.checkpoint());
                    consecutiveFailures = 0;

                } else if (outcome instanceof NoData idle) {
                    long millis = Math.max(1,
                            Math.min(10_000, idle.retryAfter().toMillis()));
                    Thread.sleep(millis);

                } else if (outcome instanceof TemporaryFailure failure) {
                    consecutiveFailures++;
                    if (consecutiveFailures > 5) {
                        throw new IOException(
                                "Source unavailable: " + failure.reason());
                    }
                    long backoffMillis = Math.min(
                            5_000, 200L << (consecutiveFailures - 1));
                    Thread.sleep(backoffMillis);

                } else if (outcome instanceof SourceFinished) {
                    // Adapter emits this only when a bounded source
                    // confirms all data in scope has ended.
                    return;
                } else {
                    throw new IOException("Unknown read outcome");
                }
            }
        }
    }
}
```

Key points when moving this pattern to production:

1. `Records` may carry an empty list while **the checkpoint still advances** (e.g., the adapter skipped a page containing zero valid records). `NoData` means "no progress to commit," so not all empty lists carry the same meaning.
2. `SourceFinished` must originate from a **trustworthy terminal signal** from the adapter—never synthesize it after an arbitrary count of `NoData` polls.
3. The example retries only when the adapter **classified the failure as transient**. Unclassified `IOException`s propagate out to avoid infinite retries on misconfiguration or bad data.
4. `Thread.sleep` throws `InterruptedException`; coordinators must handle cancellation and restore the interrupt flag if caught. Real services typically use schedulers and jittered retries to prevent thundering herds across instances.
5. `reader.commit` is separate from `sink.writeIdempotently`. If the sink write succeeds and offset commit fails, the next run may re-read the batch; hence **idempotency, transactions, or framework-level exactly-once mechanisms** must be explicitly designed. This example does not guarantee exactly-once by itself.
6. Cap retries by **attempt count and deadline**, adding observability/alerting; beyond thresholds, transition to an intervention-needed state rather than silently dropping data.
7. Here a single `Reader` represents one linear stream of progress. For multiple partitions, checkpoints must carry per-partition offsets/cursors.

## 6. Safe Recovery When a Source Is Interrupted

Order of operations is critical. Consider page `P42` with checkpoint `offset=1000`.

**Scenario A — sink write succeeds, connection drops before checkpoint:**

```text
read P42 -> transform -> write sink OK -> (disconnect) -> offset uncommitted
restart -> re-read P42 -> write sink again
```

If the sink uses raw additive updates without deduplication keys, revenue gets doubled. If the sink upserts by output key + version or deduplicates by event ID, replay is safe.

**Scenario B — checkpoint first, sink write fails:**

```text
read P42 -> commit offset=1000 -> write sink FAILED
restart -> read after offset=1000 -> P42 skipped
```

This is why you **never commit input progress before output is durably persisted**, unless the pipeline shares an atomic transactional rollback guarantee.

### Retry and resume checklist

| Question | Decision to document |
|---|---|
| Where to resume from? | Committed offset, durable cursor, or snapshot ID |
| Can the source still be re-read? | Retention window, message age limits, cursor expiration |
| Can data duplicate? | Dedup by event ID or idempotent writes |
| Can data mutate between reads? | Snapshot isolation, versions, ETags, or watermarks |
| How should backoff work? | Capped exponential backoff, jitter, and retry budget |
| When must it stop? | Batch deadline, max attempts, permanent errors |
| What if failure hits mid-batch? | Record `incomplete` status, avoid publishing partial results as final |

**An interruption does not automatically invalidate previously read records**, nor can you assume all of them were safely persisted. Separate **received**, **processed**, **output committed**, and **source checkpointed**.

With input files that can be replaced or rotated, storing byte offsets alone can be unsafe: offset 500 in a new file is not offset 500 of the old file. Also track file version/inode/ETag or snapshot ID; for compressed files, byte offsets are not always directly resumable.

## 7. When There Is No Data: What Should the Business Output Be?

"No data" is a technical signal; the right business output depends on **the business contract**.

Example daily revenue reporting pipeline:

| Situation | Correct output per illustrative contract |
|---|---|
| Batch completes and proves zero valid orders | May emit `total=0` with date and status `FINAL` if business agrees "no orders" equals zero revenue |
| Source unreachable due to timeout | Never emit `total=0` as fact; report `INCOMPLETE` or `UNKNOWN` |
| 100 orders read, all filtered out as cancelled | `accepted=100`, `selected=0`; sum over "valid orders" may be 0 if rules allow |
| Streaming temporarily sees no new events | Retain committed results and freshness state; do not fabricate 0s for every window |
| One join side lacks reference data yet | Apply join policy (wait, left join, side output, or fail) rather than filling arbitrary 0/nulls |
| One partition silent while others remain active | Do not conclude the whole source ended; inspect watermarks and partition status |

In Java, `Optional.empty()`, `Collections.emptyList()`, `Stream.empty()`, and `null` carry different semantics. None can simultaneously represent "not found," "not yet available," "finished," and "failed." Operational readers should use **explicitly tagged outcome types** or typed exceptions.

When aggregating, note empty-set behavior: `Stream.mapToLong(...).sum()` returns `0`; `average()` returns `OptionalDouble.empty()`. Mathematically those mean different things. "Average order value when there are zero orders" is usually **undefined**, not automatically 0.

## 8. Empty Sources and Watermarks in Streaming

**Event-time** streaming maintains windowed state, such as per-minute order counts. A silent source can affect how windows close.

Suppose there are two partitions:

```text
Partition A: events 10:01, 10:02, 10:03 -> watermark keeps advancing
Partition B: event 10:01, then silent    -> B's watermark stalls
                              |
                   combined watermark may stall
                              |
                     window results emit late
```

In some engines, the downstream watermark tracks the **minimum** across active inputs. A long-idle partition stalls window completion even while other partitions advance. Configure **idle-partition detection** if supported by the framework, using sensible thresholds and safeguards so disconnects are not mistaken for healthy idleness.

Key distinction:

- **Idle source:** no recent records, yet the source is confirmed healthy; idle watermark policy may apply.
- **Interrupted source:** health unknown or unreachable; prematurely marking it idle to advance watermarks can close windows before delayed data recovers.
- **Finished source:** for bounded sources with terminal markers, the engine drains and closes remaining windows per framework semantics.

When a silent partition wakes up, events carrying older event times may be treated as **late**, causing drops, side outputs, or aggregate updates. Align idle policies, watermarks, allowed lateness, TTLs, state recovery, and sink update capabilities.

A single empty poll **is never enough** to push an event-time watermark forward to wall-clock time. Event-time watermarks must obey source/engine contracts and preserve bounds for delayed data.

## 9. Distributed: Per-Partition Completion Differs from Full-Source Completion

In distributed pipelines, each worker manages multiple partitions, each with independent status:

| Partition | Status | Can we conclude the whole source is done? |
|---|---|---|
| P0 | `COMPLETED` | Not yet |
| P1 | `NO_DATA`, waiting | Not yet |
| P2 | `RETRYING` after transient error | Not yet |
| P3 | `COMPLETED` | Not yet |

For bounded sources, declaring **whole-source completion** requires verifying the full assigned partition/work-unit set, trustworthy terminal signals from **all required units**, in-flight drain, and committed outputs. Never infer global completion from the fastest worker or a single partition.

With dynamic partition assignment, also define when the snapshot's partition list is closed; if partitions can still appear, "finished currently visible partitions" may not cover the full scope.

Distributed execution also introduces:

- Disconnected workers undergo **partition reassignment**: checkpoints must persist cleanly so the new worker resumes accurately.
- **In-flight** records must be controlled across ownership handoffs; overlapping processing causes duplicates.
- One silent partition does not mean the whole system is idle.
- Systems may **scale in** or **drain** even with no new business events; support graceful cancellation and shutdown.
- Multi-source joins are not complete merely because one source or partition hit EOF; use watermarks/cutoffs and join rules.

## 10. Throttling and Resource Management When Sources Stall or Drop

A reading pipeline can fail from **how it waits**, not just bad data. Calling an API 1,000 times/second when empty wastes CPU, sockets, quotas, and floods logs. Conversely, hammering a degraded broker every 100 ms across instances hinders recovery.

Mitigations:

| Issue | Solution |
|---|---|
| Too-frequent empty polls | Long polling or API-guided backoff |
| Synchronized retry storms across instances | Jitter and capped exponential backoff |
| Slow broker/API filling buffers | Bounded queues and backpressure |
| Large file reads | Buffered/chunked streaming; avoid unbounded `toList()` |
| Unclosed connections on error | `try-with-resources` and clean shutdown |
| Retries exceeding batch deadline | Time-remaining retry budgets; fail/alert on expiry |
| Consumers gone while source still emits | Monitor lag/backlog; scale within resource bounds |
| Unpersisted state/offsets | Durable checkpoints and safe replay |

### Example retry budget

A batch job must finish by 02:10; at 02:09:55 it is waiting for source recovery. If one retry takes 30 seconds, it cannot keep retrying forever and still finish on time. Compute **remaining time until deadline**, budget for processing/commit overhead, and fail early with an explicit error status.

Continuous streaming lacks a single job deadline, yet needs SLOs for **ingest-to-commit latency**, recovery time, max backlog, and anomaly alerts when data stops arriving unexpectedly.

## 11. Monitoring to Distinguish "Normal Silence" from "Stuck"

Looking solely at "new events = 0" is insufficient. Minimum metrics:

| Metric | Purpose |
|---|---|
| `read_attempt_total{result="data/no_data/end/error"}` | Counts each read outcome by state |
| `records_read_total` | Total records received from source |
| `records_valid_total`, `records_filtered_total`, `records_rejected_total` | Separates source-empty from post-filter-empty |
| `last_successful_poll_timestamp_seconds` | Last successful source contact, even if `NoData` |
| `last_record_received_timestamp_seconds` | Last time a new record arrived |
| `source_unavailable_seconds` | Duration of disconnects or access errors |
| `read_retry_total`, `read_failure_total` | Tracks error and retry rates |
| `consumer_lag`, `queue_depth`, `oldest_unprocessed_age_seconds` | Observes congestion and backlogs |
| `checkpoint_age_seconds`, `last_committed_offset` | Verifies durable progress |
| `source_partition_state`, `watermark_lag_seconds` | Monitors idle/finished partitions and event-time progress |
| `batch_completion_status`, `batch_input_count`, `batch_output_count` | Evaluates valid completion, empty runs, or failures |

Design alerts around **source expectations**:

- A high-traffic 24/7 event source silent for 10 minutes likely warrants an alert.
- A monthly report source having zero data for days may be completely normal.
- Fresh `last_successful_poll` with stale `last_record_received`: source is likely healthy and idle.
- Stale `last_successful_poll`, rising retries, connection errors: source is likely disrupted.
- Rising `records_read` with flat `records_valid`: check schemas, filters, and data quality rather than calling the source empty.

Tag metrics by `source` and `partition` within bounded cardinality; never use `eventId` as a metric label. Use correlation IDs in logs/traces to investigate individual records.

## 12. Acceptance Test Scenarios

| Scenario | How to simulate | Expected outcome |
|---|---|---|
| Valid empty file | 0-byte file at valid snapshot | Batch completes cleanly with `input=0`, output per contract |
| File with only blank lines | Multiple `""` or whitespace lines | Blank lines not mistaken for EOF; `linesRead > 0` |
| File ends after N records | 100-line file | All 100 lines read before terminal, output committed cleanly |
| File disappears mid-read | I/O exception midway | Not marked completed; fails or resumes per policy |
| Repeated empty streaming polls | Healthy source with no messages | Does not exit, backs off, resumes when new events arrive |
| Empty API page with token | `items=[]` alongside valid `nextPageToken` | Continues paginating without dropping later pages |
| Source 503 then recovers | Transient errors across a few polls | Bounded retries, resumes from checkpoint |
| Permanent schema error | Unparseable record received | Quarantined/failed per policy, no infinite retries |
| Sink write OK, offset commit fails | Inject failure right after write | Replay creates no out-of-contract duplicates |
| Offset commit before write | Inject write failure | Test exposes data loss risk; fix ordering or transaction |
| Mid-run cancellation | Send shutdown/interrupt while waiting | Releases resources, preserves valid checkpoint |
| One partition idle | P0 active, P1 silent | Watermark and source progress follow policy |
| Input exists, filters yield 0 output | Feed 20 validly filtered records | Reports `input=20, filtered=20, output=0` |
| All bounded partitions finish | Send trusted terminal markers to all partitions | Flushes state/sink before marking completed |

Verification should record **input count, output count, checkpoint, final status, and actual sink data**. For retries/restarts, counting method invocations is insufficient; compare final stored data to catch losses or duplicates.

## 13. Common Implementation Mistakes

1. **`if (batch.isEmpty()) break;` in streaming.** One empty poll does not mean the source ended.
2. **`while(true) poll()` without backoff.** Causes busy loops and wasted load.
3. **Treating every `IOException` as EOF.** Network and disk errors must be classified; swallowing errors loses data.
4. **Treating HTTP 204 / `200 []` as pagination end.** Follow the pagination contract's explicit termination signal.
5. **Marking a batch successful at reader EOF.** Must still flush, write/commit sink, and confirm all stages finished.
6. **Checkpointing before writing output.** Mid-crash loses records; checkpoints and commits must stay consistent.
7. **Retrying without idempotency.** Doubles writes on redelivery.
8. **Treating both "no transactions" and "source unreachable" as revenue 0.** Distinguish `EMPTY_VALID` from `UNKNOWN/FAILED`.
9. **Advancing watermarks artificially on silence.** Risks closing windows early and misclassifying recovered data as late.
10. **Forgetting per-partition status.** One finished partition does not mean the entire distributed job finished.

## 14. Implementation Checklist for Read Contracts

- [ ] Defined whether source is bounded, unbounded, or micro-batch; snapshot/offset/partition scope explicit.
- [ ] Adapter layer distinguishes `DATA`, `NO_DATA`, `END`, `ERROR`, and `CANCELLED`.
- [ ] EOF condition matches each source API rather than using "empty list" universally.
- [ ] Backoff/long polling, heartbeats, retry budgets, timeouts, resource bounds, and shutdown implemented.
- [ ] Checkpoints occur after output writes/commits; replays cause no out-of-contract loss or duplication.
- [ ] Explicit statuses exist for valid empty completion, non-empty completion, failure, and incomplete runs.
- [ ] Streaming defines window, watermark, idle-partition, and late-event policies.
- [ ] Metrics, logs, and tests distinguish idle sources, interrupted sources, and stalled pipelines.
- [ ] Input/output counts reconciled across filters, joins, aggregations, and worker restarts.

**Key Takeaway:** **EOF** is recognized only when the source emits a trusted completion signal for the read scope; **interruption** triggers controlled recovery or failure; **no data** is often a normal state requiring continued monitoring. Separating these three at the read layer enables DATA_PROCESSING pipelines to preserve accuracy across batch and streaming, stay consistent when distributed, and avoid wasting resources.
