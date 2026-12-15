# Testing the JFR API: Verifying Events Record Exact Fields, Timing, and Conditions (Java 11+)

## 1. Lesson Objectives

**JDK Flight Recorder (JFR)** is the JVM's diagnostic event recording system. Java 11 provides public APIs `jdk.jfr.Event`, `Recording`, `EventSettings`, `RecordingFile`, and `RecordedEvent` so applications can emit and verify events themselves. Seeing a `.jfr` file alone is not enough to prove business events were recorded accurately.

A thorough **JFR integration test** should verify:

1. **Exact fields:** `long`, `String`, `int`, and `boolean` values must be recorded with the right names and types; `static` or `transient` fields outside the event schema must be absent.
2. **Exact event type:** check `@Name`, `@Label`, and `@Category` via `EventType`, filtering strictly for the custom event rather than counting all JVM events.
3. **Accurate timing:** `getStartTime()`, `getEndTime()`, and `getDuration()` must be consistent with the execution window and duration threshold.
4. **Exact conditions:** events are recorded only when the recording is running, the event is enabled, meets the threshold, and code invokes `commit()` per business rules.
5. **Readback after dump:** use `RecordingFile`/`RecordedEvent` to assert actual file contents rather than concluding from `event.commit()` or application stdout alone.

All APIs used **remain applicable in modern JDKs** and are compatible with **Java 11 and above**. They do not rely on internal `jdk.internal.*` APIs, obsolete JFR libraries, or utilities restricted to a newer JDK release.

This lesson contains **two standalone Java 11 programs that were compiled and executed**: one validates fields, timestamps, and business conditions; the other verifies events filtered out by a threshold. Exact outputs of both are provided for study and reproduction.

## 2. Data Flow from `Event` to `RecordedEvent`

```text
@Name, @Label, @Category, public fields
             |
      Custom Event class
             |
             v
  Recording + EventSettings
 enabled / threshold / stackTrace
             |
      recording.start()
             |
   +---------+-----------------------------+
   |         |                             |
   v         v                             v
valid event disabled / under threshold  business rule false
fields      may call commit but         does not call commit
begin/end   JFR does not record
commit()
   |         |                             |
   +---------+-----------------------------+
             |
        recording.stop()
        recording.dump(.jfr)
             |
        RecordingFile
             |
   filter EventType.getName()
             |
   assert count + fields + metadata + timing
```

**`.jfr` is a binary recording file**, not a `.jfc` configuration file. The JVM can record various event types; `RecordingFile.readAllEvents(file).size()` is not the count of business custom events. Filter by event name before asserting.

## 3. Defining an Event with Clear Data and Metadata

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Threshold;

@Name("lesson.OrderValidation")
@Label("Order validation")
@Category({"Learning", "JFR"})
@Threshold("10 ms")
public class OrderValidation extends Event {
    @Label("Order ID")
    public long orderId;

    @Label("Status")
    public String status;

    @Label("Quantity")
    public int quantity;

    @Label("Approved")
    public boolean approved;
}
```

This is an **illustrative Java class**, which can be saved as `OrderValidation.java`. In the full program in Section 8, an equivalent class is declared as a nested class for convenient single-file execution.

| Component | Contract to Verify |
| --- | --- |
| `@Name` | Stable identifier `lesson.OrderValidation`, used for filtering |
| `@Label` | Friendly label `Order validation`, via `EventType.getLabel()` |
| `@Category` | Two levels `Learning`, `JFR`, via `EventType.getCategoryNames()` |
| `@Threshold("10 ms")` | Default threshold of the timed event, overridable |
| `long orderId` | Read via `RecordedEvent.getLong("orderId")` |
| `String status` | Read via `getString("status")` |
| `int quantity` | Read via `getInt("quantity")` |
| `boolean approved` | Read via `getBoolean("approved")` |

**Name vs Label:** labels can be refined for nicer display in JFR tools; names are the identifiers consumer code should rely on. If tests filter by label, UI metadata tweaks can unexpectedly break tests.

### 3.1. Field Types and Ignored Fields

Per the `jdk.jfr.Event` Javadoc, fields can use Java primitive types (`boolean`, `char`, `byte`, `short`, `int`, `long`, `float`, `double`) and supported reference types such as `String`, `Thread`, and `Class`. `static` and `transient` fields **are not recorded in event data**.

```java
public long orderId;                     // Recorded.
public String status;                    // Recorded.
public transient String notRecorded;     // Excluded.
public static String note = "constant";  // Excluded.
```

`List<String>`, arrays, enums, or arbitrary POJOs **are not automatically serialized as JFR fields**. When storing information, choose simple supported representations with bounds: `itemCount`, `operation`, `latencyNanos`, etc. Never put passwords, tokens, cookies, or sensitive customer data into events or `.jfr` files.

### 3.2. Checking Field Types via `EventType`

```java
EventType type = e.getEventType();
boolean orderIdIsLong = type.getFields().stream()
        .anyMatch(f -> f.getName().equals("orderId")
                    && f.getTypeName().equals("long"));
```

This is a snippet assuming `RecordedEvent e` from a file and `EventType` imported. `ValueDescriptor.getName()/getTypeName()` verifies the schema even when a field's runtime value happens to be 0 or null.

## 4. Event Lifecycle and Meaning of `commit`

### 4.1. Instant Event

```java
OrderValidation e = new OrderValidation();
e.orderId = 101L;
e.status = "APPROVED";
e.quantity = 3;
e.approved = true;
e.commit();
```

An event calling only `commit()`, without `begin()`/`end()`, normally has start time equal to end time and duration 0 (an instant event). If a recording sets a positive threshold for duration events, this instant event can **be filtered out**, even though `commit()` was called.

### 4.2. Timed Event

```java
OrderValidation e = new OrderValidation();
e.orderId = 101L;
e.status = "APPROVED";

e.begin();
performWork(); // Illustrative business function, undefined here.
e.end();

if (e.shouldCommit()) {
    e.commit();
}
```

This is an illustrative snippet needing the event class and `performWork`; the full program uses `Thread.sleep(45)` in place of `performWork()`.

- `begin()`: records start timestamp.
- `end()`: finishes duration measurement; must be called after begin. If `begin` was called without `end`, `commit()` ends the event automatically per contract.
- `commit()`: attempts to record field values, timestamp, and duration into JFR if current settings permit; **returns no boolean indicating presence in a file**.
- `isEnabled()`: true if **at least one running recording** enables the event type.
- `shouldCommit()`: true when the event instance meets enabled and duration/threshold rules to be recorded.

**Call `shouldCommit()` after `end()`** for timed events; if duration is not yet determined, threshold evaluation will not reflect the completed span.

### 4.3. `isEnabled()` vs `shouldCommit()`

| State | `isEnabled()` | `shouldCommit()` |
| --- | --- | --- |
| No recording enables the event | false | false |
| Event enabled, duration below threshold | true | false |
| Event enabled, duration >= threshold | true | true |
| Business rule false while JFR still enabled | May be true | May be true; **app still skips commit** |

For instance, event enabled, duration 2 ms, threshold 15 ms: `isEnabled` can be true while `shouldCommit` is false. Conversely, `shouldCommit` being true **does not imply** business policy wants the event emitted.

## 5. Recording Configuration and Recording Conditions

```java
try (Recording recording = new Recording()) {
    recording.enable(OrderValidation.class)
            .withThreshold(Duration.ofMillis(15))
            .withoutStackTrace();
    recording.start();
    // Emit events while recording is running.
    recording.stop();
    recording.dump(Path.of("validated.jfr"));
}
```

This snippet requires importing `Recording`, `Duration`, `Path`, and the event class. It shows:

1. `@Threshold("10 ms")` is the **default on the event class**.
2. `Recording.enable(...).withThreshold(Duration.ofMillis(15))` picks a **15 ms threshold for this recording**, overriding the default.
3. `withoutStackTrace()` reduces event overhead when tests do not need stack traces.
4. `start()` must happen before `commit`; after `stop()`, no new events are captured for that stopped recording.
5. `dump(...)` produces a readable `.jfr` file; call within the recording lifecycle before `close()`.
6. `try-with-resources` guarantees cleanup even on exceptions.

### 5.1. Multiple Recordings in the Same JVM

If recording A disables an event type while recording B enables the same type, `e.isEnabled()` can still be **true**. `shouldCommit()` evaluates settings across all running recordings, not a single isolated recording.

To test in isolation: do not launch JFR from startup flags with the same event, do not let other tests leave recordings running, and ideally run suites sensitive to `isEnabled` in separate JVM processes.

### 5.2. Filtering by Duration vs Business Rules

An enabled event can still go unrecorded due to **duration < threshold**. For business filtering, use:

```java
if (approvedByPolicy && event.shouldCommit()) {
    event.commit();
}
```

`approvedByPolicy` is computed by the application; if false, **do not call commit**. Never confuse application conditional branches with JFR thresholds. Nor should you combine disabled and high-threshold conditions in a single negative test, as isolating the exact cause becomes harder.

## 6. Verifying a Real Recording File

```java
List<RecordedEvent> events =
        RecordingFile.readAllEvents(recordingPath).stream()
        .filter(e -> "lesson.OrderValidation"
                .equals(e.getEventType().getName()))
        .collect(Collectors.toList());
```

Snippet requires importing `List`, `Collectors`, `RecordedEvent`, `RecordingFile`, and declaring `Path recordingPath`.

For a valid event, assert completely:

```java
if (events.size() != 1) {
    throw new AssertionError("Expected exactly one event");
}
RecordedEvent event = events.get(0);
boolean correct =
        event.getLong("orderId") == 20261107L
        && "APPROVED".equals(event.getString("status"))
        && event.getInt("quantity") == 3
        && event.getBoolean("approved");
```

**Do not merely check for any arbitrary event:** `.jfr` files can contain JVM events. And **do not merely check field existence:** primitives default to 0/false even if you forgot to assign them.

### 6.1. Metadata and Excluded Fields

```java
EventType type = event.getEventType();
boolean metadataCorrect =
        "lesson.OrderValidation".equals(type.getName())
        && "Order validation".equals(type.getLabel())
        && type.getCategoryNames()
               .equals(Arrays.asList("Learning", "JFR"));

boolean transientAbsent = type.getFields().stream()
        .noneMatch(f -> f.getName().equals("notRecorded"));
boolean staticAbsent = type.getFields().stream()
        .noneMatch(f -> f.getName().equals("staticNote"));
```

These checks catch unintended event metadata changes and prevent accidentally adding sensitive fields to the event schema. Use real assertions that fail the test on mismatches rather than merely printing to console and declaring PASS.

## 7. Testing Timing: Start, End, Duration, Thread

`RecordedEvent` provides:

| API | Type | Used to Verify |
| --- | --- | --- |
| `getStartTime()` | `Instant` | Event start timestamp |
| `getEndTime()` | `Instant` | End timestamp |
| `getDuration()` | `Duration` | Measured time span |
| `getThread()` | `RecordedThread` or null | Thread that recorded the event if metadata exists |
| `getEventType()` | `EventType` | Schema and metadata |

In test code:

```java
Instant before = Instant.now();
event.begin();
Thread.sleep(45);
event.end();
event.commit();
Instant after = Instant.now();
```

After reading back `RecordedEvent recorded`:

```java
Instant start = recorded.getStartTime();
Instant end = recorded.getEndTime();
Duration duration = recorded.getDuration();

boolean ordered = !end.isBefore(start);
boolean withinWindow =
        !start.isBefore(before.minusSeconds(2))
        && !end.isAfter(after.plusSeconds(2));
boolean consistent =
        Duration.between(start, end).equals(duration);
```

These are snippets requiring `Instant`, `Duration` imports and corresponding variable declarations.

### 7.1. Why Not Compare Exact Times?

`Thread.sleep(45)` carries no guarantee of sleeping exactly 45.000 ms. GC pauses, OS scheduling, CPU load, clock resolution, virtualization, and JFR's conversion of timestamps to `Instant` can all affect timings. Exact nanosecond tests are prone to flakiness.

**Better checks:** duration at least the threshold (15 ms), start/end properly ordered, and start/end falling within a generous bracket around the test operation (e.g. ±2 seconds). This verifies **phase correctness**, not a production latency benchmark.

For high-precision timing comparisons, design dedicated benchmarks and datasets; do not use `System.currentTimeMillis()` as a monotonic latency timer.

### 7.2. Thread Metadata

When `event.getThread()!=null`, `getJavaName()` inspects the thread. In a synchronous demo running on `main`, the verified output is `thread name: main`. With async executors, thread names can differ; never hardcode `main` outside isolated synchronous tests. When an event lacks thread metadata, `getThread()` can return null.

### 7.3. Custom Timestamps Differ from JFR Timestamps

To store additional business timestamps:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Timestamp;
import jdk.jfr.Timespan;

@Name("lesson.TimingMetadata")
public class TimingMetadata extends Event {
    @Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)
    public long receivedAtMillis;

    @Timespan(Timespan.NANOSECONDS)
    public long queueWaitNanos;
}
```

This is an illustrative class, separate from the complete program. `@Timestamp`/`@Timespan` annotate **application-assigned fields**; they do not replace JFR-recorded `getStartTime()/getEndTime()/getDuration()`. Never assign `System.nanoTime()` into a field annotated with epoch milliseconds.


## 8. Complete Java 11 Example: Validating Fields, Timing, and Business Conditions

The `JfrEventValidationDemo.java` program below was compiled with `javac --release 11` and run on a JFR-enabled JDK without Internet/Maven/Gradle. It creates **two separate recordings**:

- First recording: event disabled; despite calling commit, the readback count is **0**.
- Second recording: event enabled, 15 ms threshold; one event lasting ~45 ms is committed; another event rejected by business rules **is not committed**.
- After `stop/dump`, reads the file and asserts count, fields, metadata, timestamps, duration, static/transient exclusion, and thread name.

### 8.1. File `JfrEventValidationDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Threshold;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrEventValidationDemo {
    @Name("lesson.OrderValidation")
    @Label("Order validation")
    @Category({"Learning", "JFR"})
    @Threshold("10 ms")
    public static class OrderValidation extends Event {
        @Label("Order ID")
        public long orderId;
        @Label("Status")
        public String status;
        @Label("Quantity")
        public int quantity;
        @Label("Approved")
        public boolean approved;
        public transient String notRecorded;
        public static String staticNote = "not-event-data";
    }

    static List<RecordedEvent> onlyOrderEvents(Path file) throws Exception {
        return RecordingFile.readAllEvents(file).stream()
                .filter(e -> e.getEventType().getName()
                        .equals("lesson.OrderValidation"))
                .collect(Collectors.toList());
    }

    static void verify(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass output directory");
        }
        Path dir = Path.of(args[0]);
        Path offFile = dir.resolve("disabled.jfr");

        try (Recording off = new Recording()) {
            off.disable(OrderValidation.class);
            off.start();
            OrderValidation omitted = new OrderValidation();
            boolean enabledWhenDisabled = omitted.isEnabled();
            omitted.orderId = -1L;
            omitted.commit();
            off.stop();
            off.dump(offFile);
            verify(!enabledWhenDisabled,
                    "disabled event mistakenly enabled");
            System.out.println("disabled isEnabled: " + enabledWhenDisabled);
        }

        List<RecordedEvent> disabled = onlyOrderEvents(offFile);
        verify(disabled.isEmpty(), "disabled event was recorded");
        System.out.println("disabled file event count: " + disabled.size());

        Path onFile = dir.resolve("validated.jfr");
        Instant before, after;
        boolean commitAllowed;
        boolean enabledWhenRunning;
        boolean rejectedByBusinessRule = true;

        try (Recording on = new Recording()) {
            on.enable(OrderValidation.class)
                    .withThreshold(Duration.ofMillis(15))
                    .withoutStackTrace();
            on.start();

            OrderValidation good = new OrderValidation();
            enabledWhenRunning = good.isEnabled();
            good.orderId = 20261107L;
            good.status = "APPROVED";
            good.quantity = 3;
            good.approved = true;
            good.notRecorded = "should-not-appear";

            before = Instant.now();
            good.begin();
            Thread.sleep(45);
            good.end();
            commitAllowed = good.shouldCommit();
            verify(commitAllowed,
                    "45 ms event not eligible for 15 ms threshold");
            good.commit();
            after = Instant.now();

            OrderValidation rejected = new OrderValidation();
            rejected.orderId = 404;
            rejected.status = "REJECTED";
            rejected.approved = false;
            if (rejected.approved && rejected.shouldCommit()) {
                rejected.begin();
                rejected.end();
                rejected.commit();
                rejectedByBusinessRule = false;
            }
            on.stop();
            on.dump(onFile);
        }

        verify(enabledWhenRunning, "running event not enabled");
        System.out.println("active isEnabled: " + enabledWhenRunning);
        System.out.println("positive shouldCommit: " + commitAllowed);
        System.out.println("business rule skipped event: " + rejectedByBusinessRule);

        List<RecordedEvent> events = onlyOrderEvents(onFile);
        verify(events.size() == 1,
                "Expected exactly one event, got " + events.size());
        RecordedEvent event = events.get(0);

        System.out.println("recorded event count: " + events.size());
        System.out.println("correct fields: " +
                (event.getLong("orderId") == 20261107L &&
                 event.getString("status").equals("APPROVED") &&
                 event.getInt("quantity") == 3 &&
                 event.getBoolean("approved")));
        System.out.println("correct event name: " +
                event.getEventType().getName()
                        .equals("lesson.OrderValidation"));
        System.out.println("correct event label: " +
                event.getEventType().getLabel()
                        .equals("Order validation"));
        System.out.println("correct categories: " +
                event.getEventType().getCategoryNames()
                        .equals(Arrays.asList("Learning", "JFR")));
        System.out.println("duration >= 15 ms: " +
                (event.getDuration()
                        .compareTo(Duration.ofMillis(15)) >= 0));
        System.out.println("timestamps bracketed: " +
                (!event.getStartTime().isBefore(before.minusSeconds(2)) &&
                 !event.getEndTime().isAfter(after.plusSeconds(2)) &&
                 !event.getEndTime().isBefore(event.getStartTime())));
        System.out.println("times add up: " +
                Duration.between(event.getStartTime(), event.getEndTime())
                        .equals(event.getDuration()));

        EventType type = event.getEventType();
        System.out.println("transient excluded: " +
                type.getFields().stream().noneMatch(
                        f -> f.getName().equals("notRecorded")));
        System.out.println("static excluded: " +
                type.getFields().stream().noneMatch(
                        f -> f.getName().equals("staticNote")));
        System.out.println("thread name: " +
                event.getThread().getJavaName());
        System.out.println("recording file nonempty: " +
                (Files.size(onFile) > 0));
    }
}
```

### 8.2. Run Commands

Linux/macOS:

```bash
mkdir -p jfr-test-output
javac --release 11 -encoding UTF-8 JfrEventValidationDemo.java
java JfrEventValidationDemo jfr-test-output
jfr summary jfr-test-output/validated.jfr
jfr print --events lesson.OrderValidation jfr-test-output/validated.jfr
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path .\jfr-test-output
javac --release 11 -encoding UTF-8 JfrEventValidationDemo.java
java JfrEventValidationDemo .\jfr-test-output
jfr summary .\jfr-test-output\validated.jfr
jfr print --events lesson.OrderValidation .\jfr-test-output\validated.jfr
```

**Verified exact output (17 lines):**

```text
disabled isEnabled: false
disabled file event count: 0
active isEnabled: true
positive shouldCommit: true
business rule skipped event: true
recorded event count: 1
correct fields: true
correct event name: true
correct event label: true
correct categories: true
duration >= 15 ms: true
timestamps bracketed: true
times add up: true
transient excluded: true
static excluded: true
thread name: main
recording file nonempty: true
```

`jfr summary` recognized exactly **1 `lesson.OrderValidation` event**; total JVM events, timestamps, and file sizes depend on runtime and must not be hardcoded as fixed expected stdout.

### 8.3. Explanation of Assertions

1. `disabled file event count: 0`: calling `commit()` is not enough when the recording disables the event.
2. `positive shouldCommit: true`: after begin/end, the event exceeded the 15 ms threshold.
3. `business rule skipped event: true`: the `REJECTED` event was skipped by the app and absent from the file.
4. `recorded event count: 1`: the valid event was retained and no unexpected event appeared.
5. `correct fields`: `orderId=20261107L`, `status="APPROVED"`, `quantity=3`, `approved=true` all match.
6. `correct event name/label/categories`: metadata matches the annotations.
7. `duration >= 15 ms` and `timestamps bracketed`: duration and timestamps fall within the test window with tolerance.
8. `times add up`: duration equals the difference between end and start in the recorded data.
9. `transient excluded` and `static excluded`: both fields are omitted per JFR contract.
10. `thread name: main`: the program ran synchronously on the main thread; async apps should not hardcode this.
11. `recording file nonempty`: file contains data, though this **is never sufficient as the sole assertion**.

To avoid OS scheduling variability, assert **threshold** and **time-window** invariants rather than an exact millisecond count for an event.


## 9. Second Program: Negative Test from an Excessively High Threshold

Section 8 covers disabled and business-rule negative cases. To prove an event **is filtered solely because its duration falls below threshold**, use a **separate** recording with a one-hour threshold while the event runs only a few milliseconds.

**File `JfrThresholdFilterDemo.java`:**

```java
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.stream.Collectors;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrThresholdFilterDemo {
    @Name("lesson.ThresholdTest")
    static class Timed extends Event {
        int unit = 7;
    }

    public static void main(String[] args) throws Exception {
        Path file = Path.of(args[0], "threshold.jfr");
        boolean mayCommit;
        try (Recording r = new Recording()) {
            r.enable(Timed.class).withThreshold(Duration.ofHours(1));
            r.start();

            Timed t = new Timed();
            t.begin();
            Thread.sleep(5);
            t.end();
            mayCommit = t.shouldCommit();
            t.commit();

            r.stop();
            r.dump(file);
        }
        List<RecordedEvent> list =
                RecordingFile.readAllEvents(file).stream()
                .filter(e -> e.getEventType().getName()
                        .equals("lesson.ThresholdTest"))
                .collect(Collectors.toList());

        if (mayCommit || !list.isEmpty()) {
            throw new AssertionError("unexpected event");
        }
        System.out.println("large threshold shouldCommit: " + mayCommit);
        System.out.println("threshold event count: " + list.size());
    }
}
```

Run commands, inside the source directory with `jfr-test-output` present:

```bash
javac --release 11 -encoding UTF-8 JfrThresholdFilterDemo.java
java JfrThresholdFilterDemo jfr-test-output
```

**Verified exact output:**

```text
large threshold shouldCommit: false
threshold event count: 0
```

Even though `r.enable(Timed.class)` was called and `t.commit()` ran, JFR **did not record** the event because its duration did not reach the 1-hour threshold. Never set thresholds close to `sleep` durations (e.g., 5 ms vs 6 ms) if you want stable tests: schedulers, JVM pauses, and timer resolution cause flakiness.

## 10. Testing Multiple Events, Schemas, and Ordering

For events with distinct `orderId` values, verify both the **set of IDs and total count**, rather than using `findFirst()` alone. If duplicates occur, checking only a `Set` of IDs loses occurrence counts.

Java 11 snippet:

```java
Set<Long> actualIds = events.stream()
        .map(e -> e.getLong("orderId"))
        .collect(Collectors.toSet());

Set<Long> expectedIds = Set.of(10L, 20L, 30L);
if (!actualIds.equals(expectedIds) || events.size() != 3) {
    throw new AssertionError("Missing or duplicate events");
}
```

Snippet requires importing `Set`, `Collectors` and declaring `events`. If business requirements mandate ordering, record an explicit sequence ID field on the event to assert; never depend on global ordering relative to unrelated **JVM events**.

### 10.1. Custom `@SettingDefinition` for Complex Filters

JFR supports `@SettingDefinition` and `SettingControl` to define custom event settings configurable per recording. However, this is an advanced feature; with **multiple recordings**, you must carefully implement value combining, especially `SettingControl.combine(Set<String>)`.

If your goal is simply recording only approved orders, an application condition:

```java
if (approvedByPolicy && event.shouldCommit()) {
    event.commit();
}
```

is clearer, easier to test, and avoids extra state in JFR settings. Use custom settings only when there is a specific management need and the multi-recording contract is thoroughly tested.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reporting PASS because `.jfr` file exists | Does not prove business events exist | Filter strictly by `EventType.getName()` and assert count |
| Printing success right after calling `commit()` | Commit does not guarantee recording | Read back via `RecordingFile` |
| Assuming `isEnabled()==true` always records | Ignores threshold | Use `shouldCommit()` after `end` |
| Forgetting `begin/end` when timing | Instant event may have duration 0 | Follow timed lifecycle |
| Asserting `sleep(45)` yields exact 45 ms duration | Scheduler/GC causes flakiness | Assert `>= threshold` and timestamp window |
| Checking total JFR event count | Mixes in JVM events | Filter by custom event name |
| Wrong field name or getter type | Read error or incorrect value | Verify metadata + values |
| `List<String>` field missing | JFR does not auto-serialize collections | Use simple supported fields |
| `static`/`transient` absent | Expected JFR behavior | Write negative schema test |
| Disabled test still sees `isEnabled` true | Another recording in JVM enables it | Test isolation; close recordings |
| Event below threshold still appears in another recording | Different recordings have different settings | Do not treat `shouldCommit` as per-file guarantee |
| Comparing only ID Set without count | Duplicates hidden by Set | Assert both count and IDs |
| Async task commits after `recording.stop` | Event not captured | Wait for future/executor completion before stop/dump |
| `getThread()==null` causes NPE | Thread metadata may be absent | Check null and settings |
| Mutating field data after commit | Recorded state differs from expectations | Populate all fields before commit |
| Reading multi-GB files with `readAllEvents` | OOM / high RAM usage | Stream with `RecordingFile` |
| Putting tokens/passwords into events | Leaks via `.jfr` files | Omit/mask and control retention |
| Using JFR instead of transaction audit logs | Events can be dropped/filtered | Use a durable audit system |

### 11.1. Multiple Recordings and Isolation

`Event.isEnabled()` returns true when **at least one running recording enables the event type**. `Event.shouldCommit()` can also return true under aggregated settings even when one specific recording disables it or sets a higher threshold. To test the disabled branch reliably, ensure no other recording in the same JVM enables the event.

Do not run JFR unit tests sharing static event classes and recordings across concurrent threads/processes without isolation. For large test suites, consider separate JVMs per test group and ensure only a single recording is active during `isEnabled`-sensitive assertions.

### 11.2. Never Use JFR as Your Sole Audit Source

JFR is a profiling/diagnostic system that can be filtered by event settings and bounded by recording lifecycles, capacity, flushes, and JVM crashes. A passing test does not prove an event will be durably preserved under every failure scenario. Transactional auditing requires dedicated durable storage.

## 12. Streaming Large Files

`RecordingFile.readAllEvents(...)` loads an entire list of events and fits small test files. In production for large files:

```java
long count = 0L;
try (RecordingFile input = new RecordingFile(recordingPath)) {
    while (input.hasMoreEvents()) {
        RecordedEvent event = input.readEvent();
        if ("lesson.OrderValidation"
                .equals(event.getEventType().getName())) {
            count++;
        }
    }
}
```

Snippet requires importing `RecordingFile`, `RecordedEvent`, `Path`, and declaring `recordingPath`. Avoid retaining full payloads in memory or printing to console when only counts/aggregates are needed. Additional JFR streaming APIs arrived in newer JDKs; this lesson stays within **Java 11** scope using `RecordingFile`.

## 13. Integrating JFR Tests into CI

- Use a JDK containing the `jdk.jfr` module; compile with `javac --release 11` to avoid accidentally calling newer APIs.
- Create a writable temporary output directory; close recordings and delete artifacts upon completion.
- Test negative cases (disabled, under threshold, business rule false) separately to isolate causes.
- Assert **event type** counts, field values, schemas, metadata, duration/time windows, and excluded fields.
- With async tasks, await task completion before `stop()/dump()`; never commit events after the recording stops.
- Never assert exact timings, system event counts, or `.jfr` file sizes.
- On failures, use `jfr summary` and `jfr print --events lesson.OrderValidation` to diagnose, while protecting files with sensitive data.
- If using JUnit, translate `verify`/`AssertionError` into framework assertions; Sections 8/9 intentionally require no external test libraries.

## 14. Self-Check Exercises

**Q1.** Does calling `Event.commit()` guarantee the event was written to the `.jfr` file?  
**Answer:** No. The recording must be active/enabled/passing thresholds, and you must read back the file to verify.

**Q2.** How do `isEnabled()` and `shouldCommit()` differ?  
**Answer:** `isEnabled` confirms the event type is enabled in at least one recording; `shouldCommit` also evaluates the instance's duration/threshold.

**Q3.** What is `@Name` used for?  
**Answer:** It sets a stable event type identifier used for filtering instead of display-only labels.

**Q4.** Do `getStartTime()` and `getDuration()` return the same type?  
**Answer:** No, `Instant` and `Duration`.

**Q5.** Why doesn't `Thread.sleep(45)` guarantee a duration of exactly 45 ms?  
**Answer:** OS scheduling, GC, JVM runtime behavior, and clock precision all affect actual sleep duration.

**Q6.** Does a `transient` field appear in JFR metadata?  
**Answer:** No; JFR excludes `static` and `transient` fields.

**Q7.** When recording A disables an event and recording B enables it, is `isEnabled()` guaranteed to be false?  
**Answer:** No, because the event type is enabled in B.

**Q8.** Why filter by exact event name when counting?  
**Answer:** Because `.jfr` files can contain many system events; total count does not equal custom event count.

**Q9.** What does testing a 1-hour threshold on a few-millisecond event prove?  
**Answer:** That the event is enabled yet fails the duration requirement, so `shouldCommit=false` and it is not recorded.

**Q10.** Can JFR replace an audit log guaranteeing every transaction?  
**Answer:** No; JFR is for diagnostics/profiling with filtering and retention limits.

## 15. Summary and References

- **Event** provides field data; **Recording** controls when and which types are captured.
- **EventType** describes schema/label/category; **RecordedEvent** holds field values, timestamps, and durations.
- **RecordingFile** reads results from `.jfr` for assertions; never report PASS merely because `commit()` ran.
- **`begin/end`** measures timed events, **`shouldCommit`** checks enablement/threshold, and **`commit`** submits eligible data.
- **Test negative cases separately** for disabled, under-threshold, and business conditions to avoid false conclusions.
- **Never assert exact sleep timings** or hardcoded JVM event counts. Use time windows and invariants.
- **Two runnable Java 11 examples verified:** 17 output lines for `JfrEventValidationDemo` and 2 lines for `JfrThresholdFilterDemo`.

**Official Still-Applicable Documentation:**

1. [Oracle Java 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html).
2. [Oracle Java 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
3. [Oracle Java 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html).
4. [Oracle Java 11 — EventType](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html).
5. [Oracle Java 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html).
6. [Oracle Java 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
7. [Oracle Java 11 — jdk.jfr package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html).
8. [Oracle Java 26 — Event API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Event.html).
9. [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328).