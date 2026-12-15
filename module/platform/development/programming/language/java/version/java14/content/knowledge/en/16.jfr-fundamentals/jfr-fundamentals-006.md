# Period, Threshold, and Stack Trace in `EventSettings` of Java Flight Recorder (JFR)

## 1. Purpose and Nature of `EventSettings`

Java Flight Recorder (**JFR**) collects structured JVM and application events to analyze performance, latency, CPU load, I/O, memory allocation, and execution behavior. In Java, the **`jdk.jfr.EventSettings`** class configures **a single event type** for a *recording*, for example:

```java
import java.time.Duration;
import jdk.jfr.Recording;

try (Recording recording = new Recording()) {
    recording.enable("jdk.CPULoad")
            .withPeriod(Duration.ofSeconds(1));

    recording.enable("jdk.FileRead")
            .withThreshold(Duration.ofMillis(10))
            .withStackTrace();

    recording.start();
    // Execute the workload to observe...
    recording.stop();
}
```

**This is a short configuration example** and does not guarantee both event types will always appear: JFR must actually observe matching activity while the recording runs. A complete runnable program that emits custom events, runs, and reads back the `.jfr` file appears in Section 9.

The three core configuration options have **distinct** meanings:

| Setting | `EventSettings` API | Primary effect | Typical usage |
| --- | --- | --- | --- |
| **Period** | `withPeriod(Duration)` | Sets the requested interval for a **periodic event** | `jdk.CPULoad`, custom periodic events with registered hooks |
| **Threshold** | `withThreshold(Duration)`, `withoutThreshold()` | Records only events whose **duration meets the threshold** | Slow I/O, lock waits, custom duration events |
| **Stack trace** | `withStackTrace()`, `withoutStackTrace()` | Enables/disables capturing the call stack alongside the event | Investigating where `commit()` was called or slow behavior |

These settings balance **data detail** against **observation overhead**; they do **not** substitute for one another. A `20 ms` threshold does not turn an event into a 20 ms sampler; a `200 ms` period does not mean "only record events lasting over 200 ms."

**Current status:** `jdk.jfr` and `EventSettings` have existed since Java 9 and remain maintained in modern JDKs. Examples in this lesson are compiled and run with **JDK 17**, without preview APIs or deprecated JFR mechanisms. When studying within the Java 14 module, distinguish when related features were introduced from the stable APIs still used today.

## 2. Obtaining and Configuring `EventSettings`

There are two commonly used overloads on `Recording`:

```java
// By event name:
EventSettings a = recording.enable("jdk.CPULoad");

// By custom JFR event Class:
EventSettings b = recording.enable(MyEvent.class);
```

These two lines are an **illustrative snippet**, requiring an existing `recording` variable of type `Recording` and a class `MyEvent extends jdk.jfr.Event`. `enable(...)` both enables that event type for the recording and returns the configuration object for **that event type**.

`EventSettings` supports **method chaining**:

```java
recording.enable("jdk.FileRead")
        .withThreshold(Duration.ofMillis(10))
        .withStackTrace();
```

Each configuration method returns `EventSettings` for further chaining. You do not instantiate `new EventSettings()` yourself because it is an abstract class; obtain it from APIs such as `Recording.enable(...)`.

**Recommendation:** configure events **before** `recording.start()` to establish a consistent initial state and avoid changing settings mid-workload. Some settings can be changed while a recording is running, but data collected before and after the change may not be uniform.

### 2.1. Related methods

| Method | Meaning |
| --- | --- |
| `withPeriod(Duration.ofSeconds(1))` | Sets the interval for a periodic event type |
| `withThreshold(Duration.ofMillis(20))` | Requires duration of at least 20 ms for the event to qualify for recording |
| `withoutThreshold()` | Disables duration-threshold filtering; equivalent to `with("threshold", "0 s")` |
| `withStackTrace()` | Enables stack trace capture; equivalent to `with("stackTrace", "true")` |
| `withoutStackTrace()` | Disables stack trace capture; equivalent to `with("stackTrace", "false")` |
| `with(String name, String value)` | Sets a setting by string name/value, e.g., `with("period", "1 s")` |

For any given event type, which settings are **supported** depends on the event's metadata and kind. Do not arbitrarily attach `period` to a non-periodic event and expect the JVM to emit it on a schedule. Likewise, setting `stackTrace` does not generate stack traces for events that are disabled or never recorded.

## 3. `withPeriod(Duration)` — Interval of a *Periodic Event*

A **periodic event** is an event type that JFR requests to be emitted on a periodic cadence rather than only when application code executes a business action. Built-in example:

```java
recording.enable("jdk.CPULoad")
        .withPeriod(Duration.ofSeconds(1));
```

The goal is to collect CPU load roughly once per second. The `Duration` value here is the **configured interval**, not the execution duration of an event. `withPeriod` is only meaningful for **periodic event types supported by JFR**.

### 3.1. Configuring a custom application periodic event

For a custom JFR event, you typically need:

1. A class extending `Event` with an explicit event name (`@Name`).
2. A default `@Period("1 s")` annotation if desired.
3. A hook registered via `FlightRecorder.addPeriodicEvent(EventClass.class, Runnable)`. This hook creates and `commit()`s the event.
4. On `Recording`, calling `enable(...).withPeriod(...)` to override the default interval.

Condensed example (integrated in full in Section 9):

```java
@Name("demo.Tick")
@Period("1 s")
static class Tick extends Event {
    int sequence;
}

AtomicInteger counter = new AtomicInteger();

Runnable hook = () -> {
    Tick event = new Tick();
    event.sequence = counter.incrementAndGet();
    event.commit();
};

FlightRecorder.addPeriodicEvent(Tick.class, hook);

try (Recording recording = new Recording()) {
    recording.enable("demo.Tick")
            .withPeriod(Duration.ofMillis(200));
    recording.start();
    Thread.sleep(1100);
    recording.stop();
} finally {
    FlightRecorder.removePeriodicEvent(hook);
}
```

This condensed snippet **must reside inside a class with proper imports** and primarily illustrates configuration; Section 9 provides standalone runnable code.

**Meaning:**
- `@Period("1 s")` declares the **default value** for the periodic setting on type `Tick`.
- `withPeriod(Duration.ofMillis(200))` is the **recording setting**, targeting a 200 ms cadence.
- The hook must **return quickly**, avoiding heavy operations because it is invoked by JFR's scheduler and could stall other recording/diagnostic work.
- The actual event count **has no real-time guarantee**; it depends on runtime duration, JVM scheduling, system load, enabled status, and file flushing. Therefore, do not write unit tests asserting exactly 5 events when sleeping 1 second.

### 3.2. `period` can take special values

In addition to time intervals like `"200 ms"`, JFR metadata supports period values tied to **chunks** (recording segments), where `"everyChunk"` means emitting at least once per chunk as provided by the JFR mechanism. For example, some built-in JFR events use `everyChunk` or corresponding chunk phases.

It can be configured as a string for supporting types:

```java
recording.enable("jdk.ThreadAllocationStatistics")
        .with("period", "everyChunk");
```

**This is an illustrative configuration**: chunk frequency depends on data rotation/finalization and is not equivalent to `Duration.ofSeconds(...)` or a fixed timer. Do not use `everyChunk` to promise a specific events-per-second rate. For custom events, choose a period mode that matches how JFR registers hooks and the nature of the data.

## 4. `withThreshold(Duration)` — Filtering Events by Duration

A **duration event** has start/end timestamps and a measurable duration. For events with a threshold setting, `withThreshold(d)` filters out events whose `duration` is **shorter than `d`**; only events meeting or exceeding the threshold qualify to be recorded, provided other settings allow.

```java
recording.enable("jdk.FileRead")
        .withThreshold(Duration.ofMillis(10))
        .withStackTrace();
```

This example targets `FileRead` operations **taking roughly 10 ms or longer**, instead of recording every file read regardless of length. The threshold applies to the **event's duration**, not file size, byte count, or total recording length.

### 4.1. Custom event with `begin()`, `end()`, and `commit()`

```java
@Name("demo.Timed")
static class Timed extends Event {
    String label;
}

// Snippet inside a method after recording.start():
Timed slow = new Timed();
slow.label = "slow";
slow.begin();
Thread.sleep(80);
slow.end();
slow.commit();
```

If type `demo.Timed` is configured as:

```java
recording.enable("demo.Timed")
        .withThreshold(Duration.ofMillis(20))
        .withStackTrace();
```

then an event measuring roughly 80 ms **exceeds the 20 ms threshold** and can be recorded. If you emit an instant event via `new Timed().commit()` without wrapping work in `begin/end`, its duration is 0 and it is dropped by the 20 ms threshold.

**Note:** calling `Thread.sleep(80)` is an illustration of duration, not a precise benchmarking technique. In real analysis, inspect `RecordedEvent.getDuration()`, confirm the event is enabled, and verify how the event brackets the work.

### 4.2. `withoutThreshold()` does not mean disabling the event

```java
recording.enable("demo.NoStack")
        .withoutThreshold()
        .withoutStackTrace();
```

`withoutThreshold()` is equivalent to **`with("threshold", "0 s")`**, meaning **no duration-based filtering threshold is applied**. It is **not** equivalent to `Recording.disable(...)`. If the event type is enabled and `commit()` is called, an instant event can still be recorded.

The default `@Threshold` of a custom JFR event is `"0 ns"`, though a JFR configuration or code may alter it; for an explicit contract, configure it explicitly when needed.

### 4.3. Threshold and period are completely different

| Scenario | Behavior |
| --- | --- |
| Event takes 5 ms, threshold 20 ms | Event fails the duration filter |
| Event takes 80 ms, threshold 20 ms | Event passes threshold; still requires enabled and `commit()` |
| Periodic event with period 200 ms | JFR attempts to invoke the hook at the corresponding interval |
| Threshold 20 ms | **Does not** cause the event to be invoked every 20 ms |
| Period 200 ms | **Does not** automatically drop events shorter than 200 ms |
| Threshold 0 | No duration filter; other filters or limits may still apply |

Do not use `withThreshold(Duration.ZERO)` as a blanket default for every very high-frequency event. Recording more events increases data volume and collection overhead.

## 5. `withStackTrace()` and `withoutStackTrace()`

### 5.1. When stack traces are enabled

```java
recording.enable("demo.Timed")
        .withStackTrace();
```

This setting instructs JFR to capture the **call stack** for recorded events, if supported by the event type and runtime. For application events extending `jdk.jfr.Event`, the `@StackTrace` documentation states that the stack trace is captured **at the time `Event.commit()` is called**; it does not automatically capture the stack at `begin()` or the origin of earlier asynchronous operations.

When reading the `.jfr` file:

```java
RecordedEvent event = ...; // Event read from RecordingFile.
boolean hasStack = event.getStackTrace() != null;
```

`RecordedEvent.getStackTrace()` returns `null` if the event **has no stack trace**. When a trace is present, you can inspect `getFrames()` to examine relevant frames. Results depend on event type, runtime, and settings; do not unconditionally assume stack traces always contain frames in every environment.

### 5.2. When stack traces are disabled

```java
recording.enable("demo.NoStack")
        .withoutStackTrace();
```

Setting `stackTrace=false` reduces data volume and the cost of capturing/storing stacks on event types where the call stack is unnecessary. **The event can still be recorded** with its timestamp, duration, and defined data fields. In the tested example, `RecordedEvent.getStackTrace()` for `demo.NoStack` returns `null`.

### 5.3. Why not enable stack traces unconditionally?

- Each stack trace adds metadata to capture, process, transmit, and parse.
- Event frequency and stack depth affect data size; many short events with stack traces can cost more than a properly thresholded event set.
- In production, enable stack traces only for event types that aid root-cause investigation, and monitor actual overhead.
- Enabling stack traces **does not** guarantee finding the root cause; it is a snapshot of the call stack at the point the event was committed.

**Different from Java exception stack traces:** `withStackTrace` configures **JFR event** capture, not `Throwable.getStackTrace()` on Java exceptions in general.

## 6. Default Annotations and Per-Recording Overrides

**Event-type-level** annotations establish defaults:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Period;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;

@Name("demo.DatabaseRequest")
@Threshold("15 ms")
@StackTrace(true)
class DatabaseRequest extends Event {
    String operation;
}

@Name("demo.Tick")
@Period("1 s")
class Tick extends Event {
    int sequence;
}
```

These declarations are **separate class examples**; `Tick` still needs a periodic hook if JFR is to emit it periodically. `@Threshold` sets the **default** minimum duration; `@StackTrace` sets the **default** trace capture behavior; `@Period` sets the **default** period.

A recording can override them:

```java
try (Recording r = new Recording()) {
    r.enable("demo.DatabaseRequest")
            .withThreshold(Duration.ofMillis(30))
            .withoutStackTrace();

    r.enable("demo.Tick")
            .withPeriod(Duration.ofMillis(200));
}
```

Here, even though `@Threshold("15 ms")` and `@StackTrace(true)` are on the class, the recording explicitly uses a 30 ms threshold and `stackTrace=false`. For `demo.Tick`, a 200 ms period replaces the 1-second default.

**When a JVM runs multiple recordings concurrently**, the collection engine and effective settings can be influenced by how the JVM combines requirements across recordings; do not assume JFR creates an isolated event producer per recording at the source. Rely on actual data read from each recording, and test when tuning production settings.

### 6.1. Setting names used with `with(String, String)`

Standard names:

```java
eventSettings.with("period", "200 ms");
eventSettings.with("threshold", "20 ms");
eventSettings.with("stackTrace", "true");
eventSettings.with("stackTrace", "false");
```

These lines are **snippets** assuming a variable `eventSettings` of type `EventSettings`. Whenever convenience methods exist, prefer `withPeriod`, `withThreshold`, `withStackTrace`, and `withoutStackTrace` to avoid typos in names/units and improve clarity.

Other setting names may exist for specific events; inspect metadata via `EventType.getSettingDescriptors()` before relying on a non-standard setting name.

## 7. `Recording.getSettings()`, Event Names, and IDs

JFR provides:

```java
Map<String, String> settings = recording.getSettings();
```

In this `Map`, keys typically follow **`eventName#settingName`** or **`eventId#settingName`**, depending on which `Recording.enable(...)` overload you called. With the **String** overload:

```java
recording.enable("demo.Timed")
        .withThreshold(Duration.ofMillis(20));
```

you can look up `"demo.Timed#threshold"`; whereas the `Class` overload may use the **event type ID** in the key, such as `"1855#threshold"`. **Never hardcode event IDs**, because IDs are assigned at runtime and are not stable across runs.

`Duration` values may be normalized to nanosecond string units when stored as settings. On the tested JDK 17:

```text
demo.Tick#period       = 200000000 ns
demo.Timed#threshold   = 20000000 ns
demo.NoStack#stackTrace = false
```

This is an example representation when using `enable("demo...")`, **not a rigid output format to hard-parse across all JDKs**. To verify configuration, inspect the map and metadata on the target runtime, paying attention to which overload you invoked.

### Why is `getSettings()` insufficient to know events were emitted?

`getSettings()` only shows the **requested configuration**. A periodic event still may not appear if no hook is registered, the recording ran too briefly, the event is disabled, or the system did not emit it. A duration event may fail to meet the threshold or never call `commit()`. To verify what data actually exists in the file, use consumer APIs like `RecordingFile.readAllEvents(...)`.

## 8. Proper Workflow for Creating, Recording, and Reading JFR

1. **Identify the event type** to observe (e.g., built-in `jdk.CPULoad`, `jdk.FileRead`, or custom `demo.Timed`).
2. **Determine how it is emitted:** is it a periodic event with a hook, or a duration/instant event committed by code?
3. **Enable and configure** each type via `Recording.enable(...)` and `EventSettings` **before `start()`**.
4. **Start the recording** and run the workload; for custom duration events, call `begin()`, `end()`, `commit()`; for periodic events, the hook creates and commits per JFR's schedule.
5. **Stop the recording**, call `dump(Path)` to save a `.jfr` file if out-of-process analysis is needed.
6. **Read back** using `RecordingFile` or `jfr` / JDK Mission Control; check durations, stack traces, event counts, and filter conditions.
7. **Release resources** with `try-with-resources` for `Recording`, remove self-registered periodic hooks, and clean up temporary files if applicable.

In production, you can use built-in JFR templates (such as `default.jfc` or custom configurations) and toggle them dynamically according to diagnostic goals. Avoid copying demo code containing `Thread.sleep` as a general-purpose production collection template.

## 9. Complete, Verified Java 17+ Program

This example defines **three custom JFR event types** to independently verify **threshold**, **period**, and **stack trace**. Save as **`JfrEventSettingsDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Name;
import jdk.jfr.Period;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrEventSettingsDemo {
    @Name("demo.Timed")
    static class Timed extends Event {
        String label;
    }

    @Name("demo.NoStack")
    static class NoStack extends Event {
        String label;
    }

    @Name("demo.Tick")
    @Period("1 s")
    static class Tick extends Event {
        int sequence;
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger counter = new AtomicInteger();

        Runnable hook = () -> {
            Tick event = new Tick();
            event.sequence = counter.incrementAndGet();
            event.commit();
        };

        FlightRecorder.addPeriodicEvent(Tick.class, hook);
        Path path = Files.createTempFile("jfr-eventsettings-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.enable("demo.Timed")
                        .withThreshold(Duration.ofMillis(20))
                        .withStackTrace();

                recording.enable("demo.NoStack")
                        .withoutThreshold()
                        .withoutStackTrace();

                recording.enable("demo.Tick")
                        .withPeriod(Duration.ofMillis(200))
                        .withoutStackTrace();

                System.out.println("periodSetting=" +
                        recording.getSettings().get("demo.Tick#period"));
                System.out.println("thresholdSetting=" +
                        recording.getSettings().get("demo.Timed#threshold"));
                System.out.println("traceSetting=" +
                        recording.getSettings().get("demo.NoStack#stackTrace"));

                recording.start();

                Timed fast = new Timed();
                fast.label = "fast";
                fast.commit(); // Duration = 0, below 20 ms threshold.

                Timed slow = new Timed();
                slow.label = "slow";
                slow.begin();
                Thread.sleep(80);
                slow.end();
                slow.commit(); // Meets 20 ms threshold.

                NoStack brief = new NoStack();
                brief.label = "instant";
                brief.commit(); // No threshold.

                Thread.sleep(1100); // Allow periodic hook a chance to run.

                recording.stop();
                recording.dump(path);
            }

            List<RecordedEvent> events = RecordingFile.readAllEvents(path);

            long fast = events.stream()
                    .filter(e -> e.getEventType().getName().equals("demo.Timed"))
                    .filter(e -> e.getString("label").equals("fast"))
                    .count();

            List<RecordedEvent> slow = events.stream()
                    .filter(e -> e.getEventType().getName().equals("demo.Timed"))
                    .filter(e -> e.getString("label").equals("slow"))
                    .toList();

            List<RecordedEvent> noStack = events.stream()
                    .filter(e -> e.getEventType().getName().equals("demo.NoStack"))
                    .toList();

            List<RecordedEvent> ticks = events.stream()
                    .filter(e -> e.getEventType().getName().equals("demo.Tick"))
                    .toList();

            System.out.println("fastRecorded=" + (fast > 0));
            System.out.println("slowRecorded=" + (slow.size() == 1));
            System.out.println("slowHasStack=" +
                    (slow.size() == 1 && slow.get(0).getStackTrace() != null));
            System.out.println("noStackRecorded=" + (noStack.size() == 1));
            System.out.println("noStackHasStack=" +
                    (!noStack.isEmpty() && noStack.get(0).getStackTrace() != null));
            System.out.println("periodicRecorded=" + (!ticks.isEmpty()));
            System.out.println("periodicHasStack=" +
                    (!ticks.isEmpty() && ticks.get(0).getStackTrace() != null));
        } finally {
            FlightRecorder.removePeriodicEvent(hook);
            Files.deleteIfExists(path);
        }
    }
}
```

Compile and run with a JDK that includes JFR (standard JDK 17+):

```bash
javac --release 17 JfrEventSettingsDemo.java
java JfrEventSettingsDemo
```

Verified result on JDK 17:

```text
periodSetting=200000000 ns
thresholdSetting=20000000 ns
traceSetting=false
fastRecorded=false
slowRecorded=true
slowHasStack=true
noStackRecorded=true
noStackHasStack=false
periodicRecorded=true
periodicHasStack=false
```

**Explanation of the 10 lines:**

1. `periodSetting=200000000 ns`: 200 ms is represented as 200 million nanoseconds in the settings map of the tested JDK.
2. `thresholdSetting=20000000 ns`: the 20 ms threshold is stored as 20 million nanoseconds.
3. `traceSetting=false`: `demo.NoStack` is configured not to store stack traces.
4. `fastRecorded=false`: the `fast` event did not call `begin/end`, so its duration is 0 and it is **dropped by the 20 ms threshold**.
5. `slowRecorded=true`: the `slow` event slept 80 ms, exceeded the threshold, and was recorded.
6. `slowHasStack=true`: `demo.Timed` has `withStackTrace()`; the recorded event includes a stack trace.
7. `noStackRecorded=true`: `withoutThreshold()` allows the instant `demo.NoStack` event to be recorded.
8. `noStackHasStack=false`: `withoutStackTrace()` causes `getStackTrace()` to return `null` for that event.
9. `periodicRecorded=true`: `demo.Tick`'s hook was invoked by JFR during the recording window and events were recorded.
10. `periodicHasStack=false`: the hook emitted events, while `demo.Tick` was configured not to capture stack traces.

**Example stability:** these lines reflect the verified test run. Exact periodic event counts, settings map formatting/units, or whether events fire during an extremely short recording can vary across JDKs and OS scheduling; therefore the code checks only **that at least one tick occurred**, without asserting an exact tick count. If the environment is heavily loaded or JFR is unavailable, extend observation time or inspect the JDK setup rather than treating exact counts as an API guarantee.

## 10. Common Misconceptions and Mistakes

### Mistake A — Treating `period` as a duration filter

`withPeriod(Duration.ofMillis(200))` does **not** mean "only save events at least 200 ms long." It sets the cadence for **periodic** event types. To filter slow events, use `withThreshold` on types supporting duration/threshold settings.

### Mistake B — Treating `threshold` as a sampler

`withThreshold(Duration.ofMillis(20))` does **not** ask JFR to emit an event every 20 ms. It only filters out events shorter than 20 ms. If an event is never created or committed, a threshold does nothing by itself.

### Mistake C — Setting period on a custom event but forgetting the hook

`@Period("1 s")` and `withPeriod(...)` do not execute application logic automatically. A custom periodic event must register `FlightRecorder.addPeriodicEvent` with a `Runnable` that **creates and commits the event**. Remember to unregister the hook via `removePeriodicEvent` when no longer needed.

### Mistake D — Thinking `withoutStackTrace()` disables the event completely

`withoutStackTrace()` only disables stack trace capture, **not** other event data. For example, `demo.NoStack` is still recorded when `withoutThreshold()` and `commit()` are used. To disable an event type completely, use `Recording.disable(...)`.

### Mistake E — Thinking `withoutThreshold()` means collecting no events

False. It sets `threshold = 0`, removing the duration filter, which can **increase** the number of recorded events. Whether events are created, enabled, and pass other conditions still matters.

### Mistake F — Configuring `stackTrace` yet seeing no stack

Check: is the event type enabled? Was it committed and did it pass the threshold? Did the recording run and dump successfully? Does the event type/runtime support stack traces? `RecordedEvent.getStackTrace()` can return `null` when absent, so never call `getFrames()` without a null check.

### Mistake G — Using `Recording.getSettings()` to infer guaranteed event counts

The settings map describes **configured values**, not actual recorded event counts. You must read the recording via `RecordingFile`, `jfr print`, or a supported tool to know which events were actually captured.

### Mistake H — Hardcoding event IDs in settings keys

`Recording.enable(MyEvent.class)` may produce keys using the **event type ID** in `getSettings()`. IDs are not stable names; for readability, use `enable("demo.Timed")` with `@Name` and read the exact key returned by the system.

### Mistake I — Enabling threshold 0 and stack traces for every event

Every short event may be recorded, and stack capture can raise overhead. Select event types fitting the problem, set thresholds/periods carefully, inspect real data, and tune accordingly. Test on a representative workload before applying to production.

### Mistake J — Relying on strict ordering or exact counts of periodic events

JFR may adjust sampling schedules and chunk writing depending on the environment; do not write tests requiring exactly **N** events for a fixed period and fixed runtime. Tests should verify applied settings, event presence, and field correctness, using sufficiently long windows where needed.

## 11. Self-Check Questions

**Question 1.** Which methods configure `jdk.CPULoad` to sample roughly every 1 second and `jdk.FileRead` to record only operations slower than a 10 ms threshold?

**Answer:** `recording.enable("jdk.CPULoad").withPeriod(Duration.ofSeconds(1))` and `recording.enable("jdk.FileRead").withThreshold(Duration.ofMillis(10))`; add `withStackTrace()` on file read when call-site investigation is needed.

**Question 2.** Why is an instant event with duration 0 not recorded under a 20 ms threshold, yet can be recorded after `withoutThreshold()`?

**Answer:** `withThreshold(20 ms)` drops events under 20 ms. `withoutThreshold()` sets the threshold to 0, so an instant event passes the duration filter as long as it is enabled and committed.

**Question 3.** Does `withStackTrace()` force the JVM to capture all Java exception stack traces?

**Answer:** No. It enables stack traces for the **configured JFR event type**, not `Throwable` in general.

**Question 4.** Why is `@Period("1 s")` insufficient for a custom event to appear every second?

**Answer:** Because a **periodic hook** must also be registered via `FlightRecorder.addPeriodicEvent` to emit/commit the event. `@Period` specifies the requested interval, not data generation logic.

**Question 5.** Why is `r.enable("demo.Timed").withThreshold(...)` usually easier to inspect in `r.getSettings()` than `r.enable(Timed.class)`?

**Answer:** The String overload can produce keys like `demo.Timed#threshold`, whereas the Class overload may use the event ID in the key. IDs are not stable across runs.

**Question 6.** Does `recording.enable("demo.NoStack").withoutStackTrace()` prevent code from calling `new NoStack().commit()`?

**Answer:** No. `commit()` still runs; if the event is enabled and qualifies, the event data is recorded without a stack trace.

**Question 7.** If `period=200 ms`, are you guaranteed exactly 5 events after 1 second?

**Answer:** No. It is a cadence configuration, not a real-time guarantee; JVM scheduling and recording lifecycle can affect event counts.

**Question 8.** Which API reads stack traces from a `.jfr` file, and what guard is needed?

**Answer:** `RecordingFile.readAllEvents(path)` returns `RecordedEvent` instances; call `event.getStackTrace()` and check `!= null` before accessing `getFrames()`.

## 12. Practical Implementation Checklist

- [ ] Determine whether the target event is **periodic**, **duration**, or **instant**; do not apply the wrong setting kind.
- [ ] Obtain `EventSettings` from `Recording.enable(String/Class)` and use clear method chaining.
- [ ] Configure settings **before `Recording.start()`** whenever possible.
- [ ] For periodic events: set `withPeriod(Duration)` and ensure a hook is registered for custom events.
- [ ] For duration events: pick an appropriate `withThreshold(Duration)`; understand `withoutThreshold` means threshold 0.
- [ ] Enable `withStackTrace` when call-site investigation is needed; disable with `withoutStackTrace` when overhead is unjustified.
- [ ] To set defaults on an event class, use `@Period`/`@Threshold`/`@StackTrace`; recording settings can override them.
- [ ] Do not hardcode JFR event IDs in `getSettings()`; read the name/ID provided by the runtime.
- [ ] Distinguish **configuration** from **actual recorded data**; read the `.jfr` file to verify duration, trace, and periodic events.
- [ ] Ensure `Recording` is closed, periodic hooks are removed, and JFR files are protected appropriately because they may contain sensitive technical data.
- [ ] Avoid rigid quantitative assertions on periodic event counts or exact settings formatting/units across all JDKs.
- [ ] Measure overhead under realistic workloads; never enable threshold 0 + stack traces on all high-frequency events by default.

## 13. Applicable Official Documentation

1. [Oracle Java SE 25 — `jdk.jfr.EventSettings`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withPeriod`, `withThreshold`, `withoutThreshold`, `withStackTrace`, `withoutStackTrace`, and `with` APIs.
2. [Oracle Java SE 25 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): `enable`/`disable`, `start`, `stop`, `dump`, `getSettings`.
3. [Oracle Java SE 25 — `jdk.jfr.Period`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Period.html): default period, periodic hooks, and `everyChunk`.
4. [Oracle Java SE 25 — `jdk.jfr.Threshold`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Threshold.html): default duration threshold and setting name.
5. [Oracle Java SE 25 — `jdk.jfr.StackTrace`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/StackTrace.html): `stackTrace` setting and stack capture at `Event.commit()`.
6. [Oracle Java SE 25 — `jdk.jfr.FlightRecorder`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html): `addPeriodicEvent` and `removePeriodicEvent`.
7. [Oracle Java SE 25 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getDuration()`, `getStackTrace()`, and recorded event metadata.