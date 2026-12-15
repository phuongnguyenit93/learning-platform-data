# Querying Data Fields and Metadata When Reading JFR Recordings (Java 11+)

## 1. Two Distinct Questions: "What Does the Event Contain?" and "What Does That Field Mean?"

**Java Flight Recorder (JFR)** in the JDK provides diagnostic and performance data following an **event types** and **recorded events** model. Starting in Java 11, the public `jdk.jfr` module enables reading `.jfr` files, retrieving individual events, reading field values, and analyzing metadata describing the schema. These core APIs **remain valid on modern JDKs**.

When processing a recording, distinguish between:

- **Data values**: a specific event has `rows=3`, `success=true`, `bytes=256`, recorded at a certain time, with a given duration.
- **Metadata/schema**: what the event type is named, each field's name and type, its label, whether it has `@Timespan` or `@DataAmount` annotations, and whether a field exists in the **recording version being read**.
- **Settings metadata**: which setting types an event type supports (enabled, threshold, stackTrace...), which is **not identical** to the file recording the exact full runtime configuration of every recording.
- **Analysis data types**: fields typed as `Class` or `Thread` are stored as **metadata snapshots** read via `RecordedClass`/`RecordedThread`, **not** live `Class<?>`/`Thread` objects from the recorded process.

Example data flow:

```text
application/JVM                    JFR file              Java 11 reader
       |                               |                          |
  Event.commit() --> Recording.dump("trace.jfr")                  |
                                       |                          |
                                       +--> RecordingFile(path) --+
                                               |
                           +-------------------+------------------+
                           |                                      |
                   readEventTypes()                          readEvent()
                           |                                      |
                         EventType                          RecordedEvent
                           |                                      |
                  ValueDescriptor[]                    getString/getLong...
                    (schema/units)                     getDuration/getThread...
                           +-------------------+------------------+
                                               |
                                  schema-validated data analysis
```

**Important point:** one **`EventType`** describes **many instances**; `RecordedEvent` is **one instance**. A `.jfr` file can contain multiple event types, multiple chunks, default JVM events, and application events. Do not treat "the first event in the file" as representative of the target event type.

## 2. Key Classes/APIs in Java 11

| API | Package | Primary Role |
| --- | --- | --- |
| `RecordingFile` | `jdk.jfr.consumer` | Opens a trusted JFR file, reads events sequentially, and lists event types |
| `RecordedEvent` | `jdk.jfr.consumer` | A recorded event containing field values, timing, thread, stack trace (if present) |
| `RecordedObject` | `jdk.jfr.consumer` | Base class providing `getValue`, typed getters, `hasField`, and nested field queries |
| `EventType` | `jdk.jfr` | Event type metadata: name, label, category, field descriptors, setting descriptors |
| `ValueDescriptor` | `jdk.jfr` | Field metadata: name, type, label, description, annotations, and nested structure |
| `SettingDescriptor` | `jdk.jfr` | Describes a setting type supported by an event type |
| `RecordedClass` | `jdk.jfr.consumer` | Describes a recorded class, such as class name and class loader; not `java.lang.Class` |
| `RecordedThread` | `jdk.jfr.consumer` | Describes a recorded thread, such as Java thread name/id; not a live `java.lang.Thread` |
| `RecordedStackTrace` | `jdk.jfr.consumer` | Recorded stack trace if enabled by the recording and actually captured for the event |
| `Recording` | `jdk.jfr` | Enables events and dumps to `.jfr` in examples; **not a file-reading API** |

**Distinguish reading and writing APIs:**

```java
// Writing API: jdk.jfr.Recording.
try (Recording recording = new Recording()) {
    // enable event -> start -> commit -> stop/dump
}

// Reading API: jdk.jfr.consumer.RecordingFile.
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        // Query fields and metadata.
    }
}
```

This is an **illustrative skeleton**, not a standalone program: the `path` variable and recording configuration steps must be supplied. The runnable program in section 7 will create, dump, and read back a real JFR file.

## 3. Opening Files, Listing Event Types, and Filtering Events

Common reading pattern in Java 11:

```java
try (RecordingFile file = new RecordingFile(path)) {
    for (EventType type : file.readEventTypes()) {
        System.out.println(type.getName());
    }

    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if (!event.getEventType().getName().equals("demo.QueryOperation")) {
            continue;
        }
        // Query only the needed events.
    }
}
```

This is an **illustrative snippet** requiring a `Path`-typed `path` variable and Java/JFR imports.

**`RecordingFile.readEventTypes()`** returns the list of `EventType` present in the file's metadata. Use it to **discover the schema before reading field values**. The presence of an event type in metadata **does not guarantee** there is at least one event instance of that type in the file.

**`hasMoreEvents()`** and **`readEvent()`** sequentially read all events without automatically filtering by type. Therefore, filter using `getEventType().getName()`, or use criteria such as time/field value **after** verifying a matching schema.

**`RecordingFile.readAllEvents(path)`** is convenient for small files and tests, but it creates a list in memory. For files hundreds of MBs/GBs in size, looping `hasMoreEvents()/readEvent()` generally keeps RAM consumption reasonable. This is still sequential reading: if repeated queries across many conditions on massive data are needed, consider exporting to an indexed analytics system/table.

**Do not pass a repository directory path to `RecordingFile`** as if it were a `.jfr` file. Create a completed dump or a valid JFR file. `RecordingFile` accepts files only from **trusted sources**; untrusted binary input can cause parser failures or security risks.

## 4. Querying Event Type Metadata

`RecordedEvent.getEventType()` returns the `EventType` for the current instance. Additionally, an `EventType` can be obtained from `RecordingFile.readEventTypes()`. Essential methods:

| `EventType` API | Result |
| --- | --- |
| `getName()` | Event type identifier name, e.g., `"demo.QueryOperation"` |
| `getLabel()` | Human-readable label, may be `null` |
| `getDescription()` | Human-readable description, may be `null` |
| `getCategoryNames()` | List of hierarchical category names |
| `getFields()` | List of `ValueDescriptor` for fields described by the type |
| `getField("rows")` | A `ValueDescriptor`, or `null` if that field does not exist |
| `getAnnotationElements()` | Annotation metadata of the event type |
| `getAnnotation(MyAnnotation.class)` | Matching annotation if present |
| `getSettingDescriptors()` | List of metadata for settings supported by the event type |
| `getId()` | Event type ID in the JVM/recording context; **do not use as a stable business ID** |

A careful querying approach:

```java
EventType type = event.getEventType();
System.out.println("type=" + type.getName());

ValueDescriptor rows = type.getField("rows");
if (rows != null && "int".equals(rows.getTypeName())) {
    int n = event.getInt("rows");
    System.out.println("rows=" + n);
}
```

This snippet requires `event` of type `RecordedEvent`, plus imports `EventType` and `ValueDescriptor`.

**Identifier name vs. label:** `@Name("demo.QueryOperation")` identifies the type; `@Label("Query Operation")` is displayed to users. `RecordedEvent.getEventType().getName()` returns the **type name**, not the label. For a field `@Label("Row Count") int rows;`, the getter still uses **`"rows"`**, not `"Row Count"`.

**Field order:** `getFields()` may include standard fields added by JFR such as start time, duration, event thread, and stack trace (depending on event type), **not just** fields declared by the subclass. Do not use a fixed index (e.g., field number 3) to deduce `rows`; prefer lookup by name.

### Setting Metadata Does Not Replace Actual Recording Configuration

`EventType.getSettingDescriptors()` indicates the setting kinds **supported** by the event type; settings like `enabled`, `threshold`, `stackTrace`, and `period` may be adjusted by the recording. Do not take the descriptor list and conclude the event was definitely recorded with default values. A JFR file contains data collected **after** settings took effect; reading the actual fields/timestamps directly is more meaningful than guessing an unstored config.

### Multi-JDK Compatibility Issues

Built-in event types, some field names, and metadata can change across JDK versions. Do not write a parser relying solely on a fixed field list from a different JDK version. For custom events you control, use stably namespaced names, maintain schemas, and version when making compatibility-breaking changes.

## 5. `ValueDescriptor`: Schema of a Field

`ValueDescriptor` describes **whether a field exists, its name, its type, and its unit**; it **does not hold the value of each recorded event instance**.

| `ValueDescriptor` API | Meaning |
| --- | --- |
| `getName()` | Field name used in typed getters |
| `getTypeName()` | Recorded Java type name, e.g., `"int"` or `"java.lang.String"` |
| `getLabel()` | Human-readable label (may be `null`) |
| `getDescription()` | Description (may be `null`) |
| `getAnnotation(Timespan.class)` | Whether `@Timespan` time-unit metadata is present |
| `getAnnotation(DataAmount.class)` | Whether `@DataAmount` data-size metadata is present |
| `getAnnotationElements()` | List of annotation metadata |
| `getFields()` | Sub-fields if a complex type is described by JFR |
| `isArray()` | Whether the field schema describes an array |

Example distinguishing **the value 25 milliseconds** from **metadata allowing unit interpretation**:

```java
ValueDescriptor duration = type.getField("backendMillis");
if (duration != null) {
    boolean hasUnit =
            duration.getAnnotation(Timespan.class) != null;
    System.out.println("hasUnit=" + hasUnit);
}
```

This is an illustrative snippet with `type` as `EventType`. If the field stores `long backendMillis` and carries `@Timespan(Timespan.MILLISECONDS)`, metadata helps `RecordedObject.getDuration("backendMillis")` convert the numeric value to the corresponding `java.time.Duration`. It **does not measure** processing time itself or modify the raw value.

**Note on `isArray()` and custom events:** when reading JVM built-in metadata, JFR may expose field/array structures described by the consumer API. However, in a Java 11 custom event `extends Event`, **not every Java array/object field is recorded**. Check the actual file schema; do not assume a `String[]` defined in the event class definitely exists in the file. The runnable code in section 7 verifies that array and `transient` fields are omitted.

### Hierarchical Metadata and Nested Structures

Some built-in event fields have complex JFR data types, such as `RecordedThread`, `RecordedClass`, or `RecordedStackTrace`. `ValueDescriptor.getFields()` allows traversing child metadata of a complex type when present. When displaying schemas, set depth and length limits and guard against missing/null cases: do not turn inspecting a large file into infinite printing of metadata or sensitive data.

## 6. `RecordedObject` and `RecordedEvent`: Retrieving Values Safely

### 6.1. Checking Existence Before Reading

`RecordedEvent` extends `RecordedObject`, providing:

```java
if (event.hasField("rows")) {
    int rows = event.getInt("rows");
    System.out.println(rows);
}
```

`hasField(name)` checks whether the **event schema** has that field; it **does not state that the value is non-null**. A reference field can **exist** while holding a `null` value.

**Three distinct states:**

1. **Field does not exist**: `hasField("optionalNote")==false`; `getValue("optionalNote")` typically throws `IllegalArgumentException`.
2. **Field exists but value is null**: `hasField("optionalNote")==true` and `getValue("optionalNote")==null`.
3. **Field exists and has a value**: use the matching typed getter after checking type/schema.

Do not use `getValue("field")==null` as the sole way to ask whether a field exists: the method can throw an exception when the field is absent.

### 6.2. Typed Getters and Choosing the Right Type

| JFR Field Type | Common Reading API | Result |
| --- | --- | --- |
| `boolean` | `getBoolean("success")` | `boolean` |
| `byte` | `getByte("code")` | `byte` |
| `short` | `getShort("shard")` | `short`, supports widening from byte |
| `char` | `getChar("symbol")` | `char` |
| `int` | `getInt("rows")` | `int` (with widening from suitable smaller primitives) |
| `long` | `getLong("bytes")` | `long` (with widening from suitable int/short/char/byte) |
| `float` | `getFloat("ratio")` | `float` |
| `double` | `getDouble("load")` | `double` |
| `String` | `getString("operation")` | `String` or `null` |
| `Class` | `getClass("owner")` | `RecordedClass` or `null` |
| `Thread` | `getThread("originThread")` | `RecordedThread` or `null` |
| Field with `@Timespan` | `getDuration("backendMillis")` | `Duration` per metadata unit |
| Field with `@Timestamp` | `getInstant("timestampField")` | `Instant` per timestamp metadata |
| Other types or structured fields | `getValue("field")` | Corresponding value, may be `null`; must validate type |

**Not every getter converts every type.** `getInt` widens only certain smaller numeric primitives; `getLong` accepts appropriately typed fields; do not assume `getString` automatically calls `toString()` on every field. Using a typed getter with the wrong type or a field missing from the schema can throw `IllegalArgumentException`. Some getters handle `@Unsigned` when widening; do not automatically interpret negative longs as errors or unsigned values without checking metadata.

### 6.3. `getValue(name)` Is Flexible, Not an Arbitrary Cast

`getValue(String)` returns generic `<T> T` to retrieve primitives/wrappers or JFR-typed objects by field, and supports dot-separated nested field paths (`"parent.child"`).

```java
if (event.hasField("owner")) {
    RecordedClass cls = event.getValue("owner");
    if (cls != null) {
        String name = cls.getName();
        // Use name for analysis if valid.
    }
}
```

This is an illustrative snippet with `event` of type `RecordedEvent` and `RecordedClass` imported. Although generic syntax allows assigning to a variable of type `T`, **the runtime type does not convert automatically** to another object. For example, a `Class<?> owner` field at write time is read back as `RecordedClass`; casting to `Class<?>` is wrong.

If querying a nested field (`"originThread.javaName"` or a valid JFR path), intermediate levels must exist and be **non-null**. If an intermediate is null, `RecordedObject` Javadoc allows throwing `NullPointerException`. Therefore, with potentially missing data, it is safer to read `RecordedThread thread = event.getThread("originThread")`, null-check it, and then call `thread.getJavaName()`, rather than traversing an unverified dotted path directly.

### 6.4. Event Timing Differs from Timing-Measurement Fields

`RecordedEvent` has:

- `getStartTime(): Instant` — start time.
- `getEndTime(): Instant` — end time; for instant events, equal to start.
- `getDuration(): Duration` — **the event's standard duration**, typically from `Event.begin()/end()`.
- `getThread(): RecordedThread` — thread attached to the event if present, **may be null**.
- `getStackTrace(): RecordedStackTrace` — stack trace if captured, **may be null**.

Meanwhile, `getDuration("backendMillis")` is a **separate field** carrying `@Timespan`. If the raw value is `backendMillis=10` and unit is MILLISECONDS, the getter converts it to `Duration.ofMillis(10)`. **Do not** equate that 10 ms business value with `RecordedEvent.getDuration()`: the event's own duration may be only a few micro/milliseconds.

Similarly, metadata from `@Timestamp` must be interpreted according to the timestamp unit; do not guess epoch millis/nanos conversions when the schema defines an official unit.

## 7. Complete Java Program: Creating a File, Querying Field Values and Metadata

The following demo uses **pure Java 11 APIs**, needs no Internet, and does not touch another process's repository. It records a custom event type with multiple fields, outputs a `.jfr` file to a temp directory, and reads it back:

- Checks type metadata: name, label, category, and `int` type.
- Checks `@Timespan(MILLISECONDS)` and `@DataAmount(BYTES)` via `ValueDescriptor.getAnnotation`.
- Checks that `transient` and array fields are **not in the JFR schema**.
- Reads 3 instances using `RecordedEvent.getString/getInt/getLong/getBoolean/getDuration(field)`.
- Checks that reference field `optionalNote` **exists but is null**.
- Checks that `Class<?>` and `Thread` are read as `RecordedClass`/`RecordedThread`.
- Does not depend on wall-clock time, file size, event type ID, or JFR event ordering; uses `TreeMap` for deterministic output.
- Closes `Recording` and `RecordingFile`, cleaning up output afterward.

Save to **`JfrMetadataQueryDemo.java`**:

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
import jdk.jfr.ValueDescriptor;
import jdk.jfr.consumer.RecordedClass;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedThread;
import jdk.jfr.consumer.RecordingFile;

public class JfrMetadataQueryDemo {
    @Name("demo.QueryOperation")
    @Label("Query Operation")
    @Description("Small example of custom event metadata.")
    @Category({"Demo", "Metadata"})
    static class QueryOperation extends Event {
        @Label("Operation") String operation;
        @Label("Row Count") int rows;
        @Timespan(Timespan.MILLISECONDS) long backendMillis;
        @DataAmount(DataAmount.BYTES) long bytes;
        boolean success;
        Class<?> owner;
        Thread originThread;
        String optionalNote;
        transient String ignoredTransient = "no";
        String[] ignoredArray = {"no"};
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("jfr-query-");
        Path output = dir.resolve("query.jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(QueryOperation.class)
                        .withThreshold(Duration.ZERO)
                        .withoutStackTrace();
                recording.start();
                for (int i = 1; i <= 3; i++) {
                    QueryOperation e = new QueryOperation();
                    e.operation = "op-" + i;
                    e.rows = i;
                    e.backendMillis = i * 5L;
                    e.bytes = i * 128L;
                    e.success = i != 2;
                    e.owner = JfrMetadataQueryDemo.class;
                    e.originThread = Thread.currentThread();
                    e.begin();
                    e.end();
                    e.commit();
                }
                recording.stop();
                recording.dump(output);
            }

            EventType schema = null;
            Map<String, String> values = new TreeMap<>();
            int count = 0;
            int successCount = 0;
            int totalRows = 0;
            long totalBytes = 0;
            boolean metadataFromFile = false;
            boolean ownerCorrect = true;
            boolean threadCorrect = true;
            boolean durationsConsistent = true;
            boolean nullableValue = true;
            boolean stackTracesDisabled = true;
            boolean startTimePresent = true;
            try (RecordingFile file = new RecordingFile(output)) {
                for (EventType type : file.readEventTypes()) {
                    if (type.getName().equals("demo.QueryOperation")) {
                        schema = type;
                    }
                }
                metadataFromFile = schema != null;
                while (file.hasMoreEvents()) {
                    RecordedEvent e = file.readEvent();
                    if (!e.getEventType().getName()
                            .equals("demo.QueryOperation")) {
                        continue;
                    }
                    count++;
                    if (e.getBoolean("success")) {
                        successCount++;
                    }
                    totalRows += e.getInt("rows");
                    totalBytes += e.getLong("bytes");
                    String op = e.getString("operation");
                    values.put(op, e.getInt("rows") + ":" +
                            e.getDuration("backendMillis").toMillis());
                    RecordedClass owner = e.getClass("owner");
                    RecordedThread thread = e.getThread("originThread");
                    ownerCorrect &= owner != null &&
                            owner.getName().equals("JfrMetadataQueryDemo");
                    threadCorrect &= thread != null &&
                            "main".equals(thread.getJavaName());
                    durationsConsistent &=
                            e.getDuration("backendMillis").toMillis() ==
                            e.getLong("backendMillis");
                    nullableValue &= e.hasField("optionalNote") &&
                            e.getValue("optionalNote") == null;
                    stackTracesDisabled &= e.getStackTrace() == null;
                    startTimePresent &= e.getStartTime() != null &&
                            !e.getDuration().isNegative();
                }
            }
            if (!metadataFromFile) {
                throw new IllegalStateException("Missing event schema");
            }
            ValueDescriptor durationField = schema.getField("backendMillis");
            ValueDescriptor bytesField = schema.getField("bytes");
            System.out.println("eventType=" + schema.getName());
            System.out.println("eventLabel=" + schema.getLabel());
            System.out.println("categories=" +
                    String.join("/", schema.getCategoryNames()));
            System.out.println("rowsType=" +
                    schema.getField("rows").getTypeName());
            System.out.println("hasDurationAnnotation=" +
                    (durationField.getAnnotation(Timespan.class) != null));
            System.out.println("hasBytesAnnotation=" +
                    (bytesField.getAnnotation(DataAmount.class) != null));
            System.out.println("ignoredTransient=" +
                    (schema.getField("ignoredTransient") == null));
            System.out.println("ignoredArray=" +
                    (schema.getField("ignoredArray") == null));
            System.out.println("missingField=" +
                    (schema.getField("nonexistent") == null));
            System.out.println("fromRecordingMetadata=" + metadataFromFile);
            System.out.println("events=" + count);
            System.out.println("successful=" + successCount);
            System.out.println("totalRows=" + totalRows);
            System.out.println("totalBytes=" + totalBytes);
            System.out.println("ownerAsRecordedClass=" + ownerCorrect);
            System.out.println("threadAsRecordedThread=" + threadCorrect);
            System.out.println("durationFieldConverted=" +
                    durationsConsistent);
            System.out.println("nullableField=" + nullableValue);
            System.out.println("noStackTraces=" + stackTracesDisabled);
            System.out.println("startTimeAndDuration=" + startTimePresent);
            for (Map.Entry<String, String> row : values.entrySet()) {
                System.out.println(row.getKey() + "=" + row.getValue());
            }
        } finally {
            Files.deleteIfExists(output);
            Files.deleteIfExists(dir);
        }
    }
}
```

**Compile and run:** use JDK 11 or later (with the `jdk.jfr` module). The `--release 11` flag confirms the program calls no APIs added after Java 11:

```bash
javac --release 11 JfrMetadataQueryDemo.java
java JfrMetadataQueryDemo
```

**Exact stdout** on a JDK where JFR is available and temp directory writes are permitted:

```text
eventType=demo.QueryOperation
eventLabel=Query Operation
categories=Demo/Metadata
rowsType=int
hasDurationAnnotation=true
hasBytesAnnotation=true
ignoredTransient=true
ignoredArray=true
missingField=true
fromRecordingMetadata=true
events=3
successful=2
totalRows=6
totalBytes=768
ownerAsRecordedClass=true
threadAsRecordedThread=true
durationFieldConverted=true
nullableField=true
noStackTraces=true
startTimeAndDuration=true
op-1=1:5
op-2=2:10
op-3=3:15
```

This example was **actually compiled with `javac --release 11` and run on OpenJDK 24**, producing the exact **23 lines** above. In a `jlink`-built JVM lacking the JFR module, when JFR is disabled, or when temp write permissions are missing, the program requires a suitable environment. Use `FlightRecorder.isAvailable()` to check availability when integrating into cross-platform CI.

### Reading the 23 Output Lines

**Metadata group:**

- `eventType`, `eventLabel`, and `categories` are `EventType` details the reader obtains from metadata inside the file, not strings guessed from class names.
- `rowsType=int` comes directly from `ValueDescriptor.getTypeName()`.
- `hasDurationAnnotation=true` proves `backendMillis` carries `@Timespan`, so the reader can interpret it with `getDuration("backendMillis")`.
- `hasBytesAnnotation=true` proves `bytes` carries `@DataAmount(BYTES)`. The annotation specifies the **unit**; it neither measures nor modifies data.
- `ignoredTransient=true` / `ignoredArray=true` prove those Java fields are **not recorded in the JFR custom event schema**, even though they exist in source code.
- `missingField=true` proves `getField("nonexistent") == null`; check before calling typed getters.
- `fromRecordingMetadata=true` confirms the type was found in `RecordingFile.readEventTypes()`.

**Data values group:**

- `events=3`, `successful=2`: three custom instances, one with `success=false`.
- `totalRows=6` and `totalBytes=768`: totals of 1+2+3 rows and 128+256+384 bytes.
- `ownerAsRecordedClass=true`, `threadAsRecordedThread=true`: queries `getClass("owner")` / `getThread("originThread")` and reads metadata names without attempting to cast to live Java objects.
- `durationFieldConverted=true`: `getDuration("backendMillis").toMillis()` matches `getLong("backendMillis")` on events annotated with MILLISECONDS.
- `nullableField=true`: `optionalNote` **is in the schema** but was left unset, so the read value is `null`. This is distinct from a missing field.
- `noStackTraces=true`: the recording set `withoutStackTrace()`, so `RecordedEvent.getStackTrace()` has no data.
- `startTimeAndDuration=true`: start time exists and duration is non-negative; the demo **does not assert exact runtime durations**, which vary by environment.
- `op-1`, `op-2`, `op-3`: `TreeMap` sorts by `operation` name, independent of JFR event order or thread scheduling.

### Why Not Hardcode Total Field Count or File Size?

JFR also includes **standard fields** and auxiliary metadata; counts can vary by event type/JDK. A recording file may contain various built-in events even if the demo enabled only the target type. File size, event type IDs, timestamps, and stack traces are not stable constants across all JVMs. Proper goal-oriented tests verify **expected schema existence**, **correct typed values**, and **omission of unsupported fields**.

## 8. Structured Fields, Threads, and Stack Traces: How Far Should You Read?

Some JFR events record complex information such as threads, classes, or stack frames. These are modeled under `RecordedObject`:

```java
RecordedThread thread = event.getThread("originThread");
if (thread != null) {
    String name = thread.getJavaName();
    long id = thread.getJavaThreadId();
}
RecordedClass owner = event.getClass("owner");
if (owner != null) {
    String className = owner.getName();
}
```

This is an **illustrative** snippet for an `event` of a type having those corresponding fields. `getJavaThreadId()` is the recorded thread ID, with no guarantee of meaningfulness outside the source JVM; `RecordedClass.getId()` is likewise not a stable global key across runs.

**Stack trace:**

```java
RecordedStackTrace trace = event.getStackTrace();
if (trace != null) {
    for (RecordedFrame frame : trace.getFrames()) {
        // Check frame.isJavaFrame(), getMethod(), getLineNumber()...
    }
}
```

This is an illustrative snippet requiring `RecordedStackTrace` and `RecordedFrame` imports. If event settings disable stack traces, `getStackTrace()` returns `null`; if present, some frames do not necessarily have full line number/source mappings. Do not assume stack traces are **always present** just because the application runs Java code.

A complex field can be queried with `getValue("parent.child")` when metadata and intermediate values are valid. However, for code that remains stable across JDK versions, read the parent object, check null/schema, and then use specific typed APIs. When exporting reports, avoid logging full stack trace/thread/class metadata in public systems if system paths or sensitive business names are present.

## 9. Analyzing Metadata Independently Before Extracting Values

When receiving a `.jfr` file from a service running a different version from the reader tool, **inspect the schema before batch processing**.

Suggested workflow:

1. Open the trusted file with `RecordingFile` and read `readEventTypes()`.
2. Locate the type by a stable identifier name such as `"demo.QueryOperation"`, **not** by runtime ID.
3. Call `getFields()` or `getField("rows")` and verify required names/types/annotations.
4. If a required field is missing or changed incompatibly, report a clear schema error or trigger defined migration logic; **do not swallow the error by coercing to 0**.
5. If an optional field is missing, supply an intentional default; distinguish **missing** from **present-but-null** when business logic requires.
6. Iterate events and call typed getters only after validation. Aggregate meaningful metrics; avoid printing uncontrolled full payloads.
7. Close the file in `try-with-resources`; protect output paths and report data.

Illustrative pseudo-code (not standalone):

```java
EventType schema = event.getEventType();
ValueDescriptor rows = schema.getField("rows");
if (rows == null) {
    throw new IllegalArgumentException("Missing rows field");
}
if (!"int".equals(rows.getTypeName())) {
    throw new IllegalArgumentException("Unexpected type: " +
            rows.getTypeName());
}
int count = event.getInt("rows");
```

Do not build dynamic path strings from unvalidated user input and pass them blindly to `getValue(path)`. Field names/nested structures might not exist, and the parser may incur heavy internal reflective lookups. For very large files, validate the schema once per type and use appropriate accessors instead of repeating heavy metadata checks on every event.

### JFR Metadata Is Not a Security Mechanism

Annotations such as `@Label`, `@Category`, `@Description`, `@Timespan`, and `@DataAmount` describe display/semantics. They **do not redact**, **do not encrypt**, and **do not control access permissions**. Class names, threads, paths, query IDs, user identifiers, or custom fields can become sensitive when aggregated across many events.

Store `.jfr` files in locations with restricted read permissions, apply retention policies, and avoid putting access tokens/PII into event fields in the first place. When an analysis tool is shared, export only fields genuinely needed for investigation.

## 10. Using the CLI to Quickly Inspect Metadata and Values

Alongside the Java API, the JDK CLI provides:

```bash
jfr summary sample.jfr
jfr metadata sample.jfr
jfr print --events demo.QueryOperation sample.jfr
```

These are **illustrative commands** on a `sample.jfr` file created and retained in the current directory (or given a full path). In section 7's runnable example, the file is deleted in `finally`; to use the CLI afterward, modify the program to keep the file and save it to a path you control.

- `jfr summary`: inspect event types, counts, and overview info; not a raw field-values table per instance.
- `jfr metadata`: inspect type/field/annotation descriptions to find the exact schema.
- `jfr print --events ...`: filter event instances by type and print associated data/metadata.

Text output can vary across JDK versions or event fields; do not use full CLI text matching as a durable test. For automation, prefer Java API typed getters and schema checks as in the demo.

**Version differences:** Java 11 has `RecordingFile` for completed files. Newer JDKs also have real-time streaming APIs in the JFR consumer (like `RecordingStream` in versions after Java 11); that is a **different problem**. If source must compile with `--release 11`, use the exact APIs present in Java 11, without mistakenly copying methods/classes exclusive to newer JDKs.

## 11. Common Mistakes

| Mistake/Misconception | Consequence | Correct Approach |
| --- | --- | --- |
| Thinking `readEventTypes()` returns event instances | Confuses metadata with data | `readEventTypes()` gives `EventType`; `readEvent()` gives `RecordedEvent` |
| Reading fields without filtering for the right event type | Typed getter fails when another type lacks the field | Filter `event.getEventType().getName()` first |
| Thinking `EventType.getField("x") == null` and `getValue("x") == null` are equivalent | Confuses missing with present-but-null | Check schema with `getField/hasField`, then check value |
| Using label `"Row Count"` instead of field name `"rows"` | Field not found in lookup | Use the Java field name in the schema |
| Using `getString("rows")` to print a number | Wrong type; getter may throw `IllegalArgumentException` | Use `getInt("rows")` then format for display |
| Casting Class/Thread values to live `Class`/`Thread` | `ClassCastException` or broken logic | Use `RecordedClass`/`RecordedThread` |
| Thinking `getDuration("backendMillis")` is the event's standard duration | Mixes up two quantities | Use `getDuration()` for the event, named overload for timespan fields |
| Ignoring `@Timespan`/`@DataAmount` | Misinterprets numeric measurement units | Read `ValueDescriptor` annotations |
| Thinking `getFields()` contains only custom fields in declaration order | May include standard fields; order is not a semantic key | Look up by name, check type |
| Treating event type ID as a fixed cross-process ID | ID is runtime/file-context metadata | Use namespaced type names and schema/versions |
| Printing raw `event.toString()` for all events | Leaks sensitive data, high log/CPU cost | Filter needed event types and fields |
| Using `readAllEvents(path)` for huge recordings | Easily exhausts RAM | Iterate sequentially with `RecordingFile` |
| Not handling `null` on thread/stack trace | `NullPointerException` | Null-check before accessing |
| Using nested paths when intermediate object is null | May throw `NullPointerException` | Read level-by-level and check |
| Taking metadata from current class to guess old file's schema | File may have been recorded by another JDK or app | Read schema from `RecordingFile.readEventTypes()` |
| Thinking a type present in metadata means the file has instances of it | Type may exist with zero instances | Count instances after filtering |
| Reading a repository directory as a `.jfr` file | Not a completed recording file path | Dump a valid file, then read |
| Treating JFR as a lossless audit log | Sampling, thresholds, buffers, retention may drop/filter events | Use durable logs for lossless requirements |

## 12. Self-Check Questions

**Question 1:** Do `RecordingFile.readEventTypes()` and `RecordingFile.readEvent()` return the same type?

**Answer:** No. `readEventTypes()` returns a list of `EventType` (metadata/schema); `readEvent()` returns a `RecordedEvent` (instance with field values).

**Question 2:** Given `@Label("Row Count") int rows;`, do you call the getter with `"Row Count"` or `"rows"`?

**Answer:** `"rows"`. The label is only for display and does not replace the field name in the schema.

**Question 3:** If `hasField("optionalNote")==true` yet `getValue("optionalNote")==null`, does that mean the field was deleted?

**Answer:** No. The field still exists in the schema; the current instance's value is `null`.

**Question 4:** How do `RecordedEvent.getDuration()` and `getDuration("backendMillis")` differ?

**Answer:** The zero-argument method returns the event's standard duration; the named overload reads a `@Timespan` field converted by JFR according to that field's unit.

**Question 5:** Does `getClass("owner")` return `java.lang.Class<?>`?

**Answer:** No. It returns `RecordedClass`, a metadata object for reading JFR files.

**Question 6:** Is a file containing metadata for event type `demo.QueryOperation` guaranteed to contain at least one event instance of that type?

**Answer:** No. You must iterate and count `RecordedEvent` instances of that type to confirm data exists.

**Question 7:** When upgrading JDKs, how does checking fields by name and type help the parser?

**Answer:** It detects schema changes/missing fields before typed getters throw errors or code misinterprets measurements. Intentional migration or fallbacks can be applied.

**Question 8:** Why not assert fixed file sizes and event type IDs in JFR integration tests?

**Answer:** They depend on implementation, metadata, event load, and JDK. Tests are more durable when verifying schemas, field values, conversions, and meaningful conditions.

**Remember:** When **reading JFR recordings** on Java 11+, use **`RecordingFile`** to obtain `EventType` and `RecordedEvent`; use **`EventType` + `ValueDescriptor`** to understand names/types/labels/annotations; use **`RecordedObject.hasField` and typed getters** to read values safely. Separate missing fields from null values, separate event duration from `@Timespan` fields, and separate `RecordedClass/RecordedThread` from live objects. Read trusted files, iterate sequentially for large recordings, protect sensitive data, and do not substitute JFR for durable auditing.

**Official documentation:** [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html); [Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html); [Java SE 11 — RecordedObject](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html); [Java SE 11 — EventType](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html); [Java SE 11 — ValueDescriptor](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/ValueDescriptor.html); [Java SE 11 — RecordedThread](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html); [Java SE 11 — RecordedClass](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedClass.html); [Java SE 25 — RecordedObject](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html).
