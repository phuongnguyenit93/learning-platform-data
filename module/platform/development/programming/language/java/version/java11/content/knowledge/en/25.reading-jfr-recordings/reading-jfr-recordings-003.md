# Reading JFR Recordings: `RecordedThread`, `RecordedClass`, and Stack Traces (Java 11+)

## 1. Why Inspect Thread, Class, and Stack Trace in a JFR Event?

When reading a `.jfr` file, an event record does not just state **what happened** and **when**. It can contain enough metadata to answer:

- **Which thread** emitted the event? What is its Java name? Which ID is used to correlate events within the same JVM?
- **Which class** is referenced by the event? Which class loader defined that class?
- **Where was code executing** when the event was recorded? What are the method, source line, bytecode index, and related frames?
- **Was a stack trace actually recorded**, or was it disabled / only partially captured?
- Can events be **grouped by thread, class, and call site** to investigate contention, allocations, or latency?

In Java 11, the `jdk.jfr.consumer` package provides:

```java
jdk.jfr.consumer.RecordedEvent
jdk.jfr.consumer.RecordedThread
jdk.jfr.consumer.RecordedThreadGroup
jdk.jfr.consumer.RecordedClass
jdk.jfr.consumer.RecordedClassLoader
jdk.jfr.consumer.RecordedStackTrace
jdk.jfr.consumer.RecordedFrame
jdk.jfr.consumer.RecordedMethod
jdk.jfr.consumer.RecordingFile
```

These objects are **representations of data recorded in JFR**, **not** live `Thread`, `Class<?>`, or `StackTraceElement` objects of the current JVM. A JFR file can be read after the process has exited or on another machine; there is no need to load the original classes to view the recorded names.

**Point to remember from the start:** `RecordedEvent.getThread()` and `RecordedEvent.getStackTrace()` **can return `null`**. `RecordedClass` is typically obtained via **an event field of type `Class`** or via `RecordedMethod.getType()`, rather than every event directly having a class field.

This lesson uses APIs that already existed in **Java 11** and remain valid on current JDKs, adhering to the constraint of presenting only still-applicable knowledge. Newer JDK additions such as `RecordedThread.isVirtual()` (since Java 21) are explicitly noted, but are not used in code compiled with `--release 11`.

## 2. Data Model: From `RecordingFile` to Stack Frame

```text
file.jfr
   |
   v
RecordingFile
   |
   +-- readEvent()
          |
          v
      RecordedEvent
          |
          +-- getEventType().getName()
          +-- getStartTime() / getDuration()
          |
          +-- getThread() ----------------> RecordedThread
          |                                  ├ getId()
          |                                  ├ getJavaThreadId()
          |                                  ├ getJavaName()
          |                                  ├ getOSThreadId()
          |                                  └ getThreadGroup()
          |
          +-- getClass("observedType") ---> RecordedClass
          |                                  ├ getName()
          |                                  ├ getId()
          |                                  └ getClassLoader()
          |
          +-- getStackTrace() ------------> RecordedStackTrace
                                             ├ isTruncated()
                                             └ getFrames()
                                                 |
                                                 v
                                             RecordedFrame
                                                 ├ isJavaFrame()
                                                 ├ getType()
                                                 ├ getLineNumber()
                                                 ├ getBytecodeIndex()
                                                 └ getMethod()
                                                       |
                                                       v
                                                  RecordedMethod
                                                       ├ getName()
                                                       ├ getDescriptor()
                                                       ├ isHidden()
                                                       └ getType()
                                                            |
                                                            v
                                                       RecordedClass
```

This diagram illustrates available attributes, without claiming that **every event** has all three branches. An event may lack a thread, lack a stack trace, lack a class field, or contain only partial metadata.

### Three Classes Not to Confuse

| JFR Object | Represents | Not |
| --- | --- | --- |
| `RecordedThread` | Information about **a recorded thread** in the JFR file | A running `java.lang.Thread` |
| `RecordedClass` | Metadata of **a recorded class/interface/type** | A `java.lang.Class<?>` supporting direct reflection calls |
| `RecordedStackTrace` | Stack frames **captured for an event** | An exception stack trace / live stacks of all threads |
| `RecordedFrame` | A frame in the captured stack | A Java exception `StackTraceElement` |
| `RecordedMethod` | Method info in a recorded frame | `java.lang.reflect.Method` or `MethodHandle` |
| `RecordedEvent` | An event with timestamp, type, and fields | A log line or a complete transaction audit |

A properly designed API consumer must **include null checks, check event types, validate field schemas, and handle missing data**, rather than assuming JFR guarantees all information is always present.

## 3. Reading `RecordedEvent` from a `.jfr` File

### 3.1. `RecordingFile.readAllEvents` for Small Files

```java
import java.nio.file.Path;
import java.util.List;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

Path file = Path.of("recording.jfr");
List<RecordedEvent> events = RecordingFile.readAllEvents(file);

for (RecordedEvent event : events) {
    System.out.println(event.getEventType().getName());
}
```

This is a **code snippet inside a method** that declares/handles `throws IOException`. `readAllEvents` loads all events into a `List`, making it suitable for **small files or exercises**. Do not use it unchecked on large JFR files, which can cause heap pressure.

### 3.2. Sequential Reading to Save Memory

```java
try (RecordingFile input = new RecordingFile(file)) {
    while (input.hasMoreEvents()) {
        RecordedEvent event = input.readEvent();
        inspect(event); // Application-defined helper.
    }
}
```

This is a **snippet**; `inspect` is not a JDK method. `RecordingFile` implements `AutoCloseable`, so `try-with-resources` ensures the reader is closed. When analyzing millions of events, you still need to manage aggregated result size and I/O, while avoiding materializing all event objects simultaneously.

### 3.3. Filtering by Event Type Before Reading Fields

```java
if ("demo.MetadataTrace".equals(
        event.getEventType().getName())) {
    // Only now read fields specific to demo.MetadataTrace.
}
```

Some event types have a field named `"observedType"`, while others do not. Calling `event.getClass("observedType")` when that field is absent may cause the `RecordedObject` API to throw `IllegalArgumentException`.

**Recommendation for analysis tools:** rely on `getEventType().getName()`, `hasField(name)`, and `getFields()` to guard against event schema differences across JDK versions, applications, or vendors.

## 4. `RecordedThread`: Which Thread Emitted the Event?

### 4.1. Getting the Thread from `RecordedEvent`

```java
RecordedThread thread = event.getThread();
if (thread != null) {
    System.out.println(thread.getJavaName());
}
```

Per Javadoc, `RecordedEvent.getThread()` returns the thread **where the event was committed**, or **`null` if thread info was not recorded**. Do not assume this is always the "thread that started the operation": an event may call `begin()` on one thread and `commit()` on another if code/protocol allows, or a JVM event may have a different field layout.

Some events have a **separate field of type `Thread`**, such as a related thread or observed thread object. Use:

```java
if (event.hasField("observedThread")) {
    RecordedThread related = event.getThread("observedThread");
}
```

`getThread("observedThread")` is a method **inherited from `RecordedObject`**, reading **a `Thread`-typed field with the specified name**. It is **not the same** as `RecordedEvent.getThread()` (the **zero-argument** method returning the committing thread).

### 4.2. `RecordedThread` Methods in Java 11

| Method | Returns | Meaning and Absence Handling |
| --- | --- | --- |
| `getId()` | `long` | Recorded thread ID, unique across native/Java threads within the source JVM lifetime; used to correlate JFR records |
| `getJavaThreadId()` | `long` | ID corresponding to Java thread identity; returns **`-1`** if not a Java thread |
| `getJavaName()` | `String` | Java name of the thread; **`null`** if there is no Java representation |
| `getOSThreadId()` | `long` | Thread ID provided by the OS; may be unavailable (`-1`) |
| `getOSName()` | `String` | Thread name per OS; **`null`** if nonexistent |
| `getThreadGroup()` | `RecordedThreadGroup` | Thread group in JFR; may be **`null`** |

**Three IDs must not be used interchangeably:**

- `getId()` is the **JFR recorded-thread ID**, uniquely meaningful within the recorded JVM's lifetime.
- `getJavaThreadId()` represents the **Java thread ID** corresponding to `Thread.getId()` in Java 11.
- `getOSThreadId()` is the **OS/native thread identifier**, not the Java thread ID.

Do not take `getId()` and compare it directly against `Thread.currentThread().getId()`. They may occasionally coincide in one environment, but there is **no contract** that these two ID types always match.

Do not treat a thread ID from a JFR file of JVM A as uniquely identifying a thread in JVM B; when exporting data centrally, include the application instance/JVM identity alongside the respective ID in the grouping key.

### 4.3. Thread Names Are Not Unique Identifiers

Two Java threads can share the name `"pool-1-thread-1"` at different times, or an application can rename a thread. `getJavaName()` helps with display and searching, **not as a primary key**.

Example when aggregating:

```text
Wrong:    groupBy(event.getThread().getJavaName())
Better:
          groupBy(jvmInstance, recordedThread.getId())
          then use the name only as a display label
```

Within a single JVM's JFR file, `RecordedThread.getId()` is more reliable than the name for correlating events. If comparing against thread dumps/OS telemetry, use the matching ID type at the same point in time and note that OS IDs may be reused after a thread exits.

### 4.4. `RecordedThreadGroup`

```java
RecordedThreadGroup group = thread.getThreadGroup();
if (group != null) {
    System.out.println(group.getName());
    RecordedThreadGroup parent = group.getParent();
}
```

This is a **snippet**. Thread group metadata may be missing. `getParent()` can be `null` on the root group. Thread groups are not a reliable permission/sandboxing mechanism; use them as diagnostic metadata when helpful.

### 4.5. Virtual Threads on Newer JDKs

In **Java 21 and later**, `RecordedThread` adds `isVirtual()` to distinguish virtual threads from platform threads when supported by the runtime and recorded metadata. **This method does not exist in Java 11**, so do not call it in code compiled with `javac --release 11`.

If building an analyzer that must run on both Java 11 and Java 21+, design against the Java 11 baseline API; virtual-thread classification can be added via a runtime/JDK-version branch or an appropriate separate build.

## 5. `RecordedClass`: Knowing Which Class Was Recorded Without Reloading It

### 5.1. From an Event Field of Type `Class<?>`

For example, a custom JFR event defines:

```java
@Name("demo.MetadataTrace")
public static class MetadataTrace extends Event {
    public Class<?> observedType;
}
```

When the producer sets:

```java
MetadataTrace e = new MetadataTrace();
e.observedType = java.lang.String.class;
e.commit();
```

the `.jfr` file consumer can read:

```java
RecordedClass recorded =
        event.getClass("observedType");
if (recorded != null) {
    System.out.println(recorded.getName()); // java.lang.String
}
```

`event.getClass(String)` is a specialized API on `RecordedObject`, **distinct from zero-argument `event.getClass()`**, which returns the **Java class of the consumer wrapper object**. Distinguish the overloads carefully when calling or navigating in an IDE.

### 5.2. `RecordedClass` Methods

| API | Returned Content |
| --- | --- |
| `getName()` | Recorded class/type name, e.g., `"java.lang.String"` |
| `getId()` | JFR ID for the class in the source JVM; not guaranteed identical across JVM instances |
| `getModifiers()` | Type modifier bitmask, interpretable with `java.lang.reflect.Modifier` where appropriate |
| `getClassLoader()` | `RecordedClassLoader` that defined the class; may be `null` when the bootstrap loader is represented as null by the JVM |

`RecordedClass` is **metadata**. It **does not directly contain class bytecode** and has no API to invoke constructors or static methods of that type. `Class.forName(recorded.getName())` is a completely different operation: it looks up/loads a class in the **analyzing JVM**, which may not exist, may be a different version, or may come from a different class loader. Do not do that merely to inspect JFR metadata.

### 5.3. `RecordedClassLoader`

```java
RecordedClass type = event.getClass("observedType");
if (type != null) {
    RecordedClassLoader loader = type.getClassLoader();
    String loaderName = loader == null
            ? "<bootstrap/unavailable>" : loader.getName();
    System.out.println(type.getName() + " / " + loaderName);
}
```

`RecordedClassLoader` provides:

- `getId()`: recorded class-loader ID, meaningful only within the source JVM;
- `getName()`: loader name, may be `null`;
- `getType()`: class/type of the class loader itself, may be `null`, especially for the bootstrap loader.

**Be careful:** `loader.getType()` is a `RecordedClass` describing the **class of the class-loader object**, **not** the type loaded by that loader. The target type is still the `RecordedClass` object you already had.

Two classes with the same `getName()` defined by different class loaders can be **two distinct runtime types**. When diagnosing class-loader leaks or collisions, do not group blindly by class name; also inspect loader ID/name and JVM identity.

### 5.4. `RecordedClass` from a Stack Frame

Not every event has a `Class<?>` field. However, if there is a Java stack frame, you can find the class declaring the method at that frame:

```java
RecordedStackTrace trace = event.getStackTrace();
if (trace != null) {
    for (RecordedFrame frame : trace.getFrames()) {
        if (frame.isJavaFrame()) {
            RecordedMethod method = frame.getMethod();
            if (method != null && method.getType() != null) {
                RecordedClass type = method.getType();
                System.out.println(type.getName());
            }
        }
    }
}
```

**This is the class of the method in the stack frame**, not necessarily the class **described by the event** or the type of an allocated object. For instance, an allocation event may carry a class field for the allocated object, while the top stack frame resides inside a factory method belonging to a different class.

## 6. `RecordedStackTrace`: Reading the Frame List

### 6.1. Safely Retrieving the Stack Trace

```java
RecordedStackTrace trace = event.getStackTrace();

if (trace == null) {
    System.out.println("No stack trace recorded");
} else {
    System.out.println("frames=" + trace.getFrames().size());
    System.out.println("truncated=" + trace.isTruncated());
}
```

Per Javadoc:

- `getStackTrace()` returns `null` if the event **has no stack trace**.
- `RecordedStackTrace.getFrames()` returns `List<RecordedFrame>`, **never `null`**.
- `isTruncated()` returns `true` when the stack trace **was truncated due to size limits**, `false` otherwise.

A non-null trace may have few frames or even no diagnostically useful frames. Do not write `trace.getFrames().get(0)` without checking `isEmpty()`.

### 6.2. When Is the Stack Captured?

For custom `jdk.jfr.Event`, the `stackTrace` setting captures the stack **when `Event.commit()` executes**. Thus it is not necessarily the stack at `begin()` or at the start of a long operation.

Example:

```java
event.begin();
doWork();
event.end();
event.commit();
```

The trace describes the **execution path leading to `commit()`**, not a history of methods called inside `doWork()`. For JVM-generated events, the capture point depends on the event's semantics/implementation. Do not infer an entire business call path from a single snapshot at event commit.

### 6.3. What Does `isTruncated()` Address?

A stack can be deeper than the recording limit configured in JFR. When the JVM has to truncate due to size constraints, `isTruncated()` tells you that deeper frames may have been omitted.

```java
if (trace != null && trace.isTruncated()) {
    System.out.println("Stack trace may omit deeper frames");
}
```

**Do not conclude** that `isTruncated()==false` means "you have the entire request stack from the load balancer to the database": the trace only contains the thread's stack at **capture time**, within the limits of the relevant event/sampling mechanism. If asynchronous work hops to another thread, the logical call path may not sit on the same Java stack.

### 6.4. JFR Stack Traces Are Not `Throwable.getStackTrace()`

| `RecordedStackTrace` | `Throwable.getStackTrace()` |
| --- | --- |
| Metadata recorded in `.jfr` | Stack of a `Throwable` |
| Has `isTruncated()` | No equivalent API marker |
| `RecordedFrame` has Java/non-Java marker, BCI, frame type | `StackTraceElement` has class/method/file/line info |
| Readable offline after the JVM dies | Typically lives inside a JVM Throwable object or serialized form |
| Can carry class-loader metadata via `RecordedMethod/RecordedClass` | Does not provide JFR's recorded-type model |
| `null` when the event did not record a stack trace | `Throwable` can independently configure capturing/omitting stacks |

Do not cast a `RecordedStackTrace` to `Throwable` or assume all methods return the same fields.

## 7. `RecordedFrame`: Method, Line, BCI, and Frame Type

### 7.1. Important Methods

| API | Meaning | Special Values |
| --- | --- | --- |
| `isJavaFrame()` | Whether the frame belongs to a Java method; Java native methods still count as Java frames | `false` for non-Java frames |
| `getMethod()` | `RecordedMethod` at the capture point | Javadoc states the method object is non-null |
| `getLineNumber()` | Source line if available | **-1** if unavailable |
| `getBytecodeIndex()` | Bytecode instruction offset if available | **-1** if unavailable |
| `getType()` | Describes how the frame executed, e.g., `"Interpreted"`, `"JIT compiled"`, `"Inlined"` | May be **null** |

**Do not turn `getType()` into an invented fixed enum:** the set of frame type strings can depend on the JVM/provider and JFR data representation. Display the value if present, and handle `null`.

### 7.2. Reading Method/Type in the Right Context

```java
for (RecordedFrame frame : trace.getFrames()) {
    if (!frame.isJavaFrame()) {
        continue;
    }

    RecordedMethod method = frame.getMethod();
    RecordedClass owner = method.getType();

    String className = owner == null
            ? "<unknown>" : owner.getName();

    String location = frame.getLineNumber() >= 0
            ? ":" + frame.getLineNumber()
            : " (line unavailable)";

    System.out.println(
            className + "." + method.getName() + location);
}
```

This is a **snippet** inside a method with a non-null `trace`. Checking `isJavaFrame()` before interpreting `RecordedMethod.getName/getDescriptor/getType` is important: Javadoc states that the meaning of these methods may be **undefined** for frames not belonging to a Java method.

### 7.3. How Do Source Line and Bytecode Index Differ?

- `getLineNumber()` is the **source code line** if the class has appropriate line-number metadata.
- `getBytecodeIndex()` is the **bytecode instruction position** recorded for the frame, not a Java source line number.
- Compiler optimizations, inlining, native/JIT execution, or class files lacking debug info can make line/BCI unavailable (`-1`), or map one source line to multiple bytecode positions.
- Do not treat BCI as an offset inside the `.jfr` file; it is execution-location metadata within method bytecode.

If you need to map BCI back to source, you need the **exact matching version** of the class artifact/debug info; a `.class` file recompiled from similar source may have different BCI/line mappings.

### 7.4. `RecordedMethod`

```java
RecordedMethod method = frame.getMethod();

String name = method.getName();
String descriptor = method.getDescriptor();
boolean hidden = method.isHidden();
RecordedClass declaringType = method.getType();
```

This is an **illustrative snippet when `frame.isJavaFrame()==true`** with appropriate imports.

| Method | Purpose |
| --- | --- |
| `getName()` | Method name, e.g., `"service"` or `"run"` |
| `getDescriptor()` | JVM method descriptor, e.g., `"(Ljava/lang/String;)V"` |
| `getModifiers()` | Modifier bitmask |
| `isHidden()` | Whether the method is hidden per JVM/JFR semantics, e.g., lambda wrappers |
| `getType()` | `RecordedClass` declaring the method; may be **null** if not a Java frame |

A **method descriptor** is not a human-readable Java method declaration. For example, `(Ljava/lang/String;)V` means the method takes a `String` and returns `void`; `I` is `int`, `J` is `long`, `[I` is `int[]`, and `Lpkg/Type;` is a reference type.

When grouping hot methods to build a flame graph/call tree, relying solely on `getName()` is insufficient: overloads share the same name with different descriptors. Use **class name + loader/context + method name + descriptor**, plus frame type if diagnostically relevant.

## 8. Complete Java 11 Demo: Create a JFR File Then Read Thread, Class, and Stack Trace

This program runs **offline**, requiring no external service or pre-made `.jfr` file. It:

1. Checks whether the JVM has JFR available.
2. Creates a custom JFR event `demo.MetadataTrace` with two fields of types `Class<?>` and `Thread`.
3. Enables the event with `withoutThreshold()` and `withStackTrace()`.
4. Records the event on a Java thread named `"jfr-demo-worker"`, via `callSite()` then `emitEvent()`.
5. Stops the recording and dumps to a temporary `.jfr` file.
6. Reads the file with `RecordingFile.readAllEvents`, filtering for the target event type.
7. Accesses `RecordedEvent.getThread()`, `getThread("observedThread")`, `getClass("observedType")`, and `getStackTrace()`.
8. Verifies class-loader metadata, the `emitEvent` method in captured Java frames, and line numbers.
9. Cleans up the temporary file after verification.

**Save file:** `JfrRecordedMetadataDemo.java`.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;

import jdk.jfr.consumer.RecordedClass;
import jdk.jfr.consumer.RecordedClassLoader;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedMethod;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordedThread;
import jdk.jfr.consumer.RecordingFile;

public final class JfrRecordedMetadataDemo {

    @Name("demo.MetadataTrace")
    @Label("Metadata Trace")
    public static class MetadataTrace extends Event {
        public Class<?> observedType;
        public Thread observedThread;
        public String outcome;
    }

    private static void emitEvent() {
        MetadataTrace event = new MetadataTrace();

        event.observedType = JfrRecordedMetadataDemo.class;
        event.observedThread = Thread.currentThread();
        event.outcome = "OK";

        event.begin();
        event.end();

        if (event.shouldCommit()) {
            event.commit();
        }
    }

    private static void callSite() {
        emitEvent();
    }

    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("jfrAvailable=false");
            return;
        }

        Path file =
                Files.createTempFile("jfr-recorded-metadata-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(MetadataTrace.class)
                        .withoutThreshold()
                        .withStackTrace();

                recording.start();

                Thread worker = new Thread(
                        JfrRecordedMetadataDemo::callSite,
                        "jfr-demo-worker");
                worker.start();
                worker.join();

                recording.stop();
                recording.dump(file);
            }

            List<RecordedEvent> all =
                    RecordingFile.readAllEvents(file);

            long matched = all.stream()
                    .filter(event -> "demo.MetadataTrace".equals(
                            event.getEventType().getName()))
                    .count();

            RecordedEvent event = all.stream()
                    .filter(e -> "demo.MetadataTrace".equals(
                            e.getEventType().getName()))
                    .findFirst()
                    .orElseThrow(() -> new IllegalStateException(
                            "Expected event missing"));

            RecordedThread origin = event.getThread();
            RecordedThread custom =
                    event.getThread("observedThread");

            RecordedClass type =
                    event.getClass("observedType");

            RecordedClassLoader loader =
                    type.getClassLoader();

            RecordedStackTrace trace =
                    event.getStackTrace();

            boolean containsEmit = false;
            boolean hasLine = false;
            boolean hasJavaFrame = false;

            if (trace != null) {
                for (RecordedFrame frame : trace.getFrames()) {
                    if (frame.isJavaFrame()) {
                        hasJavaFrame = true;
                    }

                    RecordedMethod method = frame.getMethod();

                    if (method != null
                            && frame.isJavaFrame()
                            && "emitEvent".equals(method.getName())
                            && method.getType() != null
                            && JfrRecordedMetadataDemo.class.getName()
                                    .equals(method.getType().getName())) {

                        containsEmit = true;
                        hasLine = frame.getLineNumber() > 0;
                    }
                }
            }

            System.out.println(
                    "matchingEvents=" + matched);

            System.out.println("eventThread=" +
                    (origin == null
                    ? "<none>" : origin.getJavaName()));

            System.out.println("threadIDsMatch=" +
                    (origin != null && custom != null
                    && origin.getId() == custom.getId()));

            System.out.println(
                    "className=" + type.getName());

            System.out.println(
                    "classLoaderKnown=" + (loader != null));

            System.out.println(
                    "stackPresent=" + (trace != null));

            System.out.println(
                    "containsEmitEvent=" + containsEmit);

            System.out.println(
                    "sourceLineAvailable=" + hasLine);

            System.out.println(
                    "containsJavaFrame=" + hasJavaFrame);

            System.out.println(
                    "stackTruncated=" +
                    (trace != null && trace.isTruncated()));

        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

### Compiling and Running on Java 11

```bash
javac --release 11 --add-modules jdk.jfr JfrRecordedMetadataDemo.java
java --add-modules jdk.jfr JfrRecordedMetadataDemo
```

**Compiled and verified stdout:**

```text
matchingEvents=1
eventThread=jfr-demo-worker
threadIDsMatch=true
className=JfrRecordedMetadataDemo
classLoaderKnown=true
stackPresent=true
containsEmitEvent=true
sourceLineAvailable=true
containsJavaFrame=true
stackTruncated=false
```

**Line-by-line explanation:**

- `matchingEvents=1`: the filter counts exactly one `demo.MetadataTrace` custom event. If JFR records other events, they do not affect this count.
- `eventThread=jfr-demo-worker`: the event was committed on the thread with the fixed name in the fixture.
- `threadIDsMatch=true`: the committing thread and the `observedThread` field point to the same recorded identity in the source JVM. In other applications, two Thread-typed fields need not point to the same thread.
- `className=JfrRecordedMetadataDemo`: the `observedType` field holds `Class<?>` of the demo class itself, read back as `RecordedClass`.
- `classLoaderKnown=true`: the sample app was loaded by a class loader with metadata, so `RecordedClassLoader` is present. Do not generalize that `String.class` or bootstrap loader classes must also have this object.
- `stackPresent=true`: event settings enabled stack trace capture.
- `containsEmitEvent=true`: captured frames contain the `emitEvent` method in the sample class.
- `sourceLineAvailable=true`: the compiler in the test included line-number metadata in the class file, so the frame has a valid source line.
- `containsJavaFrame=true`: at least one frame belongs to a Java method.
- `stackTruncated=false`: the trace in this short run was not reported as truncated; this does not mean every trace in every application is complete.

**Results are not an absolute guarantee for every runtime/JDK:** When the VM lacks JFR, the program prints `jfrAvailable=false` and exits. Under reduced stack depth, stripped debug line numbers, custom providers, or restricted environments, trace/line booleans and event counts may differ. The goal is to illustrate the **JFR consumer mechanism**, not to test scheduler/profiler determinism on every machine.

### Why Choose a Custom Event?

If the demo relied on JVM events like GC or File I/O, a tiny workload might fail to emit the desired event. Creating a custom event on a fixed thread illustrates thread/class/stack relationships clearly with observable output.

### Why Not Use `Throwable.getStackTrace()` in the Demo?

The goal requires **reading real JFR data**. Calling `new Throwable().getStackTrace()` gives a stack in the current runtime, which **does not prove** the JFR file holds a `RecordedStackTrace`. This program goes through `Recording.dump()` and `RecordingFile` to verify data from a `.jfr` artifact.

## 9. Demo 2: Disabling Stack Trace While Retaining Thread and Class

A common analysis mistake is seeing `getStackTrace()==null` and concluding **"the event is corrupted"**. In fact, stack trace capture is an **independent setting**: the event can still record thread, class fields, and timing normally.

**Save file:** `JfrStackSwitchDemo.java`.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import jdk.jfr.*;
import jdk.jfr.consumer.*;

public final class JfrStackSwitchDemo {

    @Name("demo.WithoutTrace")
    public static class WithoutTrace extends Event {
        public Class<?> target;
    }

    public static void main(String[] args) throws Exception {
        Path target =
                Files.createTempFile("jfr-without-trace-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.enable(WithoutTrace.class)
                        .withoutThreshold()
                        .withoutStackTrace();

                recording.start();

                WithoutTrace event = new WithoutTrace();
                event.target = String.class;
                event.commit();

                recording.stop();
                recording.dump(target);
            }

            List<RecordedEvent> events =
                    RecordingFile.readAllEvents(target);

            RecordedEvent found = events.stream()
                    .filter(e -> "demo.WithoutTrace".equals(
                            e.getEventType().getName()))
                    .findFirst()
                    .orElseThrow(
                            () -> new IllegalStateException("missing"));

            System.out.println(
                    "type=" + found.getClass("target").getName());
            System.out.println(
                    "traceNull=" + (found.getStackTrace() == null));
            System.out.println(
                    "threadPresent=" + (found.getThread() != null));

        } finally {
            Files.deleteIfExists(target);
        }
    }
}
```

Compile and run:

```bash
javac --release 11 --add-modules jdk.jfr JfrStackSwitchDemo.java
java --add-modules jdk.jfr JfrStackSwitchDemo
```

**Verified stdout:**

```text
type=java.lang.String
traceNull=true
threadPresent=true
```

Takeaway: `withoutStackTrace()` **does not disable recording the entire event**, nor does it disable thread/class metadata by default. `getStackTrace()==null` may simply mean the event was not configured to capture stacks. Similar results occur if the event has `@StackTrace(false)` or if recording settings disable stacks.

**Important:** Do not try to "recover" the full call stack of an old event by enabling `withStackTrace()` after the file was already recorded. Uncaptured information **cannot be fully reconstructed** solely from thread names/class metadata.

## 10. Real-World Analysis: Thread and Class Are Not Always One-to-One

### 10.1. The Emitting Thread and the Referenced Thread May Differ

For example, a JVM event has an `eventThread` field (the thread associated with the event) and a separate `parkedThread` or `targetThread` field depending on the schema. **Do not** assume `parkedThread` always exists: field names depend on the event type and JDK version.

One worker may emit an event describing another thread, or an event may correspond to a class allocated/loaded by that thread.

To preserve exact meaning:

1. Check `event.getEventType().getName()`.
2. Inspect the event fields' metadata.
3. Use `event.getThread()` for the committing thread (if present).
4. Use `event.getThread("fieldName")` for a named `Thread`-typed field.
5. Label display columns clearly as `commitThread` and `relatedThread`; do not mix the two.

### 10.2. Object Class and Stack Frame Class May Differ

For example, an allocation event:

```text
Allocated type: java.util.HashMap
Stack:
  com.example.InventoryService.buildView(...)
  com.example.InventoryController.handle(...)
  ...
```

`java.util.HashMap` is the **type of the allocated object** if the event schema provides that field. `InventoryService` is the **class of the method** at the stack frame. Both are `RecordedClass` in metadata, but answer two different questions: **"what was created?"** and **"what code caused it?"**.

To build a "top allocated classes" dashboard, group by the **class field describing the allocation**; to build an "allocation sites" flame graph, group by **stack frames**. Do not use the top stack frame's class as the allocated object type.

### 10.3. Event Time Differs from Stack Capture Time

`event.getStartTime()` gives the event start time. For custom events with `begin/end/commit`, `getStackTrace()` is normally captured at `commit`. If an event lasts 5 seconds, the stack at commit is not the entire trace of work executed throughout those 5 seconds.

For CPU sampling events, the stack represents the sampling point; it must not be read as a complete, deterministic call graph for a request.

## 11. Writing Null-Safe and Schema-Aware Reading Code

A simple parser can guard by event type:

```java
static void inspectMetadata(RecordedEvent event) {
    String eventName = event.getEventType().getName();

    RecordedThread thread = event.getThread();
    String threadName =
            thread == null ? "<unknown>" : thread.getJavaName();

    RecordedStackTrace trace = event.getStackTrace();
    int frameCount =
            trace == null ? 0 : trace.getFrames().size();

    System.out.println(eventName + ": "
            + threadName + ", frames=" + frameCount);

    if (event.hasField("observedType")) {
        // Only call getClass when schema guarantees field is of type Class.
        RecordedClass type = event.getClass("observedType");
        if (type != null) {
            System.out.println("type=" + type.getName());
        }
    }
}
```

This is an **illustrative method** with `jdk.jfr.consumer.*` imports. To use across multiple event types of an arbitrary JDK, check **the field type as well**, because `hasField("observedType")` only proves the name exists, **not** that the field is a `Class`. If the field is a `String`, `getClass(String)` can still throw `IllegalArgumentException`.

### 11.1. Reading Generic Fields via `getValue`

`RecordedObject` supports:

```java
if (event.hasField("observedType")) {
    Object value = event.getValue("observedType");
    if (value instanceof RecordedClass) {
        RecordedClass c = (RecordedClass) value;
        System.out.println(c.getName());
    }
}
```

This reduces the risk of mis-casting a field type, though it **does not automatically determine the field's semantics**. Consult `ValueDescriptor` or event schema documentation to understand its meaning.

### 11.2. Dotted Property Paths

Per `RecordedObject`, `getValue(String)` can access **nested fields** using dotted names such as `"thread.group.parent.name"` if that field structure actually exists.

Do not hardcode dotted paths from one JFR/JDK file and assume every event type shares the same layout. For general-purpose tools:

- inspect `event.getFields()`;
- verify field existence and exact type before reading;
- handle null values at every level;
- log parse errors with enough event name/schema version context to diagnose;
- do not "fall back" by silently treating a mistyped field as 0 or an empty string.

## 12. Patterns for Analyzing Top Methods and Threads

### 12.1. Grouping by Thread ID

A grouping rule:

```text
key = (jvmInstanceId, recordedThread.getId())
label = recordedThread.getJavaName()
metric = count(events) or sum(event.duration)
```

If the file comes from a single JVM and provenance is certain, you can use the recorded thread ID directly. When multiple files are merged, **preserve JVM identity** or an equivalent qualifier; do not merge threads sharing the same numeric ID from different processes.

**Do not use event counts to conclude which thread uses the most CPU.** Different JFR event types have different sampling rates/thresholds; use the right metric and weights per event type (CPU samples, allocation events, durations...) to draw sound performance conclusions.

### 12.2. Grouping by Method Key

For Java frames:

```text
methodKey = (
  jvmInstanceId,
  recordedClass.getName(),
  recordedClass.getClassLoader()?.getId(),
  recordedMethod.getName(),
  recordedMethod.getDescriptor()
)
```

This is **pseudo-code modeling the key**, not standalone Java 11 syntax. It distinguishes overloads, identically named classes from different loaders, and multiple JVMs.

A safe usage example:

```java
RecordedStackTrace trace = event.getStackTrace();
if (trace != null) {
    for (RecordedFrame frame : trace.getFrames()) {
        if (!frame.isJavaFrame()) {
            continue;
        }
        RecordedMethod m = frame.getMethod();
        RecordedClass owner = m.getType();
        if (owner != null) {
            String methodKey = owner.getName()
                    + "#" + m.getName()
                    + m.getDescriptor();
            // Increment counter for key or write to summary table.
        }
    }
}
```

This is a **snippet**; declare imports and decide whether the application needs to include class-loader ID in the key. For a "top call sites" table, include line number/BCI when available. For a flame graph, preserve the order of **all stack frames**; do not pick a single frame to represent the whole call tree.

### 12.3. Protecting Memory During Aggregation

When processing tens of GBs of JFR data:

- read via the `RecordingFile` iterator instead of `readAllEvents`;
- cap the number of groups/counters, using eviction or top-k;
- avoid keeping raw `RecordedEvent` objects in a perpetually growing list;
- separate parsing and aggregation if needed, handling backpressure;
- attach metadata on file/time range/JDK version to explain results;
- do not construct a map key from dozens of fields with unbounded cardinality like request URLs/UUIDs.

## 13. Stack Traces May Be Missing or Short: Identifying the Exact Cause

When `event.getStackTrace()==null`, practical causes include:

1. The event type is configured not to record stack traces (`stackTrace=false`).
2. `Recording.enable(...).withoutStackTrace()` disabled capture for that event type.
3. The event schema/JVM runtime does not provide stack traces for that event.
4. Metadata was not recorded / is absent in the recording file per the event type's characteristics.
5. The event does not exist in the selected file (filter/event type issue), rather than a stack-specific error.

When a trace exists but has few frames:

- `isTruncated()==true`: the JVM reports the stack was truncated due to size limits.
- `isTruncated()==false` yet few frames: the actual call path was short, sampling/capture occurred at an unexpected point, an async boundary occurred, or a JVM-specific frame representation was used.
- `getLineNumber()==-1`: no source line metadata for the frame, possibly because the class was built without debug lines or the frame cannot be mapped.
- `getBytecodeIndex()==-1`: no BCI available; do not guess the source line.
- `getType()==null`: the implementation did not supply a frame type string; method name may still be present.

### Disabling Stack vs. Disabling Event

Two methods control a JFR event differently:

```java
recording.enable(MyEvent.class)
        .withoutStackTrace()
        .withoutThreshold();
```

This still **enables the event**, simply omitting stack traces and duration thresholds. Conversely:

```java
recording.disable(MyEvent.class);
```

disables that event type for the recording. Do not use `disable` merely to reduce stack overhead if you still need thread/class fields.

### Stack Depth Is a Limit, Not Complete History

When the JVM keeps only a fixed number of frames, JFR may report `isTruncated`. Do not think increasing depth will make one event contain the complete call chain across asynchronous handoffs. Each thread only has its own call stack at snapshot time; async causality requires adding correlation IDs/events and a proper tracing model.

## 14. Compatibility Between Java 11 and Newer JDKs

The classes **`RecordedThread`, `RecordedClass`, `RecordedStackTrace`, `RecordedFrame`, `RecordedMethod`, and `RecordingFile`** have public APIs in Java 11 and continue to be useful.

However, when reading files from a newer JVM with an application built for Java 11, remember:

- A newer JDK may add **event types, fields, annotations, and metadata**.
- An older runtime's JFR file parser is **not guaranteed** to be compatible with every format extension written by future runtimes. Test your analyzer against the exact versions you will use, especially when the consumer tool runs on an older JDK.
- JVM event names and fields can change across versions; do not blindly trust an event schema without checking.
- `RecordedThread.isVirtual()` is an API **added in Java 21**, absent from the Java 11 baseline; if deep virtual-thread analysis is needed, use a runtime supporting the new API, and do not put that method in source requiring `--release 11`.
- `Thread.threadId()` is a newer API; in Java 11 use `Thread.getId()` to get the Java thread ID inside an application. Do not call `Thread.getId()` on the `RecordedThread` consumer; that API has its own `getJavaThreadId()`.

**Do not write new code depending on APIs absent from Java 11 while labeling it "compiles with --release 11".** The main examples use only methods declared in Java SE 11 JFR docs.

## 15. Information Security and Limits of JFR Metadata

### 15.1. Do Not Equate JFR with a Business Audit

JFR is a diagnostic/profiling mechanism. It may:

- sample or emit events only above a threshold;
- drop/not retain events under buffering/retention conditions;
- truncate stacks or omit stacks;
- store metadata sufficient for investigation, not full request context;
- contain sensitive class/method names, file paths, and thread names.

Do not use a single JFR file to assert that business operation X succeeded 100% or that a user accessed a specific resource. An audit log with its own integrity/retention policy is appropriate for that purpose.

### 15.2. Class/Method Names and Stack Traces Can Also Be Sensitive Data

Although JFR does not directly store passwords, metadata can reveal:

- class names related to payments, authentication, or internal data;
- thread names containing tenant/user IDs if set by the app;
- source/resource paths via annotations and metadata;
- call paths into security-sensitive handling;
- class-loader naming conventions and application architecture.

Do not send raw `.jfr` files or thousands of stack frames to unauthorized systems/third parties. For dashboards, restrict data retention, and redact or aggregate names when necessary.

### 15.3. Stack-Trace Capture Has Overhead

`withStackTrace()` and high-frequency event types can increase CPU/memory/disk overhead. When an event fires millions of times, recording full stack frames for every event creates significant volume.

Choose:

- only the event types truly needed;
- thresholds appropriate for latency;
- sampling periods rather than capturing everything if the event supports it;
- enabling stack traces during short investigation windows;
- appropriate retention/maxSize/disk quotas and file read permissions.

Do not optimize blindly by turning off all stack traces and then expecting call-site analysis. Balance detail, cost, and the investigative question.

## 16. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `event.getThread()` returns `null` | Thread metadata not recorded for event | Null-check; inspect event schema and event type |
| Java thread name is `null` | Recorded native thread has no Java representation | Use `getOSName`/`getId` if appropriate |
| `getJavaThreadId()==-1` | Not a Java thread / no Java ID | Do not treat as a Java `Thread` |
| Confusing `getId` with Java Thread ID | Two different ID kinds | Read `getJavaThreadId` when comparing to `Thread.getId` |
| Wrongly aggregating threads with same name | Thread names are not unique | Key by JVM + recorded-thread ID |
| `event.getClass()` prints `RecordedEvent.class` | Called zero-arg `Object.getClass()` | Use `getClass("fieldName")` |
| `getClass("field")` throws `IllegalArgumentException` | Missing field or not of type `Class` | Filter type, `hasField/getFields` |
| `type.getClassLoader()==null` | Bootstrap loader representation/metadata unavailable | Null-check; do not assume error by default |
| Two classes with same name merged | Multiple class loaders | Include loader ID/context |
| Stack trace is `null` | Event lacks stack setting/data | Enable `withStackTrace()` before recording; handle null |
| Empty frames | Trace exists but has no frames to read | Check `isEmpty` |
| `isTruncated()==true` | Trace cut due to size/depth | Flag incomplete info; adjust config if needed |
| `getLineNumber()==-1` | No source line info | Do not assign fake line numbers |
| `getBytecodeIndex()==-1` | BCI unavailable | Do not treat -1 as a real bytecode index |
| `RecordedMethod.getType()==null` | Non-Java frame or missing type | Check `isJavaFrame`/null |
| Calling `RecordedThread.isVirtual()` with `--release 11` | API exists only since Java 21 | Do not use in Java 11 source |
| File parser exhausts RAM | Used `readAllEvents` for large file | Use `RecordingFile` iterator |
| Class-name + method-key collides across overloads | Omitted method descriptor | Include `getDescriptor` |
| Stack trace lacks logic before a CompletableFuture | Async boundary switched call stacks | Attach separate correlation ID/event if needed |
| Event count is 0 while recording has a file | Event type didn't fire / disabled / threshold | Check event settings and filter |
| Opening untrusted JFR file | Binary file/parser from unknown source | Read only from trusted sources or isolated environments |
| Others accessing JFR files | Unauthorized export/download | RBAC, encryption, retention, auditing |

## 17. Self-Check Questions with Answers

**1.** Is `RecordedThread` a `java.lang.Thread` of the analyzing JVM?

**Answer:** No. It is metadata recorded in JFR, readable offline after the source JVM has exited.

**2.** What is the difference between `event.getThread()` and `event.getThread("observedThread")`?

**Answer:** The zero-argument method gets the thread where the event was committed (if present); the named-field method reads a `Thread`-typed value from the event schema.

**3.** Is `RecordedThread.getId()` equivalent to `Thread.getId()` in Java 11?

**Answer:** No. For the Java thread ID, use `RecordedThread.getJavaThreadId()`. `RecordedThread.getId()` is the JFR recorded-thread ID.

**4.** When `getJavaThreadId()` returns `-1`, should it be treated as a real thread ID?

**Answer:** No. `-1` is a sentinel indicating it is not a Java thread.

**5.** Can `getJavaName()` be null even when an event has thread metadata?

**Answer:** Yes. A native thread without a Java representation may not have a Java name.

**6.** Why shouldn't events across an entire company be grouped solely by `RecordedThread.getId()`?

**Answer:** The ID is scoped only to the source JVM; multiple JVMs can reuse the same numeric IDs. Include JVM/application instance identity.

**7.** What object does `event.getClass("observedType")` return?

**Answer:** `RecordedClass`, provided the field exists and has type `Class`. It is not a `Class<?>` for invoking methods directly.

**8.** Is zero-arg `event.getClass()` equivalent to `getClass("observedType")`?

**Answer:** No. Zero-arg `getClass()` is `Object.getClass()` on the wrapper.

**9.** Does `RecordedClass.getClassLoader()==null` always mean the JFR file is corrupted?

**Answer:** No. The bootstrap class loader may be represented as null by the JVM.

**10.** Does having the same class name prove two runtime types are identical?

**Answer:** No if defined by different class loaders. Inspect class-loader metadata during analysis.

**11.** Can `RecordedStackTrace.getFrames()` be `null`?

**Answer:** Per Javadoc, no. However, `event.getStackTrace()` itself can be `null`.

**12.** What does `isTruncated()==true` mean?

**Answer:** The stack trace was cut due to size/depth limits; deeper frame info may be missing.

**13.** Does `getLineNumber()==-1` mean line `-1` in source code?

**Answer:** No. It means the source line is unavailable for that frame.

**14.** Is `getBytecodeIndex()` a Java source line number?

**Answer:** No. It is the bytecode instruction position, distinct from a source line.

**15.** Why check `frame.isJavaFrame()` before using `method.getType().getName()`?

**Answer:** `RecordedMethod` of a non-Java frame may lack a declaring Java type or have an undefined name/descriptor.

**16.** What role does `RecordedMethod.getDescriptor()` play when grouping methods?

**Answer:** Used alongside method name and declaring class to distinguish overloads sharing a name but having different parameters.

**17.** If an event has a 10-second duration, does its stack trace store every method run during those 10 seconds?

**Answer:** No. It is usually a snapshot at commit/event capture, not a continuous call-path history.

**18.** Does `withoutStackTrace()` strip thread/class metadata from an event?

**Answer:** Not necessarily. The second demo shows thread and class remain present while stack trace is null.

**19.** If a JFR file lacks stack traces, can turning on `withStackTrace()` while reading add them?

**Answer:** No. It must be enabled during recording; uncaptured info cannot be reconstructed from a file containing only event/thread/class metadata.

**20.** Why avoid `RecordingFile.readAllEvents()` for huge files?

**Answer:** It loads all events into a `List` and can exhaust the heap. Use streaming iteration for aggregation tasks.

**21.** Does `RecordedThread.isVirtual()` compile with `--release 11`?

**Answer:** No. This API was introduced in Java 21.

**22.** Is `frame.isJavaFrame()` guaranteed to return false for every Java method with the `native` modifier?

**Answer:** No. Per Javadoc, a Java method marked `native` is still considered a Java frame.

**23.** Can you deduce the allocated class from the top stack frame's class?

**Answer:** No. The frame's class is where the method executes; the allocated type, if any, resides in a separate event field.

**24.** Why do the demo programs delete `.jfr` files at the end?

**Answer:** To avoid leaving temporary artifacts behind. In real systems, apply retention and protect files for investigation rather than deleting files still needed for analysis.

## 18. Extended Practice Exercises

### Exercise A — Group Events by Java Thread

Instead of printing `matchingEvents=1`, emit several events from two differently named workers. Read back the file, group by `RecordedThread.getId()` within one JVM, and display `getJavaName()`. If two threads share the same name, observe how grouping by name produces wrong results.

### Exercise B — Add Another `Class<?>` Field

In `MetadataTrace`, add a field `public Class<?> handlerType;` assigned `String.class`. After recording, use `event.getClass("handlerType").getName()` and compare it with the classes appearing in captured frames. These two kinds of class metadata serve different roles.

### Exercise C — Record Stack Trace On/Off

Use `withStackTrace()` and `withoutStackTrace()` in two independent recordings. Compare `event.getStackTrace()`, `getThread()`, and `getClass("observedType")` to see that settings are independent.

### Exercise D — Unavailable Line Numbers

Compile a class with an option omitting line-number debug info in a test environment, record a JFR event, and read the frame. Observe `getLineNumber()==-1` (unless the JVM has another way to reconstruct it from other metadata). Do not write absolute assertions across all frame types.

### Exercise E — Write a Stack-Depth Analysis

Count `trace.getFrames().size()` and `trace.isTruncated()` on a bounded recursive program. Compare with the JFR stack-depth configuration and note that depth may vary due to JIT/inlining/provider.

### Exercise F — Stream a Large JFR File

Replace `readAllEvents` with `try (RecordingFile input = new RecordingFile(path))`, aggregate event counts by method key, and retain only top-k counters. Add a test verifying memory does not scale linearly with total event count.

## 19. Still-Applicable Official Documentation

- [Oracle Java SE 11 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getThread()`, `getStackTrace()`, timestamp/event type, and `null` return conditions.
- [Oracle Java SE 11 — `RecordedThread`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html): JFR ID, Java ID, OS ID, names, and thread group.
- [Oracle Java SE 11 — `RecordedClass`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedClass.html): class name/ID/modifiers and class loader.
- [Oracle Java SE 11 — `RecordedClassLoader`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedClassLoader.html): loader ID/name/type and null bootstrap case.
- [Oracle Java SE 11 — `RecordedThreadGroup`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThreadGroup.html): thread-group name/parent.
- [Oracle Java SE 11 — `RecordedStackTrace`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedStackTrace.html): `getFrames()` and `isTruncated()`.
- [Oracle Java SE 11 — `RecordedFrame`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedFrame.html): Java frame, source line, BCI, frame type, and method.
- [Oracle Java SE 11 — `RecordedMethod`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedMethod.html): method name/descriptor/modifiers, hidden flag, and declaring type.
- [Oracle Java SE 11 — `RecordedObject`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `hasField`, `getClass(String)`, `getThread(String)`, `getValue(String)`, and field type validation.
- [Oracle Java SE 11 — `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading JFR files via stream or `readAllEvents` for small files.
- [Oracle Java SE 11 — `EventSettings`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withStackTrace`, `withoutStackTrace`, `withoutThreshold`.
- [Oracle Java SE 11 — `StackTrace` annotation](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/StackTrace.html): default stack capture setting at `Event.commit()`.
- [Oracle Java SE 26 — `RecordedThread`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html): confirms continuing API applicability and notes `isVirtual()` added since Java 21.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR in OpenJDK 11 and diagnostic event recording principles.

**Remember:** When reading a JFR file, treat `RecordedThread` as **thread identity metadata from the source JVM**, `RecordedClass` as **type metadata**, and `RecordedStackTrace` as a **snapshot of recorded frames**. The three classes are distinct and may be absent independently. Always filter by exact event type, check field schemas/nulls, distinguish thread IDs/names, distinguish event-field classes from frame classes, flag truncated traces, and avoid treating JFR data as a complete audit trail.
