# Configuration and Event Settings with the JFR API in Java 11

**Parent topic:** JFR API  
**Lesson topic:** Configuration and Event Settings  
**Scope:** `jdk.jfr.Configuration`, `jdk.jfr.Recording`, `jdk.jfr.EventSettings`, `jdk.jfr.EventType`, `jdk.jfr.SettingDescriptor`, event annotations, JFC, and reading JFR files. Uses only APIs **available on Java 11** and knowledge still applicable on modern Java; does not rely on later-version APIs or deprecated tools.

Java Flight Recorder (JFR) is an event recorder built into the JVM for observing GC, CPU, scheduling, I/O, locks, allocations, threads, and application-defined events. JFR is not simply about enabling every event: operators must choose an appropriate **configuration** and tune per-event settings to balance visibility, overhead, file size, and sensitive data. Java 11 includes the **`jdk.jfr` module** containing the standard API to accomplish this in Java.

There are two levels of control that must not be confused:

1. **Event settings:** which event types are enabled/disabled, duration threshold (`threshold`), whether to capture stack traces (`stackTrace`), periodic event interval (`period`), and custom settings.
2. **Recording options:** when the recording starts/stops, whether it stores in memory or a disk repository, retention size/age limits, and destination/dumping.

`Configuration` describes a set of event settings, typically loaded from built-in `default`/`profile` configurations or a `.jfc` file. `Recording` is an actual collection session. `EventSettings` allows overriding settings via a fluent API; `RecordingFile` lets you read `.jfr` recordings for verification.

## 1. What Will You Learn After This Lesson?

- Distinguish `.jfc` (JFR configuration) from `.jfr` (recording data).
- Retrieve and inspect configurations via `Configuration.getConfiguration("default")`, `getConfiguration("profile")`, `getConfigurations()`, `getName/getLabel/getProvider/getContents/getSettings`.
- Create configurations using `Configuration.create(Reader)` and `Configuration.create(Path)` from valid JFC.
- Use `new Recording(Configuration)` or `new Recording(Map<String,String>)`; understand that `setSettings(map)` **replaces the entire** map rather than merging.
- Override `enabled`, `threshold`, `stackTrace`, `period` via `Recording.enable/disable` and `EventSettings.with...`.
- Declare custom JFR events with `@Name`, `@Label`, `@Category`, `@Enabled`, `@Threshold`, `@StackTrace`.
- Choose `isEnabled`, `begin/end`, `shouldCommit`, and `commit` appropriately to reduce overhead.
- Inspect available settings via `EventType.getSettingDescriptors()` rather than assuming every event has `period`.
- Record three custom events, filter by threshold, dump to `.jfr`, and read them back accurately with `RecordingFile`.
- Manage retention, access permissions, and data minimization when operating JFR in production.

## 2. Getting Started with the jdk.jfr Module

On Java 11, the classes used in this lesson belong to `jdk.jfr` and `jdk.jfr.consumer`. When specifying module resolution explicitly at both compile and runtime:

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrConfigurationDemo.java
java --add-modules jdk.jfr JfrConfigurationDemo
```

In a full JDK, JFR is available; however, a custom runtime image may omit the module. When building for Java 11, verify that the target runtime actually supports JFR; do not take an example that only runs on Java 17/21 and claim it compiles with `--release 11`.

To understand the lifecycle, see:

```text
Configuration.getConfiguration("default"/"profile")
                  or Configuration.create(.jfc)
                           |
                           v
                  Map<String,String>
                     event settings
                           |
        +------------------+--------------------+
        |                                       |
   new Recording(config)            new Recording(settings)
        |                                       |
        +------------- override ----------------+
                enable/disable/with...
                           |
              recording options + start()
                           |
                     JFR events
               JVM + custom Event.commit()
                           |
                  stop() + dump(Path)
                           |
                    output.jfr
                           |
                 RecordingFile read
                           |
                  RecordedEvent
```

Having a `Configuration` alone does not create a recording, and `enabled=true` in a map does not mean an event has been committed. The recording must be started and the event must satisfy runtime conditions.

## 3. Configuration: Two Built-in Profiles

Java 11 JFR typically provides two templates:

| Name | Goal | Operations |
|---|---|---|
| `default` | Periodic observation, lower overhead | Often suitable as a baseline configuration after benchmarking |
| `profile` | Detailed collection for analysis | Use for bounded durations and monitor resources |

`profile` can collect denser data and increase cost; it should not be left enabled everywhere indefinitely just for extra visibility. Do not claim the event/setting counts of the two profiles are fixed across all vendors, update releases, and JDK modules.

```java
Configuration base = Configuration.getConfiguration("default");
Configuration profiling = Configuration.getConfiguration("profile");

System.out.println(base.getName());
System.out.println(profiling.getName());
```

This is an **excerpt**; it requires importing `jdk.jfr.Configuration` and placing it in a method handling `IOException`/`ParseException`.

### 3.1 Configuration Methods

| API | Result |
|---|---|
| `getConfigurations()` | List of built-in configurations |
| `getConfiguration(name)` | A configuration by name |
| `getName()` | Identifier, usually `default` or `profile` |
| `getLabel()` | Human-readable label |
| `getDescription()` | Configuration description |
| `getProvider()` | Configuration provider |
| `getSettings()` | Event setting key/value map |
| `getContents()` | Text content of the configuration, e.g. JFC XML |
| `create(new StringReader(xml))` | Parse configuration from a `Reader` |
| `create(pathToJfc)` | Parse configuration from a JFC file |

`getContents` and `getSettings` are not the same: JFC can contain extra metadata and control structures so UI tools can edit configurations; the settings map is the representation used to configure a Recording. Parsing from Reader/Path can throw `IOException` or `java.text.ParseException`. For untrusted files, never load arbitrary configurations into production systems.

### 3.2 Do Not Edit default.jfc Inside the JDK

Templates bundled with the JDK may change on updates. If you want multiple services to share a common event policy, create a version-controlled, tested custom JFC file; **do not edit** `default.jfc` or `profile.jfc` directly in the JDK directory. Set read permissions for services, control changes, and support rollback.

One way to verify JFC before deployment: parse the file via `Configuration.create(Path)`, inspect `getSettings`, and compare against specific requirements by event names. Do not expect the serialized JFC contents to match the original file byte-for-byte; human-authored content and control metadata can differ from the parsed map.

## 4. Event Setting Key/Value Structure

JFR uses `Map<String,String>` with the key pattern:

```text
<event-name>#<setting-name> = <setting-value>
```

An example **illustrating setting pairs**, not a full JFC XML document:

```properties
training.jfr.WorkEvent#enabled=true
training.jfr.WorkEvent#threshold=5 ms
training.jfr.WorkEvent#stackTrace=false
jdk.CPULoad#period=1 s
```

`event-name` is `EventType.getName()`, usually derived from `@Name` or the fully qualified event class name. The `@Label` annotation is for display only, not the key name. When multiple events share the same name from different class loaders, `<event-id>#<setting-name>` can be used; `EventType.getId()` is scoped to **the current JVM runtime** and should not be persisted permanently in cross-deployment configs.

### Four Standard Settings

| Setting | Meaning | Example Values | Notes |
|---|---|---|---|
| `enabled` | Whether the event is recorded | `true` / `false` | Recording must be running and event must pass other filters |
| `threshold` | Minimum duration an event must reach to be captured | `0 ms`, `10 ms`, `1 s` | Not a delay timer before emitting the event |
| `stackTrace` | Attach a stack trace to the event | `true` / `false` | Increases collection/storage/reading cost |
| `period` | Emission interval for periodic events | `1 s`, `20 ms` | Meaningful only for events supporting periodic behavior |

**Not every event supports all four settings.** For example, a manual custom event recorded with `Event.commit()` typically has `enabled`, `threshold`, and `stackTrace`, but no `period`. `jdk.CPULoad` is a periodic event that has `period`. Inspect `EventType.getSettingDescriptors()` to learn the actual contract.

Common Java 11 threshold/period units include `ns`, `us`, `ms`, `s`, `m`, `h`, `d`. A zero threshold may be represented as `0`, `0 ms`, or `0 s` depending on input/normalization. Do not rely on string comparison without resolving time semantics.

## 5. Recording: Applying Configuration to a Recording Session

There are three common initialization forms:

```java
Recording empty = new Recording();
Recording fromConfig = new Recording(
        Configuration.getConfiguration("default"));
Recording fromMap = new Recording(
        Configuration.getConfiguration("profile").getSettings());
```

This is an **excerpt**; all Recordings must be closed after use and checked exceptions handled. `Recording()` creates a recording with no explicitly configured settings; it **does not** automatically select the full default JFC. If you need a specific baseline, use `new Recording(Configuration.getConfiguration("default"))`.

**Manageable workflow:**

1. Load a base configuration or custom JFC.
2. Identify the events that genuinely need recording.
3. Override using `enable/disable/with...` or a copied settings map.
4. Configure appropriate retention, destination, and duration.
5. `start()`, and run the measured workload.
6. `stop()` and `dump(Path)`/destination per policy.
7. Use `try-with-resources` so `close()` runs even on errors.

Oracle Java SE 11 recommends configuring settings **before `start()`** for consistent data and reduced state-transition cost; modifying settings mid-recording may be valid, but produces two phases of data under different policies.

### 5.1 setSettings Always Replaces the Entire Map

`Recording.setSettings(Map)` **does not auto-merge**:

```java
Configuration base = Configuration.getConfiguration("default");
Map<String, String> copied = new HashMap<>(base.getSettings());
copied.put("training.jfr.WorkEvent#enabled", "true");
copied.put("training.jfr.WorkEvent#threshold", "0 ms");

try (Recording recording = new Recording(base)) {
    recording.setSettings(copied);
    // Settings from base remain because we copied them into the map.
}
```

This is an excerpt; import `Map`, `HashMap`, `Recording`, `Configuration`. Calling `setSettings(Map.of("training.jfr.WorkEvent#enabled","true"))` can result in the returned map **containing only that single entry**; the rest of the old Recording's settings are replaced.

Similarly, `Configuration.getSettings()` returns a map whose modification **does not alter the original Configuration object**. To change a recording, pass the new map via constructor/`setSettings` or call `Recording.enable(...)`.

**Ordering bug:** calling `recording.enable(...).withThreshold(...)` and then `recording.setSettings(oldMap)` replaces the earlier fluent override. Pick one clear strategy or apply overrides after `setSettings`.

### 5.2 Recording Options Differ from Event Settings

| Recording Option | Meaning |
|---|---|
| `setName(String)` | Session identifying name |
| `setToDisk(boolean)` | Use disk repository or in-memory buffers |
| `setMaxAge(Duration)` | Age-based retention limit |
| `setMaxSize(long)` | Retained data size limit |
| `setDuration(Duration)` | Automatic recording duration |
| `setDestination(Path)` | Dump path on stop |
| `setDumpOnExit(boolean)` | Dump on JVM exit as configured |
| `start()/stop()` | Start/stop capturing |
| `dump(Path)` | Export recording to a JFR file |
| `close()` | Release resources |

These options **do not replace** per-event `enabled/threshold/period/stackTrace`. `setMaxSize` does not limit the size of an event field; `withThreshold` does not decide how long a file is retained.

## 6. EventSettings: The Java 11 Fluent API

`recording.enable(String)` or `recording.enable(Class<? extends Event>)` returns `EventSettings`. Common methods:

```java
recording.enable("jdk.CPULoad")
        .withPeriod(Duration.ofSeconds(2));

recording.enable(WorkEvent.class)
        .withoutThreshold()
        .withoutStackTrace();

recording.disable("jdk.FileWrite");
```

This is an **excerpt** assuming `recording` exists, `WorkEvent` is a custom event, and `Duration` is imported. `disable` is analogous to `enable` but sets enabled=false. The string overload can match multiple event types sharing a name, whereas the `Class` overload specifies an exact event type.

| API | Purpose |
|---|---|
| `with("name","value")` | Set a specific setting by key/value |
| `withThreshold(Duration)` | Duration threshold |
| `withoutThreshold()` | Remove duration threshold, may be recorded as `0 s` |
| `withStackTrace()` | Enable stack trace |
| `withoutStackTrace()` | Disable stack trace |
| `withPeriod(Duration)` | Set periodic event interval |

**`withPeriod` does not automatically schedule an ordinary custom event.** An event needs a periodic emission mechanism registered by the JVM or appropriate API. Using `withPeriod` on an event type without a `period` setting will not create a new event source.

**Threshold is not a timer:** if an event takes 2 ms and the threshold is 100 ms, JFR discards that event; it does not hold the event for 98 ms before sending it. For duration events, `begin/end` measures duration; `shouldCommit()` helps skip building expensive fields when the threshold is not met.

### 6.1 Distinguishing JFR Stack Traces from Exception Stacks

`withStackTrace` configures the stack trace attached to a JFR event. Disabling an event's stack trace does not remove Java exception stack traces in the program, nor does it hide event fields written by the application. When enabling stack traces for investigation, consider CPU cost, storage size, and potentially sensitive class/file information.

### 6.2 Multiple Concurrent Recordings

One JVM can run multiple Recordings concurrently with different event setting requirements; JFR aggregates effective conditions for the event. Therefore, `Event.isEnabled()`/`shouldCommit()` can reflect requirements across multiple Recordings, not just the local map of a single `Recording` instance. Do not treat `@Enabled(false)` as a permanent block on all event collection if another Recording is allowed to enable it.

## 7. Custom Events and Annotation Defaults

A custom JFR event is a class that `extends jdk.jfr.Event`. Example:

```java
@Name("training.jfr.OrderEvent")
@Label("Order task")
@Category({"Business", "Orders"})
@Enabled(false)
@Threshold("10 ms")
@StackTrace(false)
static class OrderEvent extends Event {
    @Label("Request identifier")
    long requestId;
    @Label("Operation")
    String operation;
}
```

This is a **nested class excerpt**; imports `jdk.jfr.*` are required. Metadata/defaults explained:

- `@Name`: consistent identifier used for event settings and tools.
- `@Label`: human-readable presentation label.
- `@Category`: hierarchical grouping.
- `@Description`: describes the event/field when added.
- `@Enabled(false)`: disabled by default; a Recording can override it.
- `@Threshold("10 ms")`: default minimum execution duration.
- `@StackTrace(false)`: no stack trace attached by default.

Annotations are **defaults**, not guaranteed to be the effective settings if a recording overrides them. Event names should use a stable namespace such as `myorg.orders.OrderEvent`; do not use sensitive transaction/user names as `@Name`.

### 7.1 Committing in a Way That Avoids Unnecessary Overhead

```java
OrderEvent event = new OrderEvent();
if (event.isEnabled()) {
    event.begin();
    // Run the operation to be timed.
    event.end();

    if (event.shouldCommit()) {
        event.requestId = requestId;
        event.operation = operation;
        event.commit();
    }
}
```

This is an **excerpt**; variables `requestId` and `operation` must be declared. In real code, if an exception occurs between `begin/end`, consider `try/finally` to finish timing and record failures per policy. Never put tokens, passwords, or full request bodies into event fields.

`Event.isEnabled()` avoids constructing data when the event is disabled. `Event.shouldCommit()` also checks the threshold; when unmet, you can skip assigning/serializing auxiliary data. `commit()` is the request to submit the event to the recorder; calling it when no recording is active does not force the JVM to save a file.

## 8. Runnable Demo 1 — Configuration, Map Overrides, and EventSettings

The `JfrConfigurationDemo` demo uses Java 11 APIs to:

1. Load `default` and `profile`, confirming names/settings/JFC contents.
2. Copy settings from `default` into a new map, adding `enabled=true`, `threshold=0 ms`, `stackTrace=false` for `training.jfr.BusinessEvent`.
3. Call `setSettings` on a Recording and read back the map; verify the base Configuration remains unchanged.
4. Call `enable(...).withoutThreshold().withoutStackTrace()` and observe the threshold normalized to `0 s`.
5. Create another Recording and call `setSettings` with a single-key map to prove this method **replaces** all previous settings.

Save file **`JfrConfigurationDemo.java`**:

```java
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import java.util.HashMap;
import java.util.Map;

public class JfrConfigurationDemo {
    @Name("training.jfr.BusinessEvent")
    static class BusinessEvent extends Event {
        int code;
    }

    public static void main(String[] args) throws Exception {
        Configuration base = Configuration.getConfiguration("default");
        Configuration profile = Configuration.getConfiguration("profile");
        System.out.println("default-name=" + base.getName());
        System.out.println("profile-name=" + profile.getName());
        System.out.println("default-has-settings=" + !base.getSettings().isEmpty());
        System.out.println("default-has-jfc=" + base.getContents().contains("<configuration"));

        Map<String, String> patch = new HashMap<>(base.getSettings());
        patch.put("training.jfr.BusinessEvent#enabled", "true");
        patch.put("training.jfr.BusinessEvent#threshold", "0 ms");
        patch.put("training.jfr.BusinessEvent#stackTrace", "false");

        try (Recording recording = new Recording(base)) {
            recording.setSettings(patch);
            Map<String, String> actual = recording.getSettings();
            System.out.println("patched-enabled=" +
                    actual.get("training.jfr.BusinessEvent#enabled"));
            System.out.println("patched-threshold=" +
                    actual.get("training.jfr.BusinessEvent#threshold"));
            System.out.println("patched-stack=" +
                    actual.get("training.jfr.BusinessEvent#stackTrace"));
            System.out.println("base-unchanged=" +
                    !base.getSettings().containsKey(
                        "training.jfr.BusinessEvent#enabled"));
            recording.enable("training.jfr.BusinessEvent")
                    .withoutThreshold().withoutStackTrace();
            System.out.println("fluent-enabled=" +
                    recording.getSettings().get(
                        "training.jfr.BusinessEvent#enabled"));
            System.out.println("fluent-threshold=" +
                    recording.getSettings().get(
                        "training.jfr.BusinessEvent#threshold"));
            System.out.println("fluent-stack=" +
                    recording.getSettings().get(
                        "training.jfr.BusinessEvent#stackTrace"));
        }
        try (Recording replacement = new Recording(base)) {
            replacement.setSettings(
                    java.util.Collections.singletonMap(
                            "training.jfr.BusinessEvent#enabled", "true"));
            System.out.println("setSettings-replaces="
                    + (replacement.getSettings().size() == 1));
        }
    }
}
```

Compile/run:

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrConfigurationDemo.java
java --add-modules jdk.jfr JfrConfigurationDemo
```

**Verified stdout:**

```text
default-name=default
profile-name=profile
default-has-settings=true
default-has-jfc=true
patched-enabled=true
patched-threshold=0 ms
patched-stack=false
base-unchanged=true
fluent-enabled=true
fluent-threshold=0 s
fluent-stack=false
setSettings-replaces=true
```

**Analysis:** `base-unchanged=true` highlights that copying the map does not modify the original Configuration. `setSettings-replaces=true` proves that passing a single-entry map does **not automatically keep** other settings. `fluent-threshold=0 s` shows that `withoutThreshold` may use a different textual representation than the `0 ms` you set earlier while having the same meaning of no duration filtering.

This demo only inspects configuration; it does **not** `start`/`dump`. Do not conclude JFR recorded events just because the map returns the expected values; the next demo verifies an actual recorded file.

## 9. Runnable Demo 2 — Custom Event, Threshold, and .jfr File

`JfrRecordedEventsDemo` defines `WorkEvent` with `@Name("training.jfr.WorkEvent")`, `@Label`, `@Category`, `@Threshold("0 ms")`, and `@StackTrace(false)`. Two Recordings run sequentially so the test is clear and unaffected by multiple recordings merging settings:

- **Recording A:** enables WorkEvent, `withoutThreshold().withoutStackTrace()`, starts recording, calls `publish(1)`, `publish(2)`, `publish(3)`, stops and dumps. Reads the file with `RecordingFile`, filters by exact event name, and gets exactly 3 IDs with no stack traces.
- **Recording B:** enables the same WorkEvent but with `withThreshold(Duration.ofHours(1))`; emits one short event; stops/dumps and checks that the WorkEvent count equals **0**, proving threshold filters short events rather than scheduling them for later.

Save **`JfrRecordedEventsDemo.java`**:

```java
import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

public class JfrRecordedEventsDemo {
    @Name("training.jfr.WorkEvent")
    @Label("Work item")
    @Category({"Learning", "JFR"})
    @Threshold("0 ms")
    @StackTrace(false)
    static class WorkEvent extends Event {
        @Label("Request ID")
        int requestId;
        @Label("Action")
        String action;
    }

    static List<RecordedEvent> ownEvents(Path file) throws Exception {
        List<RecordedEvent> found = new ArrayList<>();
        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                if ("training.jfr.WorkEvent".equals(
                        event.getEventType().getName())) {
                    found.add(event);
                }
            }
        }
        return found;
    }

    static void publish(int id) {
        WorkEvent event = new WorkEvent();
        event.requestId = id;
        event.action = "process";
        if (event.isEnabled()) {
            event.begin();
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path first = Files.createTempFile("jfr-work-accepted-", ".jfr");
        Path second = Files.createTempFile("jfr-work-filtered-", ".jfr");
        try {
            try (Recording recording = new Recording(
                    Configuration.getConfiguration("default"))) {
                recording.setToDisk(true);
                recording.enable(WorkEvent.class)
                        .withoutThreshold()
                        .withoutStackTrace();
                recording.start();
                publish(1);
                publish(2);
                publish(3);
                recording.stop();
                recording.dump(first);
            }
            List<RecordedEvent> accepted = ownEvents(first);
            List<Integer> ids = new ArrayList<>();
            boolean noStacks = true;
            for (RecordedEvent event : accepted) {
                ids.add(event.getInt("requestId"));
                if (event.getStackTrace() != null) {
                    noStacks = false;
                }
            }
            System.out.println("accepted-count=" + accepted.size());
            System.out.println("accepted-ids=" + ids);
            System.out.println("accepted-no-stack=" + noStacks);

            try (Recording recording = new Recording(
                    Configuration.getConfiguration("default"))) {
                recording.enable(WorkEvent.class)
                        .withThreshold(Duration.ofHours(1))
                        .withoutStackTrace();
                recording.start();
                publish(4);
                recording.stop();
                recording.dump(second);
            }
            List<RecordedEvent> filtered = ownEvents(second);
            System.out.println("filtered-count=" + filtered.size());

            if (accepted.size() != 3 || !ids.equals(
                    java.util.Arrays.asList(1, 2, 3))
                    || !noStacks || !filtered.isEmpty()) {
                throw new AssertionError("JFR event settings mismatch");
            }
        } finally {
            Files.deleteIfExists(first);
            Files.deleteIfExists(second);
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrRecordedEventsDemo.java
java --add-modules jdk.jfr JfrRecordedEventsDemo
```

```text
accepted-count=3
accepted-ids=[1, 2, 3]
accepted-no-stack=true
filtered-count=0
```

### 9.1 Why Filter by Event Type?

JFR can record many JVM events due to the default configuration. Do not assert that `RecordingFile` contains only 3 records in total. The program filters using `event.getEventType().getName().equals("training.jfr.WorkEvent")` and then reads `event.getInt("requestId")`. Thus the expected count is for the **custom event**, not all system events.

### 9.2 Reading Large Recordings

`RecordingFile.readAllEvents(Path)` is convenient for small files, but can load a huge number of events onto the heap. For large files, use the sequential pattern:

```java
try (RecordingFile reader = new RecordingFile(path)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent event = reader.readEvent();
        // Filter event type and process record.
    }
}
```

This is an **excerpt** requiring `path` and JFR consumer imports. Java 11 Javadoc advises reading `.jfr` files only from **trusted sources**. Files may contain thread names, class/method/paths, hostnames, and sensitive custom fields; restrict read access, storage, and sharing.

### 9.3 Why Not Test Thresholds by Sleeping Close to the Threshold?

`Thread.sleep(10)` does not guarantee an event will always have an exact 10 ms duration on every OS/scheduler. Use a threshold far removed from the test event (e.g., one hour) or a time-bounded benchmark. The demo uses `Duration.ofHours(1)` so a brief few-CPU-operation event is not recorded, avoiding flaky tests.

## 10. Runnable Demo 3 — Parse JFC, Introspect, and Periodic Settings

`JfrSettingsInspectionDemo` uses JDK 11 APIs to:

1. Get `getContents()` from `default`, re-parse via `Configuration.create(new StringReader(...))`, and compare settings maps.
2. Write JFC contents to a temp file, parse with `Configuration.create(Path)`, and delete the file.
3. List `Configuration.getConfigurations()`.
4. Define event `InspectedEvent` with `@Enabled(false)`, `@Threshold("15 ms")`, `@StackTrace(false)`.
5. Call `EventType.getEventType(InspectedEvent.class)` and read `SettingDescriptor.getName()`/`getDefaultValue()`.
6. Confirm a normal custom event does not have `period` in metadata, whereas `jdk.CPULoad` can configure `period`.
7. Call `withPeriod(Duration.ofSeconds(2))` and print the duration representation JFR stores on the test runtime.

Save **`JfrSettingsInspectionDemo.java`**:

```java
import jdk.jfr.Configuration;
import jdk.jfr.Enabled;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.SettingDescriptor;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public class JfrSettingsInspectionDemo {
    @Name("training.jfr.InspectedEvent")
    @Enabled(false)
    @Threshold("15 ms")
    @StackTrace(false)
    static class InspectedEvent extends Event {
        int value;
    }

    static String defaultSetting(List<SettingDescriptor> descriptors,
                                 String name) {
        return descriptors.stream()
                .filter(d -> name.equals(d.getName()))
                .map(SettingDescriptor::getDefaultValue)
                .findFirst().orElse("<none>");
    }

    public static void main(String[] args) throws Exception {
        Configuration def = Configuration.getConfiguration("default");
        Configuration readAgain =
                Configuration.create(new StringReader(def.getContents()));

        Path file = Files.createTempFile("jfr-config-", ".jfc");
        boolean parsedFile;
        try {
            Files.write(file, def.getContents().getBytes(
                    StandardCharsets.UTF_8));
            Configuration fromFile = Configuration.create(file);
            parsedFile = !fromFile.getSettings().isEmpty();
        } finally {
            Files.deleteIfExists(file);
        }
        System.out.println("reader-settings-same="
                + readAgain.getSettings().equals(def.getSettings()));
        System.out.println("file-parse-has-settings=" + parsedFile);

        Set<String> names = Configuration.getConfigurations().stream()
                .map(Configuration::getName)
                .collect(Collectors.toSet());
        System.out.println("listed-default=" + names.contains("default"));
        System.out.println("listed-profile=" + names.contains("profile"));

        EventType type = EventType.getEventType(InspectedEvent.class);
        List<SettingDescriptor> descriptors = type.getSettingDescriptors();
        Set<String> settingNames = descriptors.stream()
                .map(SettingDescriptor::getName)
                .collect(Collectors.toSet());
        System.out.println("event-type=" + type.getName());
        System.out.println("has-enabled=" + settingNames.contains("enabled"));
        System.out.println("has-threshold="
                + settingNames.contains("threshold"));
        System.out.println("has-stackTrace="
                + settingNames.contains("stackTrace"));
        System.out.println("manual-event-has-period="
                + settingNames.contains("period"));
        System.out.println("default-enabled="
                + defaultSetting(descriptors, "enabled"));
        System.out.println("default-threshold="
                + defaultSetting(descriptors, "threshold"));
        System.out.println("default-stackTrace="
                + defaultSetting(descriptors, "stackTrace"));

        boolean cpuLoadExists =
                FlightRecorder.getFlightRecorder().getEventTypes().stream()
                .anyMatch(t -> "jdk.CPULoad".equals(t.getName()));
        System.out.println("jdk-cpuload-exists=" + cpuLoadExists);
        try (Recording recording = new Recording()) {
            recording.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofSeconds(2));
            System.out.println("cpu-load-period="
                    + recording.getSettings().get("jdk.CPULoad#period"));
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrSettingsInspectionDemo.java
java --add-modules jdk.jfr JfrSettingsInspectionDemo
```

**Verified stdout on test runtime:**

```text
reader-settings-same=true
file-parse-has-settings=true
listed-default=true
listed-profile=true
event-type=training.jfr.InspectedEvent
has-enabled=true
has-threshold=true
has-stackTrace=true
manual-event-has-period=false
default-enabled=false
default-threshold=15 ms
default-stackTrace=false
jdk-cpuload-exists=true
cpu-load-period=2000000000 ns
```

**Key point:** `@Enabled(false)`, `@Threshold("15 ms")`, and `@StackTrace(false)` set the **default metadata** of the event class, not a promise that a Recording cannot override them. `EventType.getSettingDescriptors()` indicates supported settings and defaults; `Recording.getSettings()` shows the Recording's configuration map, while `Event.isEnabled()/shouldCommit()` depend on active collection state.

One important detail: on the tested runtime, `withPeriod(Duration.ofSeconds(2))` was represented by JFR as the string **`"2000000000 ns"`**, not `"2 s"`. Both represent 2 seconds; portable tests should not compare exact display strings when the API does not guarantee a single textual form.

**Do not use `withPeriod` to "automate" a manual custom event.** An event is committed only when the application calls `commit` (or is registered via a separate periodic mechanism). `manual-event-has-period=false` in stdout clearly illustrates this.

## 11. Recording Events and Meaningful Measurements

### 11.1 Threshold Requires Real Duration

A snippet like:

```java
WorkEvent e = new WorkEvent();
e.requestId = 42;
e.begin();
doWork();
e.end();
if (e.shouldCommit()) e.commit();
```

is an **excerpt** requiring `doWork` to be implemented. If `doWork` completes faster than the threshold, the event is not recorded. To measure an async workflow, clearly define the start and end points of the work; do not assume the running thread corresponds to the entire workflow.

### 11.2 Periodic Events Differ from Duration Events

`jdk.CPULoad` can emit periodically; `jdk.JavaMonitorEnter` is a contention event with a duration threshold; `WorkEvent` is an application event emitted via explicit `commit` calls. They use different mechanisms. Do not put `period` on an unscheduled event and expect `Event.commit` to be invoked automatically every second.

### 11.3 Stack Trace and Privacy

Stack traces help locate the caller path of a slow event, but increase data volume and overhead. For events storing IDs or business content, the custom fields themselves can be sensitive even when `stackTrace=false`. Do not record passwords, tokens, raw request bodies, or unnecessary sensitive values. Restrict `.jfr` file permissions like critical telemetry data.

### 11.4 Runtime Concurrency

JFR can run with multiple Recordings. When two recordings have different enabled/threshold requirements, the JVM must combine conditions for event capture. Do not assume `Event.shouldCommit()` reflects only the single Recording you hold. If data contains secrets, design **field minimization and access control**, rather than relying solely on `@Enabled(false)`.

## 12. Advanced SettingDefinition and SettingControl

Java 11 also provides `@SettingDefinition` and `SettingControl` so custom events can define their own settings, such as filtering an event by category or pattern. `SettingControl` has:

- `getValue()`: returns a valid default/current setting value; must not be null.
- `setValue(String)`: receives setting text, validates the value, and updates state used to filter events.
- `combine(Set<String>)`: combines requirements from **multiple concurrent Recordings**, with no side effects, throwing no exceptions, returning a value allowing each Recording to capture at least the events it requested.

`@SettingDefinition` is placed on a method returning `boolean` and taking a `SettingControl` subclass as its parameter. If the method returns true, the event is allowed to commit according to the custom setting. This is infrastructure for specialized event filters; if you only need enabled/threshold/stackTrace, prefer built-in settings to reduce code and overhead.

**Do not invent arbitrary settings like `with("myFilter","...")` and assume JFR knows that filter.** The event class must declare a valid SettingDefinition/Control. For regex-based filters, validate patterns and benchmark performance; expensive matchers in hot loops can sharply increase overhead.

## 13. Configuration Files and CLI Tools

The JFR API works alongside JDK 11 tools. The following commands are **operational patterns**, not part of the stdout executed in the three demos:

```bash
# Use the real PID of the JVM to capture:
jcmd <PID> JFR.start name=diag settings=default duration=60s filename=diag.jfr
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=diag filename=diag-current.jfr

# Inspect events from a recording file using the JDK tool:
jfr print --events jdk.CPULoad diag.jfr
```

Replace `<PID>` with the actual number. `jcmd` requires appropriate attach permissions, and `filename` is resolved in the environment of the attached JVM. If the process runs in a container/remotely, pay attention to volumes/file permissions. `default` and `profile` are configuration names recognized by JFR; depending on setup, custom JFCs can be used.

When an application has both a command-line JFR recording and a Recording created via the Java API, the two recordings can run concurrently; monitor CPU/disk/retention and prevent unauthorized capture of events from another recording.

## 14. Practical Operations Plans

**Scenario A — Long-running service monitoring:** start from `default`, choose appropriate CPU/GC periods, set size/age/duration limits or data rotation, measure actual overhead, and ensure repository disk capacity.

**Scenario B — Investigating slow failures:** enable application events with a 100 ms threshold and stack trace if needed, capture over a bounded window, check request ID/operation metadata, and avoid keeping stack traces on every tiny event if too costly.

**Scenario C — Incident profiling:** you can use `profile` for a short measurement window, but never leave it on indefinitely; compare baseline, p95/p99 latency, CPU, allocation, and file size.

**Scenario D — Security compliance:** define an event schema excluding sensitive fields, control file permissions and retention, audit who can trigger JFR/read data, and never attach tokens/PII to stacks/events.

### 14.1 Setting Decision Criteria

| Question | Appropriate Decision |
|---|---|
| Is this event needed 24/7? | Default enabled state and overhead budget |
| How frequently does the event fire? | Threshold, custom sampling, or period if periodic |
| Is the caller path needed? | Enable stackTrace only where needed |
| How much data to keep? | Recording maxAge/maxSize, size quota |
| Is there sensitive data? | Schema redaction, access control, retention |
| Need real-time streaming analysis? | Check JDK baseline and APIs; Java 11 primarily uses Recording/RecordingFile |
| Multiple Recordings in the same JVM? | Check effective settings and merge behavior |
| Need shared configuration across apps? | Separate version-controlled JFC |

## 15. QA Matrix

| Case | Setup | What to Verify |
|---|---|---|
| default | `getConfiguration("default")` | Name and settings non-empty |
| profile | `getConfiguration("profile")` | Configuration present on test runtime |
| JFC Reader | `create(new StringReader(contents))` | Map matches original |
| JFC Path | Save temp `.jfc` then `create(path)` | Parses validly and cleans up file |
| Map patch | Copy base and put keys | Recording contains overrides |
| No mutation | Edit copied map | Original Configuration unchanged |
| setSettings replace | Single-entry map | Recording has only one explicit entry |
| Fluent | `enable(...).withoutThreshold()` | Corresponding enabled and threshold |
| enable class | `enable(CustomEvent.class)` | Event class enabled |
| Stack off | `withoutStackTrace()` | Event has no stack |
| Threshold short | `withThreshold(1h)` | Ultra-short event filtered |
| Custom events | Commit three events | IDs 1, 2, 3 match |
| JFR file | Dump and consume | Read exact type, don't count other events |
| EventType | `getSettingDescriptors()` | Exact setting names |
| Annotation defaults | `@Enabled(false)`... | Metadata defaults accurate |
| Manual event period | Ordinary custom event | Does not automatically have period |
| JVM periodic event | `jdk.CPULoad` | Period set meaningfully |
| Multi Recording | Two overlapping recordings | Do not assume absolute isolation |
| Runtime budget | setMaxAge/maxSize | Retention and size managed |
| File privacy | Dump containing fields | Permissions, retention, no secret leaks |
| Java11 API | Build `--release 11` | Do not use JDK14+ classes |

**Test stability:** do not assert total count of all JVM events in a recording, do not assert file byte size, do not rely on exact `Thread.sleep` near a threshold, and do not hardcode duration strings when the provider can canonicalize them.

## 16. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct Practice |
|---|---|---|
| Confusing `.jfc` with `.jfr` | Wrong parser used | Configuration for JFC; RecordingFile for JFR |
| Using `Recording()` thinking it loaded `default.jfc` | Desired baseline settings may be missing | Use `new Recording(Configuration)` |
| Mutating `Configuration.getSettings()` to change the original | Configuration does not change | Copy and pass into Recording |
| Calling `setSettings` with a single-entry map expecting merge | Old event overrides lost | Copy full map then patch |
| Calling `setSettings` with old map after fluent enable | Overwrites fluent settings | Control configuration order |
| Using label instead of event name | Key mismatch | Use `EventType.getName()` |
| Persisting numeric event IDs across JVMs | Unstable across runs | Use name or runtime-scoped ID |
| Treating threshold as a timer | Misunderstand why events are filtered | Duration filter, does not create periodic events |
| Assuming period applies to every custom Event | No periodic hook | Check descriptors and emission source |
| Comparing strictly to string `"2 s"` | Runtime may store `"2000000000 ns"` | Compare duration semantics |
| Not configuring retention/size | Exceeds disk/heap budget | MaxAge, MaxSize, Duration, quotas |
| Enabling stackTrace on every event | High overhead and volume | Enable selectively |
| Assuming `@Enabled(false)` completely protects secrets | Another Recording can enable it | Data minimization, file access controls |
| Writing raw tokens into custom events | Secret leaks | Redact and review schema |
| Counting all events in JFR to verify custom events | Wrong due to other JVM events | Filter by EventType name |
| `readAllEvents` on multi-GB files | Consumes heap | Read sequentially with RecordingFile |
| Not closing Recording/RecordingFile | Resource leaks | try-with-resources |
| Using `RecordingStream` in Java 11 code | API introduced in Java 14 | For Java 11 use Recording/RecordingFile |
| Leaving profile enabled 24/7 unmeasured | High latency/data volume | Monitored, time-boxed profiling |
| Letting external callers edit arbitrary JFC | May enable sensitive data capture | Authn/authz, allowlist, audit |

## 17. Exercises with Answers

**1.** How do `service.jfc` and `service.jfr` differ?  
**Answer:** JFC contains XML configuration/settings; JFR contains recorded events. Use `Configuration.create` for JFC and `RecordingFile` for JFR.

**2.** After `new Recording(Configuration.getConfiguration("default"))`, does calling `setSettings(Map.of("x#enabled","true"))` merge?  
**Answer:** No, it replaces the settings map. Here `x` is just an illustrative event name; an actual event name is needed.

**3.** Can you modify `config.getSettings()` and assume `config` has changed?  
**Answer:** No; use a new map to create/configure a Recording.

**4.** What does `withThreshold(Duration.ofMillis(20))` do to an event with a 3 ms duration?  
**Answer:** The event is filtered out; it does not wait 17 ms before recording.

**5.** Does `withPeriod(Duration.ofSeconds(1))` make a normal custom event auto-commit every second?  
**Answer:** No; the event must support an actual periodic mechanism.

**6.** Can an event with `@Enabled(false)` be enabled via `Recording.enable(MyEvent.class)`?  
**Answer:** Yes; annotations are defaults, and a Recording can override them.

**7.** Which API discovers whether an event supports `stackTrace`, `threshold`, and `period`?  
**Answer:** `EventType.getSettingDescriptors()` and `SettingDescriptor.getName()`.

**8.** `@Name("training.jfr.WorkEvent")` and `@Label("Work")`: what is the enabled key?  
**Answer:** `training.jfr.WorkEvent#enabled`, not the label.

**9.** With 100,000 events recorded in a file, why shouldn't you always use `RecordingFile.readAllEvents`?  
**Answer:** It can consume substantial heap; use `hasMoreEvents/readEvent` to read sequentially.

**10.** A service has two concurrent recordings: one wants an event disabled and one wants it enabled. Does `Event.isEnabled()` necessarily reflect only the first recording?  
**Answer:** No. JFR aggregates requirements across multiple recordings; consider effective settings.

**11.** Why does `cpu-load-period=2000000000 ns` not contradict `Duration.ofSeconds(2)`?  
**Answer:** Both represent 2 seconds. Do not misinterpret differing string formats.

**12.** A recording has `stackTrace=false`. Can you be confident the JFR file contains no sensitive data?  
**Answer:** No. Custom fields, system events, and metadata can still be sensitive; enforce schemas and file permissions.

**13.** You want a unified configuration across multiple deployments: should you edit `default.jfc` inside the JDK?  
**Answer:** No. Create a separate version-controlled JFC and distribute it per policy.

**14.** A snippet using `jdk.jfr.consumer.RecordingStream` is meant to compile with `--release 11`. Is that valid?  
**Answer:** No. RecordingStream was introduced in Java 14; use the Java 11 APIs in this lesson.

**15.** Why is `recording.close()` needed after dumping?  
**Answer:** To release JFR resources; use try-with-resources to guarantee cleanup even on exceptions.

## 18. Official Still-Applicable Sources

- [Java SE 11 — Configuration](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html): built-in/JFC configs, settings map, and contents.
- [Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): constructors, setSettings, enable/disable, start/stop, dump, retention.
- [Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): withThreshold, withPeriod, withStackTrace, and with().
- [Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): begin/end/isEnabled/shouldCommit/commit.
- [Java SE 11 — EventType](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html): name, metadata, getSettingDescriptors.
- [Java SE 11 — SettingDescriptor](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/SettingDescriptor.html): default value and setting name.
- [Java SE 11 — jdk.jfr package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): eventName#setting syntax and standard settings.
- [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading events from JFR files.
- [Java SE 11 — SettingControl](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/SettingControl.html) and [SettingDefinition](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/SettingDefinition.html): custom settings.
- [Java SE 14 — RecordingStream](https://docs.oracle.com/en/java/javase/14/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): introduced in Java 14, not part of the Java 11 baseline.
- [Java SE 11 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html): JFR CLI and recording options.
- [Dev.java — Configuring JFR](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): hierarchy of recording options, configuration, and event settings.

**Conclusion:** `Configuration` selects the baseline set of event settings, `Recording` creates the session and manages its lifecycle, `EventSettings` overrides enabled/threshold/stackTrace/period, and `EventType/SettingDescriptor` verifies which settings are actually supported. In Java 11, reliable practice is to **copy the map before calling `setSettings`**, configure event settings before `start`, collect only necessary data, enforce quotas/retention, and read back `.jfr` files to verify. Never confuse threshold with period, a configuration map with an active recording, or JFR being enabled with permission to capture sensitive data.