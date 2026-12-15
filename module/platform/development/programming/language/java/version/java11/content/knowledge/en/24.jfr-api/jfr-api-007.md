# JFR API — Unit, Content Type, and Stack Trace Metadata (Java 11+)

## Learning Objectives

**Java Flight Recorder (JFR)** collects events to observe and diagnose the JVM. When defining custom events, recording `long bytes = 2048` or `long elapsed = 12` **is not enough** for someone reading a recording to know what the numbers mean: is 2048 bytes or bits? Is 12 milliseconds or nanoseconds? Is 0.75 a 75% ratio or an independent measurement? Was a stack trace captured or not?

Since **Java 11**, the standard `jdk.jfr` module provides annotations and metadata APIs to describe **event names, labels, descriptions, content types, measurement units, categories, and stack traces**. The `jdk.jfr.consumer` module lets you read back events and metadata from `.jfr` files. These APIs remain current on modern JDKs; this lesson does not rely on legacy commercial flags or APIs introduced only in later Java versions.

After this lesson, you will be able to:

1. Distinguish **raw values**, **metadata describing meaning/units**, **recording control settings**, and **the actually recorded stack trace**.
2. Use `@Name`, `@Label`, `@Description`, and `@Category` to define events with clear schemas.
3. Use `@DataAmount`, `@Timespan`, `@Timestamp`, and `@Percentage` and understand how `@ContentType` helps analysis tools format values.
4. Use `EventType` and `ValueDescriptor` to read names, labels, descriptions, content types, and units from metadata.
5. Enable or disable stack traces with `@StackTrace` and `Recording.enable(...).withStackTrace()/withoutStackTrace()`; inspect `RecordedEvent.getStackTrace()`, including the `null` case.
6. Write a **complete Java 11 program** that writes a `.jfr` file via `Recording.dump`, reads it with `RecordingFile.readAllEvents`, and verifies **exact stdout**.
7. Design useful custom events, bound overhead/stack depth, and avoid exposing sensitive data when exporting recordings.

**Scope:** this lesson covers **JFR API metadata, units/content types, and stack traces**, not a general profiler replacement guide. Commands like `jfr metadata/print` are only supplementary verification tools. Safety considerations apply to both Java 11 and modern JDKs.

---

## 1. Four Layers of Meaning in a JFR Event

Consider an example recording a data transfer event:

```text
Event: demo.Transfer
  Label: "Demo transfer"
  Category: Learning / Network

  bytes = 2048                     [@DataAmount(BYTES)]
  latencyMs = 12                   [@Timespan(MILLISECONDS)]
  observedEpochMs = 1700000000000  [@Timestamp(MILLISECONDS_SINCE_EPOCH)]
  successFraction = 0.75           [@Percentage]
  operation = "copy"               [String]
  stackTrace = ...                 [depends on event settings]
```

An event has distinct layers:

| Layer | Example | Meaning |
| --- | --- | --- |
| **Payload values** | `bytes=2048L`, `successFraction=0.75` | The actual recorded numbers/strings |
| **Type/field metadata** | `@Label`, `@Description`, `@DataAmount(BYTES)` | Helps analysis tools interpret and present data |
| **Recording settings** | `enabled`, `threshold`, `stackTrace` | Determines whether the event is captured and stack saved |
| **Runtime context** | timestamp/duration, event thread, recorded stack frames | Captured by JFR at collection time when settings allow |

**Metadata does not alter program calculations.** `@Timespan(MILLISECONDS)` does not turn `latencyMs=12` into 12 nanoseconds; it describes that the field **carries milliseconds** so consumers/formatters interpret it properly. Similarly, `@Percentage` does not multiply the raw `0.75` into `75.0` inside the Java object; a display tool can format it as **75%**.

**Stack trace is not an ordinary `String` field.** JFR stores it as a structured record of Java frames when the event is captured with the corresponding setting. An event can still be recorded **without** a stack trace; the consumer returns `null` in that case.

### Metadata Is Schema, Not Access Control or Encryption

Adding `@Label("Customer ID")` to a field does not mean JFR encrypts or masks that ID. JFR metadata describes fields, while your code and collection policies must protect **tokens, passwords, emails, user data, and internal identifiers**.

## 2. Event-Type Level Metadata

Core annotations from `jdk.jfr`:

| Annotation | Example | Meaning |
| --- | --- | --- |
| `@Name` | `@Name("demo.Transfer")` | Stable type name for enabling/filtering |
| `@Label` | `@Label("Demo transfer")` | Human-readable label in JMC/JFR tools |
| `@Description` | `@Description("Tracks a sample transfer")` | Explains when/why the event is emitted |
| `@Category` | `@Category({"Learning","Network"})` | Group path for UI/categorization |
| `@StackTrace` | `@StackTrace(true)` | Sets **default** whether the event type captures a stack trace |
| `@Threshold` | `@Threshold("10 ms")` | Sets default duration threshold for recording the event |
| `@Enabled` | `@Enabled(false)` | Sets whether the event is enabled by default |
| `@Registered` | `@Registered(false)` | Controls event type registration when needed, not a business-logic filter |

In this lesson, the most important ones are **Name, Label, Description, Category, and StackTrace**.

Illustrative example:

```java
@Name("demo.Transfer")
@Label("Demo transfer")
@Description("Tracks a sample transfer without personal data.")
@Category({"Learning", "Network"})
@StackTrace(true)
static final class Transfer extends Event {
    // Fields declared below.
}
```

This is an **illustrative snippet inside an enclosing class with a nested class**, not a standalone program. The complete example in Section 7 includes all imports and methods.

### Structured Names vs Display Labels

- `@Name("demo.Transfer")`: identifier used in `Recording.enable("demo.Transfer")` or filters like `jfr print --events demo.Transfer`.
- `@Label("Demo transfer")`: human-facing name in UIs; wording can be adjusted for clarity.
- `@Description`: descriptive sentence; should state **units, emission timing, and field meaning**.
- `@Category`: hierarchical category strings; does not create new Java packages or classes.

Do not arbitrarily rename events in analytics pipelines filtering by string. If a schema serves as a monitoring/analytics contract, manage name/field changes like API versioning.

### What to Avoid in Metadata

Never embed secrets, customer names, or real request data into type labels and descriptions. That text can be written into recording metadata and exposed when files are shared. Labels, categories, and descriptions should be **static, clear, and non-sensitive**.

## 3. Field Metadata: Labels, Descriptions, and Data Types

Event payloads are declared as fields:

```java
@Label("Payload")
@Description("Size of payload transferred")
@DataAmount(DataAmount.BYTES)
long bytes;

@Label("Operation")
String operation;
```

These are field declarations inside an `Event` subclass. In Java 11, fields can be recorded as primitive types such as `boolean`, `int`, `long`, `double`, plus supported reference types `String`, `Thread`, and `Class`. **Arrays, enums, and arbitrary objects are not recorded as JFR payloads merely by declaring them on an Event**; per the Javadoc, unsupported reference types may be ignored.

Notes:

- `static` fields are not per-event payload.
- `transient` fields can be used to **exclude fields from the event schema**.
- Do not add a `byte[]` holding a request payload expecting JFR to auto-serialize it safely; design aggregate metric fields instead of large payloads.
- `@Label` on a field helps human readers, while the **Java field name** is still used when reading via `RecordedObject.getLong("bytes")`.
- `@Description` should explain the measurement semantics, e.g., "actual payload bytes transferred excluding transport overhead" rather than just "data".

### Annotation Types Are Not Java Types

A `long bytes` field still has type `long`; `@DataAmount` is **supplementary metadata**. Consumers can retrieve:

- `ValueDescriptor.getTypeName()` → Java data type recorded by JFR.
- `ValueDescriptor.getName()` → field name, e.g., `bytes`.
- `ValueDescriptor.getLabel()` → human-readable label.
- `ValueDescriptor.getDescription()` → description.
- `ValueDescriptor.getContentType()` → content type identifier, e.g., `jdk.jfr.DataAmount`.
- `ValueDescriptor.getAnnotation(DataAmount.class)` → the annotation instance with `value()` such as `BYTES`.

**Content type and unit are related but not identical.** `getContentType()` states the field is a "data amount"; `@DataAmount.value()` states whether it is measured in **BYTES** or **BITS**.

## 4. Units and Content Types Still Applicable on Modern Java

### 4.1. `@DataAmount` — Data Quantity

```java
@Label("Transferred bytes")
@DataAmount(DataAmount.BYTES)
long bytesTransferred;

@Label("Link capacity bits")
@DataAmount(DataAmount.BITS)
long bitsTransferred;
```

Both fields are `long`, yet represent **different units**. `@DataAmount` provides constants `BYTES` and `BITS`.

**Mistake:** passing 1024 *bits* into a field annotated with `@DataAmount(BYTES)` expecting JFR to divide by 8. JFR **does not convert numbers**. If a field is marked BYTES, code must record a value already computed in bytes.

### 4.2. `@Timespan` — Time Interval

```java
@Label("Latency")
@Timespan(Timespan.MILLISECONDS)
long latencyMs;
```

Units available since Java 11 include `NANOSECONDS`, `MICROSECONDS`, `MILLISECONDS`, `SECONDS`, and `TICKS`. In the demo, `latencyMs=12` means **12 milliseconds**, not "12 calls" or "12 nanoseconds".

**Common confusion:** the **automatic** event duration measured with `event.begin()` and `event.end()` is a property of the JFR record. A custom `latencyMs` field is a **separate business metric** that code can compute independently. The two values need not be equal.

If using `TICKS`, understand that it is an internal unit tied to JVM/JFR timestamp mechanics, not epoch milliseconds or guaranteed 100 ns ticks across all platforms. When you want a millisecond value interpretable across JVMs, use `Timespan.MILLISECONDS` with matching payload units.

### 4.3. `@Timestamp` — A Point in Time

```java
@Label("Observed at")
@Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)
long observedEpochMs;
```

This is an **absolute instant** in milliseconds since the Unix epoch, not a duration. Java 11 supports `Timestamp.MILLISECONDS_SINCE_EPOCH` and `Timestamp.TICKS`.

For example:

- `System.currentTimeMillis()` is appropriate for epoch milliseconds timestamps.
- `System.nanoTime()` is a **relative/monotonic** clock, **not** an epoch timestamp; never apply `MILLISECONDS_SINCE_EPOCH` to raw `nanoTime()`.
- `event.getInstant("observedEpochMs")` on the consumer side can interpret the field according to the chosen timestamp annotation.

**Distinguish from `RecordedEvent.getStartTime()`:** `getStartTime()` is JFR's timestamp for the event itself; `observedEpochMs` is an **application-assigned** timestamp. The two values do not have to match.

### 4.4. `@Percentage` — Ratio

```java
@Label("Success fraction")
@Percentage
double successFraction;
```

Typically the raw value is a **fraction**, e.g. `0.75` means **75%**, not `75.0`. Presentation tools can render 75% upon seeing content type `jdk.jfr.Percentage`. **It does not clamp** values into 0..1 automatically; your code must define semantics and validate inputs.

For instance, passing `75.0` into `successFraction` can cause a formatter expecting a fraction to display **7500%**. That is a data bug, not a JFR bug.

### 4.5. Other Content Types

JFR also includes annotations such as:

| Annotation | Meaning | Notes |
| --- | --- | --- |
| `@Frequency` | Frequency measured in Hz | Use when the payload truly is a frequency |
| `@MemoryAddress` | Memory address | Can be sensitive and highly runtime-dependent |
| `@Unsigned` | Value interpreted as unsigned | Does not make Java convert `long` to `BigInteger` |
| `@TransitionFrom` / `@TransitionTo` | Thread state transition relationship | Use per JFR semantics |
| `@ContentType` | Meta-annotation marking an annotation as a content type | Use when defining custom system content types |

**Do not apply conflicting content types simultaneously** to a single field without a clear contract. The goal is helping consumers display the right meaning, not piling on annotations.

### 4.6. Defining Custom Content Types

For specialized metadata, JFR lets you define **your own annotation**, with meta-annotations like `@ContentType`/`@MetadataDefinition` helping the runtime recognize and preserve meaningful metadata. This is a current API, though it requires checking retention/targets and tool/analytics compatibility.

Before creating a new content type, check whether standard `DataAmount`, `Timespan`, `Timestamp`, or `Percentage` suffices. Custom units are unlikely to be understood out of the box by JMC or generic consumers as cleanly as standard content types.

**Do not confuse `@ContentType` with field serialization.** It describes how to **interpret** a value JFR already stores, rather than making arbitrary objects serializable.

## 5. Metadata and JFR Reflection APIs

There are two places to read metadata:

**A. Inside the JVM when the event type is declared**

```java
EventType type = EventType.getEventType(Transfer.class);
System.out.println(type.getName());
System.out.println(type.getLabel());
System.out.println(type.getCategoryNames());

for (ValueDescriptor field : type.getFields()) {
    System.out.println(field.getName());
    System.out.println(field.getContentType());
}
```

**This is only an illustrative snippet**: requires the `Transfer` event class declared as in the complete example below, `EventType`/`ValueDescriptor` imports, and execution inside a method.

**B. Inside an exported recording file**

```java
for (RecordedEvent event : RecordingFile.readAllEvents(path)) {
    EventType eventType = event.getEventType();
    // Metadata remains accessible via eventType.getFields().
}
```

This snippet requires `Path path` pointing to a valid `.jfr` file, imports, and `IOException` handling. When analyzing a recording in a different JVM than the one that created it, file metadata lets consumers understand field names and types **without loading the application's event classes**.

### `EventType`: Event-Level Information

| API | Example Meaning |
| --- | --- |
| `getName()` | `demo.Transfer` |
| `getLabel()` | `Demo transfer` |
| `getDescription()` | Application-defined description |
| `getCategoryNames()` | `["Learning", "Network"]` |
| `getFields()` | `ValueDescriptor`s for payload and system fields |
| `getSettings()` | Descriptors for the event type's settings |
| `getAnnotationElements()` | Metadata annotations for analysis tools |

**Do not rely on event type IDs** as stable identifiers across JVMs/recordings. When building analytics pipelines, prefer namespaced event names and managed schemas; IDs are runtime details and can change.

### `ValueDescriptor`: Field-Level Information

Typical methods:

```java
ValueDescriptor bytes = requireField(type, "bytes");
String label = bytes.getLabel();
String description = bytes.getDescription();
String contentType = bytes.getContentType();

DataAmount amount = bytes.getAnnotation(DataAmount.class);
String unit = amount.value(); // "BYTES" in this example
```

This illustrative snippet uses the `requireField` helper from the complete program. `getAnnotation(...)` can return **null** if the annotation is absent; production code should check for null before calling `value()`.

**Distinguish `null` properly:**

- Field has no content type: `getContentType()` can be `null`.
- Field lacks the queried annotation: `getAnnotation(...)` can be `null`.
- Event captured without a stack: `RecordedEvent.getStackTrace()` is `null`.

Do not treat these `null` values as automatic file errors. They can be completely valid schema or recording choices.

## 6. Stack Trace: Default Annotation vs Actual Setting

A stack trace captures the **Java method call chain** when JFR records the event. It helps answer "who emitted the event?" or "which call path was running?", though it is not the entire request history and does not automatically span all involved threads.

### 6.1. `@StackTrace` Sets the Event Default

```java
@Name("demo.Transfer")
@StackTrace(true)
static final class Transfer extends Event {
    long bytes;
}
```

`@StackTrace(true)` sets the **default event setting**. It does not guarantee every recording retains stacks: a specific recording's configuration can **override** the default.

### 6.2. Controlling via `Recording`/`EventSettings`

```java
try (Recording recording = new Recording()) {
    recording.enable(Transfer.class)
            .withThreshold(Duration.ZERO)
            .withStackTrace();

    recording.enable(NoStack.class)
            .withoutStackTrace();

    recording.start();
    // Emit events...
    recording.stop();
}
```

This is an **illustrative snippet** missing the Transfer/NoStack definitions and event emission. In the full example, both types have `@StackTrace(true)`, yet the recording **disables** stacks for `NoStack` with `withoutStackTrace()`. This proves **recording settings override annotation defaults**.

APIs current on Java 11+:

| API | Result |
| --- | --- |
| `@StackTrace(true/false)` | Default stack trace setting of the event type |
| `EventSettings.withStackTrace()` | Enables stack collection for the type in this recording |
| `EventSettings.withoutStackTrace()` | Disables stack collection for the type in this recording |
| `EventSettings.withThreshold(Duration)` | Records events only meeting the duration threshold |
| `RecordedEvent.getStackTrace()` | `RecordedStackTrace` or `null` |
| `RecordedStackTrace.getFrames()` | List of `RecordedFrame` |
| `RecordedStackTrace.isTruncated()` | Whether the stack was truncated due to depth limits |

**Cost:** stack collection has overhead (CPU, memory, JFR file size) and can inflate files. For very high-frequency events, avoid enabling stacks on every occurrence unless needed. Tune thresholds/sampling/durations per measurement goals and operational policies.

### 6.3. When Is an Event's Stack Trace Captured?

Per API docs, JFR captures the stack trace when the event is **committed** (if enabled). Therefore, do not confuse this stack with the stack at `begin()`, nor assume it spans every method executed **throughout the duration** of the event.

If an event is committed inside a wrapper/helper, the top frames may be that helper. When an analysis tool filters stack frames, stripping unwanted frames happens during analysis, **without altering the underlying event**.

### 6.4. Why Can a Stack Be `null` or Incomplete?

- The recording configured `withoutStackTrace()`.
- The event defaults to no stack or was overridden by settings.
- The event was disabled or filtered by threshold → there isn't even a `RecordedEvent` to read.
- JFR depth limits caused the stack to be **truncated**.
- Different consumers/JVMs/runtimes may present differing frames (compiler optimizations, inlining, async processing).

**Do not assert an exact frame count** across all JDKs. Tests should verify **stack is non-null and has at least one frame** when enabled, or `getStackTrace()==null` when disabled on a controlled fixture.

### 6.5. `RecordedFrame` and Depth

When inspecting frames:

```java
RecordedStackTrace trace = event.getStackTrace();

if (trace != null) {
    boolean truncated = trace.isTruncated();
    for (RecordedFrame frame : trace.getFrames()) {
        String method = frame.getMethod().getName();
        // Inspect method; do not assume all frames look identical.
    }
}
```

This is an illustrative snippet requiring `RecordedEvent event` and `RecordedStackTrace`/`RecordedFrame` imports. Stack frames can point to method/class metadata, line numbers, and other info. Avoid dumping raw stack traces for sensitive requests without authorization; class/method names and call paths can expose internal design.

**Stack depth is distinct from enabling/disabling stacks.** Increasing depth limits (via JDK-dependent JFR options/configs) helps inspect deeper call paths but increases cost/file size. Even with large depths, runtime optimizations prevent guaranteeing every frame is reconstructed identically.

## 7. Complete Java 11 Program: Metadata + Units + Stack On/Off

The program below uses **Java SE** and the `jdk.jfr` module, with no HTTP server, database, or external libraries. It:

1. Defines two event types `demo.Transfer` and `demo.NoStack`.
2. Uses `@Label/@Description/@Category` on events and `@DataAmount/@Timespan/@Timestamp/@Percentage` on fields.
3. Inspects metadata directly in the JVM via `EventType.getEventType` and `ValueDescriptor`.
4. Creates a recording enabling both events; enables stack for Transfer and **disables stack for NoStack**.
5. Records a transfer event with deterministic values and duration, plus a NoStack event.
6. Calls `Recording.dump` to a temp file and reads back with `RecordingFile.readAllEvents`.
7. Verifies unit conversions of `getDuration(field)` and `getInstant(field)`, along with stack presence/absence.

### 7.1. File `JfrMetadataDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import jdk.jfr.Category;
import jdk.jfr.DataAmount;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Percentage;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.Timespan;
import jdk.jfr.Timestamp;
import jdk.jfr.ValueDescriptor;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class JfrMetadataDemo {
    @Name("demo.Transfer")
    @Label("Demo transfer")
    @Description("Tracks a sample transfer without personal data.")
    @Category({"Learning", "Network"})
    @StackTrace(true)
    static final class Transfer extends Event {
        @Label("Payload")
        @Description("Size of payload transferred")
        @DataAmount(DataAmount.BYTES)
        long bytes;

        @Label("Latency")
        @Timespan(Timespan.MILLISECONDS)
        long latencyMs;

        @Label("Observed")
        @Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)
        long observedEpochMs;

        @Label("Success fraction")
        @Percentage
        double successFraction;

        @Label("Operation")
        String operation;
    }

    @Name("demo.NoStack")
    @Label("Demo without stack")
    @StackTrace(true)
    static final class NoStack extends Event {
        @Label("Sequence")
        long sequence;
    }

    private static ValueDescriptor requireField(
            EventType type, String field) {
        for (ValueDescriptor value : type.getFields()) {
            if (value.getName().equals(field)) {
                return value;
            }
        }
        throw new AssertionError("Missing field " + field);
    }

    public static void main(String[] args) throws Exception {
        EventType type = EventType.getEventType(Transfer.class);
        ValueDescriptor bytes = requireField(type, "bytes");
        ValueDescriptor latency = requireField(type, "latencyMs");
        ValueDescriptor observed = requireField(type, "observedEpochMs");
        ValueDescriptor fraction = requireField(type, "successFraction");

        System.out.println("type=" + type.getName());
        System.out.println("label=" + type.getLabel());
        System.out.println("category="
                + String.join("/", type.getCategoryNames()));
        System.out.println("bytesContentType=" + bytes.getContentType());
        System.out.println("bytesUnit="
                + bytes.getAnnotation(DataAmount.class).value());
        System.out.println("latencyUnit="
                + latency.getAnnotation(Timespan.class).value());
        System.out.println("timestampUnit="
                + observed.getAnnotation(Timestamp.class).value());
        System.out.println("ratioContentType="
                + fraction.getContentType());

        Path file = Files.createTempFile("jfr-metadata-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(Transfer.class)
                        .withThreshold(Duration.ZERO)
                        .withStackTrace();
                recording.enable(NoStack.class)
                        .withThreshold(Duration.ZERO)
                        .withoutStackTrace();
                recording.start();

                Transfer transfer = new Transfer();
                transfer.bytes = 2048L;
                transfer.latencyMs = 12L;
                transfer.observedEpochMs = 1700000000000L;
                transfer.successFraction = 0.75d;
                transfer.operation = "copy";
                transfer.begin();
                Thread.sleep(15);
                transfer.end();
                transfer.commit();

                NoStack noStack = new NoStack();
                noStack.sequence = 1L;
                noStack.commit();

                recording.stop();
                recording.dump(file);
            }

            List<RecordedEvent> events =
                    RecordingFile.readAllEvents(file);
            RecordedEvent transfer = null;
            RecordedEvent noStack = null;
            for (RecordedEvent event : events) {
                if ("demo.Transfer".equals(event.getEventType().getName())) {
                    transfer = event;
                }
                if ("demo.NoStack".equals(event.getEventType().getName())) {
                    noStack = event;
                }
            }
            if (transfer == null || noStack == null) {
                throw new AssertionError("Recorded events missing");
            }

            System.out.println("recordedBytes="
                    + transfer.getLong("bytes"));
            System.out.println("recordedLatencyMs="
                    + transfer.getDuration("latencyMs").toMillis());
            System.out.println("timestampCorrect="
                    + Instant.ofEpochMilli(1700000000000L)
                        .equals(transfer.getInstant("observedEpochMs")));
            System.out.println("fraction="
                    + transfer.getDouble("successFraction"));
            System.out.println("eventDurationPositive="
                    + (transfer.getDuration().toNanos() > 0));
            System.out.println("stackEnabled="
                    + (transfer.getStackTrace() != null
                        && !transfer.getStackTrace()
                            .getFrames().isEmpty()));
            System.out.println("stackDisabled="
                    + (noStack.getStackTrace() == null));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

### 7.2. Compile/Run

Save as `JfrMetadataDemo.java` in a test directory. On JDK 11 or newer:

```bash
javac --release 11 -encoding UTF-8 JfrMetadataDemo.java
java JfrMetadataDemo
```

**Exact stdout verified with `javac --release 11` and run on a modern JDK:**

```text
type=demo.Transfer
label=Demo transfer
category=Learning/Network
bytesContentType=jdk.jfr.DataAmount
bytesUnit=BYTES
latencyUnit=MILLISECONDS
timestampUnit=MILLISECONDS_SINCE_EPOCH
ratioContentType=jdk.jfr.Percentage
recordedBytes=2048
recordedLatencyMs=12
timestampCorrect=true
fraction=0.75
eventDurationPositive=true
stackEnabled=true
stackDisabled=true
```

**This is actual observed output**, not a prediction. The code uses Java 11 APIs to compile, create/read the recording via the JVM itself, and verify **both metadata and recorded events in the file**. The fixed timestamp `1700000000000L` is a test fixture value and **must not be mistaken for the machine's actual run time**.

### 7.3. Explaining the Output Lines

- `type=demo.Transfer` comes from `@Name`, not inferred from the simple class name.
- `label=Demo transfer` comes from `@Label` on the event.
- `category=Learning/Network` is `String.join("/", type.getCategoryNames())`; the API actually returns a list, not a single path string.
- `bytesContentType=jdk.jfr.DataAmount` marks `bytes` as content type **data amount**.
- `bytesUnit=BYTES` is read from `@DataAmount.value()`. If the annotation changes to BITS, the value calculation in code must change accordingly.
- `latencyUnit=MILLISECONDS` corresponds to `@Timespan(MILLISECONDS)`.
- `timestampUnit=MILLISECONDS_SINCE_EPOCH` confirms how the timestamp field is interpreted.
- `ratioContentType=jdk.jfr.Percentage` hints to formatters that `0.75` means **75%**.
- `recordedBytes=2048` is the **raw value**, not formatted text like "2 KiB".
- `recordedLatencyMs=12` is read via `RecordedObject.getDuration("latencyMs")` followed by `toMillis()`.
- `timestampCorrect=true` holds when `RecordedObject.getInstant("observedEpochMs")` matches the fixture `Instant.ofEpochMilli(...)`.
- `fraction=0.75` proves the reader obtains the raw value even though the content type guides percentage formatting.
- `eventDurationPositive=true` verifies JFR `begin/end` captured a duration **independent of `latencyMs`**.
- `stackEnabled=true`: the Transfer event has a **non-empty** stack trace.
- `stackDisabled=true`: the NoStack event was still recorded, yet `getStackTrace() == null`. This proves the recording setting `withoutStackTrace()` overrode the `@StackTrace(true)` default in the fixture.

### 7.4. Why Can Metadata Be Read Before Recording?

`EventType.getEventType(Transfer.class)` returns metadata about a **registered event type**; you do not need to wait for a `.jfr` dump to inspect field names. When a consumer opens a file, `RecordedEvent.getEventType()` provides the metadata embedded in the recording.

This is why metadata must be **stable in name and type** when multiple application versions produce files analyzed by a shared dashboard. Switching from bytes to bits while keeping the same field name creates a silent semantic break.

### 7.5. Why `@StackTrace(true)` Does Not Guarantee Stacks Are Always Present

The program deliberately annotates both types with `@StackTrace(true)`, yet:

```java
recording.enable(Transfer.class).withStackTrace();
recording.enable(NoStack.class).withoutStackTrace();
```

So only Transfer includes stacks in the tested recording. Similarly, a recording can use `withThreshold(Duration.ofMillis(10))` to skip events shorter than the threshold — when an event is not recorded, consumers **have no `RecordedEvent`** on which to call `getStackTrace()`.

### 7.6. Why Doesn't the Example Hardcode Stack Frame Counts?

Frame counts depend on runtime, inlining, helper calls, stack depth configuration, and how the event is committed. They can differ between Java 11 and newer JDKs. The example only asserts **non-null and non-empty** when enabled, and **null** when disabled, avoiding brittle assertions on specific method frame lists.

## 8. External Tools: `jfr metadata` and `jfr print`

To inspect via CLI instead of the consumer API, export a recording to a recognizable filename and use the JDK `jfr` tool. In the main program, the temp file is deleted in `finally` to leave no artifacts; to inspect manually, **use a fixed test filename** before cleanup.

Example once `demo.jfr` exists:

```bash
jfr summary demo.jfr
jfr metadata demo.jfr
jfr print --events demo.Transfer demo.jfr
jfr print --events demo.Transfer --stack-depth 10 demo.jfr
```

These commands come from JDKs shipping the `jfr` tool; on Java 11 or newer JDKs, consult `jfr help`/`jfr help metadata` to verify exact version syntax.

| Command | Purpose |
| --- | --- |
| `jfr summary` | Summarizes event types and record counts |
| `jfr metadata` | Views event schemas, fields, annotations, categories |
| `jfr print --events ...` | Prints events of the type under investigation |
| `--stack-depth N` | Limits the number of frames **displayed in tool output** |

**Distinction:** `--stack-depth 10` in the print tool **does not make the JVM go back in time to capture unrecorded frames**. Stack collection happens at commit time and must be enabled in the recording. If the file lacks stacks, raising the display frame limit cannot reconstruct missing frames.

### JDK Mission Control

[JDK Mission Control (JMC)](https://openjdk.org/projects/jmc/) presents event types, metadata, durations, histograms, and flame graphs/stacks depending on the JMC version. Labels and content types improve visualization, though **support for custom annotations and units depends on the tool version**. Never rely on UI formatting alone without verifying raw values when exact calculations matter.

## 9. Related Features That Do Not Replace Metadata

### `Event.begin()` and `Event.end()`

Use when measuring an extended operation:

```java
Transfer event = new Transfer();
event.bytes = 2048L;

event.begin();
try {
    // Perform real work.
} finally {
    event.end();
    event.commit();
}
```

This is an illustrative snippet needing the event class and imports from above. If you want to record **only when duration meets a threshold**, check `event.shouldCommit()` before performing **expensive payload collection**. In the snippet, `bytes` was assigned beforehand; in production compute the value once actual byte counts are known.

**JFR duration** from begin/end differs from your custom `@Timespan latencyMs`. Do not label JFR's duration as milliseconds just because the app defines a field with that name; JFR maintains its own metadata/timebase.

### `Event.isEnabled()` and `Event.shouldCommit()`

- `event.isEnabled()` reports whether the event type is enabled in at least one active recording.
- `event.shouldCommit()` also evaluates factors like threshold to decide whether the event may be recorded.

When payloads are expensive, a common pattern is:

```java
Transfer event = new Transfer();
event.begin();
// Do work to observe ...
event.end();

if (event.shouldCommit()) {
    event.bytes = computeBytesForRecording();
    event.commit();
}
```

This is an **illustrative snippet**: `computeBytesForRecording()` is application-defined, not a Java SE API. Avoid computing sensitive/expensive payloads unnecessarily. With multiple recordings and varied settings, enable/threshold semantics can change; avoid caching `isEnabled()` and `shouldCommit()` as immutable constants for the lifetime of the JVM.

### Event Thread and Stack Trace

`RecordedEvent.getThread()` and `getStackTrace()` are separate properties. Thread metadata can exist **without a stack**. Conversely, a stack captured on the thread committing the event does not automatically represent the **entire async execution chain** of a request crossing multiple threads.

To correlate async tasks, design a **non-sensitive correlation ID** in the event payload and propagate it via context; do not assume the stack automatically contains the request ID. Consider hashing/aggregation if an ID could identify an individual.

## 10. Designing Quality JFR Schemas

A useful custom event should have:

| Component | Criteria |
| --- | --- |
| Name | Namespaced, easy to filter, and stable, e.g. `com.example.CacheMiss` |
| Label | Short and descriptive |
| Description | States when the event is committed and what it measures |
| Category | Logical grouping, not overly deep |
| Field name | Consistent convention, e.g. `bytesWritten`, `durationMs` |
| Field type | JFR-supported Java primitive/String/Thread/Class |
| Unit | Matches raw payload accurately, e.g. `BYTES` or `MILLISECONDS` |
| Content type | Annotated so formatters/consumers interpret numbers properly |
| Stack trace | Captured only when call path origin is needed |
| Threshold | Avoid recording every ultra-short operation indiscriminately |
| Sensitivity | No secrets, tokens, raw payloads, or unnecessary PII |
| Versioning | Plan for field/semantics/category changes |

### Rule Against Silently Changing Units

If version A writes `latencyMs=12` with `@Timespan(MILLISECONDS)`, version B must not suddenly write `12` nanoseconds while keeping the old field name/annotation. When units truly change, rename the field or version the schema under an explicit contract so dashboards analyzing historical data are not corrupted.

### Percentage Rule

If using `@Percentage`, standardize on the **fraction** contract, e.g., 0.75 ↔ 75%; document and test boundary values like 0, 1, and out-of-range inputs if disallowed by business rules. An annotation alone **is not validation**.

### Custom Content Types

Create a custom `@ContentType` only when your formatters/analytics **actually understand** it. For common quantities, use standard annotations to maximize interoperability across tools, recordings, and JDKs.

## 11. Security, Cost, and Limits of Stack Traces

A stack trace can reveal:

- internal package/class/method names;
- execution paths through frameworks and business method names;
- library versions, architecture, and sensitive processing points;
- combined with other metadata, hints about requests/tenants.

JFR does not scrub this information according to application security rules. In production:

1. Enable stacks only for **event types needing investigation**; document the rationale.
2. Set `threshold` on high-volume duration events to cut noise.
3. Choose appropriate `default`/`profile` recording settings and monitor real overhead.
4. Cap stack depth/retention and repository/file sizes; never collect unbounded data.
5. Never record credentials, auth headers, secret tokens, JSON payloads, SQL with PII, or private identifiers.
6. Protect `.jfr` files with access controls, encryption at rest/in transit, and retention policies.
7. When sharing recordings with third parties, inspect schemas/payloads and stacks beforehand.
8. Never treat `@Label` or `@Description` as data-masking mechanisms; they are purely metadata.
9. For high-rate events, measure both producer CPU/allocation and JFR processing costs.
10. Avoid unconditionally logging every JFR event in full: generating logs can cost more than capturing events.

**Stack traces can be truncated:** `RecordedStackTrace.isTruncated()` detects depth truncation, though missing frames cannot be restored after the recording completes. Differences in JDK/vendor/provider, JIT, and optimizations can cause detailed stack frames to vary slightly.

### Multi-Thread/Async Handling

If a task is created on thread A, queued, and committed on thread B, JFR's commit-time stack **usually reflects thread B**. To trace the full journey, use application-level correlation/tracing rather than expecting JFR stacks to span async boundaries.

## 12. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Recording `2048` without a unit | Readers don't know bytes vs bits | `@DataAmount(BYTES)` and clear description |
| Annotating bit values with `@DataAmount(BYTES)` | Metadata lies; JFR won't divide by 8 | Convert values or fix annotation |
| Annotating nanoseconds with `@Timespan(MILLISECONDS)` | Consumers misread duration | Ensure units match |
| Putting `System.nanoTime()` into epoch milliseconds | `nanoTime` is relative | Use epoch millis with `@Timestamp(MILLISECONDS_SINCE_EPOCH)` |
| Using `@Percentage` with 75 instead of 0.75 | Formatters may show 7500% | Enforce fraction contract and validation |
| Assuming `getContentType()` is always non-null | Plain fields may lack a content type | Handle `null` |
| Assuming `getAnnotation(...)` is always non-null | Annotation may be absent | Check for null |
| Thinking `@StackTrace(true)` forces stack capture | Recording settings can override | Check `withStackTrace/withoutStackTrace` |
| Thinking missing stack means event wasn't recorded | Event can exist with null stack | Inspect `RecordedEvent` and separate settings |
| Assuming `getStackTrace()` is always non-null | Stack can be disabled or absent | Null-check before `getFrames()` |
| Asserting exact N stack frames across all JDKs | Optimizations and configs vary | Assert appropriate invariants |
| Thinking `--stack-depth 100` recovers unrecorded frames | Only changes **print** depth of saved data | Enable stack capture before commit |
| Recording `List`, `Map`, or `byte[]` expecting auto-serialization | JFR event payloads support only specific types | Use numeric/String/Thread/Class fields or aggregates |
| Expecting static fields in each event's payload | Static fields are not per-record data | Use supported instance fields |
| Treating metadata as auth/encryption | Labels/descriptions don't protect data | Design privacy before committing |
| Skipping post-dump file content tests | Compiling doesn't prove runtime JFR writes | Verify with `RecordingFile`/`jfr print` |
| Using EventType ID as a stable cross-JVM key | IDs can change | Use event name + schema/version |
| Enabling stacks at 100k events/sec without measuring | CPU/disk spike and noise | Use thresholds, sampling, selective stacks |
| Confusing event duration with `latencyMs` field | Two clocks/semantics can differ | Name, annotate, and test separately |
| Testing only raw values while ignoring units/metadata | Dashboards may render wrong units | Test ValueDescriptor and content types |

## 13. Automated Tests for Metadata and Stack Traces

A strong test suite covers both **metadata QA** and **recording QA**:

### A. Metadata Schema Tests

- `EventType.getName()` matches the contract name.
- `getLabel()`/`getDescription()`/`getCategoryNames()` are clear.
- `getFields()` contains expected fields with exact type names.
- `getContentType()` matches fields with unit semantics.
- `getAnnotation(DataAmount.class).value()` is `BYTES` or `BITS` as designed.
- `@Timespan/@Timestamp` matches the unit code actually writes.
- `@Percentage` is used for 0..1 fractions when that is the contract.
- No disallowed sensitive fields appear in the schema.

### B. Recording Round-Trip Tests

- Create a recording enabling only the custom types under test.
- Emit events with deterministic fixture values.
- Dump to file and read via `RecordingFile.readAllEvents`.
- Filter by event name; do not assert arrival order unnecessarily.
- Verify raw bytes, duration unit, timestamp unit, and fraction.
- Verify event `getDuration()` > 0 when the test performs timed work.
- Verify when stack is on, `getStackTrace()!=null`/frames non-empty per fixture.
- Verify when stack is off, `getStackTrace()==null`.
- Close `Recording` and clean up temp files in `finally`/teardown.

### C. Cross-JDK Testing

- Compile with `javac --release 11` when the application targets Java 11 APIs.
- If **committed to running on Java 11**, actually run tests on JDK 11; compiling with `--release 11` on a newer JDK is insufficient.
- Also run on the current production JDK version to catch provider/settings/stack-frame differences.
- Never rely on global event order inside `.jfr` files or internal IDs.
- Test file parsing in target JFR/JMC tools, especially custom metadata.
- If newer APIs/tools exist only in newer JDKs, keep those tests separate and raise the baseline deliberately rather than mixing them into Java 11 lessons.

### Stable vs Unstable Test Outcomes

| Safe to Assert | Do Not Hardcode |
| --- | --- |
| Event name = `demo.Transfer` | Numeric JFR type ID across JVMs |
| DataAmount unit = `BYTES` | `.jfr` file byte size |
| Latency unit = `MILLISECONDS` | Count of JVM-emitted system events |
| Raw bytes = 2048 | Current wall-clock machine timestamp |
| Recorded timestamp matches fixed fixture | PID, process path, and runtime hostname |
| Transfer stack present; NoStack absent | Stack frame count and absolute method line numbers |
| Recording read succeeds | Ordering of unrelated event types outside fixture logic |

## 14. Exercises and Answers

**Exercise 1 — Content type.** A `bytes` field has `@DataAmount(BYTES)`. What can `ValueDescriptor.getContentType()` return? **`jdk.jfr.DataAmount`**; `getAnnotation(DataAmount.class).value()` is **`BYTES`**.

**Exercise 2 — Duration.** `latencyMs=12` with `@Timespan(MILLISECONDS)` means how many seconds? **0.012 seconds**. This does not force `RecordedEvent.getDuration()` to equal 12 ms.

**Exercise 3 — Timestamp.** Annotating with `@Timestamp(MILLISECONDS_SINCE_EPOCH)` while storing raw `System.nanoTime()` — is that valid? **No**. Supply true epoch millisecond timestamps.

**Exercise 4 — Percentage.** How might a formatter display `successFraction=0.75` with `@Percentage`? **75%**, while the raw value stays `0.75`.

**Exercise 5 — Annotation vs settings.** An event has `@StackTrace(true)`, yet the recording calls `withoutStackTrace()`. When reading the recorded event, what is `getStackTrace()`? **It can be null; in this lesson's fixture it is null**.

**Exercise 6 — Duration vs stack.** `event.begin()`/`end()` measures duration; at what point does `getStackTrace()` capture the stack? **At commit time** per JFR capture mechanics, not every method run between begin and end.

**Exercise 7 — Field annotation.** A field lacks `@Timespan`. What does `getAnnotation(Timespan.class)` return? **null**; JFR does not invent a unit from the field name.

**Exercise 8 — Data unit.** Can you write 8,000 bits into `@DataAmount(BYTES)` and expect JFR to convert it to 1,000 bytes? **No**; code must convert to the matching unit itself.

**Exercise 9 — Stack depth.** Does `jfr print --stack-depth 100` recover frames that were never recorded? **No**; it only changes how many recorded frames the tool prints from existing data.

**Exercise 10 — Type metadata.** Can you read metadata before starting a recording? **Yes**, via `EventType.getEventType(YourEvent.class)` for a registered type.

**Exercise 11 — Serialization.** If you add `List<String> payload` to an Event, does JFR automatically record the full list? **No**, per supported event field types. Record numeric aggregates or privacy-safe selected strings instead.

**Exercise 12 — Async.** Thread A creates an event, and thread B commits it after thread-pool processing. Does the stack trace automatically contain the full call chain from thread A? **Not by default**. Use application-level correlation/tracing.

### Pre-Production Checklist

1. Are event namespaced and schemas stable?
2. Do Label/Description/Category accurately describe semantics?
3. Are raw value units accurate: bytes/bits, millis/nanos, epoch timestamps?
4. Is Percentage a fraction or scaled by 100, with contract and tests?
5. Is metadata verified via EventType/ValueDescriptor?
6. Are event duration, user field duration, and timestamps clearly distinguished?
7. Are stack traces enabled/disabled via the proper recording settings?
8. Are null/truncated stacks handled without hardcoding frame counts?
9. Are event payloads free of unnecessary tokens/PII/secrets?
10. Have overhead, thresholds, retention, and file permissions been configured?
11. Is there a Recording → .jfr → RecordingFile round-trip test?
12. If targeting Java 11 runtime, was it verified on an actual JDK 11?

## References

- [Oracle Java SE 11 — jdk.jfr package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): custom events, annotations, types, and event settings.
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): begin/end/commit/shouldCommit and supported types.
- [Oracle Java SE 11 — DataAmount](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/DataAmount.html): BITS/BYTES and annotation metadata.
- [Oracle Java SE 11 — Timespan](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Timespan.html): time units for duration fields.
- [Oracle Java SE 11 — Timestamp](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Timestamp.html): epoch-millis and ticks for timestamp fields.
- [Oracle Java SE 11 — EventType](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html): name, category, fields, and settings metadata.
- [Oracle Java SE 11 — ValueDescriptor](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/ValueDescriptor.html): field content type/label/annotations.
- [Oracle Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): withStackTrace/withoutStackTrace/threshold.
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): enable/start/stop/dump/close.
- [Oracle Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): getEventType/getDuration/getStackTrace.
- [Oracle Java SE 11 — RecordedStackTrace](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedStackTrace.html): getFrames/isTruncated.
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading and filtering events from JFR files.
- [Oracle Java SE 25 — jdk.jfr package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): confirms the JFR API remains current.
- [Oracle Java SE 25 — jfr command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): jfr metadata/summary/print and stack-depth.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR integrated into OpenJDK since Java 11.
- [JDK Mission Control](https://openjdk.org/projects/jmc/): GUI for inspecting event metadata and stacks.

**Conclusion:** JFR metadata is **more than field names**: `@DataAmount`, `@Timespan`, `@Timestamp`, and `@Percentage` specify the **meaning/units of raw values**, helping consumers and analysis tools display them accurately. `@StackTrace` only sets the default; `EventSettings.withStackTrace()/withoutStackTrace()` controls stack collection in recordings. To verify properly, inspect both **EventType/ValueDescriptor metadata** and **RecordedEvent payload/stacks** from `.jfr` files, while managing overhead and privacy.