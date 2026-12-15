# JFR API: `@Name`, `@Label`, `@Description`, and `@Category` (Java 11)

## 1. Lesson Objectives

**JDK Flight Recorder (JFR)** collects structured events from the JVM, JDK, and applications. When creating your own event by extending `jdk.jfr.Event`, Java fields alone only express **data**; for analysis tools to understand **what the event is, how it should be displayed, and which group it belongs to**, JFR provides metadata annotations such as **`@Name`, `@Label`, `@Description`, `@Category`**.

These four annotations serve distinct purposes:

- **`@Name`:** structured identifier for stable configuration, filtering, and reading across builds.
- **`@Label`:** human-readable name displayed to operators in JFR tools.
- **`@Description`:** explains the business/technical meaning and how to interpret the event or field.
- **`@Category`:** multi-level group path for organizing events in analysis UIs.

Since **Java 11**, all of these annotations belong to the **`jdk.jfr`** module. This is the current JFR API still used in modern JDKs, not a workaround for obsolete technology.

After this lesson, you will be able to:

1. Declare all four annotations on a custom JFR event and apply annotations to appropriate fields.
2. Distinguish **event identifier** from **display label**, **description**, and **tool grouping**.
3. Understand why changing `@Name` can break filters, `.jfc` configs, and consumers, whereas changing `@Label` generally affects only presentation.
4. Use `EventType` and `ValueDescriptor` to verify metadata via the Java 11 API.
5. Record real events into a `Recording` and use `RecordingFile` to verify the event name and a field name changed via `@Name`.
6. Design an extensible, cost-effective event taxonomy while avoiding putting secrets or personal data into events.
7. Distinguish metadata annotations from other mechanisms like `@Enabled`, `@Threshold`, `@StackTrace`, or `Recording.enable`.

**Direct scope:** four metadata annotations in Java 11. The lesson includes a standalone runnable program and examples illustrating naming, categorization, schema compatibility, and operations. The JFR Event Streaming API (`RecordingStream`) arrived in JDK 14; this lesson uses `Recording`/`RecordingFile` available in Java 11.

## 2. Event Model and Metadata in JFR

In Java, a custom JFR event is typically declared as follows:

```java
import jdk.jfr.*;

@Name("com.example.orders.Operation")
@Label("Order Operation")
@Description("Measures a synthetic order operation")
@Category({"Application", "Orders"})
class OrderOperation extends Event {
    @Label("Processed Units")
    public int units;

    @Label("Outcome")
    public String outcome;
}
```

This is a **class declaration excerpt** without `main`; to record events, instantiate the object, assign fields, and call `commit()` while a matching recording is running. Annotations attach **static metadata to the event type**, not per-instance values.

There are three layers to understand:

| Layer | Example | Meaning |
| --- | --- | --- |
| **Event type** | `com.example.orders.Operation` | Shared definition: name, label, category, field schema, settings |
| **Event instance** | One `new OrderOperation().commit()` | One record with timestamp, thread, field values |
| **Recording** | `Recording.enable(OrderOperation.class)` | Decides when and which events are actually saved |

One `EventType` can produce thousands of distinct `RecordedEvent` instances. Instances **do not have custom per-request labels**: labels and categories are metadata declared on the **type**, while field values vary per emitted event.

For example, an event type has:

```text
Name        = com.example.orders.Operation
Label       = Order Operation
Description = Measures a synthetic order operation
Category    = Application / Orders
Field       = units (int), outcome (String)
```

One instance may have `units=2` and `outcome="OK"`, another `units=5` and `outcome="RETRY"`. Never create a separate event type per user or order just to get dynamic display names; use one shared schema and **safe field values**.

## 3. Comparison of the Four Annotations

| Annotation | Java 11 Target | Argument Type | Role | API to Read |
| --- | --- | --- | --- | --- |
| `@Name` | `TYPE`, `FIELD`, `METHOD` | `String` | Technical identifier for event/field/setting | `EventType.getName()`; `ValueDescriptor.getName()` |
| `@Label` | `TYPE`, `FIELD`, `METHOD` | `String` | Short, human-readable UI name | `EventType.getLabel()`; `ValueDescriptor.getLabel()` |
| `@Description` | `TYPE`, `FIELD`, `METHOD` | `String` | One or two sentences explaining meaning | `EventType.getDescription()`; `ValueDescriptor.getDescription()` |
| `@Category` | **`TYPE`** | **`String[]`** | Hierarchical category path for the event | `EventType.getCategoryNames()` |

**Important distinction:** `TYPE/FIELD/METHOD` is the annotation's `@Target` scope in Java SE 11. `@Name`, `@Label`, and `@Description` apply to event types and event fields; `METHOD` is mainly useful when defining event settings via mechanisms like `@SettingDefinition` and **does not** mean JFR turns an arbitrary Java method into a field.

`@Category` applies only at the **event class level**, not on fields. This code **will not compile**:

```java
class InvalidCategoryEvent extends Event {
    @Category({"Application", "Orders"}) // Wrong target: FIELD.
    public int units;
}
```

This is an **error pattern to recognize**, not runnable code. For the `units` field, use `@Label` and `@Description` for clarity; to express measurement units, other annotations exist such as `@DataAmount`/`@Timespan` depending on the data type.

### Metadata Is Not a Security or Filtering Rule

- `@Name` **does not** grant or deny view permissions.
- `@Label` **does not** make `outcome="OK"` secret-safe.
- `@Description` **does not** validate field values.
- `@Category` **does not** restrict event frequency, field length, write speed, or `.jfr` file read permissions.
- To enable/disable/threshold recording, use `Recording`/`EventSettings` and corresponding settings annotations.
- To protect data, **design an allowlisted schema** and enforce access/retention controls on JFR files.

## 4. `@Name`: A Technical Identifier That Must Remain Stable

### 4.1. Applied to an Event Class

```java
@Name("com.example.orders.Operation")
public static class OrderOperation extends Event {
    public int units;
}
```

This is a **nested class excerpt** (placed inside another Java class), not a standalone runnable file. The string `"com.example.orders.Operation"` is the **event type name**. It lets operators, `jfr print`, JFR configurations, and consumers filter for the exact event type to observe.

In Java SE 11, `@Name` must be a valid name according to Java identifier rules: for an event class, it can consist of dot-separated components; for a field or event setting, a valid identifier. Valid examples:

```text
com.example.orders.Operation
com.example.storage.FileSync
com.example.http.ClientCall
```

The following strings **should not be used** as `@Name`:

```text
Order Operation      (contains spaces)
Application / Orders (display path format, not an identifier)
request?id=123       (per-request dynamic value)
HTTP-Call            ('-' is not a valid Java identifier character)
```

Event names should be **stable, concise, and namespaced**, containing no user IDs, URLs, tokens, random UUIDs, or timestamps. `@Name` is also not a localization channel: localize presentation via `@Label`/`@Description` and **never** translate identifiers.

If `@Name` is **omitted**, the default event name comes from the **fully qualified Java class name**. While fine for quick experiments, renaming packages or refactoring classes can change the event ID. Use a stable `@Name` for events consumed by configs/consumers outside source code.

### 4.2. `@Name` on a Field Changes Its Name in Recordings

```java
@Name("units")
@Label("Processed Units")
@Description("Number of synthetic units processed")
int processedUnits;
```

This is a **field excerpt inside a class that `extends Event`**. In Java source you assign:

```java
event.processedUnits = 3;
```

However, in the **JFR schema** the field is stored under the name `units`. Consumers read:

```java
RecordedEvent recorded = /* event read from RecordingFile */;
int count = recorded.getInt("units");
```

This is an **excerpt**, not a runnable program. Do not call `recorded.getInt("processedUnits")` just because the Java field has that name; `@Name("units")` changed the **JFR field name**. The full runnable example in Section 8 directly verifies this.

**Consequence of renaming a field:** if recordings are already exported and tools/reports read `units`, changing `@Name("units")` to `@Name("quantity")` is a **schema** change. To keep compatibility with old data, implement consumer versioning/migration or support both schemas. Changing `@Label("Processed Units")` to `@Label("Units Processed")` normally does not require changing field getter names in consumer code.

### 4.3. Event Names in `.jfc` and Configuration

JFR setting keys typically take the form:

```text
<event-name>#<setting-name>
```

Example with a fixed event name:

```text
com.example.orders.Operation#enabled
com.example.orders.Operation#threshold
com.example.orders.Operation#stackTrace
```

A `Recording` can enable directly by class or by name:

```java
recording.enable(OrderOperation.class).withoutThreshold();
recording.enable("com.example.orders.Operation").withoutStackTrace();
```

These are **two alternative excerpts**; in practice you can chain settings on the **same `EventSettings` instance**, without calling enable twice just to prove a point. The difference: class references are convenient in code compiled alongside the event; **stable names** fit external configs, `.jfc` files, CLIs, or consumers filtering by type name.

**Do not treat `EventType.getId()` as a stable identifier across JVM restarts**: this ID is scoped to a single JVM instance. To filter or persist contracts across deployments, prefer a well-designed, stable `EventType.getName()`. When multiple class loaders define the same event type name, resolve schema/ID disambiguation per runtime conditions; never assume the name string alone avoids collisions.

## 5. `@Label`: Display Text, Not an Identifier

### 5.1. On an Event Class

```java
@Name("com.example.orders.Operation")
@Label("Order Operation")
class OrderOperation extends Event {
}
```

`@Label` defines a **human-readable name**. Oracle Java 11 guidelines recommend **headline-style capitalization** for labels without trailing punctuation. Examples:

- `Order Operation`
- `Processed Units`
- `Socket Read Duration`
- `Request Outcome`

Labels are typically short so JDK Mission Control or JFR tools can display event lists, charts, and explanations cleanly alongside data.

A label `Order Operation` **does not** replace the identifier `com.example.orders.Operation`. Therefore, never filter events by label when `getName()` is available.

### 5.2. On a Field

```java
@Label("Processed Units")
public int units;
```

In source, the field is named `units`; the JFR schema also uses `units` unless overridden by `@Name`; the label helps users understand it represents **processed units**, rather than a generic `units` variable.

As systems scale across operations teams, labels should be clear **without reading Java code**. Still, keep labels short enough not to clutter tables and free of dynamic data like request IDs.

**Is changing a label safe?** Usually safe for consumers relying on `EventType.getName()` and `ValueDescriptor.getName()`, though it can affect dashboards or rules relying on display text. Check dependencies before changing metadata in shared libraries.

### 5.3. `@Label` Is Not Dynamic Per-Locale Translation

`@Label("Order Operation")` is declared statically in the classfile. It **does not auto-localize** to the viewer's language, change with user locale, or generate country-specific event types. Visualization tools may have their own presentation logic, but never build contracts around unverified JFR localization behavior.

## 6. `@Description`: Explaining Data Meaning and Units

`@Description` provides **one or two sentences describing** an event/field so analysts understand **what the event measures, when it is emitted, and what the field represents**.

On an event:

```java
@Description("Measures a synthetic order operation")
class OrderOperation extends Event {
}
```

On a field:

```java
@Description("Number of synthetic units processed")
public int units;
```

Oracle Java 11 recommends **sentence-style capitalization** and omitting a trailing period when writing a single sentence. Descriptions should be accurate without turning into an entire tutorial.

### 6.1. What Questions Should a Good Description Answer?

- Does the event represent a **point in time** or a **duration**?
- Does it occur at **start**, **completion**, or when a **condition is met**?
- Does `units` count **items**, **bytes**, **requests**, or **attempts**?
- Does `duration` measure from queue wait or only method execution time?
- What fixed values can `resultCode` take?
- Is there a **threshold**/sampling setting that may drop some events?
- Are values **synthetic metadata** rather than sensitive business data?

A clearer description example:

```java
@Description(
    "Measures time spent processing a synthetic batch after dequeue")
class BatchProcessing extends Event {
    @Description("Number of items handled by this batch")
    public int itemCount;
}
```

This is an **excerpt**; it can be combined with `@Name`, `@Label`, and `@Category` when integrated.

### 6.2. Description Does Not Replace Typed Measurement Units

Although a description like `"Elapsed duration in milliseconds"` helps human readers, JFR also provides dedicated unit metadata annotations such as `@Timespan`, `@Timestamp`, `@DataAmount`, and `@Percentage` for appropriate field types. When accurate type/unit metadata is present, tools display values better. Do not use `@Description` to "trick" a parser into treating a `String` containing `"12ms"` as a numeric duration.

The description must match how the code produces data. If `units` is actually the number of **requested** items rather than **processed** items, describing it as `"Number of ... processed"` is wrong even though the program compiles and records events.

### 6.3. Descriptions Must Not Contain Secrets

Annotations reside in metadata, readable by JFR tools and distributed with classfiles/recordings. Never embed internal URLs with credentials, private keys, tokens, customer details, connection strings with passwords, or specific session IDs inside `@Description`. Describe only the **meaning of the field**, never **actual data values**.

## 7. `@Category`: Organizing Events by Group Path

Java 11 `@Category` is an annotation for **event TYPEs**, taking a **`String[]`** ordered from root to sub-level:

```java
@Category({"Application", "Orders"})
class OrderOperation extends Event {
}
```

At runtime:

```java
EventType type = EventType.getEventType(OrderOperation.class);
String path = String.join(" / ", type.getCategoryNames());
```

Corresponding result: `Application / Orders`.

### 7.1. Each Array Element Is One Level

Example groups:

```java
@Category({"Application", "Orders"})
class OrderOperation extends Event {}

@Category({"Application", "Payments"})
class PaymentOperation extends Event {}

@Category({"Application", "Storage", "Uploads"})
class UploadOperation extends Event {}
```

These are **excerpt declarations** illustrating taxonomy, without a `main` method.

Visualization tools can build a tree:

```text
Application
├── Orders
│   └── Order Operation
├── Payments
│   └── Payment Operation
└── Storage
    └── Uploads
        └── Upload Operation
```

Do not confuse `@Category({"Application", "Orders"})` with `@Category("Application / Orders")`: the latter has **a single string at one level**, so it does not represent the same two-element path. Java allows shorthand `@Category("Application")` for a single-element array, but for multiple levels write the curly braces explicitly.

### 7.2. Category Aids UI/Timeline Display, Not Security Boundaries

Per Oracle Java 11, category controls how events are presented and typically groups related events in charts and trees. When designing **nested duration events**, consider distinct categories to prevent confusing visual overlap in certain graphs.

However:

- Two events in the same category **do not** have to share class inheritance.
- Category **does not** create parent-child relationships between **event instances** on a timeline.
- Category **does not** define transaction boundaries and **does not** control sampling, enablement, thresholds, or recording order.
- Category **does not** stop users authorized to read a recording from reading other events.
- Category **is not** a unique identifier when reading `RecordedEvent`.

If no category is specified, Java 11 `EventType.getCategoryNames()` returns a list containing `"Uncategorized"`. This is a **default presentation state**, not an event recording error.

### 7.3. Designing a Sustainable Taxonomy

A manageable model:

```text
Application / HTTP
Application / Orders
Application / Storage
Application / Background Jobs
```

Use a few **stable groups by technical/business domain**; never create categories per:

- user ID, email, or session ID;
- URL with query string;
- filename containing sensitive information;
- retry attempt, request ID, or timestamp;
- ephemeral node/pod in infrastructure.

**Human grouping** and **machine-readable identification** are separate concerns. If you change a category to improve JMC visualization, keep `@Name` intact if consumers still depend on the event ID.

## 8. Complete Java 11 Program: Verifying All Four Annotations and Reading a JFR File

The program below uses **all four annotations**, including `@Name` on the event **and** on a field. It:

1. Reads metadata using `EventType.getEventType(...)` and `ValueDescriptor`.
2. Creates a `Recording` enabling only the custom event of interest.
3. Records two events using **synthetic data**.
4. Stops the recording and dumps to a temporary `.jfr` file.
5. Reads each `RecordedEvent` using `RecordingFile`, filtering by event name and field name **`"units"`**.
6. Verifies the event count and total units, then deletes the temp file.

**The example was compiled with `javac --release 11` and run on OpenJDK 24**. It needs no server/network and prints no timestamps, paths, or secrets.

Create file **`JfrEventMetadataDemo.java`**:

```java
import jdk.jfr.*;
import jdk.jfr.consumer.*;
import java.nio.file.*;

public class JfrEventMetadataDemo {
    @Name("com.example.orders.Operation")
    @Label("Order Operation")
    @Description("Measures a synthetic order operation")
    @Category({"Application", "Orders"})
    static class OrderOperation extends Event {
        @Name("units")
        @Label("Processed Units")
        @Description("Number of synthetic units processed")
        int processedUnits;

        @Label("Outcome")
        @Description("Safe outcome code")
        String outcome;
    }

    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("jfr_available=false");
            return;
        }

        EventType type = EventType.getEventType(OrderOperation.class);
        ValueDescriptor units = type.getField("units");
        if (units == null) {
            throw new AssertionError("Missing units field");
        }

        System.out.println("event_name=" + type.getName());
        System.out.println("event_label=" + type.getLabel());
        System.out.println("event_description=" + type.getDescription());
        System.out.println("event_category="
                + String.join(" / ", type.getCategoryNames()));
        System.out.println("field_name=" + units.getName());
        System.out.println("field_label=" + units.getLabel());
        System.out.println("field_description=" + units.getDescription());

        Path output = Files.createTempFile("jfr-meta-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(OrderOperation.class)
                        .withoutThreshold()
                        .withoutStackTrace();
                recording.start();

                for (int i = 1; i <= 2; i++) {
                    OrderOperation event = new OrderOperation();
                    event.processedUnits = i;
                    event.outcome = "OK";
                    event.commit();
                }

                recording.stop();
                recording.dump(output);
            }

            int count = 0;
            int total = 0;
            try (RecordingFile file = new RecordingFile(output)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent e = file.readEvent();
                    if (!"com.example.orders.Operation".equals(
                            e.getEventType().getName())) {
                        continue;
                    }
                    count++;
                    total += e.getInt("units");
                    if (!"OK".equals(e.getString("outcome"))) {
                        throw new AssertionError("Bad outcome");
                    }
                }
            }
            System.out.println("recorded_events=" + count);
            System.out.println("total_units=" + total);
            System.out.println("verified=" + (count == 2 && total == 3));
        } finally {
            Files.deleteIfExists(output);
        }
    }
}
```

**Compile and run:**

```bash
javac --release 11 -encoding UTF-8 JfrEventMetadataDemo.java
java JfrEventMetadataDemo
```

**Output when the JFR module is available (actually verified):**

```text
event_name=com.example.orders.Operation
event_label=Order Operation
event_description=Measures a synthetic order operation
event_category=Application / Orders
field_name=units
field_label=Processed Units
field_description=Number of synthetic units processed
recorded_events=2
total_units=3
verified=true
```

The events carry `units=1` and `units=2`, yielding two records totaling `3`. Notice `field_name=units`: in Java source the field is `processedUnits`, but the JFR schema picked up `@Name("units")`, so `e.getInt("units")` returns the right value.

### 8.1. Explanation of APIs Used

| API | Why It Is Used |
| --- | --- |
| `EventType.getEventType(OrderOperation.class)` | Retrieves descriptor of a defined event type |
| `EventType.getName()` | Retrieves technical identifier from `@Name` |
| `EventType.getLabel()` | Retrieves label from `@Label` |
| `EventType.getDescription()` | Retrieves description from `@Description` |
| `EventType.getCategoryNames()` | Retrieves category path as `List<String>` |
| `EventType.getField("units")` | Retrieves field descriptor by **JFR field name** |
| `ValueDescriptor.getName()/getLabel()/getDescription()` | Reads field metadata |
| `Recording.enable(OrderOperation.class)` | Enables this event for the recording |
| `withoutThreshold()` | Ensures ultra-short demo events are not filtered by duration threshold |
| `withoutStackTrace()` | Omits stack traces when only metadata/fields need testing |
| `Event.commit()` | Submits the event instance's values to JFR when eligible |
| `Recording.dump(output)` | Exports the recording to a `.jfr` file |
| `RecordingFile.hasMoreEvents()/readEvent()` | Reads one event at a time, avoiding loading large files at once |
| `RecordedEvent.getInt("units")` | Reads the field value using the name **changed by `@Name`** |

**Do not confuse type metadata with field values.** `type.getField("units").getLabel()` returns **`Processed Units`**, whereas `e.getInt("units")` returns the **event instance** value of 1 or 2. One is schema description; the other is measured data.

### 8.2. Why Does the Example Check `FlightRecorder.isAvailable()`?

The code uses the `jdk.jfr` module. If the module is present but JFR is unavailable on the runtime, the program prints `jfr_available=false` and exits. In a custom `jlink` runtime **lacking the `jdk.jfr` module**, loading classes that import JFR can fail even before the guard; running the example requires the module to be present.

Because metadata/runtimes can differ across JDK vendors, the example explicitly notes it needs an **environment with active JFR**. Do not expect fixed results if JFR is disabled, recording fails due to permissions/disk, or the process is killed mid-recording.

### 8.3. Why `try-with-resources` and a Temp File?

`Recording` and `RecordingFile` must be closed to release resources; the JFR file also needs cleanup in tests. `Files.deleteIfExists(output)` is placed in `finally` so the temp file is normally removed even on exceptions; if locked by another process on Windows, deletion may fail and the test reports an error.

In production systems, JFR files used for incident investigation **should not necessarily be deleted immediately**. Maintain a dedicated storage location, access controls, encryption, quotas, retention limits, and secure sharing procedures.

## 9. Flow from Annotation Declaration to Analysis Tools

Execution flow:

```text
Java source
  @Name/@Label/@Description/@Category
      |
      v
Custom Event extends jdk.jfr.Event
      |
      v
EventType metadata
  getName/getLabel/getDescription/getCategoryNames
      |
      +--------------------+
      |                    |
  Recording              Analyzer/consumer
  enable + commit           reads schema
      |
      v
  JFR repository
      |
      v
    .jfr file
      |
      v
RecordingFile / JMC / jfr print
      |
      +-- filter by event name
      +-- read fields by field name
      +-- render label/description/category
```

**Not all metadata is per-record varying data.** Metadata defines how a *type* is described. Event instances carry timestamps, threads, durations, and field values. `@Label` does not alter field data bytes; `@Category` does not decide which events to collect.

### 9.1. Viewing Event Metadata via Java API

Listing registered event types:

```java
FlightRecorder.getFlightRecorder().getEventTypes()
        .stream()
        .filter(t -> t.getName().startsWith("com.example."))
        .forEach(t -> System.out.println(
                t.getName() + " : " + t.getLabel()));
```

This is an **excerpt** requiring the JFR module, `jdk.jfr.FlightRecorder` import, and an authorized JVM. If an event class has not been registered/loaded yet, it may be missing from the list; you can explicitly call `EventType.getEventType(OrderOperation.class)` as in the demo. Filtering by type name **does not** depend on display labels.

### 9.2. Inspecting Files with the `jfr` CLI

With a **retained** `.jfr` file:

```bash
jfr summary /secure/path/example.jfr
jfr print --events com.example.orders.Operation /secure/path/example.jfr
```

These are **illustrative operational commands**; `/secure/path/example.jfr` must be replaced with a real file path with read permission. `jfr print --events` uses the **event name**, not the `Order Operation` label.

**In the demo, the temp file is deleted immediately**, so to test the CLI on the demo file, you must **explicitly keep a dump in a safe test environment** and adjust cleanup accordingly. Never treat `/secure/path/example.jfr` as a pre-created file.

JDK Mission Control can group events by `@Category` and display `@Label`/`@Description`, though JMC has its own distribution/lifecycle; do not assume the JMC GUI is installed on every server JDK image.

## 10. Changing Metadata: What Is Safe vs. Breaking?

A production system often has varied consumers: `jfr print` CLI, `RecordingFile` readers, JMC plugins, dashboards, `.jfc` configs, and rules/alerts. Manage metadata like a **schema contract**.

| Change | Typical Impact | Risk Level |
| --- | --- | --- |
| Rename Java class while **keeping `@Name`** | Event type name stays stable; name-based consumers unchanged | Usually low, still test classloading |
| Change event `@Name` | Name filters, `.jfc` settings, name-based consumers may lose events | **Breaking** |
| Remove `@Name` | Falls back to fully-qualified class name; may change event ID | **Breaking** |
| Change field `@Name` | `getInt("oldName")`/`getString("oldName")` can no longer read new data | **Breaking** |
| Rename Java field while **keeping `@Name`** | JFR field name can remain unchanged | Usually easier to keep compatible |
| Change `@Label` | Changes display text in UI/reports | Usually non-breaking for name-based consumers |
| Change `@Description` | Changes explanation, may affect doc/rule expectations | Does not change name/value, still review |
| Change `@Category` | Event moves in tree/chart views | Event name unchanged, UI/dashboard grouping may change |
| Add compatible field | Old consumers can ignore the new field | Review size/privacy and format |
| Change field type | Consumer getters may fail or misinterpret values | **Breaking** |
| Remove field | Consumers reading old field fail | **Breaking** |

### 10.1. Event Type Versioning

If an event's **meaning** truly changes incompatibly, consider a **versioned event name** with a clear policy:

```text
com.example.orders.OperationV1
com.example.orders.OperationV2
```

This is an example of **schema governance**, not a requirement to append V1/V2 to every name from day one. If the semantics are unchanged, do not rename the event just because a Java package was refactored. For recordings containing multiple event versions, consumers should identify records by event type name and field descriptors rather than UI labels.

### 10.2. Supporting Multiple Class Loaders

JFR `EventType.getId()` provides a unique ID within a JVM instance. When the same event name appears across multiple class loaders, using the name can be ambiguous for certain config/consumer tasks. Java SE 11 allows setting keys to use the event **ID** when disambiguating within the same JVM.

Do not try to embed classloader identities or random UUIDs inside `@Name` to "solve" this, as stability across restarts will be lost. In plugin architectures, define naming conventions, classloader policies, and real recording tests, or use runtime IDs in controlled scenarios.

## 11. Naming Conventions for Libraries and Large Applications

A usable set of conventions:

| Component | Rule | Example |
| --- | --- | --- |
| Event namespace | Start with stable org/product prefix | `com.example.orders` |
| Event type name | Noun phrase naming the operation/observation point | `com.example.orders.Operation` |
| Event label | Short, human-readable title | `Order Operation` |
| Event description | Accurate explanation of event kind and meaning | `Measures duration of an order operation` |
| Level-1 category | Broad application/group name | `Application` |
| Level-2 category | Domain area | `Orders`, `Storage`, `Networking` |
| Field name | Short, stable, typed identifier | `units`, `outcome` |
| Field label | Friendly label | `Processed Units`, `Outcome` |
| Field description | Explains unit/range/values | `Number of synthetic units processed` |

### 11.1. When Should You Use `@Name` on a Field?

If the Java field name is already suitable and stable, you **do not need** `@Name` on every field:

```java
@Label("Result Code")
@Description("Safe classification of the operation outcome")
public String resultCode;
```

The default JFR field name will be `resultCode`. Add `@Name("result")` when you want the **schema name to differ from the Java field name**, e.g. to preserve compatibility across refactors or match an existing consumer format. Test byte-level/event getters as shown in the demo.

### 11.2. When Is a Single-Level Category Enough?

A small application can use:

```java
@Category("Application")
class BackgroundJobEvent extends Event {
}
```

Not every application needs four levels. Overly deep category trees make JMC harder to browse, especially when branches hold a single event. Pick a depth that distinguishes **diagnostic groups**, rather than mirroring every Java source package.

### 11.3. Using Description to Prevent Misinterpretation

The name `Order Operation` may be ambiguous: is the event emitted after the order **commits** or when **processing** begins? `@Description` should clarify, for instance:

```java
@Description(
    "Measures processing time before the order commit is attempted")
class OrderOperation extends Event {
}
```

If instrumentation moves from before commit to after commit, you must **update the description** and evaluate schema semantics. An outdated description misleads operators even when data is recorded faithfully.

## 12. Metadata Annotations Do Not Make Events Appear Automatically

This is one of the biggest misconceptions when starting with JFR:

```java
@Name("com.example.jobs.Sync")
@Label("Sync Operation")
@Description("Records the duration of a synchronization operation")
@Category({"Application", "Jobs"})
class SyncEvent extends Event {
    public String outcome;
}
```

Declaring annotations alone **does not** create records. You must instantiate it, set fields, commit, and have a matching recording running:

```java
SyncEvent event = new SyncEvent();
event.outcome = "SUCCESS";
event.begin();
// Perform the work to measure ...
event.commit();
```

These are two **excerpts** without a standalone `main`. The `...` is only an explanatory comment, not verified code. Per Java 11 Javadoc, `commit()` after `begin()` automatically ends the interval at commit time. To separate the end timestamp from field preparation, call `end()` before `commit()`.

A recording must be running with the event enabled and meeting threshold/setting conditions for the event to actually be saved. `@Name`, `@Label`, `@Description`, and `@Category` **do not replace** `Recording.enable`, `Event.shouldCommit()`, or `Event.commit()`.

### 12.1. Default Configuration and Overhead

If a custom event fires very frequently, decorating it with metadata alone does not solve overhead. Set appropriate settings:

```java
recording.enable(OrderOperation.class)
        .withThreshold(java.time.Duration.ofMillis(10))
        .withoutStackTrace();
```

This is an **excerpt**; it is only meaningful for a **duration event** properly using `begin()/end()` or `begin()/commit()`. The full demo program deliberately calls `withoutThreshold()` to capture two short test events, **not** as a production configuration for every operation.

If collecting a field requires expensive computation, use:

```java
OrderOperation event = new OrderOperation();
event.begin();
try {
    doBusinessWork();
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.outcome = "OK"; // Safe code; real code should reflect actual outcome.
        event.commit();
    }
}
```

This is an **excerpt** requiring `doBusinessWork()` and proper outcome classification on failure paths; never hardcode `OK` for failing operations. `shouldCommit()` avoids computing expensive metadata when the event is disabled or below threshold. Never use JFR to replace exception handling or business auditing.

## 13. Field Schema and Data Types Supported by JFR

The Java SE 11 Javadoc for `jdk.jfr.Event` specifies the types JFR supports as event fields:

- Primitives: `boolean`, `char`, `byte`, `short`, `int`, `long`, `float`, `double`.
- Reference types: **`String`, `Thread`, `Class`**.
- `static` fields are not stored as event data.
- `transient` fields are excluded from the schema.
- Arrays, enums, and other reference types **do not** automatically become JFR event fields; JFR may ignore them.

An example **not to infer from code**:

```java
@Label("Items")
public java.util.List<String> items;  // Not a supported JFR field type.

@Label("Status")
public Status status; // Enum is not automatically recorded as a JFR field.
```

This is an **illustrative excerpt** in an event class, where `Status` is an app-defined enum. `@Label` cannot force `List`/enums to become event values. When status is needed, convert it to an allowlisted **String code** or an appropriate primitive field; avoid `toString()` on arbitrary objects since it may leak secrets or huge strings.

### Field Name and Field Type Are Not the Same

`@Name("units")` affects the **field name**. `@Label("Processed Units")` affects the **label**. `@Description(...)` affects the **explanation**. Meanwhile, `int` determines the data type and matching getter `RecordedEvent.getInt("units")`.

Do not write `@Name("long")`, `@Label("Number")` and expect to read a `String` as `long`. Consumers must check the proper field type/schema and handle versions accordingly.

## 14. Protecting Sensitive Data in Custom Events

A custom JFR event is **not a place for arbitrary logging**. `.jfr` files can be dumped, copied, stored in shared buckets, and opened by operators with metadata readers. If a field contains credentials, tokens, personal addresses, full URLs, or request bodies, those values can still leak even inside a binary format.

**Recommended policy:**

| Field | Record by Default? | Notes |
| --- | --- | --- |
| `operationCode` from fixed enum/catalog | Usually yes, if permitted | Do not log raw requests |
| `durationMs` or event duration | May be useful | Define exact start/end points |
| `units`, `byteCount` | Conditional | Granularity might reveal behavior; review |
| `outcome` as fixed error code | Usually fine | Do not use raw exception messages |
| `userEmail`, `phone` | Not by default | Personal data, often unnecessary for diagnostics |
| `accessToken`, `sessionCookie` | **No** | Reusable secrets |
| `rawUrl`, `query`, `requestBody` | **No** | May contain tokens/PII |
| Real `orderId` or durable correlation | Strict conditions | Can identify entities; prefer short-lived non-secret IDs |
| `Throwable.getMessage()` | Do not log automatically | Message can contain URLs/tokens/PII |
| `Class` and `Thread` metadata | Per policy | Can reveal internal names |

**Also audit annotation values.** Never write:

```java
@Description("Connects to https://api.example.test?token=REAL_SECRET")
class UnsafeEvent extends Event {}
```

This is an **anti-pattern**; the string is only illustrative, not a real secret. Type metadata can reside in classfiles and recordings; annotations are not the place to store runtime configs with credentials.

For events emitted thousands of times per second, besides privacy consider **frequency**, file size, retention, field creation cost, and stack traces. The four metadata annotations do not throttle volume themselves; use thresholds/settings/recording policies separately.

## 15. Common Mistakes When Using `@Name`, `@Label`, `@Description`, `@Category`

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Filtering events by `@Label` | Labels can change; not an identifier | Filter by `EventType.getName()` |
| Using `@Name("Order Operation")` | Spaces are invalid in event names | Use valid dotted identifiers |
| Changing event `@Name` during refactor without migrating | `.jfc`/consumers lose the event | Keep names stable or version/migrate |
| Omitting `@Name` on public library events | FQCN changes when renaming packages | Pick a stable namespace |
| Calling `getInt("processedUnits")` after `@Name("units")` | Field name mismatches schema | Read `getInt("units")` |
| Thinking `@Name` renames the Java field | Java source still uses `processedUnits` | Distinguish source vs JFR schema |
| Applying `@Category` to a field | **Compile error** from wrong `@Target` | Put Category on the event TYPE |
| Using `"Application / Orders"` as a single-string category | Does not create a 2-level tree | `@Category({"Application","Orders"})` |
| Putting user IDs into categories | Taxonomy explodes, leaks data | Fixed technical groupings |
| Thinking category grants view permissions | Not a security boundary | Manage file/JFR tool permissions separately |
| Putting secrets into `@Description` | Leaks inside metadata | Describe general meaning only |
| Expecting annotations to auto-emit events | Missing `commit`/recording | Create event, enable, and commit |
| Thinking `@Label` changes type/unit | Getters still follow field type | Use proper primitives and unit metadata |
| Putting enums/arrays in fields expecting data | Unsupported reference types may be ignored | Use suitable primitive/String codes |
| Using `EventType.getId()` as a persistent key across restarts | ID is runtime-scoped | Use a stable event name |
| Changing labels without checking UI dashboards | Display/grouping in dashboards may break | Review presentation dependencies |
| Using `toString()` on arbitrary objects in events | Secret leaks, heap/byte bloat | Allowlist short, typed fields |
| Using `withoutThreshold` on continuous hot paths | Can emit excessive events | Set threshold/sampling per workload |
| Expecting `RecordingStream` in Java 11 | API added in JDK 14 | Use `RecordingFile` on Java 11 |

## 16. Testing Schema and Metadata to Prevent Unintended Changes

When a custom event is used across multiple services/tools, include tests verifying the **contract**:

1. `EventType.getName()` matches the published identifier string.
2. `getLabel()` and `getDescription()` have clear messages with no secret values.
3. `getCategoryNames()` matches the exact level list.
4. `getField("units")` exists after `@Name("units")` with matching type/getter.
5. `getField("processedUnits")` is not relied upon as a schema fallback if `@Name` changed it.
6. Recordings created by real runs are readable by event name and field name.
7. No array/enum/object fields are mistakenly assumed to be auto-serialized.
8. Consumer results on files saved from older versions are still interpreted per that file's schema.
9. Refactoring Java packages does not alter public event names if `@Name` is preserved.
10. Category/label changes are verified against JMC/dashboards that must support them.
11. Tests compile/run with `--release 11` when targeting Java 11.
12. Tests verify no secret sentinels leak into fields and metadata.

### 16.1. Testing Without Relying on Time or Event IDs

`EventType.getId()` can vary across JVMs, and timestamps/thread IDs change too. In the exercise, the program **prints stable metadata and counts**, without printing event IDs, timestamps, or paths. This yields deterministic output while still verifying real write/readback.

For JUnit unit tests, assertions should check the exact critical values:

```java
EventType type = EventType.getEventType(OrderOperation.class);

if (!"com.example.orders.Operation".equals(type.getName())) {
    throw new AssertionError("Event name changed");
}
if (!type.getCategoryNames().equals(
        java.util.Arrays.asList("Application", "Orders"))) {
    throw new AssertionError("Event category changed");
}
if (type.getField("units") == null) {
    throw new AssertionError("Field name changed");
}
```

This is an **excerpt suitable for a test method**, requiring `OrderOperation` to be declared. It illustrates schema verification without depending on unrelated event ordering or JVM-assigned JFR type IDs.

### 16.2. Testing Multi-Version Schemas

If you must read `.jfr` files produced by different application versions, store fixtures/test vectors with representative event names/fields and test consumer compatibility. Do not assume JFR automatically "renames old fields to new fields" when you change `@Name`; migration is the responsibility of the analyzer app or schema versioning.

## 17. Practice Exercises and Answers

**Exercise 1.** When filtering events with `jfr print --events ...`, should you pass `"Order Operation"` or `"com.example.orders.Operation"`?

**Answer:** Use **`com.example.orders.Operation`**, i.e., `@Name`/`EventType.getName()`. `Order Operation` is the display label for humans.

**Exercise 2.** An event field is declared as `@Name("units") int processedUnits`. Which property does Java code assign, and which name does the consumer read?

**Answer:** Java code assigns `event.processedUnits`; JFR consumers use `recordedEvent.getInt("units")` because `@Name` changes the field name in metadata/schema.

**Exercise 3.** Does `@Category({"Application","Orders"})` mean the same as `@Category("Application / Orders")`?

**Answer:** No. A two-string array creates **two levels** in the category path; a single string with `/` is **one element**.

**Exercise 4.** Can you attach `@Category` to a `String outcome` field so it appears under `Success` or `Failure` groups?

**Answer:** No. `@Category` targets `TYPE` and categorizes the **event type**, not individual field values. Use an allowlisted `outcome` field to filter records; never generate dynamic event categories from data.

**Exercise 5.** Does changing `@Label("Order Operation")` to `@Label("Order Processing")` force consumers using `getEventType().getName()` to change?

**Answer:** No. `@Label` and `@Name` are independent. However, visual dashboards relying on the old label might need updates.

**Exercise 6.** Why is `@Description` needed if `@Label` is already present?

**Answer:** Label aids quick recognition, while Description explains meaning, measurement scope, and units/interpretation. A label `Processed Units` might not clarify pre-commit vs post-commit counting, whereas description clarifies semantics.

**Exercise 7.** If `@Name` is omitted on an event, what name does JFR use?

**Answer:** By default it uses the fully qualified Java class name. Refactoring packages/classes can change the event name, so public events usually set a stable `@Name`.

**Exercise 8.** Can you use a `@Name` like `order-12345` per order for easy lookup?

**Answer:** No. `@Name` must be a valid Java identifier and stable at the **event type level**; order IDs can also be sensitive. Use one fixed event type and controlled code/correlation fields if truly needed.

**Exercise 9.** Are the four annotations alone enough for a recording to contain events?

**Answer:** No. You must instantiate the event, set fields, call `commit()`, and have an active recording enabling that event type and satisfying thresholds/settings.

**Exercise 10.** Java code adds `@Label` to a `List<String>` field. Does JFR automatically serialize the list?

**Answer:** No. Per Java 11 Javadoc, arrays and reference types other than `String`/`Thread`/`Class` are unsupported event field types and may be ignored. Convert to suitable primitives or String codes; do not record arbitrary objects.

**Exercise 11.** A JMC view moves `Order Operation` into `Storage` after changing `@Category`. Does that affect `RecordedEvent.getInt("units")`?

**Answer:** No, if event/field names and types stay the same. Category changes UI grouping, not field names or data types.

**Exercise 12.** How do you prevent flaky tests when event IDs and timestamps vary across runs?

**Answer:** Assert `getName()`, label/description/category, field name presence, counts, and sums from real files; never hardcode `getId()`, timestamps, or file paths.

## 18. Code Review Checklist

- [ ] Does the event have a **stable, valid, namespaced `@Name`** when it is public/consumer-facing?
- [ ] Is `@Label` short and readable, and not used as a configuration key?
- [ ] Does `@Description` accurately explain the event/field without sensitive data?
- [ ] Is `@Category` applied on the **event TYPE**, properly structured via `String[]`?
- [ ] Does the taxonomy avoid creating dynamic categories per user/request/URL?
- [ ] Are field names overridden by `@Name` read accurately by consumers?
- [ ] Do schema field types conform to JFR-supported types?
- [ ] Are secrets, tokens, session IDs, PII, and arbitrary object serialization avoided?
- [ ] Is the recording enabled and the event committed with a proper lifecycle?
- [ ] Are threshold/stackTrace/retention tuned for the workload rather than assuming metadata is free?
- [ ] Are there tests checking `EventType`/`ValueDescriptor` and a real `RecordingFile`?
- [ ] Do event/field name changes have a compatibility or versioning plan?
- [ ] Does a Java 11 project avoid JDK 14+ `RecordingStream`?
- [ ] Are `.jfr` file access permissions and retention managed?

## 19. Summary and References

**Four roles to remember:**

- **`@Name` = identifier:** used for stable configuration and reading; renaming an event/field can be a breaking change.
- **`@Label` = display name:** gives operators a short name; never use as a machine key.
- **`@Description` = explanation:** clarifies what is measured; does not replace validation, field types, or data security.
- **`@Category` = grouping path:** organizes events in UIs, **applies only to event types**, and does not control frequency or permissions.

Metadata at the **event type** helps tools understand the schema; **event instances** carry data values and timing; **recordings/settings** control capture. Good design keeps names stable, descriptions accurate, groupings intuitive, avoids sensitive fields, and validates against real JFR files.

**Official documentation, still applicable on modern Java:**

- [Oracle Java SE 11 — `jdk.jfr.Name`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Name.html): event/field/setting identifier.
- [Oracle Java SE 11 — `jdk.jfr.Label`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Label.html): human-readable label and capitalization guidelines.
- [Oracle Java SE 11 — `jdk.jfr.Description`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Description.html): event/field descriptions.
- [Oracle Java SE 11 — `jdk.jfr.Category`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Category.html): groups and category paths in tools.
- [Oracle Java SE 11 — `jdk.jfr.EventType`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html): `getName`, `getLabel`, `getDescription`, `getCategoryNames`, `getField`.
- [Oracle Java SE 11 — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): event field types, `commit`, and `shouldCommit`.
- [Oracle Java SE 11 — package `jdk.jfr`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): metadata, recording settings, dynamic event factory.
- [Oracle Java SE 11 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): recording control.
- [Oracle Java SE 11 — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading recordings.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): integrating JFR into OpenJDK 11.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): distinguishing JDK 14+ streaming APIs from Java 11 recording APIs.
- [Oracle Java SE 25 — `EventType`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventType.html): verifying metadata APIs still used on modern JDKs.