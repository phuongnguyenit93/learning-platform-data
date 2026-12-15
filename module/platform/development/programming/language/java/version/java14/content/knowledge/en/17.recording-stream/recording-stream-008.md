# Limiting Retained Data with `setMaxAge` and `setMaxSize` in `RecordingStream`

## 1. Lesson Objectives and Java Versions

**Java Flight Recorder (JFR)** collects events from the JVM, such as garbage collection activity, threads, I/O, or application-defined events. `jdk.jfr.consumer.RecordingStream` enables a Java program to **continuously receive JFR events from the current JVM**, register callbacks, and process data as it is dispatched to the stream.

Since **Java 14, JEP 349 — JFR Event Streaming**, the `RecordingStream` API was added to Java as part of near-real-time event monitoring capabilities. Unlike a batch-captured `.jfr` file, a recording stream can run long-term inside a service. Because event data is written to and retained in the **JFR disk repository**, retention age and size should not be left to grow unchecked.

The two primary methods for **limiting JFR data retained for a stream** are:

```java
stream.setMaxAge(Duration.ofMinutes(5));
stream.setMaxSize(16L * 1024 * 1024);
```

- **`setMaxAge(Duration)`:** limits **the age of saved recording data**. When on-disk data becomes older than the allowed duration, the JVM discards old data via JFR's storage mechanism.
- **`setMaxSize(long)`:** limits **the volume of retained recording data**, measured in **bytes**. When the limit is exceeded, the JVM discards **the oldest chunk** to make room for newer chunks.

**Important:** these are limits on **on-disk recording data retention**, **not** limits on how long `RecordingStream` runs, events per second, Java heap size, CPU, or number of callback invocations. Because JFR stores data in **chunks**, these thresholds should not be interpreted as absolute limits exact to every byte or millisecond across the entire process.

This lesson uses **standard APIs still current on Java 17+**: `java.time.Duration`, `jdk.jfr.Event`, `jdk.jfr.Name`, and `jdk.jfr.consumer.RecordingStream`. No preview flags, experimental settings, or deprecated practices are required.

After this lesson, you will know how to choose suitable retention durations and sizes, handle infinite values, manage stream lifecycle, avoid data loss when consumers lag, verify with Java 17+ code, and distinguish retention from exporting, filtering, and event processing.

## 2. How Does `RecordingStream` Work?

`RecordingStream` belongs to module **`jdk.jfr`**, package `jdk.jfr.consumer`. Each instance creates a stream receiving events from the **current JVM**. A typical workflow:

1. Create `RecordingStream`.
2. Configure retention with `setMaxAge` and/or `setMaxSize`.
3. Select events with `enable(Class)` or `enable(String)`; if needed, set thresholds or collection periods.
4. Register callbacks with `onEvent(...)` and error handlers with `onError(...)`.
5. Call `startAsync()` to process on another thread, or `start()` to process on the calling thread.
6. During execution, the JVM generates and records events. The consumer reads published chunks/events and invokes callbacks.
7. When done, call `close()` to stop the stream and release resources; `try-with-resources` is recommended.

Logical model:

```text
JVM / application emits events
             |
             v
         JFR buffers
             |
             v
     JFR disk repository
       /           \
      /             \  Retention by age / size
     v               v
JFR chunks  ------>  old chunks discarded
     |
     v
RecordingStream reads data
     |
     v
onEvent(RecordedEvent) callback
     |
     v
Analysis / stats / processing
```

*Note:* this is a conceptual diagram and does not describe every internal JVM detail; buffering, flushing, chunk rotation, and cleanup schedules depend on the implementation.

If no limits are configured, the Javadoc warns that recording data **can grow without bounds**, especially when events are enabled without being consumed promptly. For streams running in production for hours or days, set **at least one sensible limit**, and usually consider **both**.

### 2.1. Do Not Confuse with the `Recording` Class

Two similarly named APIs:

| API | Focus | `setMaxAge` / `setMaxSize` |
| --- | --- | --- |
| `jdk.jfr.Recording` | Controls a recording: start/stop/dump, settings, retention | Limits recording data stored in the disk repository |
| `jdk.jfr.consumer.RecordingStream` | Continuously collects and reads events via callbacks in the current JVM | Limits data retained for the recording stream |
| `jdk.jfr.consumer.EventStream` | Common interface for consuming events | Does **not** directly define these two setters |

Both `Recording` and `RecordingStream` have corresponding setters, yet **they are not the same object**. If code uses `RecordingStream`, call the setters on that `RecordingStream` instance itself. `RecordingStream` **does not have** the `getMaxAge()`/`getMaxSize()` getter pair like `Recording` in Java 17; when tracking configuration is needed, store application-configured values in your own config/metrics.

## 3. `setMaxAge(Duration)`: Keeping Data Within a Time Window

Official signature:

```java
public void setMaxAge(java.time.Duration maxAge)
```

`maxAge` is **the maximum duration for retaining recorded data** in the repository. Example:

```java
stream.setMaxAge(Duration.ofMinutes(5));
```

The application is asking the JVM **not to retain recording data older than** roughly 5 minutes for the stream. When data exceeds that age, the JVM discards old storage per JFR mechanics. This is a **continuous retention policy**, not “run the stream for 5 minutes then stop”.

Other examples:

```java
stream.setMaxAge(Duration.ofSeconds(30));
stream.setMaxAge(Duration.ofMinutes(10));
stream.setMaxAge(Duration.ofHours(1));
```

Pick values based on monitoring goals. If you only need near-real-time events, short retention may suffice. If you need short-term history for incident investigation or post-incident dumps, longer retention helps at the cost of extra disk usage.

### 3.1. `null` Means **No Age Limit**

The `RecordingStream.setMaxAge` Javadoc specifies:

```java
stream.setMaxAge(null);
```

`null` means **infinite age** (no age limit per the API). It is **not** a command to close the stream, not “wipe all data”, and does not mean disabling JFR. If `setMaxSize` has a limit, the size limit still applies.

**Do not confuse `Duration.ZERO` with `null`.** `null` is the official API value for “unlimited”; `Duration.ZERO` is a zero duration, so do not use it as shorthand for “no limit”.

### 3.2. Negative `Duration` Causes an Error

`setMaxAge(Duration.ofSeconds(-1))` throws `IllegalArgumentException` per the Javadoc. This validation helps catch misconfigurations before execution.

Do not take user-supplied duration strings and pass them straight to the API without validation. If a setting means “unlimited”, convert it **intentionally** to `null`; if service policy forbids unlimited retention, reject that configuration at startup.

### 3.3. Age Limits Do Not Promise Exact Wall-Clock Deletion

JFR stores data in **chunks** and relies on flush/rotation mechanics. `setMaxAge` enforces recording data retention policies; it does not guarantee that an event turning exactly 5 minutes old disappears at the very next millisecond. Do not use this API as a strict compliance deletion engine or real-time scheduler.

If retention policies relate to legal/security requirements, design the full lifecycle across dump files, copies, backups, downstream destinations, and external store expiration.

## 4. `setMaxSize(long)`: Limiting Retained Data Volume

Official signature:

```java
public void setMaxSize(long maxSize)
```

`maxSize` is measured in **bytes**, not KiB/MiB and not event counts. Example:

```java
long maxBytes = 16L * 1024 * 1024; // 16 MiB = 16_777_216 bytes.
stream.setMaxSize(maxBytes);
```

When stored data exceeds the limit, the JVM discards **the oldest chunk** to make room for new data per JFR policy. That means the stream prioritizes **more recent history**, with no guarantee of keeping the entire history from startup.

Common unit examples:

| Target | Java Expression | Byte Value |
| --- | --- | ---: |
| 1 MiB | `1L * 1024 * 1024` | 1,048,576 |
| 16 MiB | `16L * 1024 * 1024` | 16,777,216 |
| 64 MiB | `64L * 1024 * 1024` | 67,108,864 |
| 128 MiB | `128L * 1024 * 1024` | 134,217,728 |

Use a `long` literal or multiply with a `long` like `16L` to avoid integer overflow for large values. Do not confuse `16_000_000` (decimal bytes) with `16 * 1024 * 1024` (16 MiB).

### 4.1. `0` Means **No Size Limit**

Per the Javadoc:

```java
stream.setMaxSize(0L);
```

A value of `0` means **infinite size**. It does **not** mean “store 0 bytes”, “stop recording”, or “delete repository files”.

This is a common configuration trap: if you try to use 0 to disable storage, you actually remove the cap and allow disk usage to grow. Do not reinterpret 0 by analogy with other APIs.

### 4.2. Negative Values Throw `IllegalArgumentException`

```java
stream.setMaxSize(-1L); // Error: negative size limit.
```

This is an **illustrative snippet intentionally triggering a runtime error**, not something to put in production config code. If unbounded size is needed, pass `0L` explicitly alongside other policy safeguards; otherwise, choose a positive byte count.

### 4.3. This Is Not a Hard Quota for the Entire Disk or Heap

`setMaxSize` limits only data **retained for the recording stream**, and does not cap:

- **Total OS/JVM disk usage**: other recordings, streams, and files share the disk.
- **Callback heap or application queues**: you could accidentally hold millions of `RecordedEvent` or other objects in memory even when the repository is capped.
- **Size of exported files or application logs**: once exported/forwarded, copies are managed by other systems.
- **Temporary spikes while the JVM writes chunks**: chunk-based eviction does not promise physical usage stays strictly below `maxSize` at every single byte.
- **Event counts**: events vary in size, and some contain stack traces or metadata.

Setting `maxSize` is a **retention** control, not a substitute for disk monitoring, backpressure control, system quotas, or export file retention.

## 5. Using **Both** Limits and Understanding Eviction Mechanics

Both can be configured together:

```java
stream.setMaxAge(Duration.ofMinutes(5));
stream.setMaxSize(16L * 1024 * 1024);
```

Intended policy:

- Data older than the **time window** need not be kept.
- If high event volume pushes data past the **size window**, the JVM must evict old chunks even if little time has passed.
- Thus retained history can be **shorter than 5 minutes** when the system produces many events.
- Conversely, if few events are recorded, the age limit can evict old data even while total bytes remain low.

Do not conclude that setting both **guarantees 5 full minutes of data are always available**. Retention defines a bound on **how much history may be kept**, not a completeness guarantee. Nor is there a guarantee of “receiving every event before deletion” simply because a callback was registered.

### 5.1. Scenario Examples

Suppose an application asks to retain at most 5 minutes and roughly 16 MiB:

| Scenario | Governing Limit | What to Understand |
| --- | --- | --- |
| Few events, only a few chunks per hour | `maxAge` | Aged-out data is discarded; low byte usage does not mean kept forever |
| Very high event rate, 16 MiB fills quickly | `maxSize` | Old chunks are evicted; actual data window may be shorter than 5 minutes |
| Slow consumer processing | Both | Old data risks being discarded before processing |
| Stream just started | Both | 5 minutes of history do not exist yet on a newly created stream |
| App dumps to a `.jfr` file | Retention + file export | The new file has its own lifecycle, not automatically deleted by setters |
| Stream already closed | Policy cannot be modified | Setters can throw `IllegalStateException` |

Numbers in the table are examples only. To choose production settings, measure actual **bytes/s, flush/chunk cycles, consumer latency, and retention goals**; do not copy 16 MiB as a universal “standard” for every service.

### 5.2. When the Consumer Cannot Keep Up

If the JVM writes data faster than callbacks read/process it and retention size/age is bounded, **old chunks can be deleted before the stream finishes processing them**, leading to lost history. That is an inherent *trade-off* of bounded retention.

The answer is not always increasing size without bounds. Consider:

1. Reducing event volume by calling `enable` only on necessary events; configure suitable thresholds/periods.
2. Keeping callbacks brief, avoiding slow I/O and heavy CPU work directly in `onEvent`.
3. If offloading to separate workers, using a **bounded queue** with an explicit overflow policy; an unbounded queue merely moves the risk from disk to heap.
4. Monitoring event rates, processing latency, discarded data volume, disk pressure, and consumer lag signs.
5. Tuning `maxAge` and `maxSize` from measured data; plan for peak loads and low-disk handling.

**Do not use `setMaxAge` as a callback delay**. Event publication latency relates to flushing/buffering and consumer pace, not directly to retention age.

## 6. Complete Java 17+ Example: Bounding Retention While Receiving Events

This example uses a custom JFR event `demo.Pulse`. The callback merely decrements `CountDownLatch` upon receiving at least one event, avoiding dependence on how many events are grouped into each chunk.

**File `RecordingStreamRetentionDemo.java`:**

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class RecordingStreamRetentionDemo {
    @Name("demo.Pulse")
    static class Pulse extends Event {
        int sequence;
    }

    public static void main(String[] args) throws Exception {
        long maxBytes = 16L * 1024 * 1024;
        CountDownLatch received = new CountDownLatch(1);

        try (RecordingStream stream = new RecordingStream()) {
            stream.setMaxAge(Duration.ofMinutes(5));
            stream.setMaxSize(maxBytes);

            stream.enable(Pulse.class).withoutThreshold();
            stream.onEvent("demo.Pulse", event -> received.countDown());
            stream.startAsync();

            for (int index = 0; index < 100; index++) {
                Pulse pulse = new Pulse();
                pulse.sequence = index;
                pulse.commit();
            }

            System.out.println("retentionMinutes=5");
            System.out.println("retentionBytes=" + maxBytes);
            System.out.println("eventSeen=" +
                    received.await(10, TimeUnit.SECONDS));
        }

        System.out.println("streamClosed=true");
    }
}
```

**Compile/run commands:**

```bash
javac --release 17 -encoding UTF-8 RecordingStreamRetentionDemo.java
java RecordingStreamRetentionDemo
```

**Verified result on HotSpot JDK 24:**

```text
retentionMinutes=5
retentionBytes=16777216
eventSeen=true
streamClosed=true
```

**Asynchrony note:** `eventSeen=true` is the observed result when the callback was invoked within the 10-second wait window. On JVMs lacking JFR, restricted-permission environments, heavy overload, or when callbacks are not processed in time, output may differ or the stream may fail to initialize. The example **does not guarantee an exact event count** and does not measure actual repository disk size; it demonstrates configuration APIs, lifecycle, and callback delivery.

### 6.1. Why Is This Ordering Correct?

- `stream.setMaxAge(...)` and `stream.setMaxSize(...)` run **before `startAsync()`**, avoiding an initial window running with unconfigured retention.
- `stream.enable(Pulse.class).withoutThreshold()` enables the custom event, removing duration thresholds for this event type so the example is easy to observe.
- `stream.onEvent("demo.Pulse", ...)` processes only matching events; the callback in the example does not retain `RecordedEvent` in memory.
- `stream.startAsync()` moves event processing to a separate thread. `main` continues creating `Pulse` instances and calling `commit()`.
- `CountDownLatch` lets `main` wait for **the signal that at least one event arrived**, rather than sleeping a fixed duration and guessing the stream flushed.
- `try-with-resources` calls `close()` automatically when exiting the block, even on exception. This is valid lifecycle management in Java 17.
- `System.out.println("streamClosed=true")` runs after `try` completes; it states that `close()` ran along the normal path, **not** an internal status check via a getter.

### 6.2. Why Not Rely on a Specific Event Count?

JFR involves buffering/chunk flushing and asynchronous event dispatch. Some events depend on runtime conditions, sampling, threshold settings, JVM permissions, and when the stream closes. Hence tests like `assertEquals(100, numberOfEventsInCallback)` right after `startAsync()` can be unreliable.

In this example, we wait for just one event to illustrate the API. For production applications requiring complete/lossless metrics, design additional monitoring, backpressure, and event-loss handling policies.

### 6.3. `start()` vs. `startAsync()`

- `start()` processes events on the **calling thread**, essentially blocking there until the stream is closed.
- `startAsync()` processes on a **separate thread** and returns to the calling thread, suitable when the application must continue other work.
- In Java 17, **`close()`** is the standard stop/resource-release operation. Certain `stop()` APIs were added after older JDK versions; do not grab newer JDK code and assume every method exists on `--release 17`.

`setMaxAge` and `setMaxSize` **do not control these two start mechanisms**. A stream can run for hours with 5-minute retention.

## 7. Input Validation and Closed Stream State

The Javadoc publishes important rules:

| Method | Special Valid Value | Negative Value | Stream Already `CLOSED` |
| --- | --- | --- | --- |
| `setMaxAge(Duration)` | `null` = no age limit | `IllegalArgumentException` | `IllegalStateException` |
| `setMaxSize(long)` | `0L` = no size limit | `IllegalArgumentException` | `IllegalStateException` |

**File `RetentionValidationDemo.java` — Java 17+:**

```java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

public class RetentionValidationDemo {
    public static void main(String[] args) {
        RecordingStream stream = new RecordingStream();
        try {
            try {
                stream.setMaxAge(Duration.ofSeconds(-1));
                System.out.println("negativeAgeRejected=false");
            } catch (IllegalArgumentException ex) {
                System.out.println("negativeAgeRejected=true");
            }

            try {
                stream.setMaxSize(-1L);
                System.out.println("negativeSizeRejected=false");
            } catch (IllegalArgumentException ex) {
                System.out.println("negativeSizeRejected=true");
            }

            stream.setMaxAge(Duration.ofSeconds(30));
            stream.setMaxSize(1024L * 1024);
            stream.setMaxAge(null);  // Unlimited age per API.
            stream.setMaxSize(0L);   // Unlimited size per API.
            System.out.println("unlimitedValuesAccepted=true");
        } finally {
            stream.close();
        }

        try {
            stream.setMaxAge(Duration.ofSeconds(10));
            System.out.println("closedAgeRejected=false");
        } catch (IllegalStateException ex) {
            System.out.println("closedAgeRejected=true");
        }

        try {
            stream.setMaxSize(4096);
            System.out.println("closedSizeRejected=false");
        } catch (IllegalStateException ex) {
            System.out.println("closedSizeRejected=true");
        }
    }
}
```

```bash
javac --release 17 -encoding UTF-8 RetentionValidationDemo.java
java RetentionValidationDemo
```

**Exact stdout on a JDK with working JFR:**

```text
negativeAgeRejected=true
negativeSizeRejected=true
unlimitedValuesAccepted=true
closedAgeRejected=true
closedSizeRejected=true
```

Explanation:

1. `Duration.ofSeconds(-1)` and `-1L` have no valid retention meaning, so they are rejected.
2. `setMaxAge(null)` and `setMaxSize(0L)` are the two **special API values meaning unlimited**; accepted, yet **not recommended for long-running production streams without other bounds**.
3. `close()` transitions the stream into a state where retention cannot be adjusted; attempting setters after closing results in `IllegalStateException`.
4. The `try/catch` blocks exist solely to demonstrate API behavior. Production code should **validate configuration upfront** rather than relying on runtime exceptions to enforce policy.

**Do not confuse `0L` with one byte, and do not use negative numbers as “disable flags”**. For `RecordingStream.setMaxSize`, unlimited size is `0L`; for `setMaxAge`, unlimited age is `null`.

## 8. Retention Differs from Event Filtering, Callbacks, and Runtime Duration

Easily confused yet non-equivalent APIs:

| Purpose | API / Related | Primary Effect |
| --- | --- | --- |
| Keep at most a time window of data | `setMaxAge(Duration)` | Retention of recorded data stored on disk |
| Keep at most a byte volume of data | `setMaxSize(long)` | Evicts oldest chunks when exceeding limit |
| Select event types to record | `enable(Class/String)`, `disable(...)` | Which/how much data is collected |
| Filter by threshold/period | `EventSettings.withThreshold`, `withPeriod` | How events are emitted/recorded per type |
| Receive events | `onEvent(...)` | Callback handling when events are consumed |
| Control consumption start/end window | `setStartTime`, `setEndTime` | Stream processing window (different from retention) |
| End processing and free resources | `close()` | Stops/closes the stream |
| Save recording to a file | `dump(Path)` (Java 17+) | Writes an export file from still-available recorded data |

### 8.1. Do Not Use `setMaxAge` to Set Stream Run Duration

`stream.setMaxAge(Duration.ofMinutes(5))` **does not mean** “the stream automatically stops after 5 minutes”. If you need to run for an exact duration, design the application lifecycle or use appropriate start/end-time event stream APIs. Do not assign scheduler semantics to retention setters.

### 8.2. Do Not Use `setMaxSize` to Cap Callback Counts

Even with a 16 MiB repository cap, callbacks can receive huge numbers of events continuously over time if the consumer keeps up. `setMaxSize` does **not** mean `onEvent` is invoked at most 16 million times or only a fixed total of event bytes is delivered over the stream's entire lifetime.

### 8.3. `RecordingStream` Limits Differ from Retaining `RecordedEvent`s in Application Memory

Callbacks can push events or snapshots into a `List`, queue, cache, or over the network. That data lives **outside** JFR's retention scope. Do not do:

```java
// Anti-pattern: unbounded heap cache of every event.
List<RecordedEvent> allEvents = new ArrayList<>();
stream.onEvent(event -> allEvents.add(event));
```

This is a **risk-illustration snippet**, without full `imports`/`main`. If events arrive continuously, `allEvents` grows unboundedly even though the stream called `setMaxSize(...)`. Replace it with metric aggregators, bounded ring buffers, bounded queues, or forwarding to an observability backend with its own retention.

### 8.4. `dump(Path)` on Java 17+

`RecordingStream.dump(Path)` has existed since Java 17 and writes still-available recording data to a `.jfr` file. The Javadoc **strongly recommends** setting `maxAge` or `maxSize` **before starting the stream**; otherwise the dump may **contain no events** depending on how the stream manages data.

```java
// Illustrative snippet when stream is started and not yet closed.
stream.dump(java.nio.file.Path.of("diagnostics.jfr"));
```

Data already evicted by retention **is not recovered** just because you call `dump`. The new `diagnostics.jfr` file has its **own lifecycle, access permissions, disk size, and deletion policy**; stream setters do not cap dump files after export.

Do not dump every second to the same filesystem without retention on exported files: it is easy to shift disk-growth risk from the JFR repository to the output directory.

## 9. Choosing `maxAge` and `maxSize` for Production

No single number fits every service. Derive values from **actual event rate**, incident investigation lookback needs, and resource limits.

### 9.1. Questions to Answer

1. How far **back in time do you need to look** when detecting a spike? Tens of seconds, minutes, or hours?
2. Under normal and peak load, **how many bytes per second does JFR generate**?
3. Do you need dump files for investigation? Which events end up in the file and how much useful history does it hold?
4. Do consumer callbacks process faster than event emission?
5. How many concurrent recordings/streams run in the JVM? Each stream's limit is **not** a machine-wide total quota.
6. Does JFR data contain stack traces, class names, or user details requiring restricted access?
7. Under overload, do you accept **dropping old events** or must you reduce recording frequency/change the collection architecture?

### 9.2. Initial Capacity Estimation

If you observe an average rate of `R` bytes/second over an interval and want to keep `T` seconds, a rough estimate is:

\[
\text{bytes to store} \approx R \times T
\]

This is an **estimate for picking test settings**, not an exact formula for disk repository usage due to overhead, chunk rotation, and load variance. **Hypothetical illustrative** example:

- `R = 40 KiB/sec`, `T = 300 sec` → roughly `12\,000 KiB \approx 11.72 MiB` before overhead.
- Choosing `maxSize = 16 MiB` may temporarily fit steady load, yet needs measurement under peak load and real environments.
- If peak load spikes severalfold, data may be evicted earlier than the `maxAge = 5 minutes` mark.

Do not treat these numbers as Java or JFR benchmarks. Measure in your real application.

### 9.3. Configuring via Environment Variables or Service Config

For an application configured with `maxAgeMinutes` and `maxSizeMiB`, **validate before creating the stream**:

```java
// Snippet inside config code, not a standalone program.
if (maxAgeMinutes <= 0 || maxSizeMiB <= 0) {
    throw new IllegalArgumentException("Retention must be positive");
}

Duration age = Duration.ofMinutes(maxAgeMinutes);
long bytes = Math.multiplyExact(maxSizeMiB, 1024L * 1024L);

stream.setMaxAge(age);
stream.setMaxSize(bytes);
```

`Math.multiplyExact` detects multiplication overflowing `long`. Because `maxAgeMinutes` / `maxSizeMiB` are placeholder config variables, replace them with real application settings and proper startup error handling. In products requiring mandatory caps, **never silently convert 0 to unlimited** when a user misconfigures input.

### 9.4. Measure Instead of Relying Only on Configuration

`RecordingStream` does not provide `getMaxAge()` or `getMaxSize()` in Java 17 as `Recording` does. Store and export your application's **configuration metrics**, while monitoring overall disk pressure, generated JFR data volume, callback latency, received event counts, and whole-system performance.

If you want to verify retention after JVM chunk cleanup, use controlled stress/test environments, generate load long enough to trigger rotation, and inspect recording dumps/chunks or appropriate JFR metrics; do not treat a tiny single-event test as proof of “always exactly 16 MiB”.

## 10. Security and Long-Term Operations

JFR is an observability tool, yet events/stack traces/class names/thread names can reflect internal structure or occasionally hold sensitive data depending on events and applications. Apply:

- **Access control:** restrict who can enable recordings, read events/dumps, and download `.jfr` files.
- **Data minimization:** enable only necessary events; avoid putting raw tokens, passwords, or PII into custom JFR events.
- **Retention across all storage locations:** `setMaxAge`/`setMaxSize` apply only to the stream; dump files, object storage, logs, APM, and backups need their own policies.
- **Disk alerts:** monitor both the repository directory, total active recordings/streams, and exported files.
- **Performance:** keep callbacks short, never hold unbounded data in heap, and prepare backpressure handling when consumers lag.
- **Resource closing:** use `try-with-resources` or application shutdown cleanup to avoid thread/resource leaks.
- **Controlled testing:** profiling/JFR overhead depends on enabled event types, thresholds, sampling, and event volume; do not assume setting retention means zero CPU/I/O cost.

In environments needing long-term retention, use a storage pipeline with proper lifecycle/retention rather than disabling all `RecordingStream` limits and letting the JVM retain data without bounds.

## 11. Common Mistakes and Fixes

### Mistake 1 — Thinking `setMaxAge(Duration.ofMinutes(5))` Makes the Stream Stop Automatically

False: that is **data retention age**, not total active runtime. Use lifecycle control mechanisms to close the stream when stopping is needed.

### Mistake 2 — Thinking `setMaxSize(0)` Means Storing Nothing

False: **0 means unlimited** per the Javadoc. Choose a positive byte count to cap storage; to stop collecting, change event/stream settings instead of using 0 as a stop flag.

### Mistake 3 — Thinking `setMaxAge(null)` Means Deleting All Data

False: `null` means **unlimited retention age**. If you do not want long-term retention, set a meaningful positive `Duration`.

### Mistake 4 — Passing Negative Numbers

`setMaxSize(-1)` and `setMaxAge(Duration.ofSeconds(-1))` throw `IllegalArgumentException`. Validate configuration; never use negative numbers as sentinels.

### Mistake 5 — Calling Setters After Closing the Stream

`stream.close(); stream.setMaxSize(1024);` raises `IllegalStateException`. Configure and adjust while the stream is still valid; after closing, create a new stream if needed.

### Mistake 6 — Assuming Byte Limit Is a Hard Disk Quota

JFR evicts by **chunk**, and the repository holds other data too. Do not rely on 16 MiB as an absolute system-wide limit; monitor total disk usage.

### Mistake 7 — Believing Retention Guarantees Zero Lost Callbacks

When consumers lag or load spikes, old data may be evicted before processing. Monitor, throttle event generation, or scale processing capacity instead of setting config once and forgetting it.

### Mistake 8 — Thinking Max Size Is an Event Count

`setMaxSize(10_000L)` specifies **10,000 bytes**, not 10,000 events. Event sizes vary and cannot be converted 1:1 into bytes.

### Mistake 9 — Confusing `Duration.ZERO` with Unlimited

For age, **`null` is the API value for “infinite”**. Do not mechanically apply size's `0` convention to age.

### Mistake 10 — Using `Recording.getMaxSize()` as if It Existed on `RecordingStream`

The two classes have different APIs. With `RecordingStream` on Java 17, track configuration parameters in the application; do not call a non-existent getter.

### Mistake 11 — Capping Only the Repository While Event Queues and Dump Files Grow Unbounded

`setMaxSize` does not automatically cap `List<RecordedEvent>`, queues, `diagnostics.jfr`, or APM systems. Each destination needs its own bounds/lifecycle.

### Mistake 12 — Not Closing the Stream

Streams can retain resources and keep running longer than intended. Use `try-with-resources`; for long-running apps, tie lifecycle to startup/shutdown and exception paths.

### Mistake 13 — Setting Retention Too Small and Concluding JFR Is Broken

If chunks are evicted before the consumer reads or dumps them, events can be missing. Test with sensible retention, verify the stream is active, measure throughput/latency, and check event configuration.

### Mistake 14 — Confusing `enable(...)` Selection with Retention

`enable("jdk.CPULoad")` decides which event types are collected; `setMaxAge` and `setMaxSize` decide how much data history is kept. The two groups affect different things yet are **both necessary** in observability design.

### Mistake 15 — Using Methods Only in Newer JDKs in a `--release 17` Project

Check the Javadoc for the exact compile target version, not just the installed JVM version. Code in this lesson using `startAsync()`, `close()`, `setMaxAge`, `setMaxSize`, and custom JFR `Event`s is all supported from Java 17.

## 12. Implementation and Testing Checklist

- [ ] At least one finite retention limit is set for long-running streams.
- [ ] `Duration` and byte values are chosen from operational goals, not left unlimited by default.
- [ ] Understood that `null` (age) and `0L` (size) mean **unlimited**, not disabled.
- [ ] All config values are validated and unit-converted accurately.
- [ ] No overflow-prone `int` multiplication when computing MiB/GiB.
- [ ] Limits are set **before `startAsync()` or `start()`**.
- [ ] Safe callbacks, error handling, and `close()` cleanup are in place.
- [ ] Event rates, processing times, and consumer lag signs are monitored.
- [ ] Internal queues/caches are bounded if callbacks forward events elsewhere.
- [ ] Tested under peak load, real JVMs, low-disk conditions, and rotation.
- [ ] No assumption of byte-exact or millisecond-exact retention.
- [ ] Exported `.jfr` dump files have separate access-control and deletion policies.
- [ ] No arbitrary inclusion of sensitive data in custom JFR events.
- [ ] Tests verify negative values and post-`close()` setters are rejected.
- [ ] Plan exists for when the stream cannot access the repository or JFR is unsupported.

## 13. Practice Exercises

1. **Basics:** Create a `RecordingStream` and configure retaining at most 2 minutes and 32 MiB. Write the corresponding `setMaxAge`/`setMaxSize` calls.
2. **Explanation:** If `setMaxAge(Duration.ofMinutes(5))` is set, does the stream close itself after 5 minutes? Why or why not?
3. **Special values:** Look up the meaning of `setMaxAge(null)` and `setMaxSize(0L)`. Why is misusing them dangerous in a continuous service?
4. **Unit math:** How many bytes is 64 MiB? Why should you write `64L * 1024 * 1024`?
5. **Both limits:** If the data generation rate is very high, is an event from 2 minutes ago guaranteed to still remain within 5-minute retention?
6. **Chunk eviction:** Explain why actual retention is not a byte-exact hard quota.
7. **Config errors:** Try `Duration.ofSeconds(-1)` and `setMaxSize(-1)` and name the exception.
8. **Lifecycle errors:** Close a stream and then call `setMaxAge(Duration.ofMinutes(1))`; name the exception.
9. **Callback:** Modify `RecordingStreamRetentionDemo` to only increment an `AtomicInteger` inside the callback, without assuming all 100 events arrive within a short deadline.
10. **Queue bounds:** If a callback pushes every `RecordedEvent` into an unbounded `ArrayList`, does `setMaxSize(16 MiB)` stop heap growth?
11. **Production:** Estimate bytes/s from real load, choose retention, and plan how to monitor signs of lost history.
12. **Dump:** Once `diagnostics.jfr` has been created, do the two setters automatically delete this file when its age expires?
13. **API comparison:** Name two practical differences between `Recording` and `RecordingStream`.
14. **Advanced:** Design an experiment generating fast event load while the consumer processes slowly; identify which metrics and outcomes to monitor.

**Guided answers:** (1) `Duration.ofMinutes(2)` and `32L * 1024 * 1024`; (2) no, retention differs from runtime duration; (3) both mean unlimited for their respective limit types; (4) 67,108,864 bytes; (5) not guaranteed if the size limit is hit first; (6) eviction operates by chunks; (7) `IllegalArgumentException`; (8) `IllegalStateException`; (9) callbacks are asynchronous; (10) no, application heap is a separate scope; (11) measure load instead of picking arbitrary fixed numbers; (12) no, dump files have their own lifecycle; (13) `Recording` controls snapshots/recordings while `RecordingStream` reads continuously via callbacks; (14) monitor callback throughput, lag, disk usage, retained history, and queue pressure.

## 14. Official Documentation Sources

- **Oracle Java SE 17 Javadoc — `jdk.jfr.consumer.RecordingStream`:** `setMaxAge(Duration)`, `setMaxSize(long)`, `startAsync()`, `dump(Path)`, validation exceptions, and infinite values: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- **Oracle Java SE 25 Javadoc — `RecordingStream`:** confirms retention APIs remain valid in modern JDKs: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- **Oracle Java SE 17 Javadoc — `jdk.jfr.Recording`:** comparison with traditional recordings and `getMaxAge`/`getMaxSize` getters: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html
- **Oracle Java SE 17 Javadoc — `jdk.jfr.Event`:** declaring and committing custom JFR events: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Event.html
- **OpenJDK JEP 349 — JFR Event Streaming:** origin of event streaming in Java 14: https://openjdk.org/jeps/349
- **Oracle JDK 14 Release Notes — JEP 349 JFR Event Streaming:** confirms event streaming capability introduced in Java 14: https://www.oracle.com/java/technologies/javase/14-relnote-issues.html

**Takeaway:** `setMaxAge(Duration)` retains recorded data by **time window**; `setMaxSize(long)` retains data by **bytes** and evicts old chunks as needed. `null` (age) and `0` (size) mean **unlimited**. Set appropriate retention **before starting**, and do not confuse it with heap limits, event counts, active runtime duration, or deletion policies for dump files.