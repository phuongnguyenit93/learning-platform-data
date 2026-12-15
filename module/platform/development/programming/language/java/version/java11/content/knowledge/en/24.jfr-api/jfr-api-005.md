# Custom Events and Data Fields in Java Flight Recorder (Java 11+)

## 1. What Is a Custom Event, and When Should You Create One?

**Java Flight Recorder (JFR)** is a performance diagnostic observation/recording system built into the JVM. Since **Java 11**, OpenJDK officially provides JFR under **JEP 328** and the public `jdk.jfr` module. Beyond events emitted by the JVM (GC, threads, I/O, etc.), applications can define **custom events** to record milestones meaningful to the product, such as an order processing step, a cache miss, a slow data read, or a batch job phase.

A custom event consists of:

1. **Event type**: the event kind defined by a class that `extends jdk.jfr.Event`; describes **name, category, metadata, and field schema**.
2. **Event instance**: an object of the event type instantiated while the application performs work. Each instance can carry its **own field values**.
3. **Timing**: timestamp and duration that JFR can record for the event; by default includes details like thread/stack trace depending on settings.
4. **Settings**: recording configuration deciding whether the event is enabled, meets the threshold, or captures a stack trace.
5. **Commit**: the application calls `event.commit()` to submit data to JFR recording. **Commit does not guarantee** every instance appears in the `.jfr` file: the event may be disabled, below threshold, or evicted due to buffer/retention limits.

Conceptual flow:

```text
class OrderStep extends Event
       |              (schema: stepName, itemCount, payloadBytes...)
       v
new OrderStep() + assign fields
       |
       +-- begin() --> business code --> end()
       |
       +-- isEnabled()/shouldCommit() check capture need
       |
       v
commit() --> JFR recorder/buffers --> recording/chunks --> dump .jfr
                                                       |
                                                       v
                                     RecordingFile / jfr print
                                     read event + field values
```

JFR is a **diagnostic tool**, not a durable transaction log guaranteed to preserve every event. If you need auditing, accounting, or exactly-once records, use a dedicated durable storage mechanism. The `Event`, `Recording`, `EventType`, and `RecordingFile` APIs in this lesson still apply on modern JDKs; examples target **Java 11** to avoid newer APIs missing from that version.

## 2. Declaring a Custom Event with `extends Event`

The simplest and usually most optimal approach when the schema is known at compile time is creating a class extending `jdk.jfr.Event`:

```java
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("demo.OrderStep")
@Label("Order Step")
@Description("Records a completed order processing step.")
@Category({"Demo", "Orders"})
class OrderStep extends Event {
    @Label("Step Name")
    String stepName;

    @Label("Item Count")
    int itemCount;

    @Label("Succeeded")
    boolean success;
}
```

This is an **illustrative class** without `main` and without opening a `Recording`. Key points:

- `@Name("demo.OrderStep")` sets a stable identifier for the event type. If omitted, JFR generally uses the fully qualified class name. A clearly namespaced name helps tools filter and prevents collisions with built-in `jdk.*` events.
- `@Label` provides a **human-readable label**, not the field name used by the API when calling `RecordedEvent.getString("stepName")`. Getters use the **Java field name**.
- `@Description` adds a description for investigators.
- `@Category({"Demo", "Orders"})` represents a **category path**; metadata can be queried via `EventType.getCategoryNames()`.
- Instance fields of supported types (such as `String`, `int`, `boolean`) form the **event payload**. You do not need setter methods for JFR to read each field.
- **There is no "automatic event emission" just from declaring a class.** The application must instantiate it, assign values, and call `commit()` while a suitable recording is active.

When the schema is known ahead of time, static declaration is generally preferable to `EventFactory`: JFR/JVM can optimize the event emission path, including minimizing overhead when the event is disabled. `EventFactory` remains a public API, but use it only when you truly must construct schemas **at runtime** (Section 8).

## 3. Which Data Types Does JFR Record as Fields?

Per the `jdk.jfr.Event` Javadoc for **Java 11 and modern JDKs**, **instance fields** of the following types are supported:

| Java Type | Field Example | Reading Back from `RecordedEvent` |
| --- | --- | --- |
| `boolean` | `boolean success;` | `getBoolean("success")` |
| `byte` | `byte state;` | `getByte("state")` |
| `short` | `short shard;` | `getShort("shard")` |
| `char` | `char kind;` | `getChar("kind")` |
| `int` | `int itemCount;` | `getInt("itemCount")` |
| `long` | `long payloadBytes;` | `getLong("payloadBytes")` |
| `float` | `float load;` | `getFloat("load")` |
| `double` | `double ratio;` | `getDouble("ratio")` |
| `String` | `String stepName;` | `getString("stepName")` |
| `Thread` | `Thread sourceThread;` | `getThread("sourceThread")` → `RecordedThread` |
| `Class` | `Class<?> component;` | `getClass("component")` → `RecordedClass` |

**Only the reference types `String`, `Thread`, and `Class` are directly supported** besides primitives. Types such as `List`, `Map`, `UUID`, `BigDecimal`, `Instant`, enums, arrays, or arbitrary domain objects **are not automatically serialized by JFR** as event fields.

Examples of fields JFR **silently ignores**:

```java
class DataEvent extends jdk.jfr.Event {
    String description;              // Supported.
    long bytes;                      // Supported.

    static String shared = "static"; // NOT recorded: static.
    transient String temp;           // NOT recorded: transient.
    String[] tags;                   // NOT recorded: array.
    java.util.List<String> details;  // NOT recorded: other reference type.
    Status status;                   // NOT recorded: enum.
}

enum Status { OK, FAILED }
```

This is an **illustrative snippet** (no `main`). Java code still compiles with these fields, but the JFR schema **does not contain** them. This is a dangerous pitfall: the program compiles, runs, and calls `commit()` with **no exception** even though expected fields are absent from the recording.

To record an enum, convert it to a meaningful `String`, e.g., `event.statusName = status.name()`; to record an object, select **a few useful primitive/`String` fields** (request type, count, byte count, step name, result code, etc.), rather than blindly calling `object.toString()`, which can be long, unstable, or leak secrets.

### Default Values and Missing Assignment Risks

If unassigned, Java rules give instance primitive fields default values (0, `false`) and reference fields `null`. JFR does not infer that `0` means "unknown" or `false` means "error". Applications should design meaningful schemas and assign fields consistently **before `commit()`**. When distinguishing absence of a value is necessary, consider a `boolean hasX` field or a documented convention rather than overloading arbitrary sentinels onto measurement fields.

### `Class`/`Thread` Fields Are Not Serialized Live Java Objects

A `Class<?>` or `Thread` field is recorded using JFR's metadata model. When reading the file, you obtain a **`RecordedClass`** or **`RecordedThread`**, not a live `Class`/`Thread` instance capable of calling back into the original JVM. Never attempt to downcast `RecordedThread` to `Thread` or use it to control threads during analysis.

## 4. Metadata Annotations: Names, Labels, Units, and Tool Display

Annotations in `jdk.jfr` provide **semantics** for the event type and each field:

| Annotation | Applies To | Meaning and Notes |
| --- | --- | --- |
| `@Name("demo.OrderStep")` | Event type | Identifier used for filtering; should have a stable namespace |
| `@Label("Order Step")` | Type or field | Human-readable label; does not rename the Java field used in getters |
| `@Description("...")` | Type or field | Describes purpose and interpretation |
| `@Category({"Demo", "Orders"})` | Event type | Hierarchical group in analysis tools |
| `@Timespan(Timespan.MILLISECONDS)` | Numeric duration field | Indicates the field value **uses milliseconds** |
| `@DataAmount(DataAmount.BYTES)` | Data size field | Indicates the field represents **bytes** |
| `@Unsigned` | Integer field | Hint for unsigned interpretation; **does not validate** assigned values |
| `@Percentage` | Ratio field | Percentage/ratio metadata for display tools |
| `@Enabled(false)` | Event type | Disabled by default; recordings can still enable explicitly |
| `@Threshold("10 ms")` | Event type | Default threshold; recordings can override via settings |
| `@StackTrace(false)` | Event type | No stack trace by default; adjustable via recording settings |

**Annotations do not compute units or values automatically.** If fields are declared as:

```java
@Label("Business Duration")
@Timespan(Timespan.MILLISECONDS)
long businessMillis;

@Label("Payload Size")
@DataAmount(DataAmount.BYTES)
long payloadBytes;
```

the application **must assign** milliseconds and bytes itself. `@Timespan` does not query the system clock to measure duration for you; `@DataAmount` does not measure request body length automatically. This metadata helps `jfr print`, JDK Mission Control, and API readers **interpret units**.

**Distinguish two kinds of duration:**

- **Standard event duration**, retrieved via `RecordedEvent.getDuration()`: calculated by JFR from `Event.begin()` to `Event.end()` (or `commit()` if `end()` was not called).
- **A business field `businessMillis`**: assigned by application code; it may represent time waiting on another service and need not equal the duration JFR measured for the event itself.

When reading a field annotated with `@Timespan`, you can use `RecordedEvent.getDuration("businessMillis")` so JFR interprets it as a `Duration`, or `getLong("businessMillis")` for the raw value. Do not take `event.getDuration()` and treat it as `businessMillis` if the two quantities were not measured the same way.

**These annotations do not encrypt data, redact sensitive data, or control retention.** Recording decisions belong to event settings/`commit()` and recordings; history retention belongs to the repository/retention settings.

## 5. Lifecycle of an Event: Create, Time, Assign Fields, and `commit()`

Core methods of `jdk.jfr.Event`:

| API | Meaning |
| --- | --- |
| `new MyEvent()` | Creates an event object; not yet a record in `.jfr` |
| `begin()` | Starts timing the event |
| `end()` | Ends the time interval; must be called after `begin()` |
| `commit()` | Submits field values along with timestamp/duration to JFR |
| `isEnabled()` | `true` if at least one running recording enables this event type |
| `shouldCommit()` | `true` if the event is enabled and duration meets active thresholds |
| `set(int,Object)` | **Only for events created with `EventFactory`**, not a general setter for subclasses |

Two common emission patterns:

**Instant event**, when you only need to mark "this happened":

```java
OrderStep e = new OrderStep();
e.stepName = "cache-miss";
e.itemCount = 1;
e.success = true;
e.commit();
```

**Duration event**, when measuring a processing step:

```java
OrderStep e = new OrderStep();
if (e.isEnabled()) {
    e.begin();
    try {
        performBusinessStep(); // Application-defined method.
        e.success = true;
    } catch (RuntimeException ex) {
        e.success = false;
        throw ex;
    } finally {
        e.end();
        if (e.shouldCommit()) {
            e.stepName = "business-step";
            e.commit();
        }
    }
}
```

Both snippets are **non-standalone illustrations** (requiring `OrderStep` and `performBusinessStep()`). The second snippet demonstrates control flow; real applications **must still execute the business step even when the event is disabled**. That means `isEnabled()` should be used to **skip expensive timing/payload preparation**, never accidentally skipping business logic. A safer implementation runs business work outside the check, or creates the event unconditionally while guarding only auxiliary collection.

### Safe Application Pattern

```java
OrderStep e = new OrderStep();
boolean capture = e.isEnabled();
if (capture) {
    e.begin();
}
try {
    // Core business logic always runs, whether JFR is on or off.
    performBusinessStep();
} finally {
    if (capture) {
        e.end();
        if (e.shouldCommit()) {
            e.stepName = "business-step";
            e.commit();
        }
    }
}
```

This is still an **illustration**, lacking `performBusinessStep`. If you want to record both success/failure outcomes, add a `success` variable updated explicitly in `try/catch` rather than assuming true. In multithreaded applications, **never share a single `Event` object across threads for concurrent field writes/commits**. Typically create **one instance per operation**, assign fields, and commit within controlled scope.

### Care with `shouldCommit()`

`isEnabled()` only checks whether an active recording enables the event; `shouldCommit()` also checks threshold/duration. With multiple concurrent recordings using different thresholds, it checks the effective threshold per JFR rules; it is not a boolean guaranteeing the event will persist in **every** recording. For instance, one recording captures events ≥10 ms and another captures ≥100 ms: a 20 ms event can appear in the first recording but not the second.

Some events have very short durations; the runnable demo below uses `withThreshold(Duration.ZERO)` to prevent fast operations from being filtered out. Do not make threshold 0 the default for every production event: if a workload emits millions of events/second, capturing all of them can consume substantial CPU, memory, and disk.

## 6. Complete Example: Custom Fields, Metadata, Recording, and Readback

This is a **standalone runnable Java 11+ program** requiring no Internet access. It demonstrates:

- Using `@Name`, `@Label`, `@Description`, `@Category` on the event type and `@Unsigned`/`@DataAmount`/`@Timespan` on fields.
- Fields **that are recorded**: `String`, `int`, `long`, `boolean`, `Class<?>`, `Thread`.
- Fields **that are ignored**: `static`, `transient`, and `String[]`.
- Creating two separate events under a `Recording` configured with the type enabled and threshold 0.
- Dumping a `.jfr` file, reading each `RecordedEvent` with `RecordingFile`, filtering by name, and reading values with typed getters.
- Printing deterministic output without printing timestamps, thread IDs, or random temp directory names; cleaning up via `try-with-resources` and `finally`.

Save file **`JfrCustomFieldsDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Map;
import java.util.TreeMap;
import jdk.jfr.Category;
import jdk.jfr.DataAmount;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Timespan;
import jdk.jfr.Unsigned;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrCustomFieldsDemo {
    @Name("demo.OrderStep")
    @Label("Order Step")
    @Description("Records a completed order processing step.")
    @Category({"Demo", "Orders"})
    static class OrderStep extends Event {
        @Label("Step Name") String stepName;
        @Label("Item Count") @Unsigned int itemCount;
        @Label("Payload Size") @DataAmount(DataAmount.BYTES)
        long payloadBytes;
        @Label("Business Duration") @Timespan(Timespan.MILLISECONDS)
        long businessMillis;
        @Label("Succeeded") boolean success;
        @Label("Component Class") Class<?> component;
        @Label("Source Thread") Thread sourceThread;
        transient String transientNote = "not-recorded";
        static String staticNote = "not-recorded";
        String[] unsupportedTags = {"not-recorded"};
    }

    public static void main(String[] args) throws Exception {
        EventType type = EventType.getEventType(OrderStep.class);
        System.out.println("eventType=" + type.getName());
        System.out.println("category=" +
                String.join("/", type.getCategoryNames()));
        System.out.println("hasPayloadField=" +
                (type.getField("payloadBytes") != null));
        System.out.println("timespanAnnotated=" +
                (type.getField("businessMillis")
                        .getAnnotation(Timespan.class) != null));
        System.out.println("hasTransientField=" +
                (type.getField("transientNote") != null));
        System.out.println("hasStaticField=" +
                (type.getField("staticNote") != null));
        System.out.println("hasArrayField=" +
                (type.getField("unsupportedTags") != null));

        Path dir = Files.createTempDirectory("jfr-fields-");
        Path output = dir.resolve("events.jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(OrderStep.class)
                        .withThreshold(Duration.ZERO)
                        .withoutStackTrace();
                recording.start();
                System.out.println("enabledDuringRecording=" +
                        new OrderStep().isEnabled());
                for (int i = 1; i <= 2; i++) {
                    OrderStep e = new OrderStep();
                    e.stepName = i == 1 ? "validated" : "charged";
                    e.itemCount = i + 2;
                    e.payloadBytes = i * 256L;
                    e.businessMillis = i * 10L;
                    e.success = true;
                    e.component = JfrCustomFieldsDemo.class;
                    e.sourceThread = Thread.currentThread();
                    e.begin();
                    e.end();
                    if (e.shouldCommit()) {
                        e.commit();
                    }
                }
                recording.stop();
                recording.dump(output);
            }

            Map<String, String> rows = new TreeMap<>();
            try (RecordingFile file = new RecordingFile(output)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent e = file.readEvent();
                    if (!e.getEventType().getName().equals("demo.OrderStep")) {
                        continue;
                    }
                    rows.put(e.getString("stepName"),
                            e.getInt("itemCount") + ":" +
                            e.getLong("payloadBytes") + ":" +
                            e.getLong("businessMillis") + ":" +
                            e.getBoolean("success"));
                }
            }

            System.out.println("recordedEvents=" + rows.size());
            for (Map.Entry<String, String> row : rows.entrySet()) {
                System.out.println(row.getKey() + "=" + row.getValue());
            }
            System.out.println("outputFileExists=" +
                    Files.isRegularFile(output));
        } finally {
            Files.deleteIfExists(output);
            Files.deleteIfExists(dir);
        }
    }
}
```

**Compile/run:** install JDK 17+ or JDK 11 with the `jdk.jfr` module; the code is verified at Java 11 API/bytecode level using `--release 11`:

```bash
javac --release 11 JfrCustomFieldsDemo.java
java JfrCustomFieldsDemo
```

**Exact stdout** in an environment with JFR and write access to the temp directory:

```text
eventType=demo.OrderStep
category=Demo/Orders
hasPayloadField=true
timespanAnnotated=true
hasTransientField=false
hasStaticField=false
hasArrayField=false
enabledDuringRecording=true
recordedEvents=2
charged=4:512:20:true
validated=3:256:10:true
outputFileExists=true
```

This program was **compiled with `javac --release 11` and run on OpenJDK 24**, matching all 12 stdout lines above. If the JVM build lacks JFR or temp directory write permission, the program needs a different environment; `FlightRecorder.isAvailable()` can check JFR availability.

### Reading the Output and Schema Significance

1. `eventType=demo.OrderStep` is the **`@Name` identifier**, not `@Label`.
2. `category=Demo/Orders` shows hierarchical metadata from `@Category`.
3. `hasPayloadField=true` and `timespanAnnotated=true` prove `EventType.getField(...)` finds supported field descriptors along with unit annotations.
4. `hasTransientField=false`, `hasStaticField=false`, and `hasArrayField=false` prove those three Java fields exist in source yet **are excluded from the JFR recording schema**. This is a valuable check when adding or changing schemas.
5. `enabledDuringRecording=true` indicates the recording is running and enables the event type. Without an active matching recording, `isEnabled()` can be false.
6. `recordedEvents=2`: in a lightly loaded test, both instances were recorded and exported. `withThreshold(Duration.ZERO)` prevents filtering overly fast events, and `withoutStackTrace()` reduces overhead.
7. The `charged=...` and `validated=...` lines are results from reading typed field values. `TreeMap` sorts by `stepName` for stable output; do not infer physical event ordering from this table.
8. `outputFileExists=true`: `recording.dump(output)` exported the file. This is a **recording file** to read, not an event instance or temporary repository. The file is deleted at the end so the demo leaves no artifacts behind.

Note: the program assigns `businessMillis=10` or `20` to illustrate units; **it does not actually sleep 10/20 ms**. JFR's standard duration from `begin/end` is very short. Never confuse this metadata field with `RecordedEvent.getDuration()`.

### Why Use `recording.dump(...)` and `RecordingFile`?

`recording.start()` enables capturing events; `stop()` ends the session; `dump(Path)` creates a readable `.jfr` file. `RecordingFile` is the Java 11 API for iterating events **as a stream from a file**, avoiding loading all data into memory. Any file may contain other built-in events; the code filters for `demo.OrderStep` to count only application-defined events.

If your goal is to run the example and **keep the file for CLI analysis**, remove the `output` deletion in `finally` and save to a path you manage. For this demo, cleanup is intentional.

## 7. Querying Schemas and Reading Typed Fields

Two commonly used API levels:

- **`EventType`** describes the schema: `getName()`, `getLabel()`, `getCategoryNames()`, `getDescription()`, `getFields()`, `getField("name")`, `getSettingDescriptors()`.
- **`RecordedEvent`** represents a recorded instance: `getEventType()`, `getStartTime()`, `getEndTime()`, `getDuration()`, `getThread()`, `getStackTrace()`; getters inherited from `RecordedObject` read named fields.

Example table:

| To Read | Java 11 API | Return Type |
| --- | --- | --- |
| Type name | `event.getEventType().getName()` | `String` |
| Step name | `event.getString("stepName")` | `String` |
| Item count | `event.getInt("itemCount")` | `int` |
| Byte count | `event.getLong("payloadBytes")` | `long` |
| Outcome | `event.getBoolean("success")` | `boolean` |
| JFR-measured duration | `event.getDuration()` | `Duration` |
| Business timespan field | `event.getDuration("businessMillis")` | `Duration` if field has suitable metadata |
| Java class | `event.getClass("component")` | `RecordedClass` |
| Assigned thread field | `event.getThread("sourceThread")` | `RecordedThread` |
| Schema check | `event.hasField("stepName")` | `boolean` |

**Do not call `getValue(...)` and cast arbitrarily to Java types.** For a `Class<?>` field, the read value is `RecordedClass`; for `Thread`, `RecordedThread`. For some built-in events, fields have nested structures; `RecordedObject` supports dot-delimited paths when reading, though schemas may vary across JDKs. For your own custom events, favor stable schemas/field names, checking `hasField(...)` when cross-version compatibility is needed.

Illustrative snippet inside an event read loop:

```java
if (event.hasField("component") && event.getClass("component") != null) {
    String javaClassName = event.getClass("component").getName();
    // Use javaClassName for diagnostics if appropriate.
}
if (event.hasField("sourceThread") &&
        event.getThread("sourceThread") != null) {
    String threadName = event.getThread("sourceThread").getJavaName();
}
```

The snippet above is **illustrative**, requiring a `RecordedEvent event` variable and relevant imports. When handling sensitive data, avoid sending class names, thread names, or fields carrying user IDs straight into public logs. And because JFR stores metadata snapshots, values read from a file are not references to live objects.

### Reading Field Metadata

`EventType.getField("businessMillis")` returns a `ValueDescriptor`. You can read `getName()`, `getTypeName()`, `getLabel()`, and `getAnnotation(Timespan.class)` to understand schema/units. Not every field must have a label; handle `getLabel() == null`. `getField(...)` also returns null if the field does not exist; **never call `.getTypeName()` directly on an unchecked result**.

`EventType.getFields()` can include standard JFR fields (timestamp, duration, thread, etc.) alongside fields you declared; **do not assert the field count equals the number of fields in your source code**. Instead, verify the presence and types of the specific fields your system cares about.

## 8. Dynamic Events with `EventFactory` and `Event.set(index, value)`

When **the schema is known only at runtime** (for instance, plugins creating distinct event types), Java 11 provides `jdk.jfr.EventFactory`. The API creates an event type from a list of **`ValueDescriptor`** and **`AnnotationElement`** instances. The generated event type can be instantiated via `newEvent()` and populated via `Event.set(index,Object)`.

A **standalone** Java 11 example needing no recording (used to illustrate schema; `commit()` without a suitable active recording does not necessarily produce a record):

Save file **`JfrDynamicEventDemo.java`**:

```java
import java.util.Arrays;
import jdk.jfr.AnnotationElement;
import jdk.jfr.Event;
import jdk.jfr.EventFactory;
import jdk.jfr.Name;
import jdk.jfr.ValueDescriptor;

public class JfrDynamicEventDemo {
    public static void main(String[] args) {
        EventFactory factory = EventFactory.create(
                Arrays.asList(
                    new AnnotationElement(Name.class, "demo.RuntimeStep")),
                Arrays.asList(
                    new ValueDescriptor(String.class, "phase"),
                    new ValueDescriptor(int.class, "items")));
        try {
            Event event = factory.newEvent();
            event.set(0, "runtime");
            event.set(1, 7);
            event.commit();
            System.out.println("dynamicEventType=" +
                    factory.getEventType().getName());
            System.out.println("customFields=" +
                    (factory.getEventType().getField("phase") != null &&
                     factory.getEventType().getField("items") != null));
        } finally {
            factory.unregister();
        }
    }
}
```

Compile/run:

```bash
javac --release 11 JfrDynamicEventDemo.java
java JfrDynamicEventDemo
```

**Exact stdout:**

```text
dynamicEventType=demo.RuntimeStep
customFields=true
```

This example was **compiled and run on OpenJDK 24 targeting Java 11** with matching output. The **indices 0 and 1** in `event.set(...)` match **the order of `ValueDescriptor`s when creating the EventFactory**; they are not indices into `EventType.getFields()` after JFR adds built-in fields.

**Only call `Event.set(int,Object)` on instances created by `EventFactory`.** Calling it on an ordinary `extends Event` subclass may throw `UnsupportedOperationException`. When the schema is known in source code, use direct field assignment like `event.stepName = "validated"`, which is clearer, type-safe, and generally better optimized.

`factory.unregister()` unregisters the dynamic event type when no longer needed; it does not permanently erase events already written in `.jfr` files. Do not create thousands of new event types per request when only **field values** differ; one stable type with many instances is cheaper and far easier to analyze.

## 9. Designing Useful, Low-Overhead, Non-Leaky Data Fields

Good custom events usually have a **small, stable, diagnostically meaningful** schema:

| Need | Suggested Field | Why |
| --- | --- | --- |
| Distinguish business step | `String operation` (fixed group values) | Easy to filter/aggregate |
| Distinguish outcome | `boolean success` or `int statusCode` | Easy to compare failure rates |
| Quantity | `int itemCount` | Avoids stringifying objects |
| Request/response size | `@DataAmount long bytes` | Tools understand the unit |
| Operation time | `@Timespan long elapsedNanos` | Distinguishes business duration from standard JFR duration |
| Java component | `Class<?> component` | Identifies handler location when useful |
| Related thread | `Thread sourceThread` | JFR can store thread metadata; weigh overhead |

**What to avoid:**

- Never put **passwords, access tokens, session tokens, API keys, payment card data, health info, or private request content** into fields. `.jfr` files and analysis tools can spread that data.
- Do not record entire request/response bodies; pick **byte counts, status, operation type, timing**, and standardized error codes.
- Do not convert arbitrary objects via `toString()`. This is hard to analyze, can throw errors, and may leak secrets.
- Avoid strings with **excessively high cardinality** like raw per-request UUIDs when aggregation is the goal; if a correlation ID is needed, enforce de-identification, retention, and access control.
- Do not compute heavy payloads only to commit an event that is disabled or below threshold: use `isEnabled()` before auxiliary measurement and `shouldCommit()` before expensive metadata calculation.
- Use `withoutStackTrace()` or suitable thresholds when per-event stack traces are not needed for diagnostics; stack data increases cost.
- Define **units** and exact semantics via annotations. Never assign milliseconds into a field with `@Timespan(NANOSECONDS)`.
- Keep type and field names stable when post-processing tools depend on the schema; renaming fields can break historical file queries.

### Relation to Threads and Asynchronous Processing

If a task starts on thread A and completes on thread B, design measurement transfer and event ownership cleanly; do not mutate the same `Event` instance from multiple threads **concurrently** without synchronization. JFR may record the committing thread alongside an application-assigned `Thread` field, and **those two values can differ**; distinguish them during analysis.

Do not benchmark performance by logging wall-clock microseconds and claiming JFR always retains every event and exact value. Events are captured according to settings and runtime conditions; timing, sampling, and flushing all have costs and limits. For critical workloads, benchmark overhead before and after enabling events with stack traces.

### Output File Management

- `Recording.setToDisk(true)` lets JFR write chunks to a temporary repository; each commit does not create its own file.
- `Recording.dump(Path)` exports a `.jfr` file for storage/analysis; `close()` releases recording data.
- Configure `maxage/maxsize` and clean up output files per policy to avoid filling disk.
- Control read permissions and retention periods for JFR files; even non-secret fields can reveal system names and topology through metadata.
- JFR **does not replace** durable tracing/logging if you require retaining every single event or real-time distributed search.

## 10. Systematic Testing of Custom Events

When a team adds a new event, test **both schema and actual data**:

1. **Schema check:** `EventType.getEventType(MyEvent.class)` must have the expected name, label/category, and required fields. Verify `static`/`transient`/unsupported fields are excluded.
2. **Settings:** enable the event in a test `Recording` and set `threshold=0`. To test thresholds, create separate short/long duration scenarios; do not mix them into schema tests.
3. **Lifecycle:** `start()` before committing, `stop()` and `dump()` before `close()`. Verify the file is created and readable.
4. **Round-trip:** filter `RecordedEvent` by `getEventType().getName()`; verify typed field values. Never assume the file contains no built-in events.
5. **Metadata units:** inspect `ValueDescriptor.getAnnotation(Timespan.class)` / `DataAmount` if analysis tools rely on units.
6. **Environment independence:** do not assert nanosecond durations, thread IDs, event type IDs, file sizes, or event ordering beyond what the application controls.
7. **Cleanup:** close `Recording`/`RecordingFile` via `try-with-resources` and delete created test files.
8. **Availability:** CI/JVM must support JFR and file write permissions. If restricted, separate logic tests from JFR integration tests; do not blame the API for missing temp directory permissions.

**Inspecting files via CLI** after retaining output:

```bash
jfr summary events.jfr
jfr print --events demo.OrderStep events.jfr
jfr metadata events.jfr
```

These are illustrative commands; `events.jfr` must be in the current working directory or replaced with a real path. `jfr print` displays labels/units, timestamps, and fields; output format depends on the tool/JDK, so never hardcode a sample CLI stdout as a guaranteed invariant.

## 11. Common Mistakes

| Mistake | Why It Is Dangerous/Wrong | How to Fix |
| --- | --- | --- |
| Only defining `extends Event` thinking JFR records automatically | No instance or `commit()` | Create, assign fields, commit while recording enabled |
| Thinking `commit()` guarantees the event appears in the file | May be disabled, below threshold, or lost to buffer/retention | Check settings and file round-trip |
| Using `String[]`, enums, `Map` as JFR payload | Unsupported types may be silently ignored | Convert to meaningful primitive/String/Thread/Class fields |
| Putting important data in `static`/`transient` fields | Both field types are excluded | Use valid instance fields |
| Thinking `@Label` renames the field for reading | Label is only display metadata | Getters use the Java field name like `"stepName"` |
| Thinking `@Timespan` measures time automatically | Only attaches unit metadata | Assign values in the right unit; `Event.begin/end` measures standard duration |
| Thinking `@Unsigned` prevents Java `int` from being negative | Only metadata/interpretation hint | Validate values in domain logic |
| Calling `event.set(0,x)` on a static subclass | API is for `EventFactory`-created events | Assign fields directly on static subclasses |
| Reading `RecordedEvent.getClass("x")` and casting to `Class<?>` | JFR returns `RecordedClass` | Use `RecordedClass.getName()` |
| Confusing `getDuration()` with `getDuration("field")` | One is event duration, one is a timespan field | Pick the API matching the quantity |
| Enabling all custom events with threshold 0 on hot paths | High overhead and data volume | Tune threshold/stack trace/settings by goal |
| Building heavy payloads before checking `isEnabled()` | Wastes CPU when recorder needs no data | Check early; `shouldCommit()` before expensive fields |
| Putting tokens, raw payloads/PII into events | `.jfr` files can be copied/read by others | Minimize sensitivity and keep schema minimal |
| Asserting exact file bytes, event duration, or event type ID | Depends on JDK, execution speed, environment | Assert schema/type and test-assigned field values |
| Calling `close()` before `dump()` expecting a file | Recording data already released | Dump before close |
| Creating a new `EventFactory` type per request | Creates unnecessary metadata/types | Use one event type with varying field values |

## 12. Self-Check Questions

**Q1:** How do `@Name("demo.OrderStep")`, `@Label("Order Step")`, and the Java field `stepName` differ?

**Answer:** `@Name` sets the event type identifier for filtering; `@Label` is a human-readable label; `stepName` is the field name used by `RecordedEvent.getString("stepName")` to read the value.

**Q2:** Do `String[] tags` and `transient String temp` appear in the Java 11 JFR schema?

**Answer:** No. Arrays are not among the supported field types; transient fields are excluded even though `String` itself is supported.

**Q3:** Does `Event.commit()` guarantee the event becomes a persisted record in the file?

**Answer:** No. The event must be enabled, satisfy thresholds, have an active recording, and data must be retained/dumped.

**Q4:** Are `isEnabled()` and `shouldCommit()` the same?

**Answer:** No. `isEnabled()` checks whether a recording enables the event type; `shouldCommit()` also checks duration/threshold. Use them to avoid unnecessary expensive instrumentation.

**Q5:** If `businessMillis=20` has `@Timespan(MILLISECONDS)`, must `RecordedEvent.getDuration()` equal 20 ms?

**Answer:** No. `getDuration()` is the standard duration from `begin/end`; `businessMillis` is an application-assigned field. Read that field separately via `getLong("businessMillis")` or `getDuration("businessMillis")`.

**Q6:** Why can't `getThread("sourceThread")` return the original `Thread` object so you can call `interrupt()`?

**Answer:** Recording files store recorded metadata/snapshots; the reader API returns `RecordedThread` for analysis, not a live thread of the original process.

**Q7:** When is `Event.set(1, 7)` used?

**Answer:** Only when the event was created by `EventFactory.newEvent()` from a dynamic schema, with the index matching the `ValueDescriptor` order at factory creation. For static subclasses, assign fields directly.

**Q8:** Why shouldn't tests assert that `Event.getDuration()` is an exact fixed number of nanoseconds/milliseconds?

**Answer:** Scheduling, VM behavior, and workload cause actual timing to vary. Check application-assigned values and meaningful invariants rather than an absolute duration.

**Remember:** A custom JFR event in Java 11+ is a **class that `extends Event` with instance fields of supported types**; annotations describe name/label/category/units; `begin/end` measures duration; `commit` proposes recording. When needed, `isEnabled/shouldCommit` reduce overhead; `Recording` enables events and exports `.jfr`, while `RecordingFile` reads `RecordedEvent`. Only the 8 primitive types plus `String`, `Thread`, and `Class` are directly supported; arrays/enums/other objects, `static`, and `transient` fields do not become JFR fields. Use `EventFactory` only when dynamic schemas are required, and always protect sensitive data.

**Official Documentation (Still Applicable APIs):** [Java SE 11 — jdk.jfr.Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html); [Java SE 11 — package jdk.jfr](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html); [Java SE 11 — EventType](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html); [Java SE 11 — EventFactory](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventFactory.html); [Java SE 11 — RecordedObject](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html); [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html); [Java SE 25 — Event](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html); [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328).