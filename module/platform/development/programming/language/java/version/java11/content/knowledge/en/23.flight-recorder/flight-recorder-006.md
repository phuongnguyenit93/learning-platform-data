# Configuring JDK Flight Recorder: `default`, `profile`, and `.jfc` Files (Java 11+)

## 1. Lesson Objectives

**JDK Flight Recorder (JFR)** is a diagnostic event-recording system built into the JVM. JFR can collect data on CPU, threads, GC, allocations, locks, I/O, class loading, and **application-defined events** with overhead controlled through configuration. In Java 11, Flight Recorder entered OpenJDK under **JEP 328** and remains a current monitoring and profiling tool in modern JDKs.

This lesson focuses on **three easily confused items**:

1. **`default` / `default.jfc`:** built-in JFR configuration geared toward continuous collection with relatively low overhead.
2. **`profile` / `profile.jfc`:** built-in configuration enabling richer data for performance investigations over a bounded window.
3. **Custom `.jfc` file:** an XML **JFR configuration file** specifying which events are enabled along with event settings such as `threshold`, `period`, `stackTrace`, and template controls if present.

After this lesson, you will be able to:

- Decide when to use `default`, `profile`, or a custom configuration.
- Start or adjust a recording via **JVM startup option**, **`jcmd`**, or the **`jdk.jfr` API**.
- Understand how `.jfc` files affect event settings and distinguish them from **`.jfr`** files containing recorded results.
- Author a minimal `.jfc`, derive a configuration from a built-in template, and verify with a Java 11 example that **actually compiles and runs**.
- Avoid mistakes such as overly heavy recording configs, missing events, unbounded storage, or expecting newer JDK commands to exist on every JDK 11 deployment.

**Applicable Special Note:** use only **current APIs and practices**. Guides mentioning `jfr configure` in newer JDKs will be explicitly noted as **not necessarily present on JDK 11**; the main runnable examples use only public Java 11 APIs.

## 2. At What Level Does JFR Operate?

JFR has **event types**, each with metadata and data fields; for example:

- `jdk.ExecutionSample`: execution samples for inspecting CPU hot methods.
- `jdk.CPULoad`: periodic CPU load information.
- `jdk.GarbageCollection`: garbage collection events.
- `jdk.JavaMonitorEnter`: monitor contention data when configured appropriately.
- `jdk.SocketRead` / `jdk.SocketWrite`: socket I/O events when enabled and meeting thresholds.
- `lesson.Work`: example custom event declared by an application via `jdk.jfr.Event`.

Events are **not always enabled** and are **not necessarily recorded on every occurrence**. A JFR configuration can set `enabled=false`, thresholds, sampling periods, or stack trace limits. Therefore, a `.jfr` file lacking an expected event **is not enough to conclude** the event never occurred.

Diagram:

```text
Running JDK/JVM + application
   |  emits event types: CPU/GC/Thread/I/O/custom...
   v
JFR event settings from default/profile/custom .jfc
   |  enabled, threshold, period, stackTrace, ...
   v
Active recording
   |  retention/buffer/disk/limits
   v
Output .jfr file
   |  jfr summary / jfr print / JDK Mission Control / consumer API
   v
Analysis: CPU, GC, contention, allocation, latency, custom events
```

A JVM can manage **multiple recordings** with separate settings and lifecycles. Do not assume "enabling JFR" means every event appears in every recording. Recording files, configuration files, memory buffers, and retention limits are distinct concerns.

## 3. Distinguishing `.jfc`, `.jfr`, and a JFR Recording

| Concept | Format / Role | Read or Created By |
| --- | --- | --- |
| **`default.jfc`** | Built-in XML event configuration aimed at low overhead | JFR via `settings=default` or `Configuration.getConfiguration("default")` |
| **`profile.jfc`** | Built-in XML event configuration aimed at deeper investigation | JFR via `settings=profile` or `Configuration.getConfiguration("profile")` |
| **`custom.jfc`** | Application-tailored XML event configuration | JFR via `settings=/path/custom.jfc`, or `Configuration.create(Path)` |
| **Recording** | Object/session recording a set of events in the JVM, with a lifecycle | `-XX:StartFlightRecording`, `jcmd JFR.start`, `jdk.jfr.Recording` |
| **`snapshot.jfr`** | **Binary recording** file containing actual event data | `jcmd JFR.dump`, recording dump/stop, or `dumponexit` |
| **JDK Mission Control (JMC)** | GUI tool for analyzing recordings and designing configurations | Opens `.jfr` files and manages templates per tool version |

**A `.jfc` is not an event recording.** Opening a `.jfc` shows XML configuration, not timestamps or threads of recorded events. **A `.jfr` is not a settings file**; it contains runtime data.

Mnemonic:

```text
*.jfc = CONFIGURE what/how to record
*.jfr = RESULTS of recording
```

Both files can involve sensitive metadata: `.jfr` can expose stack traces, thread names, classes, paths, environment properties, or application event payloads; protect files, storage locations, and access permissions accordingly.

## 4. `default` vs. `profile`: Priorities and Trade-Offs

Both templates are typically present in the JDK at:

```text
<JAVA_HOME>/lib/jfr/default.jfc
<JAVA_HOME>/lib/jfr/profile.jfc
```

Exact paths depend on the installed JDK runtime; for containers and custom runtime images, inspect the **JDK/JRE running the program**, not only the build JDK.

### 4.1. Comparison Table

| Criterion | `default` | `profile` |
| --- | --- | --- |
| Goal | **Continuous or long-term** recording balancing data and cost | **Short-term** recording for detailed performance investigation |
| Overhead | Relatively low across many workloads | Usually higher due to more events/sampling |
| Size | Typically smaller over the same interval | Typically more data; requires time/size bounds |
| Detail level | Sufficient for routine telemetry/triage | Easier to spot hot methods, allocation/sampling, blocking, and finer symptoms |
| When to use | Production baseline, long-term observation, moderate history | Investigating a CPU/GC/latency incident, load test, performance profiling |
| Setting name | `settings=default` or `default.jfc` | `settings=profile` or `profile.jfc` |
| Risk | May **omit** specific events you need | May **add noticeable cost** on sensitive workloads and generate large files |

JFR documentation describes `default.jfc` as low-overhead and suitable for continuous recording, while `profile.jfc` collects more data for profiling. **Never guarantee a fixed overhead percentage** for every JVM: it depends on CPU, event counts, stack trace frequency, allocation rate, I/O, threshold filters, JDK version, and the application.

### 4.2. Template Names Are Not an Immutable Event List

Do not assume `default`/`profile` always enable the **exact same event set and thresholds** across JDK 11, 17, 21, 25, or 26. Template contents can change across JDK versions, vendors, and security updates.

When you need to verify which events are enabled:

1. Identify the **actual runtime JDK**.
2. Inspect `$JAVA_HOME/lib/jfr/default.jfc` / `profile.jfc` or use `jdk.jfr.Configuration`.
3. Check the specific event type and setting, e.g., `jdk.ExecutionSample#enabled` or `jdk.SocketRead#threshold` if that event defines that setting.
4. Inspect recording output and distinguish **disabled event** from **event never triggered** or **filtered by threshold/sampling**.

The Java demo in Section 9 compares the two configurations using actual maps instead of hardcoding event counts or ordering from one JDK release.

### 4.3. Choosing a Template by Problem

- **Monitoring a service long-term:** start with `default`, bound recording age/size, maintain a dump policy, and protect files.
- **Investigating a CPU spike:** open a **short-duration `profile`** recording, compare against baseline, and inspect method samples and stack traces.
- **Explaining unusual pauses/GC:** start from `default`; if key details are missing, enable `profile` or targeted event settings for the diagnostic goal.
- **Needing only one custom business event:** keep `default` and add `lesson.Work#enabled=true`, avoiding full `profile` if unnecessary.
- **Ultra-latency-sensitive production hosts:** benchmark overhead under real load and enable only the minimum required events. Do not run `profile` continuously just because "more data is better."

## 5. What `.jfc` Controls vs. Recording Options

Distinguish **event settings** from **recording options**:

| Group | Example | Meaning |
| --- | --- | --- |
| **Event setting** | `jdk.ExecutionSample#enabled=true` | Which event types to collect |
| **Event setting** | `jdk.ExecutionSample#period=20 ms` | Collection interval for events supporting `period` |
| **Event setting** | `jdk.SocketRead#threshold=20 ms` | Record only events exceeding duration threshold when supported |
| **Event setting** | `lesson.Work#stackTrace=false` | Whether to attach stack traces for supported event types |
| **Recording option** | `name=baseline` | Names the recording for check, dump, stop |
| **Recording option** | `duration=60s` | How long the recording runs |
| **Recording option** | `filename=/path/report.jfr` | Output file path |
| **Recording option** | `maxage=1h`, `maxsize=256m` | Retention limits on data kept in the repository |
| **Recording option** | `dumponexit=true` | Writes output on JVM exit per startup recording semantics |

**`.jfc` primarily defines event settings and supporting UI controls/metadata.** It does not itself create a 60-second recording, pick a PID, or manage destination filenames or cleanup. Those are specified when creating or controlling a recording.

Some newer JFR tools allow overriding event settings from the command line with specific override rules; **do not copy new CLI event-level flags into a Java 11 guide** without checking the target JDK. On Java 11, the consistent approach is `settings=default/profile/path` or **`Recording.enable(...)`/`setSettings(...)`** via the public API.

## 6. Starting a Recording with `-XX:StartFlightRecording`

If you control JVM launch, you can enable JFR in the startup command:

```bash
java -XX:StartFlightRecording=settings=default,dumponexit=true,filename=baseline.jfr MyApp
```

This is an **illustrative command**. `MyApp` must be a real class/application with the appropriate classpath/module path supplied.

Meaning:

- `settings=default`: picks the built-in `default.jfc` template.
- `filename=baseline.jfr`: path where the `.jfr` file is written (relative paths resolve against the **JVM's working directory**).
- `dumponexit=true`: writes collected data to the file when the JVM exits via a supported shutdown path. Do not treat this as a guarantee if the process receives `kill -9`, crashes before dumping, or lacks write permission.
- `-XX:StartFlightRecording`: JFR JVM option, placed **before the application class/JAR**.

For time-bounded investigation:

```bash
java -XX:StartFlightRecording=settings=profile,duration=60s,filename=profile.jfr MyApp
```

If the app runs longer than 60 seconds, the recording runs for the configured duration and writes the file as specified. If the app exits earlier than `duration`, consider `dumponexit=true` or use a workload lasting long enough to gather meaningful data.

### 6.1. Option Syntax and Separators

Correct syntax:

```text
-XX:StartFlightRecording=name=bootstrap,settings=default,filename=boot.jfr
```

**Options are separated by commas `,`** within a single JVM option. Do not write `-XX:StartFlightRecording=settings=default settings=profile` as if they were separate JVM flags.

Windows PowerShell command:

```powershell
java '-XX:StartFlightRecording=settings=profile,dumponexit=true,filename=profile.jfr' -cp . MyApp
```

Quotes protect the option string when paths or shell rules require it. For paths with spaces, be careful how the shell passes the single JVM argument intact.

**A note on filenames:** `profile.jfc` is a **config**, whereas `profile.jfr` is a **result**. Name output files with timestamps and purpose to avoid overwriting or confusing them with configurations.

### 6.2. Testing a Minimal Startup Command

A minimal program solely for testing the JVM option:

```java
public class JfrStartupDemo {
    public static void main(String[] args) {
        long sum = 0;
        for (int i = 0; i < 100000; i++) {
            sum += i;
        }
        System.out.println("calculated: " + sum);
    }
}
```

Compile and run:

```bash
javac --release 11 JfrStartupDemo.java
java -XX:StartFlightRecording=settings=default,dumponexit=true,filename=startup.jfr JfrStartupDemo
jfr summary startup.jfr
```

**Tested stdout of `JfrStartupDemo`:**

```text
calculated: 4999950000
```

JFR startup may also print **`[info][jfr,startup]`** lines to the console depending on JDK/logging configuration; timestamps, PID, path, and `jfr summary` statistics vary per run. Do not treat them as fixed application stdout.

Note that a very short program will capture few CPU samples; having a valid `.jfr` file **does not guarantee enough samples were collected** for CPU hotspot analysis.

## 7. Starting a Recording on a Running JVM with `jcmd`

When a service is already running, the JDK's `jcmd` tool can send diagnostic commands to the target JVM (when permitted):

```bash
jcmd -l
jcmd 12345 JFR.start name=baseline settings=default maxage=1h maxsize=256m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=baseline filename=baseline-snapshot.jfr
jcmd 12345 JFR.stop name=baseline
```

Replace `12345` with the **actual PID of the JVM to diagnose**. These commands are illustrative; never run them against production JVMs without authorization and a clear purpose.

**Flow:**

1. `jcmd -l` lists JVMs visible in the current environment. It may not list JVMs in separate containers or user namespaces.
2. `JFR.start` creates a `baseline` recording using `settings=default`.
3. `JFR.check` inspects active recordings and identifying details.
4. `JFR.dump name=baseline filename=...` writes a `.jfr` snapshot **without stopping** the running recording.
5. `JFR.stop name=baseline` stops the named recording.

To start a short-term profiling recording:

```bash
jcmd 12345 JFR.start name=investigation settings=profile duration=60s filename=investigation.jfr
```

To use a custom file:

```bash
jcmd 12345 JFR.start name=custom settings=/opt/app/jfr/custom.jfc duration=60s filename=/opt/app/recordings/custom.jfr
```

**Syntax difference from startup:** after `jcmd PID JFR.start`, `key=value` pairs are normally **space-separated**. `jcmd` attach must be permitted by OS/process permissions, JVM packaging, and attach configuration. In containers, verify the PID namespace and where the **target process** writes files.

### 7.1. Do Not Confuse `maxage` / `maxsize` with Fixed Output File Size

`maxage` and `maxsize` control retained data in the repository; they are useful for continuous recordings. `maxsize=256m` **does not mean** every snapshot is exactly 256 MB. Event count, chunking, buffer flushes, and retention all affect size.

Do not pass `maxage=0` or `maxsize=0` assuming it harmlessly "turns off limits": depending on the option, `0` can mean **unlimited**. For long-running services, set explicit bounds and monitor disk space to prevent filling the volume.

## 8. `.jfc` File Structure: XML and Event Settings

A JFC configuration has a `<configuration>` root element and `<event>` elements containing `<setting>` tags. It may include `<control>` elements and metadata representing higher-level options read by JDK Mission Control.

A **valid minimal file** for an application-defined event:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration version="2.0" label="Minimal" provider="Local">
  <event name="lesson.JfcOnly">
    <setting name="enabled">true</setting>
    <setting name="stackTrace">false</setting>
  </event>
</configuration>
```

This example was tested with `Configuration.create(Reader)` on a Java 11-capable JDK and used to record an event. It **does not replace `default.jfc` in production**, as it omits most system event settings. Treat it as a **fixture** for studying syntax, not a complete JVM monitoring template.

### 8.1. Field Meanings

- `configuration version="2.0"`: JFC schema version, **not** Java version 2.0.
- `label`: display name shown in configuration tools.
- `provider`: configuration provider metadata.
- `event name="lesson.JfcOnly"`: **full name** of the event type, e.g., from `@Name("lesson.JfcOnly")` on a Java class extending `jdk.jfr.Event`.
- `setting name="enabled"`: enables/disables the event.
- `setting name="stackTrace"`: requests with/without stack traces when the event supports that setting.

Another JDK event configuration snippet:

```xml
<event name="jdk.SocketRead">
  <setting name="enabled">true</setting>
  <setting name="threshold">20 ms</setting>
  <setting name="stackTrace">true</setting>
</event>
```

This is only an **illustrative XML fragment inside a valid `<configuration>`**. Setting names depend on the `EventType`; do not blindly add `period` to every event or `threshold` to an event that does not support thresholds.

### 8.2. Common Event Settings

| Setting | Example Values | When Useful? |
| --- | --- | --- |
| `enabled` | `true`, `false` | Enable/disable event type to control overhead |
| `threshold` | `20 ms` | Store only duration events exceeding threshold |
| `period` | `20 ms` or `1 s` | Control interval for periodic/sampling events if supported |
| `stackTrace` | `true`, `false` | Pinpoint call sites/hot paths at added cost |

**Not every event supports all four settings.** To inspect runtime metadata, call `FlightRecorder.getFlightRecorder().getEventTypes()` and check `EventType.getSettingDescriptors()`, or use JFR/JMC tools per JDK version. A similarly named setting does not prove the JVM applies it to that event.

### 8.3. JFC Files Can Contain Controls/Expressions

The two built-in templates may define controls for configuration via UI or supported tools, such as selecting profiling level or group settings. If editing manually, **keep XML valid** and preserve referenced control expressions. Do not strip control blocks without understanding their dependencies, as event settings may evaluate against them.

After editing a file, validate by:

1. Parsing with `Configuration.create(Path)` on the **exact target JDK runtime**.
2. Inspecting `Configuration.getSettings()` to verify the event-setting map resolved as expected.
3. Creating a test `Recording` and actually recording a target event.
4. Running `jfr summary` / `jfr print` to confirm output rather than relying solely on readable XML.

## 9. How to Create `custom.jfc` Safely From a Standard Template

### 9.1. Recommendation: Copy Instead of Editing JDK Files

Never edit directly:

```text
$JAVA_HOME/lib/jfr/default.jfc
$JAVA_HOME/lib/jfr/profile.jfc
```

Reasons: standard files are managed by the JDK distribution, can be overwritten on updates, and edits unexpectedly affect every process sharing that runtime.

Sensible workflow:

1. Choose `default.jfc` or `profile.jfc` as the base.
2. Copy it to an **application-managed config directory**, e.g., `config/jfr/service.jfc`.
3. Enable/disable only the needed events and adjust threshold/period/stackTrace with clear rationale.
4. Validate via `Configuration.create(Path)` and run a short recording in a test environment.
5. Evaluate overhead, file size, sensitive data, and rollout policy.
6. Reference via `settings=/path/to/service.jfc` or `new Recording(Configuration.create(path))`.

POSIX shell example:

```bash
cp "$JAVA_HOME/lib/jfr/default.jfc" ./service.jfc
```

Windows PowerShell example:

```powershell
Copy-Item -LiteralPath "$env:JAVA_HOME\lib\jfr\default.jfc" -Destination .\service.jfc
```

**Verify `JAVA_HOME` points to the right runtime JDK.** In layered container/image setups, configs tested against one JDK may not share identical events or settings with another.

### 9.2. Current Tools for Editing `.jfc`

- **JDK Mission Control (JMC)** provides a UI for creating or tuning recording templates and analyzing results. Work from a copy of the original template rather than editing the JDK's bundled file.
- **Newer JDKs supporting `jfr configure`** (e.g., JDK 21/25) can generate configs from templates and override event settings; **do not assume this command exists on every JDK 11 build**. Check `jfr help configure` on your JDK.
- **On Java 11**, the reliable, portable way is copying an existing `.jfc` file and editing valid syntax, or using `jdk.jfr.Configuration`/`Recording` in application code.

Example **only for newer JDKs that have `jfr configure`**:

```bash
jfr configure --input default.jfc --output service.jfc
jfr help configure
```

This illustrative syntax is from modern JDKs; **do not make it a Java 11 requirement**. When overriding a specific setting, verify exact event names, settings, and shell quoting rules via `jfr help configure`.

### 9.3. Do Not Replace `default` With an "Empty" JFC Unless Intentional

If you write a `.jfc` enabling only `lesson.JfcOnly`, JDK built-in events will not receive the settings from `default.jfc`. That works well for **unit testing a single event**, but removes the CPU/GC/lock telemetry production relies on.

If you want "`default` + one custom event," copy `default.jfc` and add/update `<event>`, or in Java code copy **`Configuration.getConfiguration("default").getSettings()`** into a mutable map and apply deliberate overrides.

## 10. Public API `jdk.jfr.Configuration` (Java 11+)

You do not need `jcmd` to work with JFR settings in Java. `jdk.jfr.Configuration` provides:

| API | Role |
| --- | --- |
| `Configuration.getConfiguration("default")` | Retrieves the built-in `default` configuration |
| `Configuration.getConfiguration("profile")` | Retrieves the built-in `profile` configuration |
| `Configuration.getConfigurations()` | Lists built-in configurations provided by the JVM |
| `Configuration.create(Path)` | Reads, parses, and builds a config from a `.jfc` file |
| `Configuration.create(Reader)` | Reads JFC from a character stream, useful for tests/generators |
| `configuration.getName()` | Identifying config name, e.g., `default`/`profile` |
| `configuration.getSettings()` | Map of `event-name#setting-name` → setting value |
| `configuration.getContents()` | Text content of the configuration, handy for writing a copy |
| `new Recording(configuration)` | Creates a recording from the loaded configuration |

**`getSettings()` returns a map representing configuration contents.** Mutating that map **does not modify** the `Configuration`. Similarly, `Recording.getSettings()` is not a live backing map where putting a key automatically takes effect; to replace settings, call `recording.setSettings(map)`.

`Configuration.create(Path)` can throw `IOException` if unreadable or `ParseException` if malformed. Do not simply catch `Exception` and ignore it: report the path, JDK version, and cause appropriately (without logging secrets).

### 10.1. Are Module Flags Needed?

Module **`jdk.jfr`** is a standard JDK module; the lesson examples compile with `javac --release 11` without internal APIs. If your application uses `module-info.java` in a **named module** and calls JFR APIs directly, declare:

```java
module example.monitoring {
    requires jdk.jfr;
}
```

This is an **illustrative module descriptor**, not a standalone Java app. On the classpath / unnamed module as used in the demos, no `module-info.java` is needed.

## 11. Complete Java 11 Example: Read `default`/`profile`, Write `.jfc` Copy, Record `.jfr`

This example is designed to:

1. Load **`default`** and **`profile`** via `Configuration.getConfiguration`.
2. Compare the **actual running JDK's configurations** instead of hardcoding event counts or thresholds.
3. Write a **verbatim copy** of `default` as `custom-default.jfc` in the test directory, then parse it back with `Configuration.create(Path)`.
4. Use `new Recording(readBack)` to create a recording from that configuration.
5. Enable custom event `lesson.Work` via `Recording.enable(Work.class)`.
6. Commit 3 events, stop the recording, and dump to `sample.jfr`.
7. Read `.jfr` with `RecordingFile.readAllEvents`, verifying count and sum.

**File `JfrSettingsDemo.java`:**

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.List;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrSettingsDemo {
    @Name("lesson.Work")
    @Label("Work unit")
    public static class Work extends Event {
        @Label("Unit number")
        public int unit;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass a writable directory");
        }

        Configuration low = Configuration.getConfiguration("default");
        Configuration detail = Configuration.getConfiguration("profile");
        System.out.println("default name: " + low.getName());
        System.out.println("profile name: " + detail.getName());
        System.out.println("configurations differ: " +
                !low.getSettings().equals(detail.getSettings()));

        Path custom = Path.of(args[0], "custom-default.jfc");
        Files.writeString(custom, low.getContents(), StandardCharsets.UTF_8);
        Configuration readBack = Configuration.create(custom);
        System.out.println("custom .jfc settings match: " +
                low.getSettings().equals(readBack.getSettings()));

        Path output = Path.of(args[0], "sample.jfr");
        try (Recording recording = new Recording(readBack)) {
            recording.setName("java11-jfr-demo");
            recording.setMaxSize(16L * 1024 * 1024);
            recording.enable(Work.class).withoutStackTrace();

            recording.start();
            for (int unit = 1; unit <= 3; unit++) {
                Work event = new Work();
                event.unit = unit;
                event.commit();
            }
            recording.stop();
            recording.dump(output);
        }

        List<RecordedEvent> events = RecordingFile.readAllEvents(output);
        long count = events.stream()
                .filter(event -> event.getEventType()
                        .getName().equals("lesson.Work"))
                .count();
        int sum = events.stream()
                .filter(event -> event.getEventType()
                        .getName().equals("lesson.Work"))
                .mapToInt(event -> event.getInt("unit"))
                .sum();
        System.out.println("custom event count: " + count);
        System.out.println("custom event units sum: " + sum);
        System.out.println("recording file nonempty: " +
                (Files.size(output) > 0));
    }
}
```

**Run:** create directory `jfr-output` beforehand; on OSes with a standard shell:

```bash
mkdir jfr-output
javac --release 11 -encoding UTF-8 JfrSettingsDemo.java
java JfrSettingsDemo jfr-output
jfr summary jfr-output/sample.jfr
jfr print --events lesson.Work jfr-output/sample.jfr
```

With PowerShell on Windows:

```powershell
New-Item -ItemType Directory -Force -Path .\jfr-output
javac --release 11 -encoding UTF-8 JfrSettingsDemo.java
java JfrSettingsDemo .\jfr-output
jfr summary .\jfr-output\sample.jfr
jfr print --events lesson.Work .\jfr-output\sample.jfr
```

**Exact tested Java output of `JfrSettingsDemo` (7 lines):**

```text
default name: default
profile name: profile
configurations differ: true
custom .jfc settings match: true
custom event count: 3
custom event units sum: 6
recording file nonempty: true
```

Separate output from `jfr summary` and `jfr print` contains **metadata, timestamps, event sizes, and runtime/JDK-specific fields**, so exact line-by-line matching is unnecessary. In testing, `jfr summary` recognized the file as valid and listed `lesson.Work` with **3 events**.

### 11.1. Why Is This Output Reliable?

- `default name` and `profile name`: built-in configurations by standard names.
- `configurations differ: true`: the `default` and `profile` files provided by the running JDK have distinct event settings. **Do not hardcode the count of settings** as it changes across JDKs.
- `custom .jfc settings match: true`: a verbatim copy of `default` is parsed back and its setting map matches.
- `recording.enable(Work.class)` explicitly enables the custom event even though the default template does not define it.
- `count=3` and `sum=6`: the program commits values 1, 2, 3, and JFR records those exact events.
- `recording.dump(output)` after `stop()` writes the file before the recording closes; `try-with-resources` then releases resources.
- `RecordingFile.readAllEvents` is convenient for **small demo files**, not for loading multi-GB `.jfr` files into RAM. For large files, iterate event by event with `RecordingFile` or use JMC/JFR tools.

**Environment note:** the program requires a JDK supporting Flight Recorder and directory write permissions. A runtime image stripped of the `jdk.jfr` module will not run it; use a full JDK or package the needed module.

### 11.2. Illustrative Example for Reading Larger Recording Files

```java
try (RecordingFile file = new RecordingFile(recordingPath)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if ("lesson.Work".equals(event.getEventType().getName())) {
            System.out.println(event.getInt("unit"));
        }
    }
}
```

This is a **non-standalone snippet**: it requires `RecordingFile`, `RecordedEvent` imports and a `recordingPath` variable. Streaming iteration suits large files far better than `readAllEvents(...)` returning a full `List`. Still watch memory bounds, untrusted files, and parser performance.

## 12. Tested Minimal Custom JFC Example with Java 11

This section is solely for learning **the JFC format and how event settings apply**. It does not build upon `default`, so it is **not a production monitoring configuration**.

The program below creates JFC XML in a `StringReader` and passes it to `Configuration.create(Reader)`. Event `lesson.JfcOnly` is enabled **by the JFC**, without calling `recording.enable(...)`, and the recorded event is verified.

**File `MinimalJfcDemo.java`:**

```java
import java.io.StringReader;
import java.nio.file.Path;
import java.util.List;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class MinimalJfcDemo {
    @Name("lesson.JfcOnly")
    public static class Sample extends Event {
        public int number;
    }

    public static void main(String[] args) throws Exception {
        String xml =
                "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n" +
                "<configuration version=\"2.0\" label=\"Minimal\" provider=\"Local\">\n" +
                "  <event name=\"lesson.JfcOnly\">\n" +
                "    <setting name=\"enabled\">true</setting>\n" +
                "    <setting name=\"stackTrace\">false</setting>\n" +
                "  </event>\n" +
                "</configuration>\n";

        Configuration cfg = Configuration.create(new StringReader(xml));
        System.out.println("custom enabled: " +
                cfg.getSettings().get("lesson.JfcOnly#enabled"));
        System.out.println("custom stackTrace: " +
                cfg.getSettings().get("lesson.JfcOnly#stackTrace"));

        EventType.getEventType(Sample.class);
        Path file = Path.of(args[0], "custom-minimal.jfr");
        try (Recording r = new Recording(cfg)) {
            r.start();
            Sample e = new Sample();
            e.number = 123;
            e.commit();
            r.stop();
            r.dump(file);
        }

        List<RecordedEvent> events = RecordingFile.readAllEvents(file);
        long count = events.stream()
                .filter(e -> e.getEventType().getName()
                        .equals("lesson.JfcOnly"))
                .count();
        System.out.println("custom event count: " + count);
    }
}
```

**Run with an existing output directory:**

```bash
javac --release 11 -encoding UTF-8 MinimalJfcDemo.java
java MinimalJfcDemo jfr-output
```

**Exact tested output:**

```text
custom enabled: true
custom stackTrace: false
custom event count: 1
```

Two ways of loading configurations have been shown:

- `Configuration.create(Path)` in Section 11: reads a **real `.jfc` file**.
- `Configuration.create(Reader)` in Section 12: reads **JFC content from a `StringReader`**, useful for unit tests or configs provided by another system.

Whether XML comes from a file or a `Reader`, the same security and performance rules apply: accept configs only from trusted sources and inspect effective settings before running on production workloads.

## 13. Selectively Tuning Event Settings via Java API

To keep the `default` template while tweaking a single event:

```java
Configuration standard = Configuration.getConfiguration("default");
Map<String, String> selected = new HashMap<>(standard.getSettings());

// Example: enable ExecutionSample and set period per test policy.
selected.put("jdk.ExecutionSample#enabled", "true");
selected.put("jdk.ExecutionSample#period", "20 ms");

try (Recording recording = new Recording(selected)) {
    recording.start();
    // ... program executes workload ...
    recording.stop();
    recording.dump(Path.of("diagnostic.jfr"));
}
```

This is an **illustrative snippet** requiring imports for `Configuration`, `Map`, `HashMap`, `Recording`, `Path`, exception handling, and a workload running inside the recording. Verify event names/periods against your JDK and profiling goals.

**Why create `new HashMap<>(standard.getSettings())`?**

- `recording.setSettings(map)` **replaces** the entire settings map rather than performing an implicit merge.
- Passing a map with only `"jdk.ExecutionSample#enabled"` drops the rest of `default`'s event settings for that recording.
- To adjust a single setting on an existing recording, call `recording.enable("jdk.ExecutionSample").withPeriod(...)` or copy the current map, modify the target keys, and call `setSettings(...)` per its contract.
- Do not assume `standard.getSettings().put(...)` edits the `Configuration`; it returns a non-live data map.

Overloads of `Recording.enable(String)` or `enable(Class<? extends Event>)` return `EventSettings` to configure threshold, period, and stack trace per supported event; the goal is to **increase only the detail you need**, not turn on every event indiscriminately.

### 13.1. Application Order and Inspection

Configure the recording **before `recording.start()`** so collection state stays consistent and comparable. `Recording` may allow updating settings while running per contract, though you must account for differing behavior before and after the change.

To inspect what is actually configured:

```java
Map<String, String> effective = recording.getSettings();
System.out.println(effective.get("jdk.ExecutionSample#enabled"));
```

This is an illustrative snippet; do not assume a specific value without setting it. The map reflects the **recording's configuration**, not a 100% mirror of every low-level provider decision or proof that events occurred. Inspect the `.jfr` output and runtime environment as well.

## 14. Inspecting Recordings with `jfr` and JDK Mission Control

Common commands compatible with Java 11:

```bash
jfr summary jfr-output/sample.jfr
jfr print --events lesson.Work jfr-output/sample.jfr
jfr metadata jfr-output/sample.jfr
```

- **`jfr summary`:** summarizes file details and event counts by type.
- **`jfr print`:** prints event contents, filterable with `--events` to avoid dumping massive files.
- **`jfr metadata`:** prints event type schemas and field descriptors known in the recording.
- **JDK Mission Control:** convenient for correlating CPU/GC/thread/lock activity on a timeline or crafting templates from existing configurations.

**Avoid dumping giant `.jfr` files to the terminal**: output can flood the console, incur heavy processing, or leak sensitive data into logs. Filter by event name, time window, or use a dedicated analyzer.

### 14.1. Why Does `jfr summary` Have No Fixed Expected Output?

A recording's contents depend on timestamps, JDK version, GC/JVM events triggered, chunk count, event sizes, and sampling. Those vary by:

- Runtime and vendor.
- Workload duration and intensity.
- `default`/`profile`/custom template.
- Chunk/retention policies.
- Applied JFR event types and settings.

That is why the Java test in Section 11 **prints only 7 invariants**, while `jfr summary` confirms the file is valid and holds `lesson.Work=3` without hardcoding timestamps or total system event counts.

## 15. Overhead, Retention, and Production Safety

### 15.1. Keeping Overhead Predictable

- Start with **`default`** for long-term capture, checking event counts and overhead under real load.
- When deeper insight is needed, enable **`profile` for a short interval** or add specific events to a custom config.
- Consider `threshold` for duration events: recording every tiny socket read or monitor enter can produce huge event volume.
- `stackTrace=true` helps pinpoint call sites at added cost and size; enable purposefully.
- Short `period` values for sampling/periodic events increase data volume; do not blindly set every event to 1 ms.
- Compare **CPU, wall-clock latency, GC, disk I/O, and `.jfr` size** when evaluating new configs.

Do not read "low overhead" as a promise that JFR is free. On highly sensitive workloads, custom events logging large payloads or high-frequency stack traces can create noticeable overhead.

### 15.2. Bounding Storage and Lifecycle

An unbounded continuous recording with no age/size limits can overconsume repository space. Set appropriate limits—such as `maxage=1h` and `maxsize=256m`—and monitor in practice:

- Dump/snapshot schedule and storage location.
- Disk usage before/after dumps; chunk-based retention can cause size fluctuations.
- Lifecycle management of exported `.jfr` files: how long to retain, who can read, and when to delete.
- Alerting rules when file writes fail due to permissions or volume limits.
- With the `Recording` API, use `try-with-resources` to close and free resources.

### 15.3. Protecting Data and Endpoints

JFR can record:

- Thread names, class names, stack traces, and method names.
- JVM/process/platform info in corresponding events/metadata.
- File paths, socket endpoints, or command-line arguments depending on config/runtime.
- Fields of **custom events** populated by the application.

Never commit `.jfr` files containing production data, tokens, customer content, or sensitive configs into source repositories. Never put passwords, access tokens, or user payloads into custom event fields. `.jfr` files require ACLs, encryption at rest/in transit, and retention per operational policy.

## 16. Common Errors and How to Resolve Them

| Issue | Common Cause | How to Check / Fix |
| --- | --- | --- |
| Passing `settings=profile.jfr` | Confusing recording file with config | Use `settings=profile` or `profile.jfc` |
| Passing `.jfc` to `jfr summary` | `jfr summary` expects a **`.jfr`** file | Capture a recording first, then inspect the `.jfr` output |
| `profile` left running forever in production | Forgot `duration`/`stop` and didn't assess overhead | Run short-term, measure overhead, enforce lifecycle |
| `default` lacks an event type | `default` template does not enable every event | Inspect `getSettings()` and customize from `default` |
| Copying minimal JFC to production | Lacks JVM event settings from `default` | Copy `default`/`profile` and adjust selectively |
| `Configuration.create(Path)` throws `IOException` | Wrong path, working directory, missing permissions | Use absolute path/correct runtime, check actual file |
| `Configuration.create(...)` throws `ParseException` | Invalid XML, bad setting/control syntax | Check JFC root/attributes and parse with target JDK |
| `jfr configure` not found on JDK 11 | Command added in newer JDKs, not required on Java 11 | Use JMC/copy `.jfc`/API; check `jfr help configure` on newer JDKs |
| Modifying `getSettings()` map leaves recording unchanged | Map is a copy/data snapshot | Call `Recording.setSettings(...)` or `enable(...)` |
| `setSettings` with one entry loses other events | `setSettings` **replaces**, does not merge | Copy `default`'s map first, then override |
| No `jdk.ExecutionSample` in `.jfr` | Event disabled, workload too short, or no samples hit | Check `profile`/custom config, duration, and metadata |
| Custom event missing | `@Name` mismatch in JFC, disabled, or committed outside recording | Match full name, enable event, check start/stop and file |
| Cannot write file | Target JVM path differs from shell, permissions, or disk full | Use absolute path, inspect container/PID/ACL |
| `jcmd` cannot attach | Wrong PID, different user/container namespace, or attach disabled | Run with matching permissions/JDK and allowed diagnostics |
| JVM exits before `duration` ends | Insufficient capture window | Use `dumponexit=true` or run a longer workload |
| Hardcoding exact `default` event counts across JDKs | Templates evolve across JDKs/vendors | Compare against current runtime, never hardcode counts |
| Large `.jfr` causes OOM during parsing | `RecordingFile.readAllEvents` loads all into a `List` | Iterate with `RecordingFile.readEvent` or use CLI/JMC |
| Debug output leaks sensitive data | Printing all events/stacks/metadata to logs | Filter, mask, and secure storage |
| Wrong separator syntax in `jcmd` | Confusing with comma-separated startup option | `jcmd PID JFR.start key=value key=value` uses spaces |
| Keeping edited JDK `default.jfc` | JDK updates overwrite it or affect multiple processes | Copy into app config and version-control **without secrets** |

**Important note on troubleshooting:** if a recording shows no CPU hotspot samples, do not conclude the CPU had no load. Sampling depends on period, duration, thread states, and event settings; distinguish **not observed** from **did not happen**.

## 17. Choosing Practical Configurations by Goal

| Situation | Starting Configuration | What to Watch Out For |
| --- | --- | --- |
| 24/7 steady service monitoring | `default` | Set retention, periodic dumps, assess overhead |
| Sudden CPU spike | `profile` for 30–120 seconds | Watch sampling and stack traces; never leave unbounded |
| Tracking custom business events | `default` + `Recording.enable(CustomEvent.class)` or custom JFC | No PII/secrets; bound event frequency |
| Missing an I/O event type | Copy `default.jfc`, enable event / adjust threshold | Verify setting name on deployed JDK |
| Detailed trace during load test | `profile` or custom JFC | Measure added overhead when interpreting load-test metrics |
| Containerized service | `default` with explicit paths/retention | Verify PID namespaces, disk volumes, and attach rules |
| Upgrading JDK 11 to 21/25 | Re-evaluate `.jfc` templates | Event types/defaults may change; drop stale assumptions |
| Testing a single custom event briefly | Minimal JFC in tests | Do not treat minimal config as production monitoring |

## 18. Knowledge Self-Check

**Question 1.** What is the main difference between `default` and `profile`?  
**Answer:** Both are **event configurations**, but `default` balances data and overhead for long-term capture, while `profile` increases detail for short-term profiling.

**Question 2.** Is `custom.jfc` a file storing recorded CPU/GC results?  
**Answer:** No. It is an XML configuration. Results are stored in **`.jfr`** files.

**Question 3.** Do `jcmd PID JFR.start settings=default` and `-XX:StartFlightRecording=settings=default` use the same separator?  
**Answer:** No. `jcmd` separates `key=value` pairs with **spaces**, whereas a single JVM `-XX:StartFlightRecording` option uses **commas**.

**Question 4.** If `default.jfc` does not enable `jdk.SocketRead`, does that prove the system performs no socket reads?  
**Answer:** No. It only shows the recording did not collect that event as needed; omissions can also come from thresholds or sampling.

**Question 5.** How do you add `lesson.Work` while keeping `default` settings?  
**Answer:** Create `new Recording(Configuration.getConfiguration("default"))` and call `recording.enable(Work.class)`, or copy the full `default` map and add keys—do not replace it with a single-entry map.

**Question 6.** On Java 11, which API reads `.jfc` files?  
**Answer:** `Configuration.create(Path)` or `Configuration.create(Reader)`.

**Question 7.** Does `Configuration.getSettings().put(...)` alter `default.jfc`?  
**Answer:** No. `getSettings()` returns a data map without editing the underlying template. Use the configuration API properly to configure a recording.

**Question 8.** Is `jfr summary` used to read `.jfc` files?  
**Answer:** No. It inspects **`.jfr` recording files**.

**Question 9.** Why shouldn't you enable every event with a low threshold in production?  
**Answer:** Event volume, stack traces, and overhead/disk usage can spike sharply; enable by goal and measure actual performance.

**Question 10.** If the Java test records 3 `lesson.Work` events, does that prove every JDK yields the same CPU sample count?  
**Answer:** No. Only the custom events committed by the program total 3; JFR JVM/sampling events vary by runtime and workload.

**Question 11.** On JDK 11 without `jfr configure`, how do you customize a JFC?  
**Answer:** Copy `default.jfc` and edit valid XML, use JDK Mission Control, or use `Configuration.create(Path)`/`Recording` APIs; do not depend on commands exclusive to newer JDKs.

**Question 12.** What is the risk if a recording is left enabled with unbounded size/age?  
**Answer:** It can accumulate huge amounts of data, exhausting repository/disk space. Configure retention and monitor appropriately.

## 19. Takeaways and Reference Sources

- **`default.jfc`**: built-in JFR configuration intended for lower overhead, suitable for baseline/continuous use.
- **`profile.jfc`**: richer configuration useful for time-bounded profiling.
- **`.jfc` is XML config**, **`.jfr` is binary recording**; choose config via `settings=default`, `settings=profile`, or `settings=/path/custom.jfc`.
- **`jcmd JFR.start`**, **`-XX:StartFlightRecording`**, and **`jdk.jfr.Recording`** remain supported; syntax and lifecycles differ.
- **`Configuration.getConfiguration(...)`**, **`Configuration.create(Path/Reader)`**, and **`Recording(Configuration)`** work from Java 11 onward.
- **Never edit templates inside the JDK**; maintain an application copy, validate it, and test with real `.jfr` output.
- **Enable only needed events**, control thresholds/sampling/stack traces, cap `maxage`/`maxsize`/`duration`, and protect JFR data.
- **Never hardcode event counts, overhead, or newer JDK CLI flags** across all versions; verify against the running runtime.
- The Java 11 examples were executed and produced the expected outputs: **7 lines** in `JfrSettingsDemo`, **3 lines** in `MinimalJfcDemo`, and startup JFR producing a `.jfr` file readable by `jfr summary`.

**Current official documentation:**

1. [Oracle Java 11 — JFR Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html).
2. [Oracle Java 11 — Configuration API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html).
3. [Oracle Java 11 — Recording API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
4. [Oracle Java 11 — RecordingFile API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
5. [Oracle Java 24 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/24/jfapi/flight-recorder-configurations.html).
6. [Oracle Java 25 — jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html).
7. [Oracle Java 26 — Configuration API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Configuration.html).
8. [Dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/).
9. [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328).
