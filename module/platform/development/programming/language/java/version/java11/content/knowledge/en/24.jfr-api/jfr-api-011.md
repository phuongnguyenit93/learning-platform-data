# `EventFactory`, `ValueDescriptor`, and Dynamic Events in the JFR API (Java 11)

## 1. Goals and Context

**Java Flight Recorder (JFR)** is a diagnostic event collection mechanism built into the JDK. An event can capture start time, duration, executing thread, and business data to analyze performance, errors, or application behavior. The **JFR API** lives in the **`jdk.jfr`** module, while reading data uses the **`jdk.jfr.consumer`** package.

There are two ways to create JFR events:

- **Static events (statically defined):** write a class that `extends jdk.jfr.Event`, declaring fields at compile time. This is the **preferred approach when the schema is known ahead of time**, because the JVM can optimize it more aggressively and tools recognize its metadata easily.
- **Dynamic events (dynamically defined):** use **`EventFactory.create(...)`** to construct an event type **at runtime**, describing fields with **`ValueDescriptor`**, metadata with **`AnnotationElement`**, and setting values via **`Event.set(index, value)`**. Use this only when the schema is genuinely unknown until runtime—such as plugins, adapters whose field sets come from runtime config, or systems observing dynamically loaded job types.

`EventFactory`, `ValueDescriptor`, and `AnnotationElement` were introduced in Java 9 and remain supported in **Java 11 and current JDKs**. This lesson uses public APIs without `jdk.internal.*` or obsolete proprietary JFR libraries. All complete runnable examples use **Java 11-compatible source**.

After this lesson, you will be able to:

1. Explain how to create dynamic events and why they should not be used when schemas are fixed.
2. Use `ValueDescriptor(Class<?> type, String name, List<AnnotationElement>)` to define field types, names, and metadata.
3. Use `AnnotationElement` to model `@Name`, `@Label`, `@Description`, `@Category`, `@Timespan`, and `@Registered` without declaring a new Event class in source.
4. Understand that **`ValueDescriptor` order determines `Event.set(index,Object)` indices**, rather than inferring them from `EventType.getFields()`.
5. Create events via `EventFactory.newEvent()`, call `begin/end`, check `isEnabled/shouldCommit`, and call `commit`.
6. Configure `Recording.enable(name).withThreshold(Duration.ZERO)` so events are captured; `stop`, `dump`, and read back via `RecordingFile` and `RecordedEvent`.
7. Understand default registration and manual lifecycles with `@Registered(false)`, `register()`, and `unregister()`.
8. Identify JFR-supported field types and avoid passing `Map`, `List`, `UUID`, or JSON objects directly into `ValueDescriptor`.
9. Run a standalone Java 11 test covering Vietnamese Unicode, metadata, numeric types, invalid index/identifier errors, real JFR files, and manual registration.
10. Apply current best practices for **overhead, schema stability, event cardinality, avoiding secrets/PII, memory bounds, and resource cleanup**.

## 2. When to Use `EventFactory` Instead of an `Event` Subclass?

### 2.1. Static Event Class

When the schema is known, declare it directly:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("demo.orders.WorkFinished")
@Label("Work Finished")
class WorkFinishedEvent extends Event {
    @Label("Message")
    String message;

    @Label("Count")
    int count;
}
~~~

This is an **illustrative class** without `main`. Applications can create `new WorkFinishedEvent()`, assign `message`/`count`, and call `commit()`. The JVM can optimize instrumenting such events, even eliminating overhead when no active recording captures them.

### 2.2. Dynamic Events

If fields are only known when loading a plugin or runtime configuration, describe them as data:

~~~java
List<ValueDescriptor> fields = Arrays.asList(
    new ValueDescriptor(String.class, "message"),
    new ValueDescriptor(int.class, "count")
);

List<AnnotationElement> annotations = Arrays.asList(
    new AnnotationElement(Name.class, "demo.orders.DynamicWork"),
    new AnnotationElement(Label.class, "Dynamic Work")
);

EventFactory factory = EventFactory.create(annotations, fields);
Event event = factory.newEvent();
event.set(0, "Xin chào");
event.set(1, 3);
event.commit();
~~~

This is an **illustrative snippet** assuming `java.util` and `jdk.jfr` classes are imported. For the event to actually appear in a file, **at least one Recording must be running with that exact event type enabled** (or matching JFR config). Calling `commit()` when the event is disabled neither creates a JFR file nor guarantees persistence.

**Important:** when the layout is known at compile time, Oracle recommends **static events**. `EventFactory` generates types at runtime with higher cost and fewer optimizations; downstream tools may also struggle with unfamiliar dynamic schemas without metadata or prior configuration.

### 2.3. Lifecycle Diagram

~~~text
Runtime schema (field names/types/annotations)
           |
           v
EventFactory.create(eventAnnotations, fields)
           |
           +--> event class/type created and usually registered
           |          |
           |          +--> EventFactory.getEventType() -> metadata
           |
           v
Recording.enable(eventName).withThreshold(...)
Recording.start()
           |
           v
EventFactory.newEvent()
           |
           +--> Event.begin() / Event.end() for duration
           +--> Event.set(0, message)
           +--> Event.set(1, count)
           +--> Event.shouldCommit()
           +--> Event.commit()
           |
           v
Recording.stop() -> Recording.dump(path)
           |
           v
RecordingFile / RecordedEvent consumer
           |
           v
Recording.close() + EventFactory.unregister() when no longer needed
~~~

This is the typical flow; multiple recordings may run concurrently in practice. **`EventFactory` creates an event type and event objects, not a recording**; `Recording` controls enabling and persisting events.

## 3. `ValueDescriptor`: Runtime Field Schemas

### 3.1. Two Constructors

~~~java
ValueDescriptor plain =
        new ValueDescriptor(String.class, "message");

ValueDescriptor labeled = new ValueDescriptor(
        long.class,
        "elapsedNanos",
        Arrays.asList(
                new AnnotationElement(Label.class, "Elapsed ns"),
                new AnnotationElement(Timespan.class, Timespan.NANOSECONDS))
);
~~~

A `ValueDescriptor` captures:

- **`type`:** the Java/JFR type of the field.
- **`name`:** the field's identifier, which must be a **valid Java identifier**.
- **`annotations`:** optional metadata such as label, description, and unit/timespan.

The `ValueDescriptor` constructor can throw `IllegalArgumentException` if the name is invalid. For example, `"elapsed-nanos"` or `"not valid"` contains a hyphen or space and is **not a valid Java identifier**. Use `"elapsedNanos"` for the name and put friendly display text into `@Label` via `AnnotationElement`.

A common mistake is treating JFR field names like arbitrary JSON keys. **JFR fields belong to a fixed typed schema**, not an ad-hoc map where keys are added or removed per instance.

### 3.2. Supported Field Types

Per the Java 11 `ValueDescriptor` Javadoc, when **creating dynamic events**, the following types are supported:

| Group | `Class<?>` Passed to ValueDescriptor | Examples |
| --- | --- | --- |
| Integers | `byte.class`, `short.class`, `int.class`, `long.class` | retry counts, byte sizes, record counts |
| Floating-point | `float.class`, `double.class` | ratios, throughput, measurements |
| Character | `char.class` | single-character flag (rarely used) |
| Boolean | `boolean.class` | success/failure |
| Text | `String.class` | action, module, filtered message |
| Java type | `Class.class` | originating class for the event |
| Thread | `Thread.class` | thread associated with the event |

**Do not** pass `List.class`, `Map.class`, `UUID.class`, `BigDecimal.class`, arbitrary domain POJOs, enums, or arrays as dynamic event fields expecting JFR to serialize them like JSON. Convert truly needed metadata into a `String` or predefined scalar fields, without serializing entire object graphs unchecked.

For `Class`/`Thread`, JFR **consumers** expose specialized representations: `RecordedClass` and `RecordedThread`. They are not live Java objects from the recorded process. Consult the consumer Javadoc to use the right accessors rather than blindly coercing to `String`.

### 3.3. Metadata and Unit Semantics

Declaring `ValueDescriptor(long.class,"elapsedNanos", ...)` differs from writing a plain `long` with an arbitrary name. Adding:

~~~java
new AnnotationElement(Timespan.class, Timespan.NANOSECONDS)
~~~

specifies that the number represents **nanoseconds**. JFR tools recognizing `Timespan` annotations can display and convert values appropriately.

Other useful annotations:

| Metadata | Target | Purpose |
| --- | --- | --- |
| `Name` | Event type | Sets stable event identifier, e.g. `demo.app.WorkCompleted` |
| `Label` | Event or field | Human-readable display title |
| `Description` | Event or field | Explains meaning and origin of the event |
| `Category` | Event type | Groups events in analysis tools, e.g. Demo → Operations |
| `Timespan` | Duration-valued field | Duration unit |
| `Timestamp` | Point-in-time field | Appropriate timestamp/unit interpretation |
| `Percentage` | Ratio field | Hint for percentage formatting in JFR |
| `Registered` | Event type | Selects auto-registration vs manual registration |
| `StackTrace` | Event type | Configures default stack trace capture |
| `Threshold` | Event type | Default duration threshold for the event |

**Choose only annotations with real meaning:** never attach `Timespan(NANOSECONDS)` to a count field or `Percentage` to a byte size. Annotations are metadata hints for consumers; **they do not turn wrong values into right ones** or replace producer-side validation.

### 3.4. Inspecting `ValueDescriptor` Metadata

~~~java
EventType type = factory.getEventType();
ValueDescriptor descriptor = type.getField("elapsedNanos");

String fieldName = descriptor.getName();
String jfrType = descriptor.getTypeName();
String label = descriptor.getLabel();
List<AnnotationElement> metadata = descriptor.getAnnotationElements();
~~~

`EventType.getField(name)` returns `null` if the field does not exist. `getFields()` returns the event type's field descriptors and **can include implicit JFR fields** such as start time, duration, event thread, and stack trace; never use positions in that list to determine `Event.set(index, value)` indices.

To verify metadata completeness, look up `getField("message")` and `getField("count")` by **name**. In applications with versioned schemas, add startup or post-plugin-load tests checking field names, types, and annotations.

## 4. `EventFactory.create`: Creating Event Types and Annotations

### 4.1. Signature and Argument Order

~~~java
EventFactory create(
    List<AnnotationElement> annotationElements,
    List<ValueDescriptor> fields
)
~~~

This is a simplified signature form. The actual method is **static `EventFactory.create(...)`**. The two lists mean different things:

- `annotationElements`: metadata applied to the **event type**.
- `fields`: descriptors of the **application-added data fields**.

**The order of `fields` is the contract for `Event.set(int,Object)`.** For example:

~~~text
fields[0] = ValueDescriptor(String, "requestId")
fields[1] = ValueDescriptor(int, "attempt")
fields[2] = ValueDescriptor(boolean, "success")

event.set(0, "REQ-123")      // requestId
event.set(1, 2)              // attempt
event.set(2, true)           // success
~~~

Reordering `fields` without updating value-setting code causes type mismatches or swapped data. Extra JFR-added metadata fields in `EventType.getFields()` **do not shift the indices of application fields**. Indices passed to `set` strictly count from the `ValueDescriptor` list given to `create`.

### 4.2. Creating Runtime Metadata with `AnnotationElement`

~~~java
List<AnnotationElement> metadata = Arrays.asList(
    new AnnotationElement(Name.class, "demo.app.WorkCompleted"),
    new AnnotationElement(Label.class, "Work Completed"),
    new AnnotationElement(Description.class,
            "Observes the result of one work item"),
    new AnnotationElement(Category.class,
            new String[]{"Application", "Work"})
);
~~~

This is an **illustrative snippet**. `Name.class` sets a stable event identifier; `Label.class` gives a readable title; `Category.class` sets groupings. `new AnnotationElement(Category.class, new String[]{...})` is the syntax used in the official `EventFactory` examples.

Distinguish: the `Name` annotation takes a dotted string like `"demo.app.WorkCompleted"` (event type name), whereas a **`ValueDescriptor` field name** is a **Java identifier** like `"requestId"`. Do not apply the same validation rule to both names.

### 4.3. Dynamic Schemas Must Be Governed

Creating another `EventFactory` can create a new event type and metadata entries. Never create **a new factory per request** or embed user IDs, trace IDs, or random timestamps into **event type names**. Creating a distinct event type per request explodes **metadata cardinality**, inflating type management costs and breaking dashboards/tools.

Recommendations:

1. Create each factory **once per schema** for the lifetime of the plugin/module; cache/reuse it as appropriate.
2. Use a stable, namespaced **event name** like `demo.app.WorkCompleted`; record `requestId` in a field rather than the event type name.
3. For incompatible schema evolutions, version the schema explicitly and test consumers before rollout.
4. Limit field counts, String sizes, and commit rates; keep large object graphs and raw payloads out of JFR.
5. When a plugin unloads or a schema is retired, call `unregister()` and drop references; **`unregister` does not delete events already written into older recording files**.

## 5. `Event.set(index, value)` and Event Lifecycle

### 5.1. `newEvent` Creates a New Event Object

~~~java
Event event = factory.newEvent();
event.set(0, "sample");
event.set(1, 100);
event.commit();
~~~

Each `newEvent()` creates an instance for one logical event. **Never** share a single mutable event object across threads for independent recordings. Allocate a fresh instance, populate fields, and commit once within the owning execution flow.

Per the `Event.set` Javadoc:

- Valid only for **events dynamically defined via `EventFactory`**.
- `index` is 0-based matching the `ValueDescriptor` position passed to `create`.
- Indices < 0 or >= field count throw **`IndexOutOfBoundsException`**.
- The API documents **`UnsupportedOperationException`** if the event was not dynamically created. Never use `set` on static events as a regular data path; static source events should assign fields directly.
- `value` may be `null` per the signature, yet the application must respect field types, semantics, and JFR representability. Do not assume `null` is valid for primitives or all contexts.

For an `int.class` field, pass an `Integer` via autoboxing (`event.set(1, 100)`). Never pass a `String` `"100"` expecting JFR to parse it into an integer: that violates the schema and causes runtime errors. Validate and convert types before calling `set`.

### 5.2. `begin`, `end`, `commit`

~~~java
Event event = factory.newEvent();
event.begin();

// Perform the work to measure. Populate field data.
event.set(0, "completed");
event.set(1, 1);

event.end();
event.commit();
~~~

- `begin()` marks the start timestamp.
- `end()` marks the end timestamp; `end` must follow `begin`.
- `commit()` writes field values, timestamp, and duration to Flight Recorder **if enabled/threshold conditions are met**.
- If `begin` was called without an explicit `end`, the Javadoc states `commit` ends the event at commit time.
- Standard event duration is a built-in JFR property. **Do not** confuse it with a custom `elapsedNanos` business duration field if you add one. The two numbers can differ: one brackets `begin/end`, while the other can come from another system metric.

### 5.3. `isEnabled` and `shouldCommit`

~~~java
Event event = factory.newEvent();
if (event.isEnabled()) {
    event.begin();
    // Perform business work
    event.end();
    if (event.shouldCommit()) {
        // Compute expensive fields only when the event will be recorded.
        event.set(0, "sample");
        event.commit();
    }
}
~~~

This is an **illustrative snippet**: business work must execute **whether recording is on or off**; never wrap core business logic inside `if(isEnabled())`. Use this guard **only to skip observability data preparation** (such as formatting stack traces, serializing long strings, or querying system info).

- `isEnabled()` reports whether at least one running recording enables the event type.
- `shouldCommit()` checks enablement and **duration threshold**. It signals eligibility at inspection time, not a guarantee of permanent retention or presence in a deleted file.
- `commit()` must be called to submit the event to JFR; `shouldCommit() == true` alone does not record it.
- Do not divert event data to logs as a hidden fallback when `isEnabled()` is false; manage logging/metrics under separate policies.

## 6. `Recording`, `RecordingFile`, and Consumers

### 6.1. Enabling Dynamic Events

Once registered, enable the event type by name:

~~~java
try (Recording recording = new Recording()) {
    recording.enable("demo.app.WorkCompleted")
             .withThreshold(Duration.ZERO);
    recording.start();

    // Create and commit dynamic events while recording is running.

    recording.stop();
    recording.dump(path);
}
~~~

This is an **illustrative snippet** assuming `path` and imports exist. For dynamic events, `Recording.enable(String name)` fits because the Event class is generated at runtime with no compile-time class literal to pass to `enable(MyEvent.class)`.

`withThreshold(Duration.ZERO)` lets very brief events pass this recording's filter. With a large threshold, brief events are dropped even if `commit()` is called. Never default to threshold 0 for **every high-frequency event in production**: it can create severe overhead and data volume; tune thresholds per diagnostic needs.

### 6.2. Dumping and Reading Files

~~~java
recording.stop();
recording.dump(path);

for (RecordedEvent item : RecordingFile.readAllEvents(path)) {
    if ("demo.app.WorkCompleted".equals(
            item.getEventType().getName())) {
        String message = item.getString("message");
        int count = item.getInt("count");
        // Process values recorded by JFR.
    }
}
~~~

`RecordingFile.readAllEvents(path)` is convenient for **small recordings/tests**. It loads all events into a `List`, making it unsuitable as a default for multi-GB files. For large files, use:

~~~java
try (RecordingFile reader = new RecordingFile(path)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent item = reader.readEvent();
        // Filter and process sequentially within memory bounds.
    }
}
~~~

This is also an illustrative snippet. The `RecordingFile` Javadoc warns to read only **recording files from trusted sources**; never download untrusted `.jfr` files from the Internet and parse them blindly in a privileged production JVM.

**JFR event files are diagnostic data** and can expose stack traces, thread names, classes, and field values. JFR performs no automatic redaction/anonymization; event authors must control allowed fields, retention, read permissions, and sharing policies.

### 6.3. `RecordedEvent` and `EventType` Are Two Distinct Levels

- `EventFactory.getEventType()` returns **event type metadata**: identifier, label, category, descriptors, settings.
- `RecordingFile.readAllEvents` returns **recorded event instances**: timestamp, duration, thread, and field values captured at commit.
- `RecordedEvent.getEventType()` links a recorded instance back to the type metadata stored in the recording file.
- `RecordedEvent.getString/getInt/getLong/getBoolean` reads values by **field name**, not by `Event.set` index.

Never use `EventType.getFields().get(0)` to infer `Event.set(0,...)` when implicit JFR fields exist. On the consumer side, field names are clear and maintainable.

## 7. Standalone Java 11 Program: Creating, Recording, and Reading Dynamic Events

### 7.1. Test Scenario

**JfrDynamicEventDemo.java** requires no external libraries. It runs a real recording and verifies:

| Area | Check | Expectation |
| --- | --- | --- |
| Metadata | `@Name`, `@Label`, `@Category`, field labels/types, `@Timespan` | Factory constructs exact metadata |
| Validation | Invalid `ValueDescriptor` field name; out-of-bounds `Event.set` index | Rejected with corresponding exceptions |
| Recording | `Recording.enable(name)`, `start`, `begin/end`, `shouldCommit`, `commit` | Eligible event is captured |
| Unicode + data | Vietnamese/emoji text, int, long, boolean | Preserved accurately via `RecordedEvent` |
| JFR file | `stop`, `dump`, `RecordingFile.readAllEvents` | Finds exactly one event of the declared type |
| Registration | `@Registered(false)`, `register`, `getEventType`, `unregister` | Metadata available only while registered |

The app creates a temporary `.jfr` file via `Files.createTempFile(...)`, writes, reads, asserts, and **deletes the file in `finally`**. Hence no file remains afterward for `jfr print`; to inspect in JDK Mission Control or CLI, modify the demo to keep the file at a chosen path.

### 7.2. File `JfrDynamicEventDemo.java`

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import jdk.jfr.AnnotationElement;
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.EventFactory;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Registered;
import jdk.jfr.Timespan;
import jdk.jfr.ValueDescriptor;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrDynamicEventDemo {
    private static final String EVENT_NAME = "demo.dynamic.WorkCompleted";
    private static final String MESSAGE =
            "Ti\u1ebfng Vi\u1ec7t " + new String(Character.toChars(0x1F642));

    private static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    private static EventFactory createFactory() {
        List<AnnotationElement> eventMetadata = Arrays.asList(
                new AnnotationElement(Name.class, EVENT_NAME),
                new AnnotationElement(Label.class, "Work Completed"),
                new AnnotationElement(Description.class,
                        "Result of one application work item"),
                new AnnotationElement(Category.class,
                        new String[]{"Demo", "Dynamic Events"}));
        List<ValueDescriptor> fields = Arrays.asList(
                new ValueDescriptor(String.class, "message",
                        Arrays.asList(
                                new AnnotationElement(Label.class,
                                        "Message"),
                                new AnnotationElement(Description.class,
                                        "Human readable result"))),
                new ValueDescriptor(int.class, "count",
                        Arrays.asList(new AnnotationElement(Label.class,
                                "Count"))),
                new ValueDescriptor(long.class, "elapsedNanos",
                        Arrays.asList(
                                new AnnotationElement(Label.class,
                                        "Elapsed ns"),
                                new AnnotationElement(Timespan.class,
                                        Timespan.NANOSECONDS))),
                new ValueDescriptor(boolean.class, "success"));
        return EventFactory.create(eventMetadata, fields);
    }

    private static void invalidSetIndex(EventFactory factory) {
        Event event = factory.newEvent();
        boolean caught = false;
        try {
            event.set(4, "out of bounds");
        } catch (IndexOutOfBoundsException expected) {
            caught = true;
        }
        check(caught, "invalid dynamic field index rejected");
    }

    private static void invalidDescriptor() {
        boolean caught = false;
        try {
            new ValueDescriptor(String.class, "not valid");
        } catch (IllegalArgumentException expected) {
            caught = true;
        }
        check(caught, "invalid Java identifier rejected");
    }

    private static void registrationLifecycle() {
        EventFactory manual = EventFactory.create(
                Arrays.asList(
                        new AnnotationElement(Name.class,
                                "demo.dynamic.ManualEvent"),
                        new AnnotationElement(Registered.class, false)),
                Arrays.asList(new ValueDescriptor(String.class, "message")));
        boolean notRegistered = false;
        try {
            manual.getEventType();
        } catch (IllegalStateException expected) {
            notRegistered = true;
        }
        check(notRegistered,
                "Registered(false) does not auto-register");
        manual.register();
        check("demo.dynamic.ManualEvent".equals(
                manual.getEventType().getName()),
                "register exposes metadata");
        manual.unregister();
        boolean unregistered = false;
        try {
            manual.getEventType();
        } catch (IllegalStateException expected) {
            unregistered = true;
        }
        check(unregistered,
                "unregister removes runtime event registration");
        System.out.println("PASS explicit registration lifecycle");
    }

    public static void main(String[] args) throws Exception {
        EventFactory factory = createFactory();
        EventType type = factory.getEventType();
        check(EVENT_NAME.equals(type.getName()), "event name");
        check("Work Completed".equals(type.getLabel()), "event label");
        check(Arrays.asList("Demo", "Dynamic Events")
                .equals(type.getCategoryNames()), "event category");
        check("message".equals(type.getField("message").getName())
                && "Message".equals(
                        type.getField("message").getLabel()),
                "field annotation metadata");
        check("long".equals(
                type.getField("elapsedNanos").getTypeName()),
                "field primitive type metadata");
        check("jdk.jfr.Timespan".equals(
                type.getField("elapsedNanos")
                        .getAnnotationElements().stream()
                        .filter(a -> a.getTypeName()
                                .equals("jdk.jfr.Timespan"))
                        .findFirst().orElseThrow()
                        .getTypeName()), "timespan annotation");
        System.out.println("PASS event and field metadata");

        invalidDescriptor();
        invalidSetIndex(factory);
        System.out.println("PASS descriptor and set validation");

        Path file = Files.createTempFile("jfr-dynamic-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(EVENT_NAME)
                        .withThreshold(Duration.ZERO);
                recording.start();

                Event event = factory.newEvent();
                check(event.isEnabled(), "event enabled by recording");
                event.begin();
                event.set(0, MESSAGE);
                event.set(1, 7);
                event.set(2, 456_000L);
                event.set(3, true);
                event.end();
                check(event.shouldCommit(), "event eligible to commit");
                event.commit();
                System.out.println("PASS JFR enabled timing and commit");

                recording.stop();
                recording.dump(file);
            }
            List<RecordedEvent> matches = new ArrayList<>();
            for (RecordedEvent event :
                    RecordingFile.readAllEvents(file)) {
                if (EVENT_NAME.equals(event.getEventType().getName())) {
                    matches.add(event);
                }
            }
            check(matches.size() == 1, "exactly one event recorded");
            RecordedEvent saved = matches.get(0);
            check(MESSAGE.equals(saved.getString("message")),
                    "Unicode message preserved");
            check(saved.getInt("count") == 7, "int field preserved");
            check(saved.getLong("elapsedNanos") == 456_000L,
                    "long field preserved");
            check(saved.getBoolean("success"), "boolean field preserved");
            check(!saved.getDuration().isNegative(),
                    "measured duration is not negative");
            System.out.println("PASS recorded Unicode and numeric values");
            System.out.println("PASS recording dump and JFR consumer");
        } finally {
            Files.deleteIfExists(file);
        }
        registrationLifecycle();
        factory.unregister();
        System.out.println("ALL JFR DYNAMIC EVENT TESTS PASSED");
    }
}
~~~

### 7.3. Compile and Run

Use JDK 11+ with the `jdk.jfr` module. In the directory containing the file:

~~~bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrDynamicEventDemo.java
java --add-modules jdk.jfr JfrDynamicEventDemo
~~~

`--add-modules jdk.jfr` makes the required module explicit. On many full JDKs, this module is resolved automatically when compiling/running directly from the classpath, but naming it explicitly clarifies dependencies. Custom runtime images built with `jlink` must include `jdk.jfr` if the application uses JFR.

The program **does not call `Thread.sleep(...)` hoping an event gets flushed**; it calls `Recording.stop()` then `dump(...)` before reading the file. JFR still uses internal threads/buffers, and stop/dump provides a deterministic test boundary.

**Expected stdout when all assertions pass:**

~~~text
PASS event and field metadata
PASS descriptor and set validation
PASS JFR enabled timing and commit
PASS recorded Unicode and numeric values
PASS recording dump and JFR consumer
PASS explicit registration lifecycle
ALL JFR DYNAMIC EVENT TESTS PASSED
~~~

On failure, `check(...)` throws `AssertionError` so checks always run without `-ea`. The program prints only the PASS lines above, omitting full events or stack traces on the happy path so output stays deterministic and easy to compare.

### 7.4. Why Does the Example Check Those Details?

**Metadata:** `EventFactory.getEventType()` returns the event type. The test checks the name `demo.dynamic.WorkCompleted`, label, category, and `ValueDescriptor.getLabel/getTypeName`, including the `Timespan` annotation on the duration field.

**Validation:** a field name containing a space is not a Java identifier, so the `ValueDescriptor` constructor rejects it. With four fields indexed **0..3**, calling `event.set(4, ...)` throws `IndexOutOfBoundsException`.

**Recording:** only when the event type is enabled and the recording has `start()`ed does `event.isEnabled()` return true. `begin/end` times the event; `shouldCommit()` confirms the event meets configured thresholds prior to `commit()`.

**Unicode:** `MESSAGE` is built from Vietnamese Unicode escapes plus supplementary code point U+1F642. `RecordedEvent.getString("message")` returns the exact string after dump/parse. `int`, `long`, and `boolean` fields are read via typed accessors.

**File:** code filters events by **event type name**, without assuming the file holds only one event; JFR may record other internal events in the same recording. The test counts only events matching the exact name.

**Lifecycle:** the `ManualEvent` factory carries `Registered(false)`, so `getEventType()` initially throws `IllegalStateException`. After `register()`, metadata is available; after `unregister()`, metadata can no longer be queried as a registered type.

**Cleanup:** `Recording` is in try-with-resources, the temp file is deleted in `finally`, and the factory is unregistered at the end. The program requires no Internet access, uploads no JFR files, and retains no long-lived test data.

## 8. `EventFactory` Registration and `Registered(false)`

### 8.1. Default Behavior

`EventFactory.create(...)` **typically auto-registers** the event type immediately upon creation. This lets `EventFactory.getEventType()` work and recordings enable it by name.

To defer registration, add the dynamic annotation:

~~~java
List<AnnotationElement> metadata = Arrays.asList(
        new AnnotationElement(Name.class, "demo.app.ManualEvent"),
        new AnnotationElement(Registered.class, false)
);

EventFactory factory = EventFactory.create(
        metadata,
        Arrays.asList(new ValueDescriptor(String.class, "message")));
~~~

Before registering, `factory.getEventType()` throws **`IllegalStateException`**. When ready:

~~~java
factory.register();
EventType type = factory.getEventType();
// Use factory; at end of lifecycle:
factory.unregister();
~~~

Calling `register()` when already registered and `unregister()` when unregistered can be treated as no-ops per Javadoc, without multi-level conditional checks. Never create multiple factories with the same event name to "update schemas in-place" without managing lifecycle; JFR event type IDs and metadata belong to the specific JVM runtime.

### 8.2. `unregister` Does Not Delete Previously Recorded Data

`EventFactory.unregister()` prevents the type from being registered to **record new events** and removes it from live `FlightRecorder` registered event type queries. It is **not a JFR file redaction tool** and does not erase records previously written into older recordings.

Specifically when unloading plugins/modules, stop event producers, drain any live event objects per policy, and then unregister. Deleting diagnostic files created by the application requires a separate **file retention/access-control workflow**, not `unregister`.

### 8.3. Event Name vs `EventType` ID

- **`EventType.getName()`** is the identifier usable in recording configs and consumers.
- **`EventType.getId()`** is a unique ID scoped to **a single JVM instance**, not a durable identifier across restarts/hosts.
- Multiple class loaders can create event types with the same name; when disambiguation is needed, JFR settings can reference event IDs. Avoid poorly namespaced names and never hardcode IDs across runs.
- In long-term charts/dashboards, use explicitly versioned names when schemas change while minding metadata/type IDs.

## 9. Collecting Data Efficiently and Safely

### 9.1. Do Not Compute Expensive Data When Events Are Not Recorded

An event may appear on hot paths tens of thousands of times per second. Even though JFR is engineered for low overhead, **building huge Strings, serializing JSON, reading stack traces, or querying databases for metadata** still incurs application cost even when JFR is disabled.

Conceptual pattern:

~~~java
Event event = factory.newEvent();
if (event.isEnabled()) {
    event.begin();
    // Measure only when measurement is needed.
    event.end();
    if (event.shouldCommit()) {
        event.set(0, formatSmallSafeMessage());
        event.commit();
    }
}
~~~

This is an **illustrative snippet**; `formatSmallSafeMessage()` is application-provided and absent from the runnable demo. In real code, business work must run independently of JFR observation branches; never use `if(isEnabled)` to skip business processing.

`shouldCommit` is especially helpful after `begin/end` for thresholded events, letting you inspect duration before constructing expensive metadata fields.

### 9.2. Bounding Size, Frequency, and Type Counts

Risks to control:

- **Cardinality:** never create a new type per user/request/trace ID. High type counts strain metadata, memory, and analytics.
- **Event rate:** avoid committing every tiny operation unnecessarily; pick sensible thresholds/sampling.
- **String size:** never record HTTP bodies, SQL params, long formatted stack traces, or huge serialized objects on every event.
- **Field count:** more fields increase write/read cost and schema governance burden. Capture only what is needed.
- **Storage:** `Recording` provides `setMaxSize`/`setMaxAge` per policy; never record unbounded in production by default.
- **Consumer:** for large files, use `RecordingFile` streaming instead of `readAllEvents` loading everything into RAM.
- **Lifecycle:** unregister unused dynamic types and close recordings/readers; avoid leaking references to factories/class loaders of unloaded plugins.

### 9.3. Privacy and Security

A `message` field can easily carry tokens, email addresses, sensitive identifiers, or raw HTTP payloads if developers forget to filter. JFR files and tools may persist for a long time, be copied to support, downloaded from production, or shared across teams.

Best practices:

1. Build a **schema allowlist** of scalar fields required for diagnostics.
2. Never record passwords, access tokens, session cookies, private keys, authorization headers, or raw request bodies.
3. Bound message lengths, strip control characters if routed to reports/logs, and apply masking/redaction.
4. Control permissions on JFR files, retention, data transfers, and export paths.
5. Never construct event type names from user-controlled input; use stable names/categories and validate field schemas.
6. Never automatically parse untrusted user-uploaded JFR files in a high-privilege production process; `RecordingFile` Javadoc requires trusting file sources.

**JFR is an observability tool, not an authentication, authorization, or data-protection mechanism**. Metadata labels and descriptions do not make sensitive data safe.

## 10. Common Errors and Troubleshooting

| Issue | Common Cause | Resolution |
| --- | --- | --- |
| `EventFactory.create` throws `IllegalArgumentException` | Invalid field name, unsupported type, invalid/unresolvable annotation | Validate schema before create; use supported scalar types |
| `ValueDescriptor(String.class,"not valid")` fails | Field name contains spaces | Use Java identifier `notValid`, separate Label |
| `event.set(4, ...)` fails with 4 descriptors | Valid indices are `0..3` | Keep schema index constants; check field count |
| Swapped field values | `set(index)` mismatched factory creation order | Map indices ↔ original ValueDescriptor list, not EventType.getFields order |
| `Event.set` on static Event | API is only for dynamic events | Assign fields directly on static events |
| Passing `"10"` to an int field | Confusing JFR schema with JSON coercion | Parse to Integer/int first; validate types |
| `EventFactory.getEventType()` throws `IllegalStateException` | Factory created with `Registered(false)` and unregistered/already unregistered | Register before querying metadata |
| Event missing in file | Recording unstarted, wrong event name, disabled setting, filtered by threshold, missing commit, wrong stop/dump | Verify registration, `Recording.enable`, `isEnabled/shouldCommit`, commit, dump |
| `isEnabled()` is false | No running recording enables type | Ensure recording started and setting name matches |
| `shouldCommit()` is false | Disabled or duration below threshold | Use appropriate threshold; tests can use ZERO |
| `RecordedEvent.getString` on int field | Wrong accessor type | Use `getInt/getLong/getBoolean` matching descriptor |
| Missing field due to implicit JFR metadata | Wrong name or wrong index | Use `EventType.getField(name)` and named consumer getters |
| Garbled Unicode | Inconsistent text encoding outside JFR | Keep `String`, verify UTF-8 at external boundaries, test code points |
| Huge JFR file causes OOM | `RecordingFile.readAllEvents` loads all | Use `RecordingFile.hasMoreEvents/readEvent` |
| Schema change breaks dashboards | Same event type name with altered field meaning/type | Manage version/schema compatibility and test consumers |
| Too many types | Creating EventFactory per request | Cache per schema, bound types, unregister promptly |
| CPU spike | Excessive commits, expensive metadata/strings | Enable/threshold/sampling, shouldCommit gate, measure overhead |
| JFR file contains secrets/PII | Putting raw data into event fields | Allowlist/redaction, access control, retention |
| `NoClassDefFoundError: jdk/jfr/...` | Runtime image/JDK lacks `jdk.jfr` module | Use JFR-enabled JDK/image; declare module dependency |
| `Recording` creation fails | JFR unavailable / repository unusable | Check runtime, repository/disk write permissions, actual exception |
| Consumer fails to parse JFR file | Invalid, truncated, unsupported format, or untrusted source | Trust sources only; check runtime and version compatibility |

### 10.1. Short Debug Checklist

1. Verify **`EventFactory` built the right metadata**: `getEventType().getName()`, `getField("...")`, label/category.
2. Verify **enabled event name** in `Recording.enable(...)` matches the factory name exactly.
3. Verify `Recording.start` ran before creating/committing events; inspect `isEnabled`.
4. If duration events are missing, check threshold and `shouldCommit` after `end`.
5. Verify `Event.set` uses **original field indices** and exact types.
6. Ensure `commit` was called and `Recording.stop/dump` completed.
7. Filter events by `RecordedEvent.getEventType().getName()` and read via matching typed accessors.
8. If testing on a custom JDK image, verify the `jdk.jfr` module is present.
9. In production, address security/retention and performance rather than blindly logging every request.

## 11. Self-Assessment Questions

**1. When should you use `EventFactory`?** — When the event schema is **known only at runtime**. If the layout is known at compile time, prefer a statically defined `extends Event` class.

**2. What does `ValueDescriptor` describe?** — Java type, valid field name, and field metadata (Label/Description/Timespan...).

**3. Where does the index for `Event.set(0, ...)` come from?** — The position of the `ValueDescriptor` in the `fields` list passed to `EventFactory.create`, not the first element in `EventType.getFields()`.

**4. Can you pass `Map.class` to `ValueDescriptor` so JFR auto-serializes JSON?** — Not a supported dynamic field type per Javadoc. Use supported scalar types and define a clear schema.

**5. Do `Name` and `Label` differ?** — Yes. Name is a **stable identifier** for configuration/filtering; Label is a friendly display string.

**6. Does `EventFactory.create` automatically save events to a file?** — No. The factory creates the event type, while a `Recording` must run and enable the type and instances must commit.

**7. How do `isEnabled()` and `shouldCommit()` differ?** — `isEnabled` checks running recordings and enablement; `shouldCommit` also evaluates the event's duration threshold.

**8. Is it valid to call `begin` without `end` before calling `commit`?** — The Javadoc states `commit` will end the event at commit time. However, for clean measurements, call `end` when the work ends.

**9. With `@Registered(false)`, can you call `getEventType()` right away?** — Not yet; it throws `IllegalStateException` until the event is registered manually.

**10. Does `unregister()` erase events already written in an older `.jfr` file?** — No. It affects event type registration for new data and live metadata queries, not deleting files.

**11. Why shouldn't `readAllEvents` be used casually for very large JFR files?** — It loads a list of all events, consuming significant RAM. Use `RecordingFile` streaming.

**12. If an app runs on a custom runtime image, what must you watch out for?** — The image must include the `jdk.jfr` module, and runtime policies must allow JFR/repository operations.

**13. Can event metadata be randomized per request?** — It should not be. Uncontrolled types/fields explode metadata cardinality and break consumer schema compatibility.

**14. Does `RecordedEvent.getDuration()` always equal an app-set `elapsedNanos` field?** — No. One is the JFR-measured `begin/end` duration; the other is an app-populated field whose meaning depends on the schema.

**15. Does JFR mask tokens/PII if a `String` field contains them?** — No. Event designers must redact/filter data and control file permissions per data policy.

## 12. Completion Checklist

- [ ] Distinguish static vs dynamic events, and know why static is preferred when schemas are fixed.
- [ ] Know `EventFactory.create(eventAnnotations, fields)` and how JFR constructs event types.
- [ ] Declare `ValueDescriptor` with supported types, Java identifiers, and metadata.
- [ ] Use `AnnotationElement` for Name/Label/Category/Description/Timespan.
- [ ] Know `ValueDescriptor` order determines `Event.set` indices.
- [ ] Never call `Event.set` on static events as a primary data path.
- [ ] Create a new event object via `newEvent()`, manage `begin/end`, and `commit`.
- [ ] Use `isEnabled/shouldCommit` to limit observability collection costs.
- [ ] Configure `Recording.enable(eventName).withThreshold(...)` and `Recording.start/stop/dump`.
- [ ] Read `RecordedEvent` from `RecordingFile` and inspect field values by name.
- [ ] Manage `Registered(false)`, `register`, and `unregister` only when truly needed.
- [ ] Bound event counts/types, overhead, field lengths, and sensitive data.
- [ ] Run `JfrDynamicEventDemo.java` with `javac --release 11` and verify all seven PASS/final output lines.
- [ ] If production genuinely requires a Java 11 runtime, also test on **Java 11 runtime in CI**, not only `--release 11` compilation on a newer JDK.

## 13. Official Documentation

1. [Java SE 11 — EventFactory: create, newEvent, getEventType, register, unregister](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventFactory.html)
2. [Java SE 11 — ValueDescriptor: field types, names, labels, annotations](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/ValueDescriptor.html)
3. [Java SE 11 — AnnotationElement: metadata for dynamic events](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/AnnotationElement.html)
4. [Java SE 11 — Event: begin/end/commit/isEnabled/shouldCommit/set](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html)
5. [Java SE 11 — EventType: name, ID, category, fields](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html)
6. [Java SE 11 — Recording: enable, threshold, start, stop, dump](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html)
7. [Java SE 11 — RecordingFile: reading JFR files and streaming](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
8. [Java SE 11 — RecordedEvent: reading event values](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html)
9. [Java SE 11 — Java Flight Recorder package overview](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
10. [Java SE 26 — EventFactory: API still supported and recommends static events when layout is known](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/EventFactory.html)
11. [Java SE 26 — jdk.jfr package: dynamic events, metadata, and overhead](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/package-summary.html)