# RecordedEvent, EventType, and Typed Fields in Java Flight Recorder

## Objectives

Once an application has collected **Java Flight Recorder (JFR) events**, the next step is to **read and interpret the event data accurately**. In the modern Java API, three concepts must be firmly understood:

- **`RecordedEvent`**: a **recorded event**, with a timestamp, duration, thread, stack trace (if present), and field values.
- **`EventType`**: describes an **event type**, including its identifying name, label, category, fields, metadata, and event settings.
- **`ValueDescriptor`**: metadata for **a single field**, such as its name, data type, label, and annotations specifying units of measurement.

Together, these three allow you to write **schema-checked consumers**, avoiding confusing `int` with `String`, a `long` storing milliseconds with a `Duration`, or reading a field that does not exist in the event type being processed.

After this lesson, you will be able to:

1. Distinguish an **event instance** from an **event type**, and field values from field metadata.
2. Read events from a `.jfr` file using `RecordingFile` and process them similarly with the `RecordingStream.onEvent(...)` callback.
3. Look up a field's name and type using `EventType.getField`, `getFields`, and `ValueDescriptor`.
4. Use the appropriate **typed getters** `getString`, `getInt`, `getLong`, `getBoolean`, `getDouble`, `getDuration`, `getInstant`, and `getValue`.
5. Handle **missing fields, wrong types, null values, nested fields**, and schema differences across JDKs/recordings.
6. Safely read an event's timestamp, duration, thread, and stack trace without confusing them with similarly named fields.
7. Compile and run a **Java 17+** example that creates a custom event, dumps a recording, and reads back all typed values.

**Current scope:** JFR has been in OpenJDK since Java 11 (JEP 328); event streaming was added in **Java 14** (JEP 349). The APIs in this lesson belong to the `jdk.jfr` module and remain supported in modern Java. The examples use **JDK 17 or later**, without preview syntax or deprecated libraries.

## 1. From an Occurrence to a RecordedEvent

When the JVM or application produces an event eligible for collection, JFR can record its data into a recording.

~~~text
JVM/application activity
        |
        v
Event type: schema + settings
        |
        v
Event instance: values + time + context
        |
        v
JFR recording or streaming
        |
        +--> .jfr file --> RecordingFile --> RecordedEvent
        |
        +--> RecordingStream.onEvent(...) --> RecordedEvent
                           |
                           v
                  EventType and typed getters
~~~

**Meaning of each component:**

| Component | Role | Example |
|---|---|---|
| `EventType` | Description of an event **type**, not a single occurrence | `jdk.GarbageCollection` or `demo.OrderMeasured` |
| `RecordedEvent` | **A single recorded occurrence** of data in a recording | Order `ORD-7` has 3 units |
| `ValueDescriptor` | Describes a field of an event type | `units` of type `int`, `elapsedMillis` of type `long` |
| `Recording` | A session collecting events by type/configuration | Enabling `demo.OrderMeasured` with threshold 0 |
| `RecordingFile` | API for sequentially reading events from a `.jfr` file | `readEvent()` |
| `RecordingStream` | Callback API receiving events while the current JVM is running | `onEvent("jdk.CPULoad", e -> ...)` |

**Do not confuse them:** `jdk.jfr.Event` is the **base class for creating custom events before recording**, whereas `jdk.jfr.consumer.RecordedEvent` is the **recorded data object read by a consumer**. You do not do `new RecordedEvent()` to emit an event.

A `RecordedEvent` is always associated with its matching `EventType`, whereas a single `EventType` can describe **many instances** in a file.

## 2. Looking at the Right Classes and Packages

Main classes:

~~~java
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.ValueDescriptor;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedObject;
import jdk.jfr.consumer.RecordingFile;
import jdk.jfr.consumer.RecordingStream;
~~~

They belong to the `jdk.jfr` module. `RecordedEvent` **extends `RecordedObject`**, so it inherits the methods from `RecordedObject` for reading fields by name.

Key relationships:

- `RecordedEvent.getEventType()` returns a **non-null** `EventType` identifying the instance's schema.
- `EventType.getName()` is the **stable identifying name according to the event type declaration**, such as `jdk.CPULoad`, or an application-defined name via `@Name`.
- `EventType.getLabel()` is a **human-readable label**, which may be null and is not a technical identifier key.
- `EventType.getFields()` returns a list of `ValueDescriptor` describing the fields of the event type.
- `EventType.getField("units")` returns the descriptor if the field exists, or **null** if it does not.
- `RecordedObject.hasField("units")` indicates whether the recorded object has a field with that name.
- `RecordedEvent.getString("orderId")` or `getInt("units")` reads the field **value** according to the corresponding type.

**Why distinguish metadata from values?** `EventType.getField("units").getTypeName()` tells you the field has type `int`; however, the actual quantity `3` or `5` must be retrieved via `recordedEvent.getInt("units")` on each event instance.

## 3. EventType: Name, Metadata, and Field Set

Example of a custom event type:

~~~java
@Name("demo.OrderMeasured")
@Label("Order measured")
static class OrderMeasured extends Event {
    String orderId;
    int units;
    boolean successful;
}
~~~

This is an **illustrative snippet inside a Java class**, not a standalone program; section 7 provides the complete imports, class, `main` method, and run commands.

`EventType` describes this type:

~~~java
EventType type = recorded.getEventType();
System.out.println(type.getName());
System.out.println(type.getLabel());
~~~

The variable `recorded` is a `RecordedEvent` that has been read. The resulting identifying name is `demo.OrderMeasured`, and the label defined by `@Label` is `Order measured`.

### 3.1. Commonly Used Metadata APIs

| API | Returns | Used for |
|---|---|---|
| `type.getName()` | `String` | Identifying/filtering the exact event **type**, instead of relying on the label |
| `type.getLabel()` | `String` or null | Displaying a friendly name |
| `type.getDescription()` | `String` or null | Describing the event type if declared |
| `type.getCategoryNames()` | `List<String>` | Grouping in visualization tools |
| `type.getId()` | `long` | ID of the event type **within the JVM**, not a durable cross-application key |
| `type.getFields()` | `List<ValueDescriptor>` | Inspecting the schema, building data tables/validators |
| `type.getField("units")` | `ValueDescriptor` or null | Checking a specific field before reading |
| `type.getSettingDescriptors()` | `List<SettingDescriptor>` | Understanding settings of the event type, such as enabled/threshold/stack trace when supported |

**Do not use `getId()` as a persistently storable identifier** across JVMs/processes. According to the JDK, the ID is unique only within the context of the JVM containing the event type and is not a key for comparing across independent recordings. When building consumers that read multiple files/versions, you generally need **event name + per-file schema**.

### 3.2. ValueDescriptor Is a Description, Not Data

~~~java
ValueDescriptor descriptor = type.getField("units");
if (descriptor != null) {
    String name = descriptor.getName();
    String typeName = descriptor.getTypeName();
    String label = descriptor.getLabel();
}
~~~

This is an **illustrative snippet** with `type` already obtained from a `RecordedEvent`.

- `getName()`: field name, e.g., `units`.
- `getTypeName()`: type name described in JFR, e.g., `int` or `java.lang.String`.
- `getLabel()`: display label, **which may be null**.
- `getAnnotationElements()`/`getAnnotation(...)`: metadata annotations, useful for determining units of time, data, or field semantics when needed.
- `getFields()` on a descriptor of a composite data type can describe the nested fields of that type.

**Special note:** Metadata indicates that a field is a `long` number, but **that alone is not enough to infer the unit**. For example, `elapsedMillis` is annotated with `@Timespan(Timespan.MILLISECONDS)` so that the field's duration meaning can be read properly via `getDuration("elapsedMillis")`; the Java name `elapsedMillis` is an author's convention and does not replace the annotation/schema.

### 3.3. `EventType.getFields()` and `RecordedEvent.getFields()`

Both provide field metadata, but from different starting points:

~~~java
List<ValueDescriptor> typeFields = type.getFields();
List<ValueDescriptor> recordedFields = recorded.getFields();
~~~

This is an **illustrative snippet** requiring `import java.util.List` and the relevant variables.

- `type.getFields()` is the schema of the **event type**.
- `recorded.getFields()` describes the fields present in the **read object** (an API inherited/overridden from `RecordedObject`).

For a general-purpose consumer, use metadata matching the `RecordedEvent` being processed. Do not hardcode every field name of a `jdk.*` event from another JDK version: schemas can have fields added, changed, or omitted across versions/recordings.

## 4. RecordedEvent: Timestamp, Duration, Thread, Stack Trace

Specific getters of `RecordedEvent`:

| Getter | Return type | Notes |
|---|---|---|
| `getStartTime()` | `java.time.Instant` | Start point, non-null |
| `getEndTime()` | `java.time.Instant` | End point, non-null |
| `getDuration()` | `java.time.Duration` | Length of the **event itself**, non-null |
| `getThread()` | `RecordedThread` or null | Thread associated with the event **if recorded** |
| `getStackTrace()` | `RecordedStackTrace` or null | Stack trace at commit **if available** |
| `getEventType()` | `EventType` | Schema, non-null |

~~~java
// Illustrative snippet in a consumer; event has type RecordedEvent.
Instant began = event.getStartTime();
Instant ended = event.getEndTime();
Duration measuredByJfr = event.getDuration();

if (event.getThread() != null) {
    System.out.println(event.getThread().getJavaName());
}
if (event.getStackTrace() != null) {
    System.out.println(event.getStackTrace().getFrames().size());
}
~~~

**Do not confuse the two types of duration:**

- `event.getDuration()`: the duration **recorded for the event** (generated by JFR from begin/end or the event type's rules).
- `event.getDuration("elapsedMillis")`: the **value of the field named `elapsedMillis`** annotated with `@Timespan` metadata; this field may describe a business measurement **different** from the event duration.

Similarly, `event.getStartTime()` gets the event's timestamp according to JFR, whereas `event.getInstant("createdMillis")` reads a `long` field annotated with `@Timestamp`. The two values can differ; do not assume they are always equal.

### Instant events

According to the Javadoc, for an instant event, the start time and end time are equal; the corresponding duration can be `Duration.ZERO`. Not every event represents a measurable interval. Therefore, do not use `getDuration() > 0` as a general condition to validate whether an "event is valid."

### Thread/stack trace may be absent

Some events do not record thread or stack trace information depending on configuration/schema; `getThread()` and `getStackTrace()` can return `null`. Do not call `event.getThread().getJavaName()` or `event.getStackTrace().getFrames()` without checking for null first.

Even when a stack trace is present, it is the context recorded at the appropriate point in time, **not guaranteed** to cover the entire call stack history or explain every performance cause.

## 5. Typed Getters: Reading Fields According to Their Defined Types

Because `RecordedEvent extends RecordedObject`, you can use methods to read fields by name:

| Getter | Returned data type | When to use |
|---|---|---|
| `getString("orderId")` | `String`, may be null | Business ID or description |
| `getInt("units")` | `int`, allows certain valid primitive widenings | Quantity, count |
| `getLong("bytes")` | `long`, allows widening from smaller integer primitives | Bytes or counters |
| `getBoolean("successful")` | `boolean` | True/false status |
| `getDouble("ratio")` | `double`, accepts widening from certain numeric primitives | Defined measured value |
| `getDuration("elapsedMillis")` | `Duration` | Numeric field with **`@Timespan`** |
| `getInstant("createdMillis")` | `Instant` | Numeric field with **`@Timestamp`** |
| `getThread("eventThread")` | `RecordedThread` or null | Field of type `Thread` |
| `getClass("eventClass")` | `RecordedClass` or null | Field of type `Class` |
| `getValue("units")` | generic `T`, pay attention to runtime type | Dynamic consumer wanting to check/dispatch by metadata |
| `hasField("units")` | `boolean` | Checking field name before reading |

**The right type matters more than a similar-looking getter name.**

~~~java
int n = event.getInt("units");          // units has schema type int
String id = event.getString("orderId"); // orderId has type String
long size = event.getLong("bytes");     // bytes has type long
~~~

These lines are an **illustrative snippet in a consumer**.

### 5.1. Type mismatch is a caller error, not automatic conversion of everything

~~~java
// Wrong type: orderId is String, not int.
int bad = event.getInt("orderId");
~~~

When calling `getInt` on a field of type `String`, JFR throws `IllegalArgumentException`. That is an accessor selection error; it **does not automatically parse** numeric strings into `int`.

### 5.2. Some primitive widenings are supported

According to the `RecordedObject` Javadoc, numeric getters may accept certain primitive types **that can widen** to the target type; for example, an `int` field can be read via `getLong(...)`. However, there is **no** arbitrary automatic narrowing rule: a `long` field cannot by default be read using `getInt(...)`.

**Good consumer design:** Use the getter matching the schema type when known. Only rely on widening if guaranteed by the Javadoc and you genuinely need it. Do not rely on raw casts or lossy type conversions.

### 5.3. `getValue(...)` does not automatically guarantee the right cast

~~~java
Object raw = event.getValue("units");
if (raw instanceof Integer count) {
    System.out.println(count);
}
~~~

This is a **Java 17 illustrative snippet**. `getValue` helps consumers handle dynamic fields, but it does not replace type validation. Do not immediately write `(String) event.getValue("units")` if the field is actually an `int` boxed as `Integer`: an invalid cast will fail.

When type safety is needed, prefer `getInt`, `getString`, `getDuration`, or `getInstant` if the schema matches. For dynamic data tables, combine `ValueDescriptor` with specific handling for each field type.

## 6. Unit Metadata: `@Timespan`, `@Timestamp`, and `@DataAmount`

**Java types alone are not enough to determine units of measurement.** The same `long` type can represent bytes, nanos, milliseconds, or epoch time. JFR provides metadata annotations to express semantics:

~~~java
// Illustrative snippet inside a class extending jdk.jfr.Event.
@DataAmount(DataAmount.BYTES)
long bytes;

@Timespan(Timespan.MILLISECONDS)
long elapsedMillis;

@Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)
long createdMillis;
~~~

### 6.1. `@Timespan` and `getDuration(fieldName)`

`@Timespan(Timespan.MILLISECONDS)` specifies that the numeric field stores **milliseconds**. `recorded.getDuration("elapsedMillis")` reads the data and converts it into a `java.time.Duration`.

For example, if the field stores `25`, `getDuration("elapsedMillis").toMillis()` returns `25`. Do not take the raw `25` and arbitrarily call `Duration.ofNanos(25)`: that is the wrong unit.

**The default of `@Timespan` is nanoseconds** when no unit is specified. If a field is not properly annotated, `getDuration(name)` may throw `IllegalArgumentException`. Always check the metadata and declare units intentionally.

### 6.2. `@Timestamp` and `getInstant(fieldName)`

`@Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)` expresses that the field stores milliseconds since the UTC Unix epoch. `getInstant("createdMillis")` converts that field into a `java.time.Instant`.

Example:

~~~java
long millis =
        Instant.parse("2026-01-02T03:04:05Z").toEpochMilli();
~~~

When `millis` is stored in a field with the annotation above, `getInstant("createdMillis")` will yield `2026-01-02T03:04:05Z`.

**Do not confuse**:

- `event.getStartTime()`: the time the event started according to JFR data.
- `event.getInstant("createdMillis")`: the timestamp **stored by application code** in the field of that name.

### 6.3. `@DataAmount` and bytes

`@DataAmount(DataAmount.BYTES)` describes a field's meaning as a number of bytes. It **does not change the primitive type** of the field: the field remains a `long`, so you read it via `getLong("bytes")`, not via a getter returning a `DataSize`.

### 6.4. Null fields and missing metadata

- A `String` field can be null; `getString` can return null. Consumer code must handle it per contract.
- Primitive numeric/boolean fields cannot be null under Java primitive semantics; however, a **non-existent** field is a different matter.
- Do not infer a field's existence or meaning solely from a guessable name. Verify `EventType.getField(name)` or `recorded.hasField(name)`; check annotations when reading depends on units.

## 7. Complete Java 17 Program: Creating and Reading 6 Typed Fields

The program below creates a custom JFR event. It uses only the `jdk.jfr` module included in the JDK and requires no Maven/Gradle or third-party libraries.

This exercise deliberately chooses fixed values so the output can be compared accurately; **the actual event timestamp is still generated by the JVM** and is not printed as a fixed value.

### 7.1. File `JfrTypedFieldsDemo.java`

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;

import jdk.jfr.Category;
import jdk.jfr.DataAmount;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Timespan;
import jdk.jfr.Timestamp;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrTypedFieldsDemo {
    @Name("demo.OrderMeasured")
    @Label("Order measured")
    @Category({"Demo", "Orders"})
    static class OrderMeasured extends Event {
        String orderId;
        int units;
        boolean successful;

        @DataAmount(DataAmount.BYTES)
        long bytes;

        @Timespan(Timespan.MILLISECONDS)
        long elapsedMillis;

        @Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)
        long createdMillis;
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-fields-", ".jfr");
        try {
            try (Recording rec = new Recording()) {
                rec.enable(OrderMeasured.class)
                   .withThreshold(Duration.ZERO);
                rec.start();

                OrderMeasured event = new OrderMeasured();
                event.orderId = "ORD-7";
                event.units = 3;
                event.successful = true;
                event.bytes = 2048;
                event.elapsedMillis = 25;
                event.createdMillis =
                        Instant.parse(
                                "2026-01-02T03:04:05Z").toEpochMilli();
                event.commit();

                rec.stop();
                rec.dump(file);
            }

            int count = 0;
            try (RecordingFile reader = new RecordingFile(file)) {
                while (reader.hasMoreEvents()) {
                    RecordedEvent event = reader.readEvent();
                    EventType type = event.getEventType();

                    if (!"demo.OrderMeasured".equals(type.getName())) {
                        continue;
                    }

                    count++;
                    System.out.println(
                            "eventType=" + type.getName());
                    System.out.println("metadata=" +
                            type.getField("units").getTypeName()
                            + "," +
                            type.getField("elapsedMillis").getTypeName());
                    System.out.println("fields=" +
                            event.hasField("orderId")
                            + "," + event.hasField("unknown"));
                    System.out.println("values=" +
                            event.getString("orderId")
                            + "," + event.getInt("units")
                            + "," + event.getBoolean("successful")
                            + "," + event.getLong("bytes"));
                    System.out.println("elapsed=" +
                            event.getDuration("elapsedMillis").toMillis());
                    System.out.println("created=" +
                            event.getInstant("createdMillis"));
                    System.out.println("rawInt=" +
                            (event.getValue("units") instanceof Integer));
                    System.out.println("timeOrder=" +
                            !event.getStartTime().isAfter(
                                    event.getEndTime()));

                    try {
                        event.getInt("orderId");
                        System.out.println(
                                "wrongGetterRejected=false");
                    } catch (IllegalArgumentException ex) {
                        System.out.println(
                                "wrongGetterRejected=true");
                    }

                    try {
                        event.getString("unknown");
                        System.out.println(
                                "missingGetterRejected=false");
                    } catch (IllegalArgumentException ex) {
                        System.out.println(
                                "missingGetterRejected=true");
                    }
                }
            }
            System.out.println("matchedEvents=" + count);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 JfrTypedFieldsDemo.java
java JfrTypedFieldsDemo
~~~

**Output verified by actual Java compilation and execution:**

~~~text
eventType=demo.OrderMeasured
metadata=int,long
fields=true,false
values=ORD-7,3,true,2048
elapsed=25
created=2026-01-02T03:04:05Z
rawInt=true
timeOrder=true
wrongGetterRejected=true
missingGetterRejected=true
matchedEvents=1
~~~

### 7.2. Why does the output look like this?

1. **`eventType=demo.OrderMeasured`**: `@Name` assigns the custom event type name. When reading the file, `getEventType().getName()` yields the exact identifier.
2. **`metadata=int,long`**: the two fields `units` and `elapsedMillis` have **primitive storage types** `int` and `long`, even though `elapsedMillis` carries the `@Timespan` unit annotation.
3. **`fields=true,false`**: `hasField("orderId")` exists, while `hasField("unknown")` does not.
4. **`values=ORD-7,3,true,2048`**: the typed getters `getString`, `getInt`, `getBoolean`, and `getLong` return the exact types and values.
5. **`elapsed=25`**: `getDuration("elapsedMillis")` converts the value `25` milliseconds into a `Duration`.
6. **`created=2026-01-02T03:04:05Z`**: `@Timestamp(MILLISECONDS_SINCE_EPOCH)` lets `getInstant` reconstruct the exact timestamp stored in the field, independent of when the program runs.
7. **`rawInt=true`**: `getValue("units")` returns a boxed `Integer` value when the field is `int`.
8. **`timeOrder=true`**: the event's start time is not after its end time, yet the program does not hardcode actual timestamps.
9. **`wrongGetterRejected=true`**: attempting to read `orderId` (String) with `getInt` fails with `IllegalArgumentException`.
10. **`missingGetterRejected=true`**: attempting to read the non-existent name `unknown` also fails, unlike a field whose value is null.
11. **`matchedEvents=1`**: the code commits one custom event and filters by name. The `.jfr` file may contain other event types; the loop only prints the desired type.

**Why use `Duration.ZERO` when enabling the event?** The program runs briefly and wants to record even instant events; setting threshold 0 avoids dropping it due to a tiny duration.

**Why is `Files.deleteIfExists(...)` present?** The example uses a temporary file and cleans up after reading. If you need to open the result in JDK Mission Control or with the `jfr` command, use a permanent file, remove the deletion step, and manage access permissions and disk space before sharing.

**Output boundary:** Actual event timestamps, thread IDs, and stack traces depend on the JVM/workload; the lesson does not assume those runtime values are fixed. The output shown prints only the explicitly set sample fields and logical checks.

## 8. Writing Schema-Resilient Consumers

`jdk.*` events can differ in fields across JDK versions, depending on platform or collection settings. A general-purpose consumer must **verify the schema before reading**.

### 8.1. Filter by event name first

~~~java
// Illustrative code in a consumer; event is a RecordedEvent.
if (!"jdk.SocketRead".equals(event.getEventType().getName())) {
    return;
}
~~~

This snippet uses `return`, so it assumes it is inside a callback or method returning `void`. Do not use `getLabel()` for identity comparison: labels can be intended for display, localized, or absent.

### 8.2. Check field/type before calling a getter

~~~java
// Illustrative snippet, where event has type RecordedEvent.
EventType t = event.getEventType();
ValueDescriptor field = t.getField("bytesRead");
if (field != null && "long".equals(field.getTypeName())) {
    long count = event.getLong("bytesRead");
    System.out.println(count);
}
~~~

In some JFR events, field names/types may differ from assumptions. This is a **checking pattern**, not a promise that every JDK has `bytesRead` in every event. When you want to support widening or dynamic schemas, use metadata to branch rather than hardcoding the same getter for all fields.

### 8.3. Do not conflate a missing field with a null value

**Case A:** metadata does not have `orderId`. Then `hasField("orderId")` is `false`; `getString("orderId")` may throw `IllegalArgumentException` because the name does not exist.

**Case B:** metadata has `orderId` of type `String`, but the actual value is null. `hasField("orderId")` can still be `true`; `getString("orderId")` returns **null**. These are two distinct situations and must be handled separately.

Good habit:

~~~java
if (!event.hasField("orderId")) {
    // The schema does not provide this field.
} else {
    String id = event.getString("orderId");
    if (id == null) {
        // The field exists but has no value in this instance.
    }
}
~~~

This is an **illustrative snippet inside a method**.

### 8.4. Nested fields and dotted paths

`RecordedObject` supports accessing certain nested fields via `"a.b.c"` syntax when the schema actually contains a nested structure, such as thread/class information:

~~~java
// Illustrative pseudocode, do not assume every event has this field.
if (event.hasField("eventThread.javaName")) {
    String javaName = event.getString("eventThread.javaName");
}
~~~

**Be careful:** When traversing a nested object whose intermediate value is null, the API may throw `NullPointerException` even if the schema describes that path. You should not assume `hasField("a.b")` automatically proves every intermediate value is non-null; use the typed API for the nested object or handle exceptions/null checks according to the field's contract.

## 9. Reading Files, Reading Streams, and Inspecting Schemas with CLI

### 9.1. RecordingFile: read sequentially to avoid loading huge files

~~~java
// Illustrative code; path is a Path pointing to a trusted JFR file.
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        System.out.println(event.getEventType().getName());
    }
}
~~~

`RecordingFile.readAllEvents(path)` is a convenient API for obtaining a `List<RecordedEvent>`, but the Javadoc recommends it for simple cases and **not for reading very large files at once**. For large recordings, iterating sequentially with `hasMoreEvents()` / `readEvent()` and filtering early saves memory.

**Do not arbitrarily read untrusted JFR files**: `RecordingFile` is a binary data parser and the Javadoc recommends using it only with trusted sources. Restrict size, access permissions, and paths according to operational requirements.

### 9.2. RecordingStream: the same RecordedEvent type in callbacks

~~~java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

// Illustrative snippet: the application is allowed to record JFR events.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
          .withPeriod(Duration.ofSeconds(1));
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEventType().getName());
        // Read event fields after verifying the schema.
    });
    stream.startAsync();
    Thread.sleep(3_000);
}
~~~

The `onEvent` callback receives a **`RecordedEvent`** object, so you can apply the same `getEventType`, `getFields`, and typed getters pattern as when reading a file.

**There is no guarantee of exactly three samples** in three seconds: events are emitted according to period, collection availability, and scheduling; the example does not assert fixed stdout. When the block ends, `try-with-resources` closes the stream.

### 9.3. Use `jfr metadata` to inspect the actual schema

With a trusted recording file:

~~~bash
jfr summary recording.jfr
jfr metadata recording.jfr
jfr print --events jdk.CPULoad recording.jfr
~~~

`jfr metadata` helps look up actual types and fields in a file before writing a hardcoded consumer. `jfr print` helps cross-check actual values. These commands use the `jfr` tool bundled with modern JDKs; `recording.jfr` is an illustrative filename and is not assumed to exist on the learner's machine.

### 9.4. Reading durations and timestamps at the right layer

In an analysis tool, several layers may exist:

- The event's own timestamp (start/end).
- The event duration (`getDuration()`).
- A field with its own time unit (`@Timespan`).
- An application time-data field (`@Timestamp`).

Do not convert everything to `long` and guess units yourself, because each access path can carry different semantics. Prefer `Duration`/`Instant` returned by the API when appropriate.

## 10. Common Mistakes and Fixes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Confusing `Event` and `RecordedEvent` | One is for emitting custom events, the other is a recorded event for consumers to process | Distinguish `jdk.jfr.Event` from `jdk.jfr.consumer.RecordedEvent` |
| Using `EventType` as an instance holding values | EventType only describes the schema | Retrieve fields via getters on each `RecordedEvent` |
| Filtering by `getLabel()` | Label is a display name, can be null or change | Filter by `getName()` |
| Hardcoding `EventType.getId()` across runs | IDs are assigned within a JVM, not durable across recordings/JVMs | Use name/schema or an explicit business key |
| Choosing `getInt` just because a value "looks like a number" | The field might be `String` or `long` | Check `ValueDescriptor.getTypeName` first |
| Calling `getInt("orderId")` | Field `orderId` is String | Use `getString`; if a number is needed, parse/validate at the application layer |
| Using `getInt` for a `long` field | Narrowing is not performed automatically | Use `getLong` and check for overflow if narrowing is required |
| Using `getDuration("bytes")` | Bytes is not a `@Timespan` field | Use `getLong("bytes")` and `@DataAmount` metadata |
| Treating `getDuration()` as `getDuration("elapsedMillis")` | One is event duration, the other is an annotated field | Explain, name, and test them separately |
| Assuming every `long` is milliseconds | It could be bytes, ticks, nanos, or a timestamp | Read annotations/field schema and use typed conversions |
| Calling `getInstant("x")` on a field without `@Timestamp` | Insufficient metadata for accurate conversion | Use only with valid timestamp fields |
| Not checking if a field exists | Event schemas can differ across versions | Check `getField(...)`/`hasField(...)` before reading |
| Confusing missing with null | A schema error differs from an instance having no value | Handle the two cases separately |
| Dereferencing `getThread()`/`getStackTrace()` when null | Some events do not record this context | Check for null and recording configuration |
| Trusting `getValue` always matches the desired generic type | May require casting and fail at runtime | Handle according to metadata; prefer typed getters |
| Reading multi-GB files with `readAllEvents` | Wastes memory unnecessarily | Read sequentially with `RecordingFile` |
| Printing all fields/events to production logs | Adds overhead and exposes sensitive data | Filter event types and fields; control access/retention |
| Assuming received event count equals all actual activity | Sampling/threshold/period may omit activity | Interpret within the scope of the recording and settings |

## 11. JFR Consumer Design Checklist

1. **Identify the source:** `.jfr` file or live stream? Are permissions and trusted data in place?
2. **Filter event types:** based on `getEventType().getName()`; avoid display labels.
3. **Inspect the schema:** `EventType.getField/getFields` or `RecordedEvent.hasField`.
4. **Choose the right getter:** string/int/long/boolean, or annotation-aware duration/timestamp.
5. **Check for null:** reference values can be null; `RecordedThread`/`RecordedStackTrace` can be null.
6. **Understand units of measurement:** `@Timespan`, `@Timestamp`, `@DataAmount` metadata; avoid arbitrarily coercing raw longs into an assumed unit.
7. **Handle cross-JDK schema differences:** fields may be added, removed, or change type; document JDK, recording settings, and data source.
8. **Limit overhead:** read large files sequentially, avoid heavy work inside stream callbacks; filter events before computing.
9. **Protect data:** recordings can contain stack traces, class names/paths, and custom payloads. Do not write tokens, passwords, or unnecessary personal data into custom events.
10. **Write tests:** test success cases, missing fields, wrong getters, and annotation-based conversions. If inferring performance, account for sampling/thresholds and place events in proper time context.

## 12. Self-Check

**Question 1.** How do `EventType.getField("units")` and `RecordedEvent.getInt("units")` differ?

**Answer:** The first API returns **field metadata** (or null) to inspect name/type/annotations; the second returns the **`int` value of the field** in a recorded instance, and throws an error if the name/type is incompatible.

**Question 2.** Does `getInt("orderId")` automatically convert `"123"` into an integer?

**Answer:** No. Typed getters obey the schema; a `String` field must be read with `getString`. If the application needs a number, parse/validate it afterward at the business layer.

**Question 3.** If `event.hasField("name")` is `true` but `event.getString("name")` returns null, is that a contradiction?

**Answer:** No. A field can **exist in the schema**, while its **specific value** in the event instance is null.

**Question 4.** Why should you not use `event.getDuration()` in place of `event.getDuration("elapsedMillis")`?

**Answer:** `getDuration()` describes the duration of the **event itself**; the overload taking a field name reads a number annotated with `@Timespan`. The two quantities can differ.

**Question 5.** Given `@Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH) long createdMillis`, which getter produces an `Instant`?

**Answer:** `event.getInstant("createdMillis")`. The `getStartTime()` getter retrieves the JFR event's own timestamp, not the custom field.

**Question 6.** If an event has a field `long bytes` with `@DataAmount(DataAmount.BYTES)`, how should it be read?

**Answer:** `event.getLong("bytes")`, then interpret the unit as bytes based on metadata. `@DataAmount` does not change the primitive type into a `Duration`.

**Question 7.** You write a consumer reading a JFR file from another JDK version and cannot find a familiar field. Should you default the value to 0 and conclude there was no activity?

**Answer:** No. You must inspect the event type, schema, configuration, JDK version, and why the field is absent. A "missing field" does not mean "value 0" or "nothing happened."

**Question 8.** Is `getThread()` guaranteed to be non-null? Why or why not?

**Answer:** No. The event type or configuration might not record thread information. If the Java thread name is needed, check for null before calling `getJavaName()`.

**Question 9.** For a very large JFR file, should you use `RecordingFile.readAllEvents` or a `hasMoreEvents/readEvent` loop?

**Answer:** Prefer the sequential loop so you do not load the entire recording into memory at once; filter early by event name and required fields.

**Question 10.** Why does `getValue("units") instanceof Integer` return true in the sample program?

**Answer:** The field is declared as primitive `int`, and when retrieved as an object it is boxed into `Integer`. `getValue` does not automatically convert it to `String`.

## Official References

- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR foundation in OpenJDK.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): event streaming and consumer APIs since Java 14.
- [Java SE 17 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): event time, duration, thread, stack trace, event type.
- [Java SE 17 — `RecordedObject`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): typed getters, nested fields, `hasField`, `getValue`.
- [Java SE 17 — `EventType`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/EventType.html): name, ID, fields, settings, and metadata of an event type.
- [Java SE 17 — `ValueDescriptor`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/ValueDescriptor.html): field name and data type, annotations/labels.
- [Java SE 17 — `RecordingFile`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading `.jfr` sequentially; advises reading only trusted files and avoiding `readAllEvents` for large files.
- [Java SE 17 — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): receiving `RecordedEvent` in streaming callbacks.
- [Java SE 17 — `Timespan`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Timespan.html): measurement units and annotation for duration fields.
- [Java SE 17 — `Timestamp`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Timestamp.html): epoch/ticks units for timestamp fields.
- [Java SE 17 — `DataAmount`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/DataAmount.html): data quantity units such as bytes.
- [Oracle Java 17 — `jfr` command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): `summary`, `metadata`, `print` for inspecting JFR files.

**Key takeaway:** `RecordedEvent` is **a recorded event**, `EventType` is the **schema of the event type**, and `ValueDescriptor` describes the **type and metadata of each field**. Verify the event type and field existence, pick the **typed getter matching the schema**, and pay attention to unit annotations; do not arbitrarily treat all fields as `String` or `long`. When processing JFR in real systems, account for versions, sampling, access permissions, and data volume before drawing conclusions.