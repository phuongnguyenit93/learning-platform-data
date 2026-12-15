# `jdk.jfr` and `jdk.jfr.consumer` in Modular Java Applications

## 1. Two Packages, One Java Module

**Java Flight Recorder (JFR)** is a mechanism for recording events about JVM and application activity. Instead of merely printing line-by-line logs, JFR stores typed events with metadata: event name, timestamp, duration, thread, data fields, and related information when enabled. It can be used to study performance, latency, operational failures, and runtime behavior.

Java provides two key packages:

| Package | Role | Common APIs |
| --- | --- | --- |
| `jdk.jfr` | **Creating events and controlling recording** | `Event`, `Recording`, `FlightRecorder`, `EventType`, `Name`, `Label`, `Configuration` |
| `jdk.jfr.consumer` | **Reading/analyzing recorded events or consuming event streams** | `RecordingFile`, `RecordedEvent`, `RecordingStream`, `EventStream` |

**Core point of this lesson:** `jdk.jfr` and `jdk.jfr.consumer` are **two packages belonging to the same JPMS module named `jdk.jfr`**. In a Java application with `module-info.java`, you only need to declare:

```java
module com.example.jfrapp {
    requires jdk.jfr;
}
```

Do not write `requires jdk.jfr.consumer;`: that is **not a module name**. `requires` declares **module** dependencies, not individual packages.

**Currency:** JFR and the `jdk.jfr` module have been JDK APIs since Java 9; the consumer APIs continue to be maintained in Java 17, 21, and newer JDKs. This lesson uses **Java 17+**, without relying on preview APIs, legacy commercial JFR libraries, or obsolete experimental flags.

## 2. Relationship Between JPMS and JFR

**JPMS (Java Platform Module System)** manages modules, module readability, and exported packages.

A modular application needs to distinguish three elements:

1. **The `jdk.jfr` module:** provides APIs for creating/controlling events and consumers.
2. **The application module**, e.g., `com.example.jfrapp`: declares `requires jdk.jfr;` so the compiler and runtime know the dependency.
3. **Packages in the application source**, e.g., `com.example.jfrapp`: contain the executable classes and custom event classes.

JPMS calls this mechanism **readability**: the application module reads module `jdk.jfr` when `requires jdk.jfr;` is present. Module `jdk.jfr` exports both API packages `jdk.jfr` and `jdk.jfr.consumer`, so application code can `import` classes from both.

Examples of imports that are all valid with `requires jdk.jfr;`:

```java
import jdk.jfr.Event;
import jdk.jfr.Recording;
import jdk.jfr.FlightRecorder;
import jdk.jfr.consumer.RecordingFile;
import jdk.jfr.consumer.RecordedEvent;
```

**`requires java.base;` is unnecessary** because every Java module implicitly reads `java.base`. **`exports com.example.jfrapp;` is also unnecessary** if this module is only a self-contained runnable application and no other module needs to compile against its classes publicly.

Conversely, if you are building a **library** with a public API in its own package for other modules to use, consider exporting that public package with `exports`. If a reflection-based library such as a serialization framework needs deep access to a package, using `opens` relates to **that framework**; creating JFR events and reading data via the public API in the example below **does not require `opens`**.

### Inspecting the JDK-provided module

```bash
java --describe-module jdk.jfr
```

A suitable JDK will list the `jdk.jfr` module and its exported packages, including `jdk.jfr` and `jdk.jfr.consumer`. The list may also include internal packages or qualified exports; **do not depend on the internal package `jdk.jfr.internal`** in application code.

If using a **custom runtime image** created by `jlink`, ensure the runtime image includes module `jdk.jfr`. Declaring `requires jdk.jfr;` in your application allows the module resolver to know this dependency when assembling the image.

## 3. Writer Side: `jdk.jfr.Event` and `Recording`

A custom JFR event is typically defined by **extending `jdk.jfr.Event`**:

```java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("demo.OrderProcessed")
@Label("Order processed")
class OrderProcessed extends Event {
    @Label("Order ID")
    String orderId;

    @Label("Amount")
    long amount;
}
```

This is an **illustrative snippet** for an event class, not a standalone runnable program. Meaning:

- `@Name("demo.OrderProcessed")` sets a stable event name for filtering on the consumer side. Choose a clear namespaced name to avoid colliding with other event types.
- `@Label` provides a human-readable display label for analysis tools.
- The two fields `orderId` and `amount` are the **payload** that will appear in the recording if the event is recorded.
- Field types `String` and `long` are supported by JFR. Do not assume every Java type becomes a JFR field: arrays, collections, or arbitrary objects are not automatically recorded as custom structures.

Creating an event and calling `commit()`:

```java
OrderProcessed event = new OrderProcessed();
event.orderId = "A-100";
event.amount = 250L;
event.commit();
```

`commit()` submits the event to the JFR system **when the event is enabled and satisfies recording settings**. It does not implicitly create a standalone `.jfr` file, and it does not guarantee the event is retained if no recording is running or if the event is disabled/filtered.

### `Recording` lifecycle

`Recording` in package `jdk.jfr` controls a recording session:

1. Create a `Recording`.
2. Configure event types, duration thresholds, max size, or max age as needed.
3. Call `start()`.
4. Execute the code that generates events.
5. Call `stop()`.
6. Call `dump(Path)` to write a `.jfr` file, then `close()` to release resources.

`Recording` implements `AutoCloseable` and should be placed in **try-with-resources**. It can be constructed from `Configuration.getConfiguration("default")` or `"profile"` to use standard JDK configurations; for simple examples, you can start with `new Recording()` and **explicitly enable your custom event type**.

**Event timing:** `Event.begin()` and `Event.end()` measure operation duration if needed; calling `commit()` can also end an event that was `begin()`-ed but not yet `end()`-ed. `shouldCommit()` helps avoid computing expensive payloads when the current configuration will not record the event. Not every event needs to measure duration.

## 4. Reader Side: `jdk.jfr.consumer`

Once a recording file exists, analysis code **does not need to create new events**. It can use:

- `RecordingFile`: sequentially reads events one by one from a `.jfr` file.
- `RecordedEvent`: represents a recorded event, providing metadata and APIs to retrieve fields by name.
- `RecordedEvent.getEventType().getName()`: retrieves the event type name for filtering, e.g., `demo.OrderProcessed`.
- `RecordedEvent.getString("orderId")` and `getLong("amount")`: read payload fields by **field name and matching type**.
- `RecordingFile.readAllEvents(path)`: convenient for small files when you want a `List<RecordedEvent>`, but can consume significant memory on large files.

Sequential, memory-efficient reading:

```java
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if ("demo.OrderProcessed".equals(event.getEventType().getName())) {
            System.out.println(event.getString("orderId"));
        }
    }
}
```

This is an **illustrative snippet**, assuming `path` is a `java.nio.file.Path` pointing to a valid recording. In practice, a file can contain **many JVM and application event types**. Filter accurately for the type of interest, and never assume the first event is always your own event.

A JFR recording is structured data, **not a text log** to parse with regex. Use the methods on `RecordedEvent` and related consumer objects. Some fields may be absent or have different types across event types; when processing unfamiliar files, inspect the schema/metadata rather than calling `getString` unconditionally.

## 5. Complete JPMS Application Example on Java 17+

The following example uses **both `jdk.jfr` and `jdk.jfr.consumer` packages within the same named module**. The application emits an event, writes a recording to a temporary file, reads the event back, and deletes the temporary file.

### 5.1. Directory layout

```text
src/
└── com.example.jfrapp/
    ├── module-info.java
    └── com/
        └── example/
            └── jfrapp/
                └── Main.java
```

This is the **module source path** layout: the directory directly under `src` carries the exact module name `com.example.jfrapp`. The package maps to the path `com/example/jfrapp`.

### 5.2. File `src/com.example.jfrapp/module-info.java`

```java
module com.example.jfrapp {
    requires jdk.jfr;
}
```

Only one `requires jdk.jfr;` is needed to use both packages. Do not declare `requires jdk.jfr.consumer`.

### 5.3. File `src/com.example.jfrapp/com/example/jfrapp/Main.java`

```java
package com.example.jfrapp;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

@Name("demo.OrderProcessed")
@Label("Order processed")
class OrderProcessed extends Event {
    @Label("Order ID")
    String orderId;
    @Label("Amount")
    long amount;
}

public class Main {
    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("JFR unavailable");
            return;
        }

        Path output = Files.createTempFile("demo-recording-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(OrderProcessed.class)
                         .withThreshold(Duration.ZERO)
                         .withoutStackTrace();
                recording.start();

                OrderProcessed event = new OrderProcessed();
                event.orderId = "A-100";
                event.amount = 250L;
                event.commit();

                recording.stop();
                recording.dump(output);
            }

            int matching = 0;
            try (RecordingFile file = new RecordingFile(output)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent event = file.readEvent();
                    if (!"demo.OrderProcessed".equals(
                            event.getEventType().getName())) {
                        continue;
                    }
                    System.out.println(
                            "event=" + event.getEventType().getName());
                    System.out.println(
                            "orderId=" + event.getString("orderId"));
                    System.out.println(
                            "amount=" + event.getLong("amount"));
                    matching++;
                }
            }
            System.out.println("matchingEvents=" + matching);
        } finally {
            Files.deleteIfExists(output);
        }
    }
}
```

**How the program works:**

1. `FlightRecorder.isAvailable()` checks whether the JVM supports JFR. If not, the program prints a message and exits; the example does not try to force a recording on an unsupported runtime.
2. `Files.createTempFile(...)` creates a temporary file path with the `.jfr` extension; `finally` ensures deletion upon completion or error.
3. `recording.enable(OrderProcessed.class)` enables the custom event type, `withThreshold(Duration.ZERO)` allows events even with very short duration, and `withoutStackTrace()` omits stack traces to keep the example lightweight.
4. `recording.start()` begins recording, then an event with fixed values is `commit()`-ed once.
5. `recording.stop()` ends collection; `recording.dump(output)` saves the recording contents to the file.
6. `RecordingFile` reads the file sequentially, **filters by event name**, and uses `getString` and `getLong` to extract fields.
7. `try-with-resources` closes `Recording` and `RecordingFile`; the application leaves no temporary JFR file behind after execution.

**Why use `@Name`?** Consumers often analyze files in a different process without direct references to the Java class `OrderProcessed` that created the event. The event type name is the stable identifier in the recording format.

### 5.4. Compiling and running

Position the terminal in the **parent directory of `src`** and use JDK 17 or newer:

```bash
javac --release 17 -d out --module-source-path src -m com.example.jfrapp
java --module-path out --module com.example.jfrapp/com.example.jfrapp.Main
```

Parameter explanation:

- `--release 17`: compiles targeting Java 17 language and API level.
- `-d out`: writes class files to `out`.
- `--module-source-path src`: locates modules under `src/<module-name>/...`.
- `-m com.example.jfrapp`: selects the module to compile.
- `--module-path out`: tells the launcher where to find compiled modules.
- `--module com.example.jfrapp/com.example.jfrapp.Main`: runs `Main` in the selected module.

**Verified output on OpenJDK with JFR available:**

```text
event=demo.OrderProcessed
orderId=A-100
amount=250
matchingEvents=1
```

If the JVM does not support JFR or the runtime image lacks required components, the program may fail to run as shown or print `JFR unavailable` if that check can execute. The temporary file has a random name that is not printed, so under normal conditions **the four lines above are deterministic output**.

**Verified:** the code was compiled with `javac --release 17`, executed with `java --module-path ... --module ...`, and produced those exact four lines. No `--add-exports`, `--add-opens`, or classpath flags were needed for the public JFR packages.

## 6. Using Real-Time Streaming Consumers Instead of Reading Files

`jdk.jfr.consumer` is not limited to `RecordingFile`. In modern Java, the package also provides *streaming* APIs:

- `RecordingStream`: receives events from the **current JVM**.
- `EventStream`: interface for a JFR event stream, supporting callback attachment and lifecycle management.
- `RecordedEvent` remains the object representing each received event.

An illustrative example registering a callback:

```java
import jdk.jfr.consumer.RecordingStream;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.GarbageCollection");
    stream.onEvent("jdk.GarbageCollection", event ->
            System.out.println(event.getEventType().getName()));
    stream.start(); // Blocks the calling thread until the stream ends.
}
```

This is an **illustrative snippet** that must be placed in an appropriate class and context. `start()` executes synchronously and **can block indefinitely** until the stream closes. In request-serving applications, `startAsync()` is typically used with proper thread management, lifetime control, and `close()`; do not place a blocking `start()` on a request-handling thread.

Additionally, JVM events depend on actual runtime activity and recording configuration, so **you cannot promise that every run will receive exactly one GarbageCollection event**. Do not use GC event counts as fixed-output test assertions.

**Which API to choose?**

| Need | Typically appropriate API |
| --- | --- |
| Emitting application events, creating/configuring recordings | `jdk.jfr.Event`, `jdk.jfr.Recording` |
| Analyzing an already created `.jfr` file (offline) | `jdk.jfr.consumer.RecordingFile` |
| Quickly reading all events from a **small file** | `RecordingFile.readAllEvents(path)` |
| Receiving events from the current JVM while running | `jdk.jfr.consumer.RecordingStream` |
| Integrating continuous monitoring logic | `EventStream` or `RecordingStream` with explicit callbacks/lifecycle |

Whether choosing offline or streaming, manage resource closing, storage limits, and **event data sensitivity**.

## 7. Configuration, Overhead, and Operations

### Enable only the data you need

Recordings can capture many JVM events. Some events generate high volume or incur expensive collection; for custom events, choose genuinely useful payloads. Avoid putting **passwords, tokens, unnecessary identifiers, or sensitive request contents** into JFR.

You can adjust duration thresholds with `withThreshold(Duration...)`, frequencies, and stack traces in event settings. In Section 5's example, we intentionally used `Duration.ZERO` so short events would be recorded; that setting is not necessarily appropriate for every production system.

### Bound recording size

`Recording` provides APIs such as `setMaxAge(Duration)` and `setMaxSize(long)` to limit recorded data volume. When keeping a recording running over a long period, configure a retention policy; otherwise, disk-backed recordings can consume substantial resources.

Do not open a new `Recording` for **every HTTP request** just to emit one small event. Typically, a single monitoring recording serves the application so events across the app write into it. Tools like `jcmd` or dedicated observability agents can manage JFR without embedding the entire recording lifecycle into every business operation.

### Handle JFR files safely

`RecordingFile` can throw `IOException` if a file does not exist, is corrupted, or is not a valid JFR file. **Only open JFR files from trusted sources**, verify read/write permissions, and avoid loading very large files entirely into memory.

If an application writes files for out-of-process tools to analyze, do not delete the file immediately as in the **demo**. The demo uses and deletes a temp file to avoid clutter; real applications should write to a location with proper access controls and retention policies.

### Modular runtime images

In a minimal runtime image, **do not assume all JDK modules are present**. When building a JPMS application, `jdk.jfr` must be present in the resolved module graph. If a Java environment lacks the module, the launcher may report `Module jdk.jfr not found, required by com.example.jfrapp` before `main` runs; in that case, calling `FlightRecorder.isAvailable()` inside the program **never even executes**.

Therefore, verify both:

1. **Module resolution before launch**: does the runtime include module `jdk.jfr`?
2. **JFR availability in the running JVM**: does `FlightRecorder.isAvailable()` return `true`?

These two checks are not the same.

## 8. Common Errors and How to Fix Them

| Error | Cause | Fix |
| --- | --- | --- |
| Writing `requires jdk.jfr.consumer;` | Confusing a package with a module | Use only `requires jdk.jfr;` |
| Importing `jdk.jfr.Event` works, but `RecordingFile` is missing | Missing import or wrong class path | Import `jdk.jfr.consumer.RecordingFile`; do not add another module |
| Application module cannot read `jdk.jfr` | Missing `requires jdk.jfr;` in `module-info.java` | Add the proper directive and recompile |
| `Module jdk.jfr not found` at runtime | Runtime image lacks the JFR module | Use a runtime/JDK with the module or fix the custom image build |
| Custom event missing from file | Event not enabled, recording not started, filtered by threshold, or not committed | `enable(...).withThreshold(Duration.ZERO)`, start before commit, stop/dump in order |
| Assuming `commit()` immediately creates a `.jfr` file | Committing an event is not dumping a recording | Use `Recording.dump(Path)` or configure a destination |
| Consumer reads the first event assuming it is the custom event | File contains multiple event types | Filter using `getEventType().getName()` |
| Calling `getString("amount")` on a `long` field | Mismatched data type | Use `getLong("amount")` matching the schema |
| Using `RecordingFile.readAllEvents` on large files | Can consume excessive memory | Read sequentially with `hasMoreEvents()/readEvent()` |
| Failing to close `Recording`/`RecordingFile` | Holds onto resources unnecessarily | Use try-with-resources |
| Calling `RecordingStream.start()` on a request thread | Synchronous call may block long term | Use `startAsync()` and manage lifecycle properly |
| Putting secrets into event payloads | Recordings may be shared/collected centrally | Minimize sensitive data; enforce permissions and retention |
| Using internal API `jdk.jfr.internal.*` | Not a stable public API | Use the exported `jdk.jfr` and `jdk.jfr.consumer` packages |

## 9. Practice Questions with Answers

**Question 1.** In an application with `module-info.java` that needs both `Recording` and `RecordingFile`, how many `requires` directives are declared?  
**Answer:** One, `requires jdk.jfr;`. Both classes live in two packages of the same `jdk.jfr` module.

**Question 2.** Is `jdk.jfr.consumer` the name of a separate module?  
**Answer:** No. It is a **package** inside the `jdk.jfr` module.

**Question 3.** Why does the demo need `recording.enable(OrderProcessed.class)` before `start()`?  
**Answer:** So the custom event is explicitly enabled by configuration rather than relying on defaults; `withThreshold(Duration.ZERO)` removes the duration threshold for the demo.

**Question 4.** Does `commit()` guarantee a file is created immediately?  
**Answer:** No. It writes the event into the JFR system when enabled; you must manage the recording and call `dump(Path)` or set a destination to create a file.

**Question 5.** When a `.jfr` file contains other JVM events, how do you retrieve `demo.OrderProcessed` events?  
**Answer:** Iterate over `RecordedEvent` instances and filter with `event.getEventType().getName().equals("demo.OrderProcessed")`.

**Question 6.** Why is `RecordedEvent.getString("orderId")` valid while `getString("amount")` is not?  
**Answer:** `orderId` has type `String` while `amount` has type `long`; use the matching typed accessor, e.g., `getLong("amount")`.

**Question 7.** Is `RecordingFile.readAllEvents` appropriate for multi-gigabyte JFR files?  
**Answer:** No. It loads the full list of events into memory; iterate sequentially with `RecordingFile` or use streaming to bound memory usage.

**Question 8.** In a custom JPMS runtime image, can `FlightRecorder.isAvailable()` replace checking that the `jdk.jfr` module exists?  
**Answer:** No. If the module is missing during module resolution, the application fails to launch and cannot execute that method.

**Question 9.** If you want to observe events while the JVM is still running, which consumer API should you use?  
**Answer:** `RecordingStream` and `onEvent(...)` callbacks, combined with clear start/close lifecycle management.

## 10. Takeaways and Official Documentation

**The hallmark of a modular application using JFR properly** is having `requires jdk.jfr;` in `module-info.java`, using `jdk.jfr` to **define/record events**, using `jdk.jfr.consumer` to **read events**, and controlling resources and sensitive data.

- `jdk.jfr` and `jdk.jfr.consumer` are **not two separate modules**.
- `Event.commit()`, `Recording.start()/stop()/dump()`, and `RecordingFile.readEvent()` handle **different stages**.
- Simple examples should use custom events with stable names, clear thresholds, and properly closed resource lifecycles.
- When deploying JPMS apps or minimal runtime images, ensure **module `jdk.jfr` is present** at runtime.
- Treat recording files as potentially sensitive observational data, not harmless text logs.

Official documentation (APIs remain applicable to Java 17+):

- [Oracle Java SE 21 — Module `jdk.jfr`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/module-summary.html): module summary containing both packages.
- [Oracle Java SE 21 — Package `jdk.jfr`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/package-summary.html): events, metadata, recordings, and configuration.
- [Oracle Java SE 21 — Package `jdk.jfr.consumer`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): APIs for reading JFR data.
- [Oracle Java SE 21 — `Recording`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/Recording.html): `enable`, `start`, `stop`, `dump`, and retention limits.
- [Oracle Java SE 21 — `RecordingFile`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): sequential or full-file event reading.
- [Oracle Java SE 21 — `Event`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events and `commit`.
- [Oracle Java SE 21 — `RecordingStream`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): streaming consumer within the current JVM.