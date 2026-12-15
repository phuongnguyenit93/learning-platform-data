# Thresholds and Choosing Granularity in the JFR API — Java 11+

## 1. Overview: Why Tune How Much Information JFR Records?

**Java Flight Recorder (JFR)** is an event collection system inside the JVM and applications for investigating performance, latency, I/O, lock contention, GC, CPU, and hard-to-reproduce behavior. The standard Java API resides in the `jdk.jfr` module; this capability is present in **Java 11** and remains supported in modern JDK releases.

A common misconception is that starting a recording means JFR stores **every event**, **every stack trace**, or **every sample** at maximum detail. Recording too many events can inflate storage size, processing overhead, and the amount of sensitive data inside `.jfr` files. Conversely, filtering too aggressively can hide evidence of a brief but critical failure.

Core tuning knobs:

1. **`enabled`:** which event types are enabled for collection.
2. **`threshold`:** minimum duration of a **duration event** required for it to be recorded.
3. **`stackTrace`:** whether to capture the stack trace at the time an event is committed.
4. **`period`:** interval for emitting **periodic events** if the event defines a period setting.
5. **`default`/`profile` configurations**, filtering by event type, field count, and recording duration: combining these knobs into a meaningful level of detail.

**Crucial distinction:** `threshold` **is not a sampling frequency**. It is a **duration threshold**: events with durations below the threshold are not recorded. `period` is the parameter governing periodic emission intervals. `maxAge`/`maxSize` govern **data retained in the repository**, not replacing the two settings above.

### Lesson Objectives

- Explain `@Threshold("25 ms")` and `EventSettings.withThreshold(Duration)` accurately.
- Know when to use `withoutThreshold()` and why it increases detail while potentially increasing overhead.
- Control stack traces, enabled events, and intervals for periodic events.
- Use `Event.isEnabled()`, `begin()`, `end()`, `shouldCommit()`, and `commit()` properly.
- Read information from `EventType`, `Recording.getSettings()`, and `.jfr` files using `RecordingFile`.
- Run a practical Java 11 program comparing **strict filtering**, **summary without stacks**, and **detailed with stacks**.
- Establish controlled threshold-tuning policies when handling production incidents.

## 2. How Thresholds Work for Duration Events

Suppose an event type tracks I/O, monitor contention, or an application-defined business operation. Each event can have a **start time** and an **end time**:

```text
Event A: begin ---------------- end     duration  =  5 ms
Event B: begin -------------------------------- end = 25 ms
Event C: begin ------------------------------------------------- end = 60 ms

Threshold = 20 ms
  A -> NOT recorded (below threshold)
  B -> recorded (meets threshold)
  C -> recorded (above threshold)
```

With `threshold=20 ms`, the system targets operations lasting **at least 20 ms**. This focuses on **outliers** rather than every tiny operation.

### 2.1. Comparison Rules

Per the API, threshold is the duration **below which events are not recorded**. For an enabled duration event:

- Duration **less than** threshold: filtered out.
- Duration **greater than or equal to** threshold: passes the duration check; the event must still satisfy other recording conditions.
- Threshold **0**: no duration limit; even instantaneous events near 0 duration can be recorded.
- Event **disabled**: threshold 0 **does not** auto-enable the event.
- Repository/memory retention and JFR mechanics can limit data surviving in files; **exceeding threshold does not guarantee the event is kept forever**.

This is a **per-event filter**, not the recording's run time. A 5-minute recording can use a 20 ms threshold for `jdk.SocketRead`; the two settings do not conflict because they measure different things.

### 2.2. Threshold Is Not a Timer, Timeout, or Latency SLA

`threshold=20 ms` does not cause Java to automatically:

- cancel I/O or tasks slower than 20 ms;
- throw `TimeoutException` when duration exceeds the threshold;
- prevent threads from waiting on locks;
- make an application function run slower or repeat;
- guarantee accurate p95/p99 percentiles directly from filtered events.

It only controls how much **events are observed and retained**. To enforce timeouts, use your application's timeout/synchronization APIs; to compute accurate latency statistics, account for bias introduced by event filtering and sampling.

### 2.3. Do Not Assume Every Event Defaults to 20 ms

Some JFR templates configure thresholds for I/O or monitor contention events, and tutorials often cite **20 ms** for certain events. However, **that is not a global default for every JDK/event**.

At the event setting level, the general default for `threshold` may be `0`, or set via:

- the `@Threshold` annotation on the event type;
- the selected `.jfc` configuration (`default`, `profile`, or custom file);
- `EventSettings.withThreshold(...)`, `withoutThreshold()`, or `with("threshold", "...")`;
- diagnostic tool or JFR runtime configuration depending on JDK and timing.

**Verify the actual event type and configuration on your JVM**, rather than hardcoding "20 ms for everything" into application rules.

## 3. Setting a Default Threshold with `@Threshold` on Custom Events

When creating application-specific events, Java 11 provides `jdk.jfr.Threshold`:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Threshold;

@Name("demo.TimedOperation")
@Threshold("25 ms")
public class TimedOperation extends Event {
    public String operation;
}
```

This is an **illustrative event type snippet**. `@Threshold("25 ms")` sets the **default value** for the event: when measuring durations, events completing faster than 25 ms are not recorded under that threshold, **unless the active recording applies a different setting**.

Setting strings use JFR's duration syntax:

```text
"0 ns"
"10 ms"
"1 s"
"2 m"
"1 h"
```

These are valid examples; supported JDK units include `ns`, `us`, `ms`, `s`, `m`, `h`, and `d`. With `EventSettings.withThreshold(Duration)`, passing a `java.time.Duration` object is more type-safe than assembling strings manually.

**Do not confuse `@Threshold` with `@Timespan`.** `@Threshold` is an annotation **on the event type** setting the filter threshold; `@Timespan` describes a **data field** carrying a duration value. A manual `long elapsedNanos` field on the event **does not replace** the timing JFR records via `begin()/end()`.

### 3.1. Annotations Are Defaults, Not Hard Locks on Recordings

If an event is declared:

```java
@Threshold("25 ms")
class SlowTaskEvent extends Event {
}
```

a recording can override it with:

```java
recording.enable(SlowTaskEvent.class)
        .withThreshold(Duration.ofMillis(5));
```

Thus the same event type can be collected at higher or lower detail depending on investigative goals. **You do not need to edit source or redeploy the event class just to change thresholds** when you control recording configuration.

The `SlowTaskEvent`/`recording` snippets here illustrate syntax only, not a full program. The complete program in Section 9 uses `TimedOperation` and tests three configurations.

## 4. Setting Thresholds via `Recording.enable` and `EventSettings`

In Java 11, common API usage:

```java
import java.time.Duration;
import jdk.jfr.Recording;

try (Recording recording = new Recording()) {
    recording.enable("jdk.FileWrite")
            .withThreshold(Duration.ofMillis(10))
            .withoutStackTrace();

    recording.start();
    // Perform operations to observe.
    recording.stop();
}
```

This is a **configuration snippet** that exports no file because neither `dump(Path)` nor `setDestination(Path)` is called. `jdk.FileWrite` is a JDK-provided I/O event on supported runtimes. Event settings apply to a **recording**, not a permanent global JVM variable.

### 4.1. Common Ways to Set Thresholds

| API | Practical Meaning |
| --- | --- |
| `withThreshold(Duration.ofMillis(20))` | Care only about events lasting at least 20 ms |
| `withThreshold(Duration.ofSeconds(1))` | Keep only very slow operations, 1 second or longer |
| `withThreshold(Duration.ZERO)` | No duration filtering |
| `withoutThreshold()` | Explicit expression for no threshold, equivalent to `"0 s"` |
| `with("threshold", "5 ms")` | Set by setting name and string value for generic handling |
| `enable(EventClass.class)` | Enable a specific event class for further configuration |
| `disable(EventClass.class)` | Disable that event type in this recording; **differs** from raising threshold |

`withThreshold`, `withoutThreshold`, `withStackTrace`, and `withoutStackTrace` return `EventSettings` for fluent chaining.

### 4.2. Recognizing Invalid or Non-Applicable Settings

Not every event shares the exact same settings. For example:

- **Duration events** suit `threshold`.
- **Periodic events** suit `period`.
- **Instant events** have near-zero duration; a positive threshold can filter them out completely.
- Some runtime events have specific constraints; check metadata for setting names and semantics before applying them.

The fact that `with("threshold", value)` stores a name/value pair in the recording **does not guarantee the event type defines that setting or that it behaves as you expect**. When configuring by name, retrieve supported settings from `EventType.getSettingDescriptors()`.

### 4.3. Enabling Events vs Removing Thresholds

Compare two lines:

```java
recording.disable(TimedOperation.class);
recording.enable(TimedOperation.class).withoutThreshold();
```

Line one **disables** the event. Line two both **enables** the event and **removes duration filtering**. There is no concept of "`withoutThreshold` means do not capture events".

To reduce overhead, it is usually more effective to **disable an event irrelevant to your investigation** than to leave it enabled capturing everything; if you need outlier evidence, enable the event with an appropriate threshold.

## 5. Lifecycle of a Duration Event: `begin`, `end`, `shouldCommit`, `commit`

`jdk.jfr.Event` provides:

```java
TimedOperation event = new TimedOperation();
event.operation = "load-customer";
event.begin();

// Business code to measure goes here.

event.end();
if (event.shouldCommit()) {
    event.commit();
}
```

This is a code snippet assuming `TimedOperation` is declared and a recording is active.

- `begin()` marks the **start** time of the event.
- `end()` marks the **end** time. Calling `commit()` without `end()` may automatically end timing at commit time.
- `shouldCommit()` reports whether the event is enabled and its duration meets the threshold at runtime.
- `commit()` submits the event to Flight Recorder; JFR applies the recording's collection and retention rules.

### 5.1. Why Call `isEnabled()` Before Expensive Work?

In a custom event with expensive payload construction:

```java
TimedOperation event = new TimedOperation();
if (event.isEnabled()) {
    event.begin();
    performBusinessOperation();
    event.end();
    if (event.shouldCommit()) {
        event.operation = describeOperationSafely();
        event.commit();
    }
} else {
    performBusinessOperation();
}
```

This is an **illustrative snippet**; `performBusinessOperation` and `describeOperationSafely` are application-defined. The intent is building extra descriptions only when the event is genuinely worth recording, avoiding expensive string concatenation/stack traces/payloads for filtered events.

**Never duplicate business logic or alter business behavior based on event settings.** In real code, prefer non-duplicated structure (e.g., an instrumentation wrapper method with `try/finally` calling `end()` on exceptions).

### 5.2. `isEnabled` and `shouldCommit` Are Not the Same

| Method | Question Answered |
| --- | --- |
| `event.isEnabled()` | Is there a running recording where this event type is enabled? |
| `event.shouldCommit()` | Is the event enabled and does its duration meet the threshold to commit? |

`isEnabled() == true` **does not** mean the event passes the threshold. A 2 ms operation can be enabled, yet `shouldCommit() == false` if the threshold is 20 ms.

`shouldCommit()` helps avoid building unnecessary payloads **after the operation finishes**. Still, it is not a "guarantee the event stays forever in `.jfr`": events can still be lost to storage limits, lifecycle conditions, or other operational factors.

### 5.3. What About Multiple Concurrent Recordings?

A subtle point in Java 11: `Event.shouldCommit()` evaluates the smallest threshold among **running** recordings for that event type. For instance, if one recording requests a 50 ms threshold and another requests 0 ms, event emission must satisfy the more detailed requirement.

Therefore:

- Do not treat `shouldCommit() == true` as proof that every recording will receive the event.
- A "verbose" recording in the same JVM can raise collection work even when another recording is configured minimally.
- Never use `isEnabled()` or `shouldCommit()` as authorization checks deciding whether business logic may run.
- To compare overhead cleanly across configurations, test recordings **sequentially** so a second recording does not skew observations.

The test program in Section 9 follows this principle: creating and closing each recording before running the next case.

## 6. Choosing Granularity: Event Types, Stack Traces, Periods, and Payloads

Threshold is only **one tuning knob**. Actual detail also depends on **which events are enabled** and **what metadata is recorded**.

| Tuning Knob | Lower Detail | Higher Detail | Impact / Risk |
| --- | --- | --- | --- |
| **enabled** | Disable unrelated events | Enable events targeting failure hypotheses | More events can raise overhead |
| **threshold** | Raise, e.g., 100 ms | Lower to 5 ms or 0 | Low thresholds produce many duration events |
| **stackTrace** | `withoutStackTrace()` | `withStackTrace()` | Stacks locate call sites but cost metadata and may expose class/method names |
| **period** (periodic) | Sample less often, e.g., 5 s | Sample more often, e.g., 100 ms | Periodic event volume rises; not applicable to all types |
| **configuration profile** | `default` | `profile` or custom diagnostic config | Varies by JDK; measure overhead |
| **custom fields** | Essential minimal metadata | Add safe correlation/context keys | Increases payload size and sensitive data exposure |
| **recording duration** | Short window | Long window | Increases stored data/retention, does not change thresholds |

**Choosing granularity does not mean "turn every setting up to maximum".** Start from the **diagnostic question**: are you hunting slow I/O, lock contention, CPU-heavy methods, or failing transactions? Then enable only the event types and detail sufficient to answer that question.

### 6.1. Stack Trace: Captured at Commit Time, Not the Whole Request History

`EventSettings.withStackTrace()` enables stack traces for the event. In Java 11 Javadoc, stack trace data is captured **when `Event.commit()` is called**, so for custom events it reflects the stack at commit time, not every stack traversed between `begin()` and `end()`.

```java
recording.enable(TimedOperation.class)
        .withoutThreshold()
        .withStackTrace();
```

To reduce data:

```java
recording.enable(TimedOperation.class)
        .withThreshold(Duration.ofMillis(20))
        .withoutStackTrace();
```

`RecordedEvent.getStackTrace()` returns `null` if the event **has no stack trace**. In some contexts, stack traces may be limited by depth settings or runtime conditions, so do not assume it is always present merely because the setting is `true`.

**Trade-off:** stack traces pinpoint which code path caused latency, yet increase bytes/event and CPU cost at high event rates. For millions of tiny events, filter by duration first and enable stack traces only during brief investigative windows.

### 6.2. Period Applies Only to Periodic Events

Java 11 example on a JDK periodic event:

```java
recording.enable("jdk.CPULoad")
        .withPeriod(Duration.ofSeconds(1));
```

`period=1s` requests periodic emission intervals for `jdk.CPULoad`. It **does not** mean "only record duration events longer than one second", and `withPeriod` **does not cause a custom `TimedOperation` to emit automatically every second**.

To create custom periodic events, define and register them via JFR's **periodic event** mechanism (e.g., `FlightRecorder.addPeriodicEvent` with matching metadata), or use existing JDK events. Never apply `withPeriod` mechanically to arbitrary event types.

### 6.3. Threshold vs Sampling

Sampling observes **a subset of points in time or events** at a configured interval or rate. Duration event thresholds evaluate **the duration of each occurrence** while the event type is enabled.

Examples:

- `jdk.CPULoad`: periodic measurement controlled by `period` when supported.
- `jdk.SocketRead`: duration event typically targeting slow socket reads; threshold filters out short reads.
- `jdk.JavaMonitorEnter`: duration event useful for investigating lock contention.
- `demo.TimedOperation`: custom begin/end event where threshold filters short operations.

Configure based on the **event names and settings actually present on your JDK**, rather than treating one JDK event's configuration as a universal rule.

### 6.4. Do Not Use Custom Fields as Unbounded Logs

`String`, `long`, identifiers, and labels help analysis, yet:

- Avoid recording passwords, tokens, PII, or full SQL containing sensitive data.
- Never stuff megabyte payloads into event fields as a substitute for logging/storage.
- Avoid excessive cardinality if you only need histograms or operation groupings.
- When metadata string construction is expensive, use `isEnabled()`/`shouldCommit()` to skip building unused fields.
- Remember stack traces also expose internal package, class, method, and path names.

## 7. Reading and Modifying `EventSettings`, `EventType`, and Recording Settings

### 7.1. `EventType` Reveals Which Settings an Event Supports

```java
import jdk.jfr.EventType;
import jdk.jfr.SettingDescriptor;

EventType type = EventType.getEventType(TimedOperation.class);
for (SettingDescriptor setting : type.getSettingDescriptors()) {
    System.out.println(setting.getName() + " = "
            + setting.getDefaultValue());
}
```

This is a **snippet** requiring `TimedOperation` to be declared. `getSettingDescriptors()` inspects whether settings like `enabled`, `threshold`, and `stackTrace` actually exist for that event type. The list may vary by event/JDK/provider. Do not assume a fixed print order or that every event has `period`.

`EventType.getEventType(Class)` exists in Java 11, alongside `EventType.getName()` and `getId()`. If two custom events share the same name across different class loaders, name-based configuration can affect both; use `Recording.enable(Class)` or IDs as needed to distinguish them.

### 7.2. Setting Key Syntax in Map Configuration

Setting keys in Java 11 follow:

```text
<event-name>#<setting-name>
```

Example:

```text
demo.TimedOperation#enabled    = true
demo.TimedOperation#threshold  = 25 ms
demo.TimedOperation#stackTrace = false
jdk.CPULoad#period             = 1 s
```

These illustrate **key/value pairs**, not a claim that all are enabled together on one JVM. `enabled`, `threshold`, `stackTrace`, and `period` are standard settings defined in `jdk.jfr`; apply each only to appropriate event types.

You can configure intentionally in Java:

```java
import java.util.HashMap;
import java.util.Map;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

try (Recording recording = new Recording(
        Configuration.getConfiguration("default"))) {

    Map<String, String> settings =
            new HashMap<>(recording.getSettings());

    settings.put("jdk.SocketRead#threshold", "5 ms");
    settings.put("jdk.SocketRead#stackTrace", "true");
    recording.setSettings(settings);

    recording.start();
    // Run workload under investigation, then stop/dump before close.
}
```

This is an **illustrative snippet** without a dump, so it creates no file. Apply setting names only after verifying matching events on the runtime. Important:

**`Recording.setSettings(Map)` replaces ALL recording settings**; it does not auto-merge. When starting from a `default` or `profile` template, copy `recording.getSettings()` and patch the needed keys as shown, rather than passing a two-entry Map that accidentally wipes out all other event settings.

**Modifying the Map returned by `getSettings()` does not reconfigure the Recording**; you must call `setSettings(...)`. When not replacing the entire configuration, `recording.enable("jdk.SocketRead").withThreshold(...)` is usually simpler, clearer, and less error-prone.

### 7.3. Configure Before Start

`Recording` allows changing settings during appropriate lifecycle phases; however, the Javadoc recommends configuring **before `recording.start()`** so settings apply consistently and efficiently.

Changing settings while a recording runs can yield differing granularity for events around the transition boundary. Do not use a handful of boundary events to draw strict conclusions about exact per-setting timing across JVMs.

## 8. Practical Workflow for Choosing Granularity

### 8.1. Tier 1 — Continuous Observation, Low Overhead

Suitable when no incident is active or when retaining continuous production data:

- Use `Configuration.getConfiguration("default")` if the JDK provides that profile.
- Enable only events and fields needed for routine diagnostics.
- Keep thresholds high enough for high-frequency events that are rarely slow.
- Disable stack traces for events where call paths are unnecessary.
- For periodic events, choose sensible intervals rather than overly dense sampling.
- Bound repository retention age/size and verify overhead under realistic load.

Do not blindly apply "20 ms for every event" or "disable all stack traces", as critical event types could lose diagnostic value.

### 8.2. Tier 2 — Isolating Suspect Events

When seeing elevated p99 request latency or slow I/O:

- Focus only on relevant event types, such as `jdk.SocketRead`, `jdk.FileRead`, or `jdk.JavaMonitorEnter` when supported by the runtime.
- Lower thresholds in a controlled step, e.g., from 20 ms to 5 ms, to catch shorter operations.
- Enable stack traces for **just that event type** to pinpoint call sites.
- Keep the recording long enough to reproduce the issue, without unbounded volume growth.
- Monitor event counts, file sizes, and impact on CPU/latency.

### 8.3. Tier 3 — Short-Term Deep Investigation

Suitable when a narrow incident window has been isolated:

- Use `profile` or a reviewed specialized configuration.
- Drop threshold to 0 **only for the specific events under investigation**, not everything.
- Enable stack traces where emission sites are needed.
- Optionally tighten periods for relevant periodic events.
- Run for a short window with explicit size limits, file permissions, and stop controls.
- Restore lighter settings after capturing the snapshot.

**Higher detail does not always yield better conclusions**: excessive data can bury signal, raise write cost, complicate filtering, and perturb the workload. Form a hypothesis before cranking up granularity.

### 8.4. `default` and `profile` Configurations Are Not "One Global Threshold"

Java 11 supplies built-in default and profile JFR configurations in the JDK. They define **per-event settings tailored to each event type**, not a single global threshold.

```java
Configuration defaultConfig =
        Configuration.getConfiguration("default");
Configuration profileConfig =
        Configuration.getConfiguration("profile");
```

This is a snippet requiring `jdk.jfr.Configuration` import and proper exception handling. **Event catalogs and values change across JDKs/updates/vendors**. Never hardcode that every JDK 11/17/25 has an identical set of `jdk.*` events or thresholds.

To verify rather than guess, inspect `Configuration.getSettings()` or `EventType.getSettingDescriptors()` on the real runtime.

## 9. Java 11 Program Testing Thresholds and Three Granularity Levels

The following example **runs standalone** on Java 11 or above, needing no external libraries or Internet access. It defines a custom event with:

- `@Name("demo.TimedOperation")` for type filtering when reading files;
- `@Threshold("25 ms")` setting the type's **default**;
- `@StackTrace(true)` setting the **default** for stack traces;
- `operation` as a field describing the event.

It then records three recordings **sequentially**:

1. **filtered:** overrides threshold to **1 hour**; two operations around 0/80 ms yield zero recorded custom events.
2. **summary:** calls `withoutThreshold()` and `withoutStackTrace()`, records an instant operation, and reads back **one custom event without a stack trace**.
3. **detailed:** calls `withoutThreshold()` and `withStackTrace()`, records a quick operation and a `sleep(80)` operation, and reads back **two events with two stack traces**, confirming positive duration on the slow one.

**Testing limits:** `80 ms` merely produces an easy positive duration; the program **does not attempt to prove an exact 25 ms boundary** under varying OS scheduler conditions. It reliably tests a very high threshold and zero threshold while observing metadata and stack traces.

Create file **`JfrThresholdDetailDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.stream.Collectors;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrThresholdDetailDemo {
    @Name("demo.TimedOperation")
    @Label("Timed Operation")
    @Threshold("25 ms")
    @StackTrace(true)
    public static class TimedOperation extends Event {
        @Label("Operation")
        public String operation;
    }

    private static void emit(String name, int waitMillis)
            throws Exception {
        TimedOperation event = new TimedOperation();
        if (!event.isEnabled()) return;

        event.operation = name;
        event.begin();
        if (waitMillis > 0) Thread.sleep(waitMillis);
        event.end();

        if (event.shouldCommit()) event.commit();
    }

    private static List<RecordedEvent> read(Path file)
            throws Exception {
        return RecordingFile.readAllEvents(file).stream()
                .filter(e -> e.getEventType().getName()
                        .equals("demo.TimedOperation"))
                .collect(Collectors.toList());
    }

    private static void check(boolean pass, String message) {
        if (!pass) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass output folder");
        }
        Path folder = Path.of(args[0]);
        Files.createDirectories(folder);
        Path filteredFile = folder.resolve("filtered.jfr");
        Path summaryFile = folder.resolve("summary.jfr");
        Path detailedFile = folder.resolve("detailed.jfr");

        String defaultThreshold =
                TimedOperation.class.getAnnotation(
                        Threshold.class).value();
        boolean settingAvailable =
                EventType.getEventType(TimedOperation.class)
                        .getSettingDescriptors().stream()
                        .anyMatch(s -> s.getName().equals("threshold"));

        check(defaultThreshold.equals("25 ms")
                        && settingAvailable,
                "Event metadata not registered");
        System.out.println("annotation threshold = "
                + defaultThreshold);
        System.out.println("threshold setting available = "
                + settingAvailable);

        try (Recording r = new Recording()) {
            r.setName("filtered");
            r.setToDisk(true);
            r.enable(TimedOperation.class)
                    .withThreshold(Duration.ofHours(1))
                    .withoutStackTrace();

            r.start();
            emit("quick", 0);
            emit("slow", 80);
            r.stop();
            r.dump(filteredFile);
        }

        List<RecordedEvent> filtered = read(filteredFile);
        check(filtered.isEmpty(),
                "Hour-long threshold should filter events");
        System.out.println("filtered events = "
                + filtered.size());

        try (Recording r = new Recording()) {
            r.setName("summary");
            r.setToDisk(true);
            r.enable(TimedOperation.class)
                    .withoutThreshold()
                    .withoutStackTrace();

            r.start();
            emit("summary", 0);
            r.stop();
            r.dump(summaryFile);
        }

        List<RecordedEvent> summary = read(summaryFile);
        check(summary.size() == 1
                        && summary.get(0).getStackTrace() == null,
                "Expected one event without stack trace");
        System.out.println("summary events = "
                + summary.size());
        System.out.println("summary has stack = "
                + (summary.get(0).getStackTrace() != null));

        try (Recording r = new Recording()) {
            r.setName("detailed");
            r.setToDisk(true);
            r.enable(TimedOperation.class)
                    .withoutThreshold()
                    .withStackTrace();

            r.start();
            emit("quick", 0);
            emit("slow", 80);
            r.stop();
            r.dump(detailedFile);
        }

        List<RecordedEvent> detail = read(detailedFile);
        long stacks = detail.stream()
                .filter(e -> e.getStackTrace() != null)
                .count();
        boolean positiveDuration = detail.stream()
                .anyMatch(e ->
                        e.getValue("operation").equals("slow")
                        && e.getDuration().toNanos() > 0);

        check(detail.size() == 2
                        && stacks == 2 && positiveDuration,
                "Detailed recording missing event/stack/duration");
        System.out.println("detailed events = "
                + detail.size());
        System.out.println("detailed stack traces = "
                + stacks);
        System.out.println("slow duration positive = "
                + positiveDuration);
        System.out.println("ALL CHECKS PASSED");
    }
}
```

**How to run** on JDK 11 or newer:

```bash
javac --release 11 JfrThresholdDetailDemo.java
java JfrThresholdDetailDemo .
```

The trailing `.` passes the current directory as the output folder. The program creates **`filtered.jfr`**, **`summary.jfr`**, and **`detailed.jfr`**. Run it in a **dedicated writable test directory**, not inside your main source repository; delete the three test files after inspecting results.

**Verified actual output:**

```text
annotation threshold = 25 ms
threshold setting available = true
filtered events = 0
summary events = 1
summary has stack = false
detailed events = 2
detailed stack traces = 2
slow duration positive = true
ALL CHECKS PASSED
```

The program compiled with `javac --release 11` and ran successfully on a JFR-enabled JDK. An additional check with `jfr summary detailed.jfr` also showed **2 `demo.TimedOperation` events**; the ordering and counts of **other JDK events** in the file can vary.

### 9.1. Interpreting the Results

- **`annotation threshold = 25 ms`:** the class annotation exists with the exact declared default value. Recordings can override it.
- **`threshold setting available = true`:** `EventType.getSettingDescriptors()` advertises the `threshold` setting for the custom type.
- **`filtered events = 0`:** one hour far exceeds test execution time, so both custom events were filtered out.
- **`summary events = 1`:** `withoutThreshold()` allows recording short events despite the 25 ms annotation default.
- **`summary has stack = false`:** `withoutStackTrace()` omitted stack traces for the custom event in the summary file.
- **`detailed events = 2`:** `withoutThreshold()` captured both quick and slow.
- **`detailed stack traces = 2`:** `withStackTrace()` captured stack traces for both events in the test environment.
- **`slow duration positive = true`:** JFR recorded positive duration for the event with `begin`, `sleep`, and `end`.
- **`ALL CHECKS PASSED`:** all assertions succeeded.

Each recording **uses `setToDisk(true)`**, `stop()`, then `dump(Path)` before `close()`. Do not confuse **calling commit** with writing the file: you must stop/dump and verify the actual file.

### 9.2. What Not to Infer from the Test

- Do not claim the **25 ms** boundary itself was tested; only the annotation, 1-hour threshold, and zero threshold were tested.
- Do not claim stack traces always include every frame down to the root: they are subject to depth limits and runtime optimizations.
- Do not extrapolate production overhead from a few events in a short program.
- Do not claim `RecordingFile.readAllEvents` suits huge `.jfr` files; it loads **all events into memory**, so use the streaming `RecordingFile` API for large files.
- Do not treat `80 ms` as exact nanosecond execution time across all systems.
- Do not assume other JDK events in the file have identical counts across runs.
- Do not treat a low threshold as guaranteeing zero event loss when repository age/size limits apply or the process terminates abruptly.

## 10. Inspecting Files and Results with JFR Tools

Once demo files exist:

```bash
jfr summary filtered.jfr
jfr summary summary.jfr
jfr summary detailed.jfr
jfr print --events demo.TimedOperation detailed.jfr
```

`jfr summary` displays event types and counts; `jfr print` prints details for selected events (including duration, thread, stack trace, fields). In the demo, `demo.TimedOperation` shows **0** in filtered (it may not appear in the summary), **1** in summary, and **2** in detailed.

Goals when comparing:

- **Event count:** did filtering capture the intended target?
- **Duration:** are there short or slow events matching hypotheses?
- **Stack trace:** is it present when enabled, and does it reveal useful call sites?
- **Field data:** do labels/operations provide context or just noise?
- **File size:** how much did size change when enabling stacks or lowering thresholds?
- **Overhead:** were actual CPU, throughput, or latency impacted?

Never share raw `.jfr` files externally if they contain unreviewed class names, stack traces, paths, or sensitive data.

### 10.1. Why Not Use File Size to Prove Thresholds Worked?

A `.jfr` file also contains metadata, chunk headers, and JVM system events. Therefore:

```text
filtered.jfr can be > 0 bytes
even when demo.TimedOperation count = 0.
```

A non-empty file **does not prove custom events passed the threshold**. Filter by **exact event type** using `RecordedEvent.getEventType().getName()` or `jfr summary`.

### 10.2. Reading Durations and Stack Traces via `RecordingFile`

Java snippet for small files:

```java
for (RecordedEvent event :
        RecordingFile.readAllEvents(Path.of("detailed.jfr"))) {
    if (event.getEventType().getName()
            .equals("demo.TimedOperation")) {
        Duration duration = event.getDuration();
        boolean hasStack = event.getStackTrace() != null;
        System.out.println(duration + " / " + hasStack);
    }
}
```

This is an **illustrative code snippet** needing imports `Duration`, `Path`, `RecordedEvent`, and `RecordingFile`. Duration output varies across runs, so no fixed stdout is listed. For large files, use `RecordingFile`'s iterator sequentially.

## 11. Performance Diagnostics with Suitable Configurations

### 11.1. Example: Slow Socket Reads

If you suspect network I/O is increasing response times, consider a recording with events:

- `jdk.SocketRead`, `jdk.SocketWrite` if supported on the runtime;
- `jdk.FileRead`/`jdk.FileWrite` if file I/O is suspected;
- appropriate monitor/park/thread events if contention or waiting is suspected.

Start with a moderate threshold for socket duration events, e.g., `20 ms`, then lower to `5 ms` in a short recording to check whether many small reads add up to significant total latency. Enable stack traces when identifying which code triggers the operations.

**Note:** use only event/setting names exposed by that specific JVM. Never assume every template pre-enables all these events; `default` and `profile` can differ.

### 11.2. Example: Lock Contention

If an application suffers latency variance from Java locks:

- Enable appropriate contention events, such as `jdk.JavaMonitorEnter` on supported runtimes.
- Pick a threshold targeting block durations long enough to matter.
- Enable stack traces for that event type if you need contention sites.
- If a 20 ms threshold shows nothing while logs hint at many brief waits, try a lower threshold briefly and measure overhead.

Do not confuse **"one 50 ms wait"** with **"many 1 ms waits totaling 50 ms"**. A 20 ms threshold drops individual 1 ms waits; to see their cumulative impact, lower the threshold or use another measurement approach.

### 11.3. CPU Profiling Does Not Depend Solely on Thresholds

For CPU sampling, events and settings such as sample period matter more than duration thresholds on I/O/monitor events. Identify the exact event types on your current JVM, use a JDK-supported profile configuration, and watch overhead. Do not apply `withThreshold(20ms)` to CPU samples expecting "sample every 20 ms".

## 12. Using `jcmd` and `.jfc` Files on a Running JVM

On a JVM with JFR and attach permissions, you can start a recording from a profile:

```bash
jcmd <PID> JFR.start name=Focused settings=profile duration=60s filename=focused.jfr
```

`<PID>` is a **placeholder to replace with the real process ID**; never type angle brackets literally in the shell. `settings=profile` is a built-in template that may capture more data than default depending on JDK; `duration=60s` is **recording run duration**, not an event threshold. `filename` sets the saved file on stop as supported by the tool.

To inspect actual parameters and state:

```bash
jcmd <PID> help JFR.start
jcmd <PID> JFR.check
```

**Do not treat the `JFR.start` command above as changing every event's threshold simultaneously.** To tune individual thresholds in an operational recording, use:

- `Recording.enable(eventName).withThreshold(...)` via the Java API inside the app;
- a `.jfc` configuration file specifying `eventName#threshold` or runtime-appropriate JFR configuration;
- JDK Mission Control/recording settings tools when authorized;
- final verification via `Recording.getSettings()` and `.jfr` output inspection.

Do not edit template files installed inside the JDK directly without configuration management; prefer custom version-controlled and tested configurations.

### 12.1. `period` and `threshold` Are Independent Knobs in `.jfc`

Inside a JFR configuration, you can express settings such as:

```text
jdk.CPULoad#period = 1 s
jdk.SocketRead#threshold = 10 ms
jdk.SocketRead#stackTrace = true
```

These illustrate **setting pairs**, **not complete XML syntax of a `.jfc` file**. To create a real `.jfc`, use tools/templates matching your target JDK and the defined JFR configuration XML schema.

Before deploying to production, test the file in staging and inspect event types and overhead, especially when lowering thresholds or increasing sampling frequencies.

## 13. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No events despite starting recording | Event disabled or didn't occur in window | Check `enable(...)`, `getSettings()`, recording duration |
| Slow events missing | Threshold too high, or repository evicted data | Lower threshold with justification; check maxAge/maxSize |
| Enabled event yet `isEnabled()` is false | No active running recording enables that event | Check `Recording.start()` and lifecycle |
| `shouldCommit()` false | Event disabled or duration below threshold | Check `end()` before duration evaluation; check threshold |
| Adjusting `maxSize` hoping to capture more events | MaxSize is repository retention, not an event filter | Adjust `threshold` and `enabled` per event type |
| `@Threshold("25 ms")` seems ignored | Recording setting overrides annotation | Inspect `Recording.getSettings()` |
| Thinking `withoutThreshold()` disables the event | Removes duration filter, does not disable | Use `Recording.disable(...)` to disable |
| Stack trace always `null` | `withoutStackTrace()`, no stack support, or runtime limit | Check event setting and `RecordedEvent.getStackTrace()` |
| Stacks unneeded yet files are huge | StackTrace enabled on high-frequency events | Disable on unneeded events and reduce volume |
| `withPeriod` has no effect on custom event | Event not registered as a periodic event | Check metadata and periodic event mechanism |
| `jdk.*` config name does not exist | Different JDK/version or typo in event name | Inspect `FlightRecorder.getEventTypes()` and metadata |
| `setSettings` wipes out template configuration | Passed new Map, replacing all settings | Copy `recording.getSettings()`, merge, then `setSettings` |
| Massive short events cause overhead | Threshold too low/0 or too many event types | Bound investigation window; raise thresholds selectively |
| p95/p99 inferred wrongly from JFR | Event filtering/sampling causes selection bias | Measure full latency stats with proper app metrics |
| `.jfr` file non-empty yet custom event missing | File has JDK/metadata events; custom type filtered | Filter by exact event type name when reading |
| `RecordingFile.readAllEvents` runs out of heap | Large file loaded completely into List | Read sequentially via `RecordingFile` |
| Hard to reproduce across JDKs | Templates, event settings, stack depth, policies differ | Record JDK/version/config and test on target runtime |
| Too much sensitive data captured | Stack traces/custom fields leak internals | Trim fields, enforce access controls, redaction, retention |
| Two concurrent recordings produce unexpected results | Global event emission affected by multiple settings | Test sequentially; inspect each recording and runtime metadata |

## 14. Responsible Deployment Checklist

1. **Define the diagnostic question:** measuring slow I/O, contention, CPU, or a custom business operation?
2. **Choose the right event types:** consult runtime JFR metadata; never enable everything out of habit.
3. **Set meaningful thresholds:** capturing outliers or every occurrence? Zero is not a safe production default.
4. **Decide on stack traces:** are emission sites required? If not, `withoutStackTrace()` reduces data volume.
5. **Distinguish periodic/sampling:** apply `withPeriod` only to eligible events and measure frequency cost.
6. **Use annotations for custom type defaults:** `@Threshold`/`@StackTrace`; recordings can override per goal.
7. **Measure duration accurately:** bracket the observed work with `begin()/end()`; call `shouldCommit()` after duration to skip expensive payloads.
8. **Configure before `start()`** whenever possible for consistency.
9. **Watch concurrent recordings:** never assume a high-threshold config isolates itself from a verbose concurrent recording.
10. **Verify saved files:** check with `RecordingFile` or `jfr summary` for expected event types/counts/durations/stacks.
11. **Measure real overhead:** CPU, latency, throughput, file size, and analytics processing cost.
12. **Protect `.jfr` files:** permissions and retention; keep secrets out of custom fields.
13. **Revert to lightweight config after investigation:** avoid leaving threshold 0 or tight periods on indefinitely.
14. **Document JDK vendor/version:** JDK-provided events and settings can change across updates.

## 15. Self-Check Questions and Exercises

**Q1.** What does `@Threshold("25 ms")` do?  
**Answer:** Sets the default duration threshold for a custom event; recordings can override it. Events shorter than the threshold are not recorded unless another setting permits them.

**Q2.** Does `withThreshold(Duration.ofMillis(20))` cancel operations exceeding 20 ms?  
**Answer:** No. It only controls event recording, not a business operation timeout.

**Q3.** Does `withoutThreshold()` disable an event?  
**Answer:** No. It removes duration filtering, equivalent to threshold 0. To disable an event, use `Recording.disable(...)`.

**Q4.** How does `event.isEnabled()` differ from `event.shouldCommit()`?  
**Answer:** `isEnabled()` asks whether the event is enabled in an active recording; `shouldCommit()` also evaluates duration against the threshold.

**Q5.** Why can JFR record only events above threshold yet still miss part of the history?  
**Answer:** Threshold decides whether an event is captured, while repository retention, closing the recording, or other operational limits decide how long data is kept.

**Q6.** At what moment does `withStackTrace()` capture a stack for custom events?  
**Answer:** The event's stack trace is captured at `Event.commit()`, rather than recording the entire call stack history from begin to end.

**Q7.** Does `withPeriod(Duration.ofSeconds(1))` filter events slower than 1 second?  
**Answer:** No. That is the periodic emission interval if the event supports `period`; filtering by duration uses `threshold`.

**Q8.** Why compare three recordings sequentially rather than concurrently?  
**Answer:** With multiple recordings, `shouldCommit()` uses the smallest threshold and emission is influenced by concurrent settings, so sequential runs isolate results cleanly.

**Q9.** Does `Recording.setSettings(map)` automatically merge with existing settings?  
**Answer:** No. It replaces all settings; to merge, read/copy the current Map, update entries, and call `setSettings` again.

**Q10.** If `RecordingFile.readAllEvents` yields many JDK events, how do you confirm your custom event is present?  
**Answer:** Filter `event.getEventType().getName().equals("demo.TimedOperation")`. Never rely on file size or total event count.

**Q11.** To investigate many very fast method calls, should you raise or lower the threshold?  
**Answer:** Lower or remove the threshold in a brief recording after assessing overhead, and only for the specific event types needed.

**Q12.** How do you discover which settings an event type supports?  
**Answer:** Call `EventType.getEventType(EventClass.class).getSettingDescriptors()` for custom classes, or look up the event via `FlightRecorder.getEventTypes()` and inspect descriptors.

## 16. Summary

```text
             JFR event type
                   |
              enabled = true?
                   |
          +--------+---------+
          |                  |
         NO                 YES
          |                  |
      Not recorded    Duration >= threshold?
                             |
                    +--------+--------+
                    |                 |
                   NO                YES
                    |                 |
                Not recorded     Record event
                                  |
                    +-------------+-------------+
                    |                           |
             stackTrace=false            stackTrace=true
              Less metadata              Add stack trace
                                  |
                                  v
                   Data enters JFR recording
                                  |
                                  v
                  Disk/memory retention, dump
```

- **`threshold`**: filters **duration events** by execution duration. Lowering threshold → higher detail and typically more events.
- **`enabled`**: decides whether an event type is observed.
- **`stackTrace`**: adds call stack context; useful yet carries cost.
- **`period`**: controls periodic events, **not** thresholds.
- **`@Threshold`** is the event type's default; **`EventSettings.withThreshold/withoutThreshold`** can override per recording.
- **`isEnabled()`** and **`shouldCommit()`** are not synonymous; `shouldCommit` can be affected by multiple active recordings.
- **Good tuning** selects the right events, just enough detail to answer the question, measures overhead, and verifies the resulting files.

This JFR API **remains applicable from Java 11 to modern JDKs**. In operations, always check live metadata on your target runtime and guard sensitive data in recordings.

### Official References

- [Oracle Java SE 11 — jdk.jfr.EventSettings: withThreshold, withoutThreshold, withStackTrace, withPeriod](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html)
- [Oracle Java SE 11 — jdk.jfr.Event: begin, end, isEnabled, shouldCommit, commit](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html)
- [Oracle Java SE 11 — jdk.jfr.Threshold annotation](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Threshold.html)
- [Oracle Java SE 11 — jdk.jfr.StackTrace annotation](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/StackTrace.html)
- [Oracle Java SE 11 — jdk.jfr.Recording: enable/disable/getSettings/setSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Oracle Java SE 11 — jdk.jfr.EventType and SettingDescriptor](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html)
- [Oracle Java SE 11 — jdk.jfr package settings, threshold/period/stackTrace](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Oracle Java SE 11 — jdk.jfr.consumer.RecordedEvent.getDuration/getStackTrace](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html)
- [Oracle Java SE 11 — JFR performance troubleshooting and thresholds](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [OpenJDK — JEP 328: Flight Recorder](https://openjdk.org/jeps/328)
- [Oracle Java SE 26 — EventSettings API still supported](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/EventSettings.html)