# Testing Missing JFR Events Due to Configuration, Thresholds, or Observation Timing

## 1. Problem: Not Seeing an Event Does Not Mean the App Never Emitted It

In **Java Flight Recorder (JFR)**, an event may have been produced by the application yet **not appear in analysis output**. Causes go beyond event-emitting code: the recording may not be running, the event type may be disabled, duration may fall short of the threshold, the event may never have called `commit()`, the time range may be too narrow, the callback may filter on the wrong name, the stream may not have started, or the file being read may not be the newly dumped file.

To test properly, separate **two layers**:

1. **Recording layer (*production/recording*)**: Did the JVM create and save the event into the recording? Check `Recording` state, `enabled` setting, `threshold`, `period` mechanics for periodic events, `commit()` timing, and retained data range.
2. **Reading layer (*consumption/observation*)**: Does the event exist in the `.jfr` file while being excluded from what we inspect? Check `EventStream.openFile`, `onEvent`, `setStartTime`, `setEndTime`, `start`/`startAsync`, event name, flush timing, and the exact source file.

**Testing principle:** seeing no callback **does not mean** the event is absent from the file; seeing `event.isEnabled() == true` **does not mean** the event will pass the threshold; setting `withPeriod` also **does not guarantee** an exact emission count within a short interval.

This lesson uses **stable JFR APIs still applicable in modern Java**, compiled with **Java 17+**. Event Streaming appeared in JDK 14 (JEP 349), though examples here use no preview features, internal APIs, or legacy mechanisms.

## 2. Map of Points Where an Event Can "Disappear"

```text
Application wants to record an event
          │
          ▼
[1] Is the Recording running?
    ├─ No → event is not recorded into that recording
    └─ Yes
          │
          ▼
[2] Is the event type enabled?
    ├─ No → not recorded
    └─ Yes
          │
          ▼
[3] Was the event committed and did it pass filters?
    ├─ Not committed / duration below threshold → not recorded
    └─ Yes
          │
          ▼
[4] Is the event in retained/dumped data?
    ├─ No → absent from the analyzed file
    └─ Yes → event exists in .jfr
          │
          ▼
[5] Is the file/stream reading the right source?
    ├─ No → expected event cannot be observed
    └─ Yes
          │
          ▼
[6] Wrong name filter or time window?
    ├─ Yes → callback misses event even though file has it
    └─ No
          │
          ▼
[7] Stream started, finished processing, not closed early?
    ├─ No → incomplete processing or no callbacks
    └─ Yes → consumer receives event
```

This diagram is a **diagnostic workflow**, not an exact sequence of every internal JVM filter. Other factors such as multiple concurrent recordings, file corruption, out-of-disk conditions, event metadata, storage levels, or callback code itself can also affect outcomes.

**How to prove the cause:** construct **a control event expected to be present** and an event **intentionally filtered out**. Read the file with minimal filters first, then add observation conditions to pinpoint which layer dropped the event.

## 3. Setting Up a Repeatable Baseline

Suppose we use three custom-defined event types:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;

@Name("demo.Work")
class Work extends Event {
    String label;
}

@Name("demo.Marker")
class Marker extends Event {
    String label;
}

@Name("demo.Hidden")
class Hidden extends Event {
    String label;
}
```

These are **illustrative declarations**, not a standalone runnable file; the full classes, recording lifecycle, and tests appear in section 10.

Baseline goals:

- `demo.Work`: one task **faster than the threshold** is dropped; one task **longer than the threshold** is recorded.
- `demo.Marker`: two instant events emitted **while the recording is running**; events before `start()` and after `stop()` do not belong to that recording.
- `demo.Hidden`: type is `disable`d; even calling `commit()` will not make it appear in the recording.
- When reading the file, a callback using exact name `demo.Marker` sees two markers; a callback using misspelled `demo.Makr` sees 0; `setStartTime(...)` placed between the two markers retains only the later marker.

This test suite generates **deterministic source data**, making it easy to distinguish recorder omissions from consumer omissions. Do not use a built-in event like `jdk.CPULoad` as your sole test if JVM activity varies across environments.

## 4. Missing Because Recording Has Not Started or Already Stopped

### 4.1. `Recording.start()` and `Recording.stop()` define the collection span

```java
try (Recording recording = new Recording()) {
    recording.enable("demo.Marker").withoutThreshold();

    // Events committed before this point do not belong to the recording.
    recording.start();

    // Events committed while the recording runs can be collected.

    recording.stop();
    // Events committed after this point do not belong to the stopped recording.
}
```

An `Event.commit()` can be recorded into JFR only when runtime conditions permit, requiring at least one running recording with the event type enabled. In an example with **only one recording**, `new Marker().isEnabled()` returns `false` before `start()` and after `stop()`, while inside the active span it can return `true`.

**Note on multiple recordings:** `Event.isEnabled()` queries the effective state in the **JVM**: it can return `true` if another recording is still running and enables that event type. Thus, when testing why one specific recording lacks an event, isolate recordings or check each recording's settings; do not rely on a single `isEnabled()` call as absolute proof about one file's contents.

### 4.2. Explicitly mark timeline milestones

| Action | Meaning when testing a single recording |
| --- | --- |
| `event.commit()` before `recording.start()` | Cannot be collected into a recording that has not started |
| `event.commit()` after `recording.start()` and before `stop()` | Eligible to be recorded if enabled, above threshold, and other conditions hold |
| `event.commit()` after `recording.stop()` | Does not belong to the stopped recording |
| `recording.dump(path)` after `stop()` | Exports collected/retained data into a JFR file |
| `recording.getStartTime()` and `getStopTime()` | Helps identify recording bounds, though does not replace inspecting individual event timestamps |

**Do not infer from file creation time:** a `.jfr` file can be dumped after events occurred. File metadata or modification timestamps do not prove when individual events took place.

### 4.3. `commit()` does not mean "guaranteed to be in the file"

Even when an event is created during an active recording, it may still be absent because the type was not enabled, duration fell below threshold, other JFR conditions applied, or retention evicted it. Check both **settings** and the **dumped file**, not merely constructor call counts.

## 5. Missing Due to `enabled`: Event Type Disabled or Wrong Name

Enabling and disabling event types on a recording:

```java
try (Recording recording = new Recording()) {
    recording.enable("demo.Work");
    recording.disable("demo.Hidden");

    recording.start();
    // Emit events here.
    recording.stop();
}
```

`recording.disable("demo.Hidden")` marks that event type as disabled for this recording; `new Hidden().commit()` remains a valid Java call, yet **will not cause the event to appear in the recording where it was disabled**.

### 5.1. Checking settings by event name

```java
String enabled = recording.getSettings().get("demo.Work#enabled");
String threshold = recording.getSettings().get("demo.Work#threshold");
```

This is a **snippet in a scope having variable `recording`**. When using `enable("event-name")`/`disable("event-name")`, `Recording.getSettings()` contains keys of the form `eventName#settingName` for configured settings. If you use the `enable(MyEvent.class)` overload, the runtime may use an **event ID** instead of the name in the key. Do not hardcode that ID or assume the map displays every default setting not explicitly configured.

In real bugs, cross-check:

- `@Name("demo.Work")` on the event declaration class.
- The string passed to `Recording.enable("demo.Work")`.
- The string passed to `EventStream.onEvent("demo.Work", callback)`.
- `EventType.getName()` of events **actually inside the file**.

A typo `"demo.Makr"` instead of `"demo.Marker"` causes the misnamed callback to receive **0** events, **even though the file contains `demo.Marker` events**. That is an **observation** bug, not a recording bug.

### 5.2. `isEnabled()` and `shouldCommit()` are not equivalent

`jdk.jfr.Event` provides two checks:

| API | Meaning | What it does **NOT** prove |
| --- | --- | --- |
| `event.isEnabled()` | A running recording and `enabled` setting allow recording this event type at the JVM level | Does not prove duration exceeded threshold or that `commit()` was called |
| `event.shouldCommit()` | The event satisfies effective enabled state and duration threshold | Does not prove the final file being read is the right file or already contains the event |
| `event.commit()` | Requests writing the event data to JFR | Does not guarantee the event appears in every recording or every consumer window |

**Note:** `shouldCommit()` reflects the effective threshold across **running recordings** (the minimum threshold when multiple matching recordings exist), not necessarily the exact threshold of **one target file** if concurrent recordings differ. To test one recording accurately, isolate concurrent recordings and inspect dumped data.

### 5.3. Event never called `commit()`

```java
Work work = new Work();
work.label = "notCommitted";
// Missing work.commit();
```

Merely constructing an event object or calling `begin()/end()` without **`commit()`** is insufficient to record a custom event. Conversely, `commit()` can automatically end duration if `begin()` was called without `end()`, per `jdk.jfr.Event`'s contract. Do not treat object instantiation as proof an event was emitted.

## 6. Missing Due to `threshold`: Event Was Too Short

`EventSettings.withThreshold(Duration)` sets the **minimum** duration required for an event to qualify for recording. Example:

```java
recording.enable("demo.Work")
        .withThreshold(Duration.ofMillis(30));
```

In a test, you can create two cases:

```java
Work quick = new Work();
quick.label = "short";
quick.commit(); // Duration = 0, below the 30 ms threshold.

Work slow = new Work();
slow.label = "long";
slow.begin();
Thread.sleep(100);
slow.end();
slow.commit(); // Duration > 30 ms in normal test environments.
```

In the example above, `quick` is dropped because its duration is below threshold. `slow` is measured between `begin()` and `end()` and exceeds the threshold, so it qualifies for recording. While debugging, **`quick.isEnabled() == true` can still occur**, because `enabled` and `threshold` check two distinct properties.

For `slow`, you can check **after `end()` but before `commit()`**:

```java
boolean allowed = slow.shouldCommit();
```

With a running recording, enabled type, and 30 ms threshold, `allowed` will be `true` once the measured duration reaches the threshold.

### 6.1. What does `withoutThreshold()` do?

```java
recording.enable("demo.Marker").withoutThreshold();
```

This is equivalent to setting threshold to 0, so **instant events** of `demo.Marker` with duration 0 are not filtered out by a positive threshold. It does **not** force the recorder to capture every event regardless of enabled state, retention, or observation timing.

### 6.2. How should thresholds be tested?

- A **0-duration** event against a positive threshold is a clear negative test case.
- An event whose duration exceeds the threshold by a **wide margin** is a clear positive case; do not test exactly 30 ms against a 30 ms threshold due to scheduling/timing jitter.
- When genuinely testing boundary behavior at nanosecond/microsecond precision, inspect `RecordedEvent.getDuration()` or use specialized tools rather than inferring from absolute `Thread.sleep` durations.
- `withThreshold(Duration.ZERO)` or `withoutThreshold()` is useful for **disabling duration filtering in diagnostic tests**, yet can add data volume/overhead in production.

**Mental formula:** **period ≠ threshold**. `withPeriod` applies to periodic event types; `withThreshold` filters by duration. Switching to `withPeriod(Duration.ofMillis(30))` does not mean "only record tasks slower than 30 ms."

## 7. Missing Due to Emission Timing and Observation Window Length

At least **three time windows** must be distinguished:

1. **Recording window**: from `Recording.start()` to `Recording.stop()`, subject to retention and collection conditions.
2. **Event creation/commit time**: custom events must actually execute while the recording is active and satisfy settings.
3. **Reading window**: when consumers call `EventStream.setStartTime(Instant)`/`setEndTime(Instant)` or when a live stream tracks only newly arriving data.

### 7.1. A file contains events, yet the filter displays only later ones

Suppose we emit two markers:

```java
mark("first");
Thread.sleep(30);
Instant cutoff = Instant.now();
Thread.sleep(30);
mark("second");
```

These calls run while the recording is active, and `mark(...)` commits a custom `Marker`. `cutoff` is captured **after the first marker and before the second marker**.

When reading the entire file:

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.Marker", event ->
            System.out.println(event.getString("label")));
    stream.start();
}
```

We see **first** and **second**. However, when setting a time filter:

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.setStartTime(cutoff);

    stream.onEvent("demo.Marker", event ->
            System.out.println(event.getString("label")));
    stream.start();
}
```

Only marker **second** appears. Event **first** is still inside the file! This is a textbook **consumer-side omission**.

Both are **snippets**; the complete program with `mark`/`cutoff`/`file` and exact outputs is in section 10.

### 7.2. `setEndTime(Instant)` can also exclude newer data

`setEndTime` sets the stream window's end bound. If the bound is too early, events occurring afterward are not dispatched. Configure `setStartTime`/`setEndTime` **before** `start()` or `startAsync()`.

When diagnosing failing tests, record:
- The stream's `startTime` and `endTime` bounds;
- Actual `getStartTime()`/`getEndTime()` of the `RecordedEvent`s;
- Timezone **only at the presentation layer**; `Instant` is an absolute timeline point;
- The actual file source and recording, not confusing them with when the file was dumped.

Do not place test boundaries razor-close together, because timestamp reads and event execution across threads have measurement/scheduling jitter; use **clear margins** and inspect actual recorded data.

### 7.3. `EventStream.openRepository()` differs from `openFile()`

- `EventStream.openFile(file)` starts reading from the **first event in the file** by default, suitable for offline testing.
- `EventStream.openRepository()` starts by default from the **next flushed event** in the JVM's JFR repository. Opening the stream **after events have already occurred** may miss them unless an appropriate start time is set.
- `RecordingStream` manages its own recording and observes during its active lifecycle; ensure the stream has started/is ready before the workload emits events.

Therefore, when suspecting **missed events due to late listener registration**, read a **complete dumped file** with `openFile`/`RecordingFile` before concluding the recorder failed to emit events.

## 8. `period` and Periodic Events: Missing Because Observation Was Too Short

For a built-in periodic event (such as `jdk.CPULoad`):

```java
recording.enable("jdk.CPULoad")
        .withPeriod(Duration.ofSeconds(1));
```

This configuration requests an approximate 1-second period for the periodic event type; it **does not guarantee** exactly one event every 1 second across all runtimes and loads.

If the recording runs for only **100 ms**, a test requiring `jdk.CPULoad` to appear is unreliable: the scheduled emission or flush may not have occurred yet.

For **custom periodic events**, an emission hook must be registered:

```java
@Name("demo.Tick")
@jdk.jfr.Period("1 s")
class Tick extends Event {
    int sequence;
}
```

`@Period` or `withPeriod` **does not automatically run your constructor/commit**. You need `FlightRecorder.addPeriodicEvent(Tick.class, hook)` to instantiate and commit the event inside the hook, and remove the hook when no longer needed.

When testing periodic event types:
- Give the stream/recording an **observation window long enough** relative to the period.
- Verify the event type is enabled and the hook is registered (for custom events).
- Do not assert exactly `N` events in `N × period`; assert **at least one event** or suitable statistical criteria.
- Do not confuse `period` events with duration events and apply invalid threshold semantics.

### 8.1. Streaming/buffering/flushing is not "lost events"

JFR can collect data and **flush in batches/chunks** before consumers see it. In `EventStream`, `onFlush(Runnable)` indicates a batch finished dispatching; it is not an event-generation mechanism. A live stream that has not flushed or reached a batch boundary may temporarily see no data, while a post-stop/dumped file still contains it.

When checking, separate:
- Is the event in the complete recording/file?
- Does the live consumer receive it after a flush?
- Has the async handler finished processing before checking result variables?

Never assume "waiting 100 ms is enough"; that depends on period, flush, environment, and workload.

## 9. Distinguishing Missing Events at the Recorder vs. Missing Callbacks at the Consumer

| Observation | Possible explanation | How to verify |
| --- | --- | --- |
| `isEnabled() == false` | No matching recording is running or event type is not enabled | Check `Recording.getState()`, `getSettings()`, event name |
| `isEnabled() == true` yet `shouldCommit() == false` | Duration did not reach threshold | Measure `begin/end`, inspect threshold, test `withoutThreshold` |
| Event never called `commit()` | Object created without requesting recording | Add `commit()` at the right place, compare counts |
| Events before start / after stop absent | Outside the recording window | Record start/stop bounds, place control events inside window |
| `RecordingFile.readAllEvents` lacks target event | Event was not recorded/retained in this file | Check enabled, threshold, source file, retention |
| `RecordingFile` has event yet callback sees none | Wrong event name, time filter, or stream lifecycle | Use catch-all callback, drop time filters, check start/close |
| Filter from cutoff sees only second event | First event is older than reading window | Remove `setStartTime` or adjust cutoff |
| Periodic event has 0 records | Missing hook, period not elapsed, disabled, or too short | Increase observation window and check period/hook |
| Live stream does not see it immediately | Not flushed yet, or stream not ready / closed early | Read dumped file after stop; `awaitTermination` if async |
| File has data yet event name mismatches | `onEvent("wrongName", ...)` does not match | Compare actual `EventType.getName()` from data |

`RecordingFile.readAllEvents(path)` loads **all** events from the file into a list; handy for small test files, though for large files read incrementally with `RecordingFile` or `EventStream` to avoid heavy memory usage.

### 9.1. Concise diagnostic sequence

**Check the recorder first:** enable the event type by exact name, ensure `start` precedes emission, set threshold 0 for instant events or sufficiently long duration for slow events, call `commit`, `stop`, then `dump`. Read the file without time filters and count events by **`EventType.getName()`**.

**Check the consumer second:** if the file contains events yet callbacks count 0, inspect the `onEvent` name, `setStartTime`/`setEndTime`, `start()`/`startAsync()`, `awaitTermination()`, and `onError`. Do not tweak recorder settings when the real issue is a consumer read filter.

## 10. Complete Java 17+ Program: Reproducing Three Causes of Missing Events

The example creates and verifies simultaneously:

- **Configuration:** `demo.Hidden` is disabled → absent from file.
- **Threshold:** `demo.Work` has a 30 ms threshold → instant event `short` is dropped, duration event `long` is recorded.
- **Recording timing:** `beforeStart` and `afterStop` are outside the recording.
- **Reading timing:** the file has both markers `first`/`second`, yet `setStartTime(cutoff)` delivers only `second`.
- **Misspelled name filter:** callback `"demo.Makr"` receives 0 events even though the file has `demo.Marker`.

Save the file as **`JfrMissingEventsDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;

public class JfrMissingEventsDemo {
    @Name("demo.Work")
    static class Work extends Event { String label; }

    @Name("demo.Marker")
    static class Marker extends Event { String label; }

    @Name("demo.Hidden")
    static class Hidden extends Event { String label; }

    static void mark(String label) {
        Marker event = new Marker();
        event.label = label;
        event.commit();
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("missing-events-", ".jfr");
        try {
            boolean beforeEnabled = new Marker().isEnabled();
            boolean afterEnabled;
            Instant cutoff;
            boolean fastAllowed;
            boolean slowAllowed;
            boolean hiddenEnabled;

            try (Recording recording = new Recording()) {
                recording.enable("demo.Work")
                        .withThreshold(Duration.ofMillis(30));
                recording.enable("demo.Marker")
                        .withoutThreshold();
                recording.disable("demo.Hidden");

                mark("beforeStart"); // Absent from this recording.
                recording.start();

                hiddenEnabled = new Hidden().isEnabled();
                Hidden hidden = new Hidden();
                hidden.label = "hidden";
                hidden.commit();

                Work shortWork = new Work();
                shortWork.label = "short";
                shortWork.commit();
                fastAllowed = shortWork.shouldCommit();

                Work longWork = new Work();
                longWork.label = "long";
                longWork.begin();
                Thread.sleep(100);
                longWork.end();
                slowAllowed = longWork.shouldCommit();
                longWork.commit();

                mark("first");
                Thread.sleep(30);
                cutoff = Instant.now();
                Thread.sleep(30);
                mark("second");

                recording.stop();
                mark("afterStop"); // Absent from the stopped recording.
                afterEnabled = new Marker().isEnabled();
                recording.dump(file);
            }

            List<String> workLabels = new ArrayList<>();
            List<String> markerLabels = new ArrayList<>();
            List<String> incorrectCallback = new ArrayList<>();

            try (EventStream stream = EventStream.openFile(file)) {
                stream.onEvent("demo.Work",
                        e -> workLabels.add(e.getString("label")));
                stream.onEvent("demo.Marker",
                        e -> markerLabels.add(e.getString("label")));
                stream.onEvent("demo.Makr",
                        e -> incorrectCallback.add(e.getString("label")));
                stream.start();
            }

            List<String> filtered = new ArrayList<>();
            try (EventStream stream = EventStream.openFile(file)) {
                stream.setStartTime(cutoff);
                stream.onEvent("demo.Marker",
                        e -> filtered.add(e.getString("label")));
                stream.start();
            }

            System.out.println("beforeEnabled=" + beforeEnabled);
            System.out.println("hiddenEnabled=" + hiddenEnabled);
            System.out.println("afterEnabled=" + afterEnabled);
            System.out.println("shortShouldCommit=" + fastAllowed);
            System.out.println("longShouldCommit=" + slowAllowed);
            System.out.println("work=" + workLabels);
            System.out.println("markers=" + markerLabels);
            System.out.println("badNameEvents=" + incorrectCallback.size());
            System.out.println("afterCutoff=" + filtered);
            System.out.println("fileValid=" + (Files.size(file) > 0));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

### 10.1. Compile and run

```bash
javac --release 17 JfrMissingEventsDemo.java
java JfrMissingEventsDemo
```

**Verified stdout (run twice on JDK 17):**

```text
beforeEnabled=false
hiddenEnabled=false
afterEnabled=false
shortShouldCommit=false
longShouldCommit=true
work=[long]
markers=[first, second]
badNameEvents=0
afterCutoff=[second]
fileValid=true
```

### 10.2. Reading each line to identify causes

| Result | Practical meaning |
| --- | --- |
| `beforeEnabled=false` | Before recording start, no other recording in the test environment is collecting `Marker` events |
| `hiddenEnabled=false` | `Hidden` is `disable`d in the active recording |
| `afterEnabled=false` | After stop, no other recording enables `Marker` in the test environment |
| `shortShouldCommit=false` | Instant event `Work` with duration 0 is filtered by the 30 ms threshold |
| `longShouldCommit=true` | Work duration ~100 ms exceeds the 30 ms threshold |
| `work=[long]` | File contains duration event `long`, **not** `short` |
| `markers=[first, second]` | File contains both markers committed within the recording window |
| `badNameEvents=0` | Callback uses non-existent name `demo.Makr`, not a recorder bug |
| `afterCutoff=[second]` | Consumer applied `setStartTime`, so it misses `first` even though the file has it |
| `fileValid=true` | Dumped file is non-empty; successful stream reading also indicates it is a valid JFR file for the test |

**Why are `beforeStart`/`afterStop` absent?** They were invoked outside the single recording's lifecycle. If another concurrent recording captures `demo.Marker`, results must be interpreted in a multi-recording context; the example assumes **only the program's own recording exists**.

**Why is `hidden` absent?** `recording.disable("demo.Hidden")` excludes that event type at the recording layer. **Why is `short` absent?** It falls below the threshold, not because of consumer name filtering. **Why did `first` vanish in `afterCutoff`?** Because the reading window starts after `first` was committed; the underlying file still contains `first`.

This example used `EventStream.openFile` with **synchronous** `start()`, extracting the **`String` immediately inside the callback**. It does not retain `RecordedEvent` past the callback, so `setReuse(false)` is unnecessary. If you store `RecordedEvent` in a list for later use, disable reuse or save only extracted values, because `EventStream` may reuse event objects.

### 10.3. Timing limitations of the demo test

`Thread.sleep(100)` stays well clear of the 30 ms threshold so the test does not depend on a razor-thin boundary; `Thread.sleep(30)` before and after `Instant.now()` separates both sides of the cutoff. Under heavy system load, scheduler or clock resolution may require wider margins. This is a **limitation of wall-clock-based tests**, not of `EventSettings`.

For reliable CI tests: avoid asserting **duration equals exactly 100 ms**; only assert the event meets the threshold and carries the expected label. To test exact threshold boundaries, inspect `RecordedEvent.getDuration()` directly rather than inferring from sleep durations.

## 11. Writing Actionable Positive/Negative Tests

Instead of a single assertion "event count > 0," organize tests by cause:

| Test case | Configuration/scenario | Expected in full file | Expected in consumer |
| --- | --- | --- | --- |
| **P1 — baseline** | Marker enabled, committed while recording runs | Both markers present | Correctly named callback receives both |
| **N1 — disabled** | `disable("demo.Hidden")`, commit still called | No `demo.Hidden` in recording | Hidden callback = 0 |
| **N2 — threshold** | Work instant duration 0, threshold 30 ms | No `short` | Work callback sees only `long` |
| **P2 — duration pass** | Work begin/end ~100 ms, threshold 30 ms | `long` appears | `work=[long]` |
| **N3 — before start** | Marker committed before `start()` | No `beforeStart` | Not dispatched |
| **N4 — after stop** | Marker committed after `stop()` | No `afterStop` | Not dispatched |
| **N5 — cutoff** | Both markers in file, startTime in between | **Both still exist** in file | Filter receives only `second` |
| **N6 — wrong name** | Callback registered for `demo.Makr` | File **still has** `demo.Marker` | Misnamed callback = 0 |
| **P3 — remove filter** | Re-read same file without cutoff | Both markers present | Both `first` and `second` |
| **N7 — missing commit** | Create event without calling `commit()` | Event absent | Callback = 0 |

For threshold tests, include **a clear positive case** instead of only dropped events. For time-filter tests, prove the full file contains events **before and after** the cutoff; otherwise, seeing 0 filtered events cannot establish the cause.

### 11.1. Recommended assertions

In a JUnit or compatible test suite, the core ideas are:

```java
// PSEUDOCODE illustrating assertions, NOT a standalone JUnit file:
assertTrue(allMarkers.contains("first"));
assertTrue(allMarkers.contains("second"));
assertEquals(List.of("second"), markersAfterCutoff);
assertEquals(List.of("long"), recordedWorkLabels);
assertEquals(0, callbackWithWrongNameCount);
```

To avoid flaky tests, create a separate file per test run, isolate application event names, and do not depend on the ordering of built-in JVM events. Never reuse stale JFR files from prior test runs.

### 11.2. Reading files with `RecordingFile` for independent verification

If you suspect a callback is wrong, inspect the file **without using the suspected callback**:

```java
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Path;
import java.util.List;

List<RecordedEvent> events =
        RecordingFile.readAllEvents(Path.of("capture.jfr"));

long markerCount = events.stream()
        .filter(e -> e.getEventType().getName().equals("demo.Marker"))
        .count();

System.out.println(markerCount);
```

This is an **illustrative snippet inside a method**; it requires an actual `capture.jfr` file. `RecordingFile.readAllEvents` loads all events into RAM, suitable for small test files. For large files, use incremental `RecordingFile` (`hasMoreEvents`/`readEvent`) or sequential `EventStream`.

If the file contains events yet callbacks fail to fire, inspect the **consumer layer**. If the file lacks them, inspect the **producer/config/retention layer**.

## 12. Testing Asynchronous `EventStream`/`RecordingStream`

A very common source of false negatives is **checking results before the stream finishes**:

```java
// UNSAFE if you want to read the whole file:
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.Marker", e -> counter.incrementAndGet());
    stream.startAsync();
}
// try closes the stream immediately; dispatch may not have finished.
```

This snippet assumes `Path file` and `AtomicInteger counter` exist. Clear async usage:

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.Marker", e -> counter.incrementAndGet());

    stream.startAsync();
    stream.awaitTermination();
}

System.out.println(counter.get());
```

`startAsync()` processes events on another thread; `awaitTermination()` waits for the stream to end. When reading a **finite file** without needing concurrency, **synchronous `start()`** is simpler and less error-prone.

**Be careful:** `awaitTermination(Duration timeout)` is a **maximum wait time**, not a guarantee the stream finished processing when the timeout expires. Check state/lifecycle instead of declaring data complete simply because the timeout elapsed.

When monitoring a live JVM with `RecordingStream`, listeners must be registered and the stream actually running before the workload emits events. Never use `Thread.sleep(50)` as a reliable synchronization mechanism across environments; use meaningful readiness/lifecycle signals or design tests around dumped files to isolate issues.

## 13. Inspect Actual Settings and Files, Not Configuration Intent

### 13.1. `Recording.getSettings()`

Example after calling `recording.enable("demo.Work").withThreshold(Duration.ofMillis(30))`:

```java
Map<String, String> actualSettings = recording.getSettings();
System.out.println(actualSettings.get("demo.Work#threshold"));
```

**This is a snippet**, not a standalone method. Values are typically normalized to unit strings such as `"30000000 ns"` on the tested JDK, though **do not hardcode unit formatting** as a cross-JDK correctness assertion. The settings map shows **recording configuration**, not how many events actually exist in the file.

### 13.2. `jfr print` to inspect files from CLI

Beyond the Java API, the JDK includes the `jfr` tool:

```bash
jfr print --events demo.Marker capture.jfr
```

With a valid file and supported runtime, this prints events of the selected type, independently verifying application callbacks. In real environments, consult `jfr help print` on your exact JDK to confirm syntax and options. **Open files only from trusted sources**, as JFR files are binary artifacts that can hold sensitive technical details.

### 13.3. Data can be evicted by retention or read from the wrong file

A recording can cap size or retention age using `setMaxSize` or `setMaxAge`. If older data ages out of the recording due to retention, dumping the file afterward cannot recover lost events. Do not confuse **retention** with **`EventStream` time filters**.

Before concluding Java lost an event:
- Confirm `Path` and file belong to the right run, recording, and host.
- Confirm the recording started, stopped, and dumped successfully.
- Check retention settings, collection window, and file size.
- Ensure callbacks do not apply additional unlogged filters on label, category, duration, or business logic.

## 14. Common Mistakes to Avoid

### Mistake A — Relying solely on `isEnabled()`

`isEnabled() == true` does not prove duration passed threshold. Also check `shouldCommit()` and inspect the output file; remember concurrent recordings can influence effective settings.

### Mistake B — Calling `withThreshold` for instant events and wondering why data vanishes

Instant events have duration 0, so a positive threshold filters them out. Use `withoutThreshold()` or `withThreshold(Duration.ZERO)` in tests requiring instant events. In production, select thresholds matching measurement goals.

### Mistake C — Using `withPeriod` to test a duration threshold

`period` controls **periodic** event types; it does not replace `threshold` and does not emit events automatically unless a custom periodic hook is registered.

### Mistake D — Thinking events emitted before start belong to the recording

Events committed before `Recording.start` do not belong to that recording; similarly for events committed after `stop`. Place control events clearly **inside** the recording span.

### Mistake E — Expecting custom events without calling `commit()`

Merely `new Work()` or `begin()/end()` is not enough. `commit()` is required; even when committed, the event must still qualify to be recorded.

### Mistake F — Callback uses the wrong event name

`onEvent("demo.Makr", ...)` will not receive `demo.Marker`. Check `@Name` and actual `EventType.getName()`, avoiding mismatched labels or Java class names.

### Mistake G — Forgetting to remove `setStartTime`/`setEndTime` in baseline checks

If the observation window is too narrow, the file has events yet callbacks miss them. Re-read the entire file without time filters to isolate.

### Mistake H — Opening a live stream after events were emitted

`EventStream.openRepository` defaults to following the next flushed events. Starting late misses past history. Read a dumped file with `openFile` or configure a supported start time.

### Mistake I — Using `startAsync` and asserting too early

Callbacks run on another thread. Wait for completion or synchronize properly; do not read counters before callbacks run or close the stream prematurely.

### Mistake J — Counting exact periodic events by wall clock

With `period=1 s`, running a recording for one second does not guarantee exactly one tick. Choose an adequate observation window and assert presence rather than exact counts when timing/scheduling is uncontrolled.

### Mistake K — Assuming file size > 0 proves target events are present

A JFR file can contain only metadata or other event types. Inspect actual `EventType.getName()`/fields and count the **target event type**.

### Mistake L — Forgetting `onError` or ignoring callback errors

If a callback throws without `onError`/stderr monitoring, tests may misinterpret the failure as missing events. In automated jobs, surface callback/stream errors as explicit failures.

### Mistake M — Conflating effects from concurrent recordings

An event type may be enabled because another recording is active; `shouldCommit()` reflects the effective threshold across recordings. Isolate or account for concurrent recordings when testing individual files, avoiding false conclusions from a single method check.

## 15. Self-Check Exercises

**Question 1.** `Work.isEnabled()` returns true, yet the event is missing from the file. Why could this happen?

**Answer:** An enabled type does not guarantee duration passed threshold, `commit()` was called, the right file was read, or data remained retained. Check `shouldCommit()`, duration, lifecycle, and file contents.

**Question 2.** Why is `Work` with duration 0 dropped under a 30 ms threshold while `Work` with duration 100 ms is recorded?

**Answer:** Threshold is the minimum duration. `0 ms < 30 ms` while `100 ms > 30 ms`. This is **duration-based** filtering, not a period.

**Question 3.** The file contains `demo.Marker`, yet `onEvent("demo.Makr", ...)` never runs. Which layer has the bug?

**Answer:** The **consumer** layer, due to a misspelled event name. Fix the callback name to match the actual `EventType.getName()` in the file.

**Question 4.** Why does `setStartTime(cutoff)` receive only `second` even though the file has both `first` and `second`?

**Answer:** The consumer dispatches only events within the configured window, while the file itself still holds both. Removing the filter reveals both.

**Question 5.** If `new Hidden().commit()` was called, must `Hidden` be recorded?

**Answer:** No. An event type that was `disable`d is not recorded into that recording, regardless of calling `commit()`.

**Question 6.** For a custom periodic event with `@Period("1 s")` but no periodic hook, is the event guaranteed to fire?

**Answer:** No. You need `FlightRecorder.addPeriodicEvent` with a hook that actually instantiates and commits the event. Period alone does not run application logic.

**Question 7.** `RecordingFile.readAllEvents` sees the event, yet the `EventStream` callback does not. What should you check first?

**Answer:** The `onEvent` event name, `setStartTime`/`setEndTime`, `start()`/`startAsync()`, premature stream closure, and callback exceptions. Since the file already contains the event, do not adjust recorder thresholds first.

**Question 8.** Why write positive and negative tests side by side?

**Answer:** If every case returns 0, the test has not proven the file/consumer works at all. Positive controls confirm the pipeline collects and reads events; negative controls confirm filters drop the intended cases.

**Question 9.** Does calling `Thread.sleep(100)` prove the event duration is exactly 100 ms?

**Answer:** No. Actual elapsed duration is affected by the scheduler and runtime. Leave ample margin around thresholds and assert threshold satisfaction or inspect `RecordedEvent.getDuration()`.

**Question 10.** In production, is not seeing earlier events immediately after calling `openRepository` a Java bug?

**Answer:** Not necessarily. Repository streams default to starting from the next flushed events rather than replaying all past events. Use a file dump or configure an appropriate start time when investigating history.

## 16. Debugging Checklist for Missing JFR Events

- [ ] Clearly identify event type, `@Name`, and callback name; do not confuse label with name.
- [ ] Include a **positive control** known to record and a **negative control** intentionally filtered.
- [ ] Check recording `start/stop`, event `commit`, and timestamp span.
- [ ] Check type enabled state in the recording and any concurrent recordings affecting `isEnabled/shouldCommit`.
- [ ] For duration events, check `withThreshold` and `RecordedEvent.getDuration()`; for instant events, verify threshold 0.
- [ ] For periodic events, check period, hook registration, recording length, and flush mechanics.
- [ ] Dump the complete file after stopping and verify the file comes from the right run/host/recording.
- [ ] Do an unfiltered pass with `EventStream.openFile` or `RecordingFile` before applying time filters.
- [ ] If only the consumer misses events, inspect `setStartTime/setEndTime`, `onEvent`, `start/startAsync`, `awaitTermination`, `onError`, and early closing.
- [ ] Do not treat file size > 0 as proof that the target event is in the file.
- [ ] Avoid asserting exact periodic event counts or exact sleep durations when runtime is nondeterministic.
- [ ] Record settings/thresholds/observation windows in test reports, and protect `.jfr` file permissions.

## 17. Still-Applicable Official Documentation

1. [Oracle Java SE 26 — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Event.html): `begin`, `end`, `commit`, `isEnabled`, `shouldCommit`, and threshold semantics.
2. [Oracle Java SE 26 — `jdk.jfr.EventSettings`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withThreshold`, `withoutThreshold`, `withPeriod`, and stack trace settings.
3. [Oracle Java SE 26 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Recording.html): `enable`, `disable`, `start`, `stop`, `dump`, `getSettings`, retention, and state.
4. [Oracle Java SE 26 — `jdk.jfr.consumer.EventStream`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openFile`, `openRepository`, `onEvent`, `setStartTime`, `setEndTime`, `startAsync`, `awaitTermination`, `onError`.
5. [Oracle Java SE 26 — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading individual events, `readAllEvents`, and verifying dumped files.
6. [OpenJDK — JEP 349: JFR Event Streaming](https://openjdk.org/jeps/349): streaming API added in JDK 14, still supported.
7. [Dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): semantics of `enabled`, `period`, `threshold`, and modern recording options.