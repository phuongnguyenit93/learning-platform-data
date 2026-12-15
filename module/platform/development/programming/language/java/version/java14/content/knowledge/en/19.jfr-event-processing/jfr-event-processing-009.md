# Aggregating Metrics by Time Window and Event Type in JFR

> **Context:** **Java 14 → JFR Event Processing**. This lesson focuses on transforming `jdk.jfr.consumer.RecordedEvent` instances into summary tables **by time window** and **event type name**. The JFR APIs used here remain current in Java; examples run on **Java 17+**, without preview features or legacy workflows. You must distinguish **when an event occurred**, **when an event was received**, and **when a statistics window is finalized**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read `RecordedEvent.getEventType().getName()`, `getStartTime()`, `getEndTime()`, and `getDuration()`, and choose the appropriate field for grouping.
2. Build a composite key **(windowStart, eventType)** to count occurrences, compute sums, averages, maximums, or additional measurements per event type.
3. Explain fixed **tumbling windows** using half-open intervals `[start, end)` and distinguish them from **sliding windows**.
4. Choose **event time** instead of confusing it with **processing time** in historical aggregations.
5. Compute UTC buckets using `Instant.truncatedTo(ChronoUnit.MINUTES)` for 1-minute windows and `Math.floorDiv` for arbitrary window widths.
6. Handle late or **out-of-order** events across JFR batches; understand why `onFlush` **does not automatically close** a wall-clock window.
7. Use `RecordingFile` for offline aggregation from `.jfr` files, or `EventStream` / `RecordingStream` for live metric updates while the JVM runs.
8. Avoid common pitfalls around `threshold`, retention, event duration, p95/p99 metrics, missing events, concurrency, and duplicate result publishing.
9. Run Java 17+ programs and distinguish deterministic-stdout examples from environment-dependent timestamp examples.

**Main idea:** Each event is turned into **a contribution with a timestamp + event type + metric**. The aggregator maps that contribution to a **time window** and an **event type group**, then updates the statistics. JFR delivers data to consumers in batches, yet **a JFR batch is not your one-minute window**.

## 2. Data Source: From `Event` to `RecordedEvent`

When an event is emitted in the JVM, if enabled and meeting recording conditions, JFR records it. Application code can declare:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;

@Name("demo.RequestFinished")
class RequestFinished extends Event {
    public int statusCode;
}
```

The producer can instantiate, time, and commit:

```java
RequestFinished e = new RequestFinished();
e.statusCode = 200;
e.begin();

// Actual application work happens here.

e.end();
e.commit();
```

Both blocks above are **illustrative snippets**, not a file with `main`. On the consumer side, code receives **`RecordedEvent`**, not the original `RequestFinished` instance:

```java
// Inside an onEvent callback or a RecordingFile read loop:
String type = recorded.getEventType().getName();
java.time.Instant end = recorded.getEndTime();
java.time.Duration duration = recorded.getDuration();
```

Values on `RecordedEvent`:

| API | Returns | Use when |
| --- | --- | --- |
| `getEventType().getName()` | JFR event type name, e.g., `jdk.GarbageCollection` or `demo.RequestFinished` | Grouping by **event type**. |
| `getStartTime()` | `Instant` | Needing to know when the event started. |
| `getEndTime()` | `Instant` | Assigning the event to a window by **end time**. |
| `getDuration()` | `Duration` | Measuring event duration, average duration, max duration. |
| `getInt("statusCode")` or matching getter | Specific field of the event type | Sub-grouping by status, byte count, technical identifier, etc., if present in schema. |
| `getEventType().getName()` vs. prefix | String | Filtering the right event namespace, avoiding mixing in unrelated system events. |

**Note:** Not every event measures a meaningful time span. For **instant events**, `getStartTime()` equals `getEndTime()`, and duration is zero under `RecordedEvent`'s contract. Consequently, averaging `getDuration()` is useful only for event types that genuinely represent durations. Do not lump `jdk.CPULoad` and `jdk.FileRead` into the same "average duration" calculation without understanding their schemas.

### 2.1. Choosing the time field and filter criteria

For "number of requests completed per minute," choosing **`getEndTime()`** is appropriate. For "number of requests started per minute," choose **`getStartTime()`**. For "GC pause time overlapping each minute," process the **interval `[start, end)`** and apportion its overlap across each window rather than counting it once by `endTime`.

If an event spans from 10:00:58 to 10:01:03, grouping by **end time** places the entire event into the 10:01 window. That is valid for **counting completed events**, yet insufficient to claim all 5 seconds of execution occurred during minute 10:01.

## 3. Defining "Time Window" Precisely

### 3.1. Tumbling windows: fixed non-overlapping intervals

Example dividing each minute in UTC:

```text
[10:00:00, 10:01:00)
[10:01:00, 10:02:00)
[10:02:00, 10:03:00)
```

The notation `[start, end)` means **inclusive of start, exclusive of end**. Therefore:

| Event timestamp | Belongs to 1-minute window |
| --- | --- |
| `10:00:00.000Z` | 10:00 |
| `10:00:59.999Z` | 10:00 |
| `10:01:00.000Z` | **10:01** |
| `10:01:59.999Z` | 10:01 |

A timestamp belongs to **exactly one** tumbling window for a given time zone, origin, and width.

Using `Instant` in Java:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant eventEnd = Instant.parse("2026-11-07T10:00:59.999Z");
Instant start = eventEnd.truncatedTo(ChronoUnit.MINUTES);
// start = 2026-11-07T10:00:00Z
```

This is an illustrative snippet inside a method, not a standalone program.

**Why use UTC?** `Instant` is an absolute point on the timeline. One-minute buckets computed from `Instant` are unaffected by machine timezone, viewer timezone, or daylight saving time transitions. When displaying reports in local time, convert the **window label** after grouping rules are settled; if business logic requires calendar boundaries in local time, define them explicitly with `ZoneId` rather than assuming UTC buckets always fit.

### 3.2. Grouping key is the pair `(windowStart, eventType)`

Suppose the events are:

```text
10:00:02Z  demo.DB        12 ms
10:00:20Z  demo.HTTP      40 ms
10:00:59Z  demo.HTTP      20 ms
10:01:00Z  demo.HTTP      60 ms
10:01:15Z  demo.DB         8 ms
10:01:40Z  demo.HTTP      80 ms
```

We need **four groups**:

| Window (UTC) | Event type | Count | Total duration | Average | Max |
| --- | --- | ---: | ---: | ---: | ---: |
| 10:00 | `demo.DB` | 1 | 12 ms | 12 ms | 12 ms |
| 10:00 | `demo.HTTP` | 2 | 60 ms | 30 ms | 40 ms |
| 10:01 | `demo.DB` | 1 | 8 ms | 8 ms | 8 ms |
| 10:01 | `demo.HTTP` | 2 | 140 ms | 70 ms | 80 ms |

Do not merge `demo.DB` with `demo.HTTP` merely because they fall in the same minute; each type carries distinct semantics. Likewise, do not collapse all `demo.HTTP` events into a single global total when you need trends over time.

For a window of width `W` seconds, **rate** can be computed as `count / W`, e.g., 120 events in 60 seconds → 2 events/s window average. This is an **average rate**, not proof that events occurred uniformly in every second of that minute.

### 3.3. Sliding windows: overlapping intervals

A **sliding window** with length 60 seconds and slide step 10 seconds:

```text
[10:00:00, 10:01:00)
[10:00:10, 10:01:10)
[10:00:20, 10:01:20)
...
```

A single event can contribute to **multiple** sliding windows. This is a good choice when dashboards need smooth trend lines or "last 60 seconds" alerts, yet **do not** run a single-bucket tumbling algorithm and call it a sliding window.

**Choose tumbling windows** when you need non-overlapping report rows that sum cleanly over a day. **Choose sliding windows** when you need rolling window evaluation with finer update steps. If adding sliding windows, state window width, slide step, and late-event handling explicitly.

## 4. Fundamental Aggregation Algorithm

For each valid `RecordedEvent`, the conceptual steps are:

```text
1. type      = event.getEventType().getName()
2. end       = event.getEndTime()
3. start     = floorToWindow(end, width)
4. key       = (start, type)
5. stats     = map.computeIfAbsent(key, new Stats())
6. stats.n++
7. stats.totalDuration += event.getDuration()
8. stats.maxDuration = max(stats.maxDuration, event.getDuration())
```

**Memory scales with the number of active groups**, not necessarily the number of events: `O(number_of_active_windows × number_of_types)`. Still, if finalized windows are never removed, the map grows unboundedly over time. Streaming requires an **eviction/retention** policy for old groups.

### 4.1. What should be stored in `Stats`?

A minimal `Stats`:

- `count`: number of events received and counted into the group by the consumer.
- `totalDuration`: sum of durations (when the metric is meaningful).
- `maxDuration`: largest duration.
- `minDuration` or sums of numeric fields if needed.
- Error/success counters for an event type with a clear status field.
- A histogram or quantile estimator if p95/p99 is needed; **p95 cannot be derived from count + sum + max alone**.

**Watch out when computing averages:** `avg = sum / count`. Do not divide when `count == 0`; when summing durations, choose explicit units and precision. `Duration.toMillis()` **truncates down to milliseconds** (for non-negative durations), which can lose microsecond-level data. For very short measurements, sum in `toNanos()` or an appropriate smaller unit, while guarding against overflow for very large sums.

### 4.2. Which additional dimensions are safe to group by?

Beyond event type, you can group by:

- `statusCode` on a custom request event;
- **Normalized** operation names, such as `"GET /orders/:id"` instead of URLs containing actual IDs;
- Stage names such as `"deserialize"`/`"db-query"`;
- Thread information if controlled analysis is needed.

**Do not put unique per-request IDs into the key** when the goal is aggregation: cardinality explodes, leaving almost every group with a single event. Also never leak tokens, emails, or user content into metric labels. Pick bounded dimensions free of sensitive data.

## 5. Java 17+ Example with Deterministic Output: Aggregating Sample Data

The first program uses sample data with **fixed timestamps**, allowing us to verify the algorithm and stdout **without depending on actual JVM clock times**. Although it does not read a `.jfr` file yet, the same `Sample` model below applies when mapping `RecordedEvent` to aggregated records.

Save file **`WindowAggregationDemo.java`**:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class WindowAggregationDemo {
    record Sample(Instant endTime, String type, Duration duration) {}
    record Key(Instant windowStart, String eventType) {}

    static final class Stats {
        long count;
        long totalMillis;
        long maxMillis;

        void add(Duration duration) {
            long millis = duration.toMillis();
            count++;
            totalMillis += millis;
            maxMillis = Math.max(maxMillis, millis);
        }
    }

    static void aggregate(Map<Key, Stats> groups, Sample sample) {
        Instant start = sample.endTime()
                .truncatedTo(ChronoUnit.MINUTES);
        Key key = new Key(start, sample.type());
        groups.computeIfAbsent(key, k -> new Stats())
                .add(sample.duration());
    }

    public static void main(String[] args) {
        List<Sample> samples = List.of(
            new Sample(Instant.parse("2026-11-07T10:00:02Z"),
                    "demo.DB", Duration.ofMillis(12)),
            new Sample(Instant.parse("2026-11-07T10:00:20Z"),
                    "demo.HTTP", Duration.ofMillis(40)),
            new Sample(Instant.parse("2026-11-07T10:00:59.999Z"),
                    "demo.HTTP", Duration.ofMillis(20)),
            new Sample(Instant.parse("2026-11-07T10:01:00Z"),
                    "demo.HTTP", Duration.ofMillis(60)),
            new Sample(Instant.parse("2026-11-07T10:01:15Z"),
                    "demo.DB", Duration.ofMillis(8)),
            new Sample(Instant.parse("2026-11-07T10:01:40Z"),
                    "demo.HTTP", Duration.ofMillis(80))
        );

        Map<Key, Stats> groups = new HashMap<>();
        for (Sample sample : samples) {
            aggregate(groups, sample);
        }

        List<Map.Entry<Key, Stats>> rows =
                new ArrayList<>(groups.entrySet());
        rows.sort((a, b) -> {
            int time = a.getKey().windowStart()
                    .compareTo(b.getKey().windowStart());
            return time != 0 ? time
                    : a.getKey().eventType()
                            .compareTo(b.getKey().eventType());
        });

        for (Map.Entry<Key, Stats> row : rows) {
            Key key = row.getKey();
            Stats stats = row.getValue();

            System.out.println(key.windowStart()
                    + " " + key.eventType()
                    + " count=" + stats.count
                    + " totalMs=" + stats.totalMillis
                    + " maxMs=" + stats.maxMillis);
        }
        System.out.println("groups=" + groups.size());
        System.out.println("events=" + samples.size());
    }
}
```

Compile and run:

```bash
javac --release 17 WindowAggregationDemo.java
java WindowAggregationDemo
```

**Exact stdout:**

```text
2026-11-07T10:00:00Z demo.DB count=1 totalMs=12 maxMs=12
2026-11-07T10:00:00Z demo.HTTP count=2 totalMs=60 maxMs=40
2026-11-07T10:01:00Z demo.DB count=1 totalMs=8 maxMs=8
2026-11-07T10:01:00Z demo.HTTP count=2 totalMs=140 maxMs=80
groups=4
events=6
```

**Code explanation:**

1. `Sample` represents the three fields to summarize: end time, event type, and duration.
2. `Key` is a Java record, so `equals/hashCode` are compiler-generated from its components, making it suitable as a `HashMap` key since `Instant` and `String` are immutable.
3. `truncatedTo(ChronoUnit.MINUTES)` places the event into its UTC minute. `10:00:59.999` still belongs to 10:00; `10:01:00.000` belongs to 10:01.
4. `computeIfAbsent` creates a dedicated `Stats` per `(minute, type)` pair, then updates summary fields.
5. `Map` does not guarantee iteration order, so `rows` is sorted by `windowStart` and `eventType` before printing.
6. The code uses `Duration.toMillis()` because demo inputs are whole milliseconds; in real systems, consider preserving nanoseconds or using an appropriate histogram distribution.
7. `groups=4` differs from `events=6` because the two HTTP events in the same minute are merged into one row.

**Important QA note:** This example **does not read the current clock**, uses no randomness, and makes no asynchronous JFR streaming calls, so the stdout above is deterministic when compiled properly and run on Java 17+.

## 6. Reading Real JFR and Aggregating by Window

Now apply the idea to `RecordedEvent` instances read from a `.jfr` file. Required APIs:

```java
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

// Illustrative snippet inside a method that throws Exception:
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        String type = event.getEventType().getName();
        java.time.Instant time = event.getEndTime();
        java.time.Duration duration = event.getDuration();

        // Use time/type/duration to update groups.
    }
}
```

**Advantage:** Iterates through the file sequentially without loading all events into a huge `List`. `RecordingFile.readAllEvents(path)` remains useful for small files and tests, yet the Javadoc advises against using it on very large files.

### 6.1. Complete program recording a file and aggregating

The following program creates two custom JFR event types, records a brief recording, dumps it to a file, reads each event, and aggregates by the key **(minute, type)**. Because actual event emission times depend on runtime, **the number of minute-based groups is not fixed** (events may straddle a minute boundary). However, the **total event count per type** created in the sample recording is deterministic when JFR works properly.

Save file **`JfrWindowFileDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.Map;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrWindowFileDemo {
    private static final String REQ = "demo.AggregateRequest";
    private static final String JOB = "demo.AggregateJob";

    @Name(REQ)
    public static class Request extends Event {
        public int id;
    }

    @Name(JOB)
    public static class Job extends Event {
        public int id;
    }

    record Key(Instant minute, String eventType) {}

    static void emitRequest(int id) {
        Request e = new Request();
        e.id = id;
        e.commit();
    }

    static void emitJob(int id) {
        Job e = new Job();
        e.id = id;
        e.commit();
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("jfr-window-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(Request.class).withoutThreshold();
                recording.enable(Job.class).withoutThreshold();

                recording.start();
                emitRequest(1);
                emitRequest(2);
                emitJob(1);
                emitRequest(3);
                emitJob(2);
                recording.stop();
                recording.dump(path);
            }

            Map<Key, Long> groups = new HashMap<>();
            long requestCount = 0;
            long jobCount = 0;

            try (RecordingFile file = new RecordingFile(path)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent e = file.readEvent();
                    String type = e.getEventType().getName();
                    if (!type.equals(REQ) && !type.equals(JOB)) {
                        continue;
                    }

                    Instant minute = e.getEndTime()
                            .truncatedTo(ChronoUnit.MINUTES);
                    groups.merge(new Key(minute, type), 1L, Long::sum);

                    if (type.equals(REQ)) {
                        requestCount++;
                    } else {
                        jobCount++;
                    }
                }
            }

            long groupedTotal = groups.values().stream()
                    .mapToLong(Long::longValue).sum();

            System.out.println("request-count=" + requestCount);
            System.out.println("job-count=" + jobCount);
            System.out.println("grouped-total=" + groupedTotal);
            System.out.println("at-least-two-groups="
                    + (groups.size() >= 2));
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
```

Compile and run when JDK 17+ has the `jdk.jfr` module and file-creation permissions:

```bash
javac --release 17 JfrWindowFileDemo.java
java JfrWindowFileDemo
```

**Expected stdout when JFR records all custom events:**

```text
request-count=3
job-count=2
grouped-total=5
at-least-two-groups=true
```

**Explanation:**

1. Both `Request` and `Job` classes have independent `@Name` annotations, letting the consumer filter by exact event type name.
2. `Recording.enable(...).withoutThreshold()` enables both types without filtering out fast events via duration thresholds.
3. `Recording.start()` opens the recording interval; five `commit()` calls execute within that interval.
4. `stop()` ends recording; `dump(path)` exports the file; `RecordingFile` reads the file offline.
5. The filter retains only `demo.AggregateRequest` and `demo.AggregateJob`, ignoring other JFR event types.
6. `groups.merge(...)` increments counts by **end minute and event type**.
7. `grouped-total=5` verifies that the sum of counts across all groups equals the filtered event count.
8. `at-least-two-groups` must be true when both event types exist, whether all five events fall in the same minute or span multiple minutes.

**Do not assert `groups.size() == 2`:** If the program runs right across a minute boundary, one event type may appear in two windows and yield more than 2 groups. That is why the output checks **per-type totals and overall grouped total** instead of printing machine-dependent timestamps as fixed values.

For actual duration events, you can replace `Map<Key, Long>` with `Map<Key, Stats>` as in section 5 and call `Stats.add(e.getDuration())`. To count bytes or errors, read fields defined on the event type after verifying the type name and field existence.

## 7. Window Partitioning Is Not Always Per Minute

### 7.1. 5-minute windows using `Math.floorDiv`

For tumbling windows of width **5 minutes** aligned to the epoch, you cannot simply change `ChronoUnit.MINUTES` to `ChronoUnit.FIVE_MINUTES` because Java has no such constant. Example calculation:

```java
import java.time.Duration;
import java.time.Instant;

static Instant bucketFiveMinutes(Instant end) {
    long widthMs = Duration.ofMinutes(5).toMillis();
    long startMs = Math.floorDiv(end.toEpochMilli(), widthMs)
            * widthMs;
    return Instant.ofEpochMilli(startMs);
}
```

This is an illustrative method to place inside a class. Use `Math.floorDiv` rather than plain integer division because it floors **pre-epoch timestamps** toward negative infinity; Java's `/` operator truncates toward zero, which can produce wrong buckets prior to 1970.

**Limitation:** using `toEpochMilli()` has millisecond resolution. For multi-minute buckets this is usually sufficient; if nanosecond windows or extreme timestamps outside `long` epoch millis are required, use an appropriate representation and overflow checks.

### 7.2. Calendar-based local-time windows

If requirements call for "hourly in Vietnam time" or "daily in the user's timezone," do not call `Instant.truncatedTo(DAYS)` and call it a local day. Specify `ZoneId`:

```java
java.time.ZoneId zone = java.time.ZoneId.of("Asia/Ho_Chi_Minh");
java.time.LocalDate day = eventEnd.atZone(zone).toLocalDate();
```

Grouping by `LocalDate` represents **local calendar days**, distinct from 24-hour tumbling windows starting at UTC midnight. In regions with DST, a "calendar day" may not be exactly 24 hours, and repeated or skipped hours can occur. Pick the bucketing approach matching requirements instead of silently switching between definitions.

## 8. Streaming with `EventStream` and `RecordingStream`

`RecordingFile` reads a file after recording. In a running application, two other APIs serve continuous consumers:

- `EventStream.openRepository()` reads the current JVM's repository **without creating a recording itself**. By default it starts from the **next flushed event**, rather than automatically replaying all past history.
- `RecordingStream` creates a recording together with a stream in the current JVM; you can call `enable(type)` and register `onEvent` on the same object.
- `EventStream.openFile(path)` also supports callbacks, though its source is a **finite file**, not a live producer.

### 8.1. Registering callbacks by event type

Illustrative snippet inside a method with access to `stream`:

```java
stream.onEvent("jdk.GarbageCollection", e -> {
    String type = e.getEventType().getName();
    java.time.Instant minute = e.getEndTime()
            .truncatedTo(java.time.temporal.ChronoUnit.MINUTES);

    // Update bucket (minute, type) here.
});
```

You can register `stream.onEvent(callback)` to receive all event types or `stream.onEvent("name", callback)` to filter. If an event type fires at high rates, **early filtering** and minimizing work inside callbacks are essential.

**However:** registering a callback does not enable the event producer automatically. With `RecordingStream`, call `enable("jdk.GarbageCollection")` or the custom type if you want the stream-managed recording to collect that type. With `EventStream.openRepository()`, another recording must already be collecting the data.

### 8.2. `onFlush` is for publishing snapshots, not closing time windows

Per the `EventStream` Javadoc, events are delivered in **batches**. `onFlush(Runnable)` notifies when a batch completes, making it convenient for pushing **snapshots of current groups** to a metrics backend.

```java
// Illustrative code inside a method, before stream starts.
java.util.concurrent.ConcurrentHashMap<String,
        java.util.concurrent.atomic.LongAdder> counts =
        new java.util.concurrent.ConcurrentHashMap<>();

stream.onEvent("jdk.GarbageCollection", event -> {
    counts.computeIfAbsent(
            event.getEventType().getName(),
            ignored -> new java.util.concurrent.atomic.LongAdder()
    ).increment();
});

stream.onFlush(() -> {
    long seen = counts.values().stream()
            .mapToLong(java.util.concurrent.atomic.LongAdder::sum)
            .sum();
    System.out.println("seen-so-far=" + seen);
});
```

This example shows a **total-by-event-type snapshot** to illustrate `onFlush` usage; to add the time dimension, replace the `String` key with `(windowStart, type)` as in section 5. There is no fixed stdout: GC counts, flush counts, and callback timing depend on the JVM.

**Important:** A batch is **not** a 1-minute window. One batch can contain events from **multiple minutes**, and one minute can span **multiple batches**. `onFlush` does not prove a minute window has received all its events and can be permanently finalized.

### 8.3. `start()` and `startAsync()`

- `start()` runs callbacks on the calling thread and can block until the stream stops.
- `startAsync()` runs callbacks on a dedicated thread; other threads continue serving the application.
- `close()` closes the stream; the Javadoc does not guarantee all actions have completed immediately upon return.
- `onError(...)` captures callback errors and prevents confusing processing failures with missing event recording.
- When reading/writing summary tables across multiple threads, use synchronization or appropriate concurrent collections.

For example, a `HashMap` updated only on the callback thread must not be iterated from another thread without protection. A `ConcurrentHashMap<Key, LongAdder>` supports concurrent count updates, yet **does not make a multi-key snapshot globally atomic**. When consistent snapshots are required, use locks, a single-threaded aggregator, or immutable batch exchanges.

## 9. Late and Out-of-Order Events

Per the `EventStream` Javadoc:

- Events **within the same batch** are sorted by end time, unless you disable sorting.
- **Across batches**, a later event can carry a timestamp **earlier** than an event in an earlier batch.
- `onFlush` does not promise "no more events from the previous minute will arrive after this point."
- `setOrdered(false)` can reduce sorting overhead when order is unnecessary, without changing event-time semantics.

Example:

```text
Batch 1 delivered:
  10:01:05  demo.HTTP
  10:01:08  demo.DB

Batch 2 delivered later:
  10:00:59  demo.HTTP  (late event relative to batch 1)
  10:01:09  demo.HTTP
```

If code finalizes the 10:00 bucket immediately upon seeing a 10:01 event in batch 1, the `10:00:59` event in batch 2 is omitted from published metrics. This is a **window-closing policy design error**, not an arithmetic mistake.

### 9.1. Window policies for streaming

A common design:

1. **Keep open buckets** in a map keyed by `(windowStart, eventType)`.
2. **Define an allowed lateness period** matching operational goals, e.g., 60-second windows allowing updates for 10 seconds past the boundary.
3. **Publish provisional snapshots** on `onFlush` or a timer if dashboards need fast updates.
4. Once past the window's closing boundary per policy, **emit final results** and evict bucket state to bound memory.
5. If an event arrives **later than the policy**, choose one option: revise the result (upsert/revision), increment a late-events counter, or drop it for a documented reason.
6. If the consumer restarts or replays a file, implement **recounting, deduplication, or snapshot replacement** to avoid double-counting already-processed data.

**Note:** Choosing a 10-second grace period **is an application decision**, not a JFR guarantee that all events arrive within 10 seconds. When offline completeness is required, create a finite recording, stop/dump it, and process the whole file instead of finalizing windows directly from a live stream.

### 9.2. Event time vs. processing time

| Grouping method | Time key | When appropriate | Risks |
| --- | --- | --- | --- |
| **Event time** | `RecordedEvent.getEndTime()` | Reporting "which minute the event actually finished in" | Needs a late-event policy in streaming |
| **Processing time** | `Instant.now()` inside `onEvent` | Reporting current consumer arrival load | Delayed events shift into receipt minute, skewing historical distribution |
| **Start time** | `getStartTime()` | Reporting when operations began | Does not reflect completion minute |
| **Overlap time** | Intersection of `[start,end)` with each bucket | Total time spent across multiple buckets | Must handle interval overlap and metric semantics |

Most JFR performance reports should specify **explicit time semantics**, never using a generic "per minute" label interchangeably for all four methods.

## 10. Computing Duration Statistics Properly

### 10.1. Sum/average/max per group

Suppose a bucket contains durations `12 ms`, `20 ms`, `40 ms`:

- `count = 3`;
- `sum = 72 ms`;
- `avg = 24 ms`;
- `max = 40 ms`.

**Units:** Explicitly state ms, ns, bytes, or count. With `Duration`, `toMillis()` truncates sub-millisecond fractions. When collecting microsecond events, sum in ns or use a histogram with fine-grained buckets. Long totals must check for overflow if durations or volumes are huge over long runs.

**Compute averages only over actually recorded samples.** If a JFR event uses `threshold=10 ms`, shorter events are absent from the recorded set; the average of remaining events is **not** the average of all actual operations.

### 10.2. P95/P99 require distribution data, not just simple aggregates

Keeping only `count`, `sum`, and `max` cannot yield accurate p95, p99, or medians. To compute percentiles:

- Use a histogram with defined bucket boundaries;
- Or use a streaming quantile estimator;
- Or retain samples if counts are bounded and memory permits.

At high rates, retaining every `RecordedEvent` just to compute p95 can grow heap rapidly. Pick an appropriate histogram/estimator and state accuracy bounds. Never label an average as p95.

### 10.3. Total duration is not always "wall-clock time"

If three **concurrent** requests each take 100 ms, total duration is 300 ms while wall-clock elapsed time for the group may be close to 100 ms. For GC events as well, understand each event type's semantics before interpreting total duration as "total downtime" or "CPU time"; intervals can overlap or measure non-homogeneous quantities.

When needing **system busy time within a window**, define the exact metric—such as union of intervals, throughput, CPU load, or event-span overlap—rather than summing durations mechanically.

### 10.4. Apportioning a single event across two windows

Suppose an operation runs from `10:00:58` to `10:01:03`, total duration 5 seconds:

- Bucket `[10:00:00,10:01:00)` overlaps the event by: 2 seconds;
- Bucket `[10:01:00,10:02:00)` overlaps the event by: 3 seconds.

If required to **apportion duration across time**, compute:

```text
overlap = max(0,
    min(eventEnd, windowEnd) - max(eventStart, windowStart))
```

This is a **conceptual formula**. If the requirement is only **counting completed operations**, place the event **once** in the bucket containing `endTime` without splitting counts across buckets. Keep these two problems separate to avoid double-counting.

## 11. Metrics and Missing Events

A result of `count = 0` can have several meanings:

- **No** matching activity occurred in that window;
- The event type **was not enabled**;
- Threshold/period/sampling prevented recording the data;
- The stream had not started or closed before events flushed;
- The consumer opened the repository after a flush and by default reads only from the next flush;
- Historical data exceeded `maxAge/maxSize` and aged out of the repository;
- The callback filtered the wrong event name or threw an exception;
- Aggregation code finalized/evicted the bucket before late events arrived.

Therefore, dashboards need **health/coverage metrics** alongside event counts. Never present "0 events = no issues" unless you have verified the recording and consumer are active.

### 11.1. Cross-checking with offline file recording

When QA-checking counts:

1. Enable the recording for the exact custom event type.
2. Emit a deterministic number of test events with known IDs/types.
3. `stop()` and `dump()` the recording, then read the file with `RecordingFile`.
4. Sum counts by type and reconcile bucket totals against total filtered events.
5. Compare against counts observed by the streaming consumer over the same span, accounting for time windows and retention.

A `RecordingFile` reading recorded data conveniently checks whether the **producer/recording** works; it does not prove every live stream received all events before a deadline.

## 12. Performance and Memory Optimization

### 12.1. Do not create groups with unbounded cardinality

If grouping by `(minute, eventType, requestId)` where `requestId` is unique, every request gets its own bucket. Under high request volume, the map grows nearly linearly with event count, defeating aggregation.

Prefer normalized, bounded dimensions:

```text
Good:  (minute, "demo.HttpRequest", statusClass=2xx)
Good:  (minute, "demo.HttpRequest", route="/items/:id")
Risky: (minute, "demo.HttpRequest", rawURL="/items/781239?token=...")
```

This example depicts **metric labels**, not real user info. Raw URLs can carry sensitive data; apply redaction and cardinality limits.

### 12.2. State size

With 10 event types and 15 open windows, there are at least 150 groups before counting histograms or extra dimensions. Adding 20 status/route labels makes group count grow fast. Measure:

- Number of active groups;
- State retention duration after finalization;
- Late event count;
- Time spent per `onEvent`;
- Snapshot publishing time;
- Histogram and backlog memory.

**Do not retain entire `RecordedEvent` instances "to recompute later if needed"** when only count/sum/max are required. Read needed fields and update stats immediately in the callback. Per the `EventStream` Javadoc, `RecordedEvent` object reuse exists; if keeping objects past callbacks, verify `setReuse(false)` or copy required data.

### 12.3. Keep callbacks lightweight

Inside `onEvent`:

- Filter event name/schema early;
- Compute the bucket with cheap time arithmetic;
- Update counters/summaries;
- Avoid synchronous network I/O, heavy file writes, and sleeps;
- If exporting data, batch or schedule via a separate component with a bounded queue.

If the collector falls behind, lag grows; with bounded retention, full history may not be observed. **JFR is not a message broker guaranteeing exactly-once delivery**, so never use event aggregation as a strict transactional accounting system.

## 13. Thread Safety and Snapshot Consistency

A single-threaded offline design can use a plain `HashMap<Key, Stats>`. However, with `startAsync()`, callbacks run on a dedicated thread. If a dashboard thread iterates the map concurrently, proper synchronization is required.

| Approach | Pros | Limitations |
| --- | --- | --- |
| Single thread updates and emits snapshots | Easy consistency, minimal locking | Slows down if heavy work runs on the callback thread |
| `ConcurrentHashMap<Key, LongAdder>` for counts | Supports concurrent increments | Multi-key snapshots are not automatically atomic |
| `synchronized` or `ReadWriteLock` around map/stats | Can capture consistent snapshots | Watch out for lock contention and callback latency |
| Immutable snapshot handed to another thread | Consumers need no locks when rendering | Must copy state at clear boundaries and bound copy frequency |

If `onFlush` and `onEvent` both access the map, clarify the **API threading model and external state-sharing rules**. A callback printing to stdout can be slow; avoid letting it dominate latency.

### 13.1. Snapshots are not always final results

Streaming aggregate rows often have states:

- **OPEN:** window still accepts updates;
- **PROVISIONAL:** temporary snapshot published so dashboards see live numbers;
- **FINAL:** application decides to close the window per its allowed-lateness policy and data source.

These are **application-designed states**, not JFR object types. `onFlush` provides a convenient trigger for provisional publishing, but does not by itself imply watermarks or window finalization.

## 14. Common Mistakes and Fixes

| Misconception | Consequence | Right approach |
| --- | --- | --- |
| "Each flush is a one-minute window." | A batch can span multiple minutes and a minute can span multiple batches. | Bucket by event timestamp; use flush only to emit snapshots. |
| Using `Instant.now()` for event occurrence time. | Late data shifts into the callback minute. | Use `RecordedEvent.getEndTime()` for event-time analytics. |
| Merging all event names into one group. | Metrics can no longer distinguish GC, I/O, and custom events. | Key by `windowStart` and `eventType`. |
| Using an event type without knowing its schema. | Summing meaningless durations or reading absent fields. | Inspect JFR event metadata; compute only meaningful metrics. |
| Closing all older windows on the first event of a new minute. | Misses late events from subsequent batches. | Define allowed-lateness / revision / drop policy. |
| Treating `onFlush` as "all events received." | Incomplete totals get marked FINAL. | Emit provisional snapshots only, or finalize by an explicit policy. |
| Computing p99 from `sum/count`. | Confuses average with percentile. | Use a histogram or quantile estimator. |
| Grouping by raw request ID/URL. | Cardinality and sensitive data explode. | Normalize dimensions and bound labels. |
| Never evicting map entries. | Memory leaks in long-running jobs. | Evict finalized buckets; bound retained history. |
| Ignoring event thresholds. | Counts reflect recorded subset, not all operations. | Configure and document recording coverage. |
| Reading large files with `RecordingFile.readAllEvents`. | Can cause heap pressure. | Iterate with `hasMoreEvents()/readEvent()`. |
| Logging or calling network inside every callback. | Slows consumer, increases lag. | Update stats only; export in batches with bounded queues. |
| Concluding "0 events = 0 workload." | Events may be disabled or dropped by collector. | Add health checks and cross-check producer/recording. |
| Using local time without an explicit timezone. | Grouping hours/days differ across environments. | Choose UTC or an explicit `ZoneId`. |
| Restarting consumer and adding to old snapshots. | May double-count replayed data. | Use idempotent replace/upsert or deduplication policy. |

## 15. Production Implementation Workflow

A workflow for deploying JFR aggregation can follow these steps:

1. **Define metrics:** Do you need counts, rates, durations, or histograms? Which events actually carry suitable fields?
2. **Select event types:** e.g., `jdk.GarbageCollection`, `jdk.FileRead`, or custom `demo.RequestFinished`; verify Javadoc/metadata and enabled types.
3. **Choose time semantics:** start, end, callback time, or overlap duration? Document it clearly.
4. **Choose windows:** 1-minute UTC tumbling, 5-minute epoch-aligned, or 60-second sliding every 10 seconds.
5. **Design keys:** `(windowStart, eventType)` plus bounded dimensions if needed.
6. **Define stats:** count, total/max duration, error count, histogram; state units and overflow policies.
7. **Build the offline aggregator first:** with fixed-timestamp sample data, verify bucket boundaries and exact output as in section 5.
8. **Connect JFR input:** `RecordingFile` for test files or `RecordingStream` for live events; register callbacks and enable exact events.
9. **Handle batching/lateness:** `onFlush` for snapshots, application-defined allowed lateness/watermarks, and final/revision rules.
10. **Bound state:** evict old windows, bound cardinality/histograms, monitor lag and callback time.
11. **Define output:** UTC/zone labels, `[start,end)` intervals, event type, counts, units, coverage, and provisional/final state.
12. **Test:** synthetic boundary cases; offline recordings; restart/replay; late events; zero events; thresholds; schema mismatches; time zones and DST.
13. **Deploy safely:** restrict file/repository permissions, avoid exporting sensitive data; benchmark overhead under realistic load.
14. **Monitor collector health:** event counts, active window count, flush counts received, callback latency, errors, and late arrivals.
15. **Assess reliability:** if figures must serve as an exact ledger, use a dedicated business storage channel to reconcile, because JFR is an observability system.

## 16. Self-Check Exercises

### Exercise 1 — Bucketing at a minute boundary

Events end at `10:00:59.999Z` and `10:01:00.000Z`. Are they in the same bucket?

**Answer:** No. With 1-minute half-open windows, the first event belongs to `[10:00,10:01)`, and the second belongs to `[10:01,10:02)`.

### Exercise 2 — What goes into the grouping key?

You have two event types `demo.HTTP` and `demo.DB` in the same minute. If the key is only the minute timestamp, what goes wrong?

**Answer:** Metrics for both types are merged together. Use key `(windowStart, eventType)` so each type gets an independent summary row.

### Exercise 3 — Does `onFlush` count equal window count?

**Answer:** No. `onFlush` signals **JFR batch** boundaries, not application-chosen time boundaries. A 1-minute window can receive data from multiple batches and a batch can contain multiple windows.

### Exercise 4 — Late events

Batch 1 already contained an event at 10:01:05, then batch 2 contains an event at 10:00:59. What happens if bucket 10:00 was closed during batch 1?

**Answer:** The 10:00:59 event is missed. Design an allowed-lateness/revision policy rather than treating `onFlush` as a final watermark.

### Exercise 5 — Reading duration from instant events

You compute average `getDuration()` for an instant event type. What is the result typically?

**Answer:** Zero, because start and end of an instant event are equal. If you need to measure operation time, define a duration event measured via `begin()/end()/commit()` or use an event type with meaningful durations.

### Exercise 6 — P95 from count/sum/max

A bucket has count=100, sum=1500 ms, max=80 ms. Can you determine p95 accurately?

**Answer:** No. Those quantities do not describe the full distribution. You need a histogram, quantile estimator, or actual samples.

### Exercise 7 — Should you use `getEndTime()` or `Instant.now()`?

You want the count of requests **completed** in each UTC minute.

**Answer:** Use `RecordedEvent.getEndTime()`. `Instant.now()` inside the callback is processing time and can differ greatly if data is flushed/read late.

### Exercise 8 — When is `RecordingFile` better than a live stream?

You already have a `.jfr` file from a benchmark run and need to aggregate the exact recorded set of events.

**Answer:** Read the file with `RecordingFile`, iterate incrementally, and group by event time/type. No waiting on runtime flush callbacks is needed.

### Exercise 9 — Are counts affected by thresholds?

You record events only when duration exceeds 10 ms, yet the dashboard displays "requests per minute." Is that accurate?

**Answer:** That is only **requests recorded by JFR after the threshold**, not all requests. Pick appropriate settings or clearly document data coverage; when exact counts of all requests are required, do not infer them from threshold-filtered JFR samples.

### Exercise 10 — Total duration and concurrency

Three concurrent requests each take 100 ms within the same window. Does sum of durations = 300 ms mean the JVM spent 300 ms of continuous busy wall-clock time?

**Answer:** No. Intervals can overlap, so total duration differs from elapsed wall-clock or CPU time. Define the metric before interpreting it.

### Exercise 11 — Handling historical data on stream restart

An `openRepository()` consumer restarts. Are all earlier buckets guaranteed to be resent from the beginning?

**Answer:** No. By default it starts from the **next flushed event**. When using `setStartTime` to read retained data, design against double-counting or replace snapshots by window key.

### Exercise 12 — Why use UTC or a fixed time zone?

**Answer:** So two machines do not generate different bucket labels for the same instant; when reporting by local day/hour, specify a `ZoneId` and handle DST per calendar rules rather than relying implicitly on the system timezone.

## 17. Official Sources and Still-Applicable Knowledge

1. [Java SE 25 Javadoc — `jdk.jfr.consumer.RecordedEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getEventType`, `getStartTime`, `getEndTime`, `getDuration`, and instant event behavior.
2. [Java SE 25 Javadoc — `jdk.jfr.consumer.EventStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `onEvent`, `onFlush`, batch delivery, within-batch ordering, `openRepository`, and `setStartTime`.
3. [Java SE 25 Javadoc — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): incremental `.jfr` reading and limits of `readAllEvents`.
4. [Java SE 25 Javadoc — `jdk.jfr.consumer.RecordingStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): recording + stream in the current JVM.
5. [Java SE 25 Javadoc — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): `enable`, `start`, `stop`, `dump`, and recording management.
6. [Java SE 25 Javadoc — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events, `begin`, `end`, `commit`, `shouldCommit`.
7. [Java SE 17 Javadoc — `RecordingFile`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): cross-checking API with `--release 17` compilation.
8. [Java SE 17 Javadoc — `java.time.Instant`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html): `truncatedTo`, `atZone`, and epoch timestamps.
9. [JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): origin of the streaming API in Java 14; use current Javadocs for implementation.
10. [Dev.java — The `jfr` tool for reading and analyzing Flight Recorder files](https://dev.java/learn/jvm/monitoring-troubleshooting/monitoring/jfr/): official tool for inspecting `.jfr` event types and files.

**Key takeaway:** Use `RecordedEvent.getEndTime()` or clearly defined time semantics, construct key **(windowStart, eventType)**, and update count/duration/metrics per key. **Tumbling windows** and **sliding windows** have distinct meanings. `onFlush` marks JFR batch boundaries, **not** confirmation that a time window has closed. For streams, build late-event policies, bounded state, concurrency safety, and snapshots; for offline data, `RecordingFile` analyzes saved event sets.