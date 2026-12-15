# RecordingStream: Enabling or Disabling JFR Events by Name and by Class (Java 14+)

## 1. The Problem: Receiving Only the JFR Events You Actually Need

**Java Flight Recorder (JFR)** is a mechanism for observing JVM activity via **events**. Events can reflect garbage collection, CPU activity, file access, network communication, or business operations emitted by the application itself. With `jdk.jfr.consumer.RecordingStream`, a Java application can **subscribe to process events recorded in the currently running JVM** without having to read a `.jfr` file after the program ends.

In practice, you usually only want to observe certain event types:

- When investigating performance: receive `jdk.CPULoad` at a specific period.
- When investigating memory impact: receive `jdk.GarbageCollection`.
- When tracking a custom operation: emit the custom event `demo.OrderChecked`.
- When an event type is no longer needed: **disable recording that type in the stream** to avoid capturing useless extra data.

`RecordingStream` provides **four main overloads** for this need:

```java
EventSettings enable(String name);
EventSettings enable(Class<? extends Event> eventClass);

EventSettings disable(String name);
EventSettings disable(Class<? extends Event> eventClass);
```

These are **abbreviated API signatures for explanation**, not a standalone Java class. The methods belong to `RecordingStream`; `Event` and `EventSettings` belong to `jdk.jfr`.

**Lesson objectives:** choose accurately between **event name (`String`)** and **event class (`Class<? extends Event>`)**, understand enabling/disabling within the stream's scope, coordinate with `onEvent`/`startAsync`, test a real event, and avoid false conclusions about buffered events or same-named classes.

### Versions and Current Applicability

`RecordingStream` has been available since **Java 14** and remains supported in modern JDKs. The usage in this lesson is an **official API**, not a preview feature. The examples can be compiled with **Java 17+**; `--enable-preview` is not required. The API belongs to the **`jdk.jfr` module**, not `java.base`. Run on a JDK/JVM distribution **with JFR support**; if the runtime lacks JFR or cannot create a JFR repository, the constructor may throw `IllegalStateException`.

## 2. Understanding Three Separate Stages: Recording Configuration, Event Emission, and Callback Delivery

A custom event can be emitted with `Event.commit()`, but that does not mean every `RecordingStream` will receive it. The mental model is:

```text
Code emits event (Event.commit)
          |
          v
JFR runtime checks active recording/event settings
          |
          +--- event type disabled / threshold not met
          |        -> no event recorded for this stream
          |
          +--- event recorded
                   |
                   v
         RecordingStream reads recorded events
                   |
                   v
         onEvent(...) selects matching callback by name
                   |
                   v
            Consumer<RecordedEvent>
```

**Enabling/disabling and registering callbacks are two different things**:

- `stream.enable(...)`: configures a JFR event type to **be recorded** for the recording managed by the stream.
- `stream.disable(...)`: configures that event type to **no longer be recorded** for that recording.
- `stream.onEvent(name, handler)`: registers a **processing action** when the stream reads an event with a matching name.
- `stream.start()` or `stream.startAsync()`: begins **consuming** events from the recording.
- `stream.close()`: releases resources; use `try-with-resources` to close even if an exception occurs.

Calling `enable` alone **does not print events automatically**; calling `onEvent` alone **does not automatically enable a disabled event**. An example that both emits and observes a custom event needs **enable**, **onEvent**, **start**, and code that **commits the event**.

## 3. Enabling/Disabling by Name: `enable(String)` and `disable(String)`

Some built-in JVM events have names such as:

- `jdk.CPULoad`: CPU load event.
- `jdk.GarbageCollection`: GC event.
- `jdk.FileRead`, `jdk.FileWrite`: related I/O operations.

Use a name when the code only knows the event as a string, especially for **built-in JDK events** or systems configured via lists of names.

```java
// Snippet inside try (RecordingStream stream = new RecordingStream()).
stream.enable("jdk.GarbageCollection");
stream.enable("jdk.CPULoad")
      .withPeriod(java.time.Duration.ofSeconds(1));

stream.onEvent("jdk.CPULoad", event -> {
    System.out.println(event.getEventType().getName());
});

stream.startAsync();
// ... application does work ...
// When you no longer want to record more CPULoad for this recording:
stream.disable("jdk.CPULoad");
```

This snippet is **not a standalone program** and does not promise to print events within a fixed interval; the JVM must emit events, the stream must be active, and the consumer must receive them. Configuration changes after `startAsync()` may take time to take effect; events previously committed or sitting in buffers may still reach the callback after calling `disable`.

### Where Does an Event's Name Come From?

For custom events:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;

@Name("demo.OrderChecked")
class OrderChecked extends Event {
    public String orderId;
}
```

The `@Name` annotation declares the event name **`demo.OrderChecked`**. If `@Name` is omitted, JFR derives a name from the class, but **you should assign an explicit, stable name** when using the name as a contract in config, dashboards, or handlers.

You can query the actual name instead of guessing:

```java
String eventName = jdk.jfr.EventType
        .getEventType(OrderChecked.class).getName();
```

The above is a snippet placed after declaring `OrderChecked`. It avoids typos or name mismatches when the class is moved to another package.

### Subtlety: A Name Might Not Identify Only One Class

By API contract, if **multiple events share the same name**, such as classes loaded by **different class loaders**, `enable(String name)` and `disable(String name)` apply to **all event types with a matching name** within the relevant recording scope. Thus:

- `enable("demo.OrderChecked")` can enable multiple same-named event types.
- `disable("demo.OrderChecked")` can disable multiple same-named event types.
- If you must distinguish one exact **specific JFR event class**, prefer the overload accepting `Class`.
- The API also accepts **a string representation of an event type ID** to target a specific event type when only that identifier is available; do not confuse a type ID with a human-friendly name.

This is why **enabling/disabling by name** is very convenient for observing JDK events, yet can be broader than intended in complex plugin/class-loader systems.

## 4. Enabling/Disabling by Class: `enable(Class)` and `disable(Class)`

When the application already has a class extending `jdk.jfr.Event`, using `Class` makes configuration clear and type-safe:

```java
// Snippet inside try-with-resources with variable stream.
stream.enable(OrderChecked.class).withoutThreshold();

// ... need to stop recording events of this class ...
stream.disable(OrderChecked.class);

// ... re-enable if continued monitoring is needed ...
stream.enable(OrderChecked.class).withoutThreshold();
```

Points to remember:

1. The parameter has type `Class<? extends Event>`: the compiler ensures the passed class relates to `Event`, not just any arbitrary class.
2. `enable(Class)` / `disable(Class)` targets the **specific event class**, not all classes that happen to share the same `@Name`.
3. The passed class must be a valid, **non-abstract** event class. The API may throw `IllegalArgumentException` if given an abstract class or a class not extending `Event` via raw/unchecked code.
4. `null` is invalid. If the class/name comes from configuration or reflection, validate the input before passing it to the API.
5. This enables/disables **one event type** for the stream, not `close()` or disabling all of JFR in the JVM.

### When to Choose Name, When to Choose Class?

| Criterion | `enable/disable(String)` | `enable/disable(Class<? extends Event>)` |
| --- | --- | --- |
| Event known via text configuration | Very suitable | Requires resolving the class |
| Built-in events like `jdk.CPULoad` | Usually use name | Typically no public `Event` class to pass |
| Custom event defined by application | Can use `@Name` string | Suitable when a class reference is available |
| Multiple events with same name from different class loaders | May affect all of them | Targets the exact passed class |
| Typos in name | Can cause config to miss the intended event | Compiler checks class reference |
| Combines with `EventSettings` | Yes | Yes |
| Automatically receives callbacks | No | No; still requires `onEvent` and start |

**Common ground:** both overloads are **RecordingStream configuration APIs**, not a global switch for all recordings and not a replacement for registering event callbacks.

## 5. Both Enable and Disable Return `EventSettings`

The method signature is not `void` or `boolean`; all four overloads return **`jdk.jfr.EventSettings`**. This object lets you **chain further settings** for the event type, for example:

```java
stream.enable("jdk.CPULoad")
      .withPeriod(java.time.Duration.ofSeconds(1));

stream.enable(OrderChecked.class)
      .withoutThreshold()
      .withoutStackTrace();
```

With `withPeriod`, you choose the interval for a **periodic event type** like `jdk.CPULoad`. With `withoutThreshold`, you request not dropping events based on a duration threshold; this fits very short custom business events. `withoutStackTrace` reduces stack trace data when unnecessary. Which settings are supported and their exact meanings depend on the **event type**.

**Do not interpret the returned `EventSettings` as “the event has been received”.** It is a configuration object, not a `RecordedEvent` and not a success/failure status of a callback.

Example of a conceptual mistake:

```java
// Wrong type expectation:
// boolean enabled = stream.enable(OrderChecked.class);

// Correct: receive the configuration object.
jdk.jfr.EventSettings settings =
        stream.enable(OrderChecked.class);
```

`disable(...)` also returns `EventSettings`, **not `false`** when disabling. To verify an event is actually received by the stream, you need a consumer like `onEvent` and must check that the event flow occurs under appropriate runtime conditions.

### Related Settings

| Configuration | Example | Meaning |
| --- | --- | --- |
| No duration threshold | `withoutThreshold()` | Do not drop events just for being shorter than a threshold |
| Set threshold | `withThreshold(Duration.ofMillis(10))` | Record only events whose duration meets the threshold per event semantics |
| Event period | `withPeriod(Duration.ofSeconds(1))` | Applies to periodic events that support period |
| Disable stack trace | `withoutStackTrace()` | Do not store stack traces for the event in this setting |
| Enable stack trace | `withStackTrace()` | Requests storing stack traces, incurs overhead |
| General setting | `with("enabled", "true")` | Uses a setting name/value pair per JFR contract |

Use only the settings that are necessary and valid for the event type. Enabling many high-frequency events or detailed stack traces can incur CPU, memory, storage, and callback-processing costs.

## 6. Complete Java 17+ Example: Toggling Configuration by Name/Class and Receiving a Real Event

To build a verification test independent of each machine's GC count or CPU event cadence, we create a **custom event** and use `CountDownLatch` to wait for the callback within a finite deadline.

Create file **`JfrEventToggleDemo.java`**:

```java
import jdk.jfr.Event;
import jdk.jfr.EventSettings;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class JfrEventToggleDemo {
    @Name("demo.OrderChecked")
    @Label("Order checked")
    public static class OrderChecked extends Event {
        @Label("Order ID")
        public String orderId;
    }

    public static void main(String[] args)
            throws InterruptedException {
        String name = EventType
                .getEventType(OrderChecked.class).getName();

        CountDownLatch received = new CountDownLatch(1);
        AtomicReference<String> observed = new AtomicReference<>();
        AtomicReference<Throwable> error = new AtomicReference<>();

        try (RecordingStream stream = new RecordingStream()) {
            // Both enable/disable forms return EventSettings.
            EventSettings byClass = stream.enable(OrderChecked.class)
                    .withoutThreshold();
            EventSettings offByName = stream.disable(name);
            EventSettings byName = stream.enable(name).withoutThreshold();
            EventSettings offByClass = stream.disable(OrderChecked.class);

            // Final configuration state: enable the specific event class.
            stream.enable(OrderChecked.class).withoutThreshold();

            if (byClass == null || offByName == null
                    || byName == null || offByClass == null) {
                throw new AssertionError("Missing EventSettings");
            }

            // Register handler before starting the stream.
            stream.onEvent(name, event -> {
                if ("ORDER-42".equals(event.getString("orderId"))) {
                    observed.set(event.getString("orderId"));
                    received.countDown();
                }
            });
            stream.onError(error::set);
            stream.startAsync();

            // Wait for JFR to deliver the event with a time bound.
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(12);
            while (received.getCount() != 0
                    && System.nanoTime() < deadline) {
                OrderChecked event = new OrderChecked();
                event.orderId = "ORDER-42";
                event.commit();
                received.await(300, TimeUnit.MILLISECONDS);
            }

            if (error.get() != null) {
                throw new AssertionError(
                        "Recording stream failed", error.get());
            }
            if (received.getCount() != 0) {
                throw new AssertionError(
                        "Event not observed before timeout");
            }

            System.out.println("eventName=" + name);
            System.out.println("settingsReturned=true");
            System.out.println("received=" + observed.get());
            System.out.println("byClassAndName=true");
        }
    }
}
```

**Compile and run** on a JDK 17+ build that supports JFR:

```bash
javac --release 17 -encoding UTF-8 JfrEventToggleDemo.java
java JfrEventToggleDemo
```

**Output when passing in a test environment with JFR:**

```text
eventName=demo.OrderChecked
settingsReturned=true
received=ORDER-42
byClassAndName=true
```

The program was tested with `javac --release 17` and `java` in an environment with JFR. **The output contains those lines only when assertions succeed**; if the runtime lacks JFR support or the stream does not receive the event before timeout, the program throws an exception instead of pretending to succeed. JFR callback arrival timing may differ across machines and under heavy load.

### 6.1. Why Read the Name via `EventType`?

`EventType.getEventType(OrderChecked.class).getName()` returns the **actual JFR event name** based on `@Name("demo.OrderChecked")`. This guarantees the exact same `String` is used in:

- `stream.disable(name)`;
- `stream.enable(name)`;
- `stream.onEvent(name, handler)`.

If you accidentally type `"demo.OrderCheck"` instead of `"demo.OrderChecked"`, the handler will not receive the event as expected. Using `EventType` or a centrally managed name constant reduces typos.

### 6.2. Enable/Disable Sequence in the Example

The code sequentially calls:

1. `enable(OrderChecked.class)`: enable **by class**.
2. `disable(name)`: disable **by name**.
3. `enable(name)`: re-enable **by name**.
4. `disable(OrderChecked.class)`: disable **by class**.
5. `enable(OrderChecked.class)`: re-enable **by class** to prepare for receiving the event.

All of these operations are performed **before `startAsync()`**. The goal is to clearly demonstrate each overload without depending on configuration update latency while the stream is running. **The final configuration** enables the custom event.

The variables `byClass`, `offByName`, `byName`, and `offByClass` all have type `EventSettings` and are non-null. That confirms the API returns a configuration object, **not that an event was already received**.

### 6.3. Why Have `onEvent` and a Bounded Loop?

`stream.onEvent(name, handler)` registers a callback only for events named `demo.OrderChecked`. The callback reads the `orderId` data field using `RecordedEvent.getString("orderId")`, stores the received value, and decrements `CountDownLatch`.

`startAsync()` runs stream processing on a separate thread so the `main` thread can keep creating and calling `commit()` on events. The loop creates events with the same `orderId` until one event is received or **12 seconds** elapse. It does not assume JFR flushes immediately after a single commit.

`AtomicReference` and `CountDownLatch` safely pass results between the callback thread and the main thread. `onError(error::set)` captures errors arising during stream processing so the main thread can check them.

Upon receiving an event, the program prints `received=ORDER-42`. It **does not claim that only a single event was committed**: the loop may commit multiple events before the consumer observes the first one; this is normal with asynchronous processing.

### 6.4. Why Use `try-with-resources`?

`RecordingStream` implements `AutoCloseable`. The block:

```java
try (RecordingStream stream = new RecordingStream()) {
    // enable, onEvent, startAsync, ...
}
```

ensures `close()` is called even if an `AssertionError`/exception occurs inside the body. It prevents the stream from running indefinitely once the program or test case finishes.

## 7. Enabling/Disabling While the Stream Is Running: Understanding Asynchrony

Long-running monitoring applications may need to change configuration while the stream is still active:

```java
// Illustrative snippet; placed in a block that already has RecordingStream stream.
// Assumes callbacks are registered and stream.startAsync() was called.
stream.disable(OrderChecked.class);

// ... some time later, need to observe the event again ...
stream.enable(OrderChecked.class).withoutThreshold();
```

These calls change the **event settings** of a live stream. However, `disable(...)` should not be treated as an “absolute cutoff valve” that stops every callback at the exact nanosecond of the call:

- **Events already recorded/committed** prior to disabling may still sit in buffers and be dispatched later.
- Updating configuration across the recording, producer, and consumer can have **observable latency**.
- If **another recording** in the same JVM still enables that event type, calling `Event.isEnabled()` on the producer may reflect the combined state of the JVM rather than the state of a single `RecordingStream`.
- If you want to test “no events received after disable”, you must design synchronization tests with clear time-boundary semantics; **do not merely `sleep(100)` and assert the count did not change**.

Therefore, when you need **exact enable/disable configuration** in time-independent code, configuring before `startAsync()` as in the complete example is easiest to test. When dynamic toggling is needed, monitor by time intervals and accept the possibility of “late-arriving” buffered events.

## 8. `disable` Is Not `remove`, `close`, or `stop`

The following APIs play different roles:

| API | What does it change? |
| --- | --- |
| `stream.disable(name)` / `stream.disable(EventClass.class)` | Disables recording the corresponding **event type** for the stream's recording |
| `stream.onEvent(name, action)` | Registers a callback to receive events with a matching name |
| `stream.remove(action)` | Removes a previously registered action (per `EventStream` contract) |
| `stream.close()` | Closes the stream and releases resources |
| `stream.startAsync()` | Starts event consumption on another thread |
| `stream.setSettings(map)` | Replaces **the entire** settings map of the recording with the supplied configuration |

**Example:** If you disable `demo.OrderChecked` and then re-enable it without registering a callback, the stream still will not know what action to run when an event arrives. Conversely, a callback may stay registered after `disable`, yet will not receive **new events recorded by that stream while disabled**, except data already recorded/buffered before the change.

`setSettings(Map<String,String>)` is an API that replaces **all** settings, not “just add one event”. Thus, if you call it after several `enable/disable` calls, do not assume all previous settings remain intact.

**Version note:** `RecordingStream` adds some methods in newer JDK releases, but this lesson focuses on APIs **already available and usable on Java 17**. For lifecycle management, `try-with-resources`/`close()` is sufficient and consistent across examples.

## 9. Issues with Event Names, Class Loaders, IDs, and JVM Scope

### 9.1. Name Differs from `Class.getSimpleName()`

A JFR event name is not simply the short class name:

```java
@Name("demo.OrderChecked")
public static class OrderChecked extends Event { /* ... */ }
```

`OrderChecked.class.getSimpleName()` is `OrderChecked`, whereas the JFR name is `demo.OrderChecked`. Use `EventType.getEventType(OrderChecked.class).getName()` or the explicitly declared name.

### 9.2. Duplicate Event Names Across Class Loaders

In plugin systems or dynamic class-loading setups, two `Event` classes might be registered with the same name. In that case:

- `enable(name)` and `disable(name)` select **all event types with that name** per the API contract.
- `enable(theClass)` and `disable(theClass)` target the **specific class**.
- If you only have a type ID rather than a `Class` reference, the API allows passing the string form of the **event type ID** to target a specific type.

**Do not equate** “right name” with “guaranteed single class”. When choosing an event type risks affecting multiple plugins, use a `Class` reference or a reliable event type ID.

### 9.3. RecordingStream Only Receives Events from the Current JVM

By contract, `RecordingStream` consumes events from the **current JVM**. It does not automatically connect to another JVM over the network; do not confuse it with remote JFR monitoring solutions. Monitoring multiple processes/JVMs requires a corresponding architecture outside the scope of a local `RecordingStream`.

### 9.4. One Stream's State Differs from “JVM-Wide” State

A JVM can have multiple recordings. If stream A disables an event while recording B still enables it, the producer may continue recording the event for B. Therefore `event.isEnabled()` or JVM-wide stats do not necessarily prove whether **stream A enabled or disabled it**. Test on the consumer/recording you manage and understand the effect of concurrent recordings.

## 10. Choosing Parameters and Overhead When Enabling Events

When enabling many JFR events, we are asking the system to **record more data**, which can consume additional resources. Common considerations:

1. **Enable only the event types needed for investigation.** Periodic `jdk.CPULoad` may fit load charts, whereas tracing every `FileRead`/`FileWrite` in an I/O-heavy app can generate massive event volume.
2. **Use reasonable thresholds** for duration events to ignore very short operations not needing analysis. `withoutThreshold()` is helpful for demos or when every event must be seen, but can increase actual event volume.
3. **Consider stack traces.** `withStackTrace()` helps locate where behavior originates, yet increases collection cost and data size.
4. **Choose a period for periodic events** when supported by that event type, avoiding excessively frequent intervals just because you can.
5. **Bound retained data.** For long-running streams, check `setMaxAge(Duration)` and `setMaxSize(long)` to keep on-disk data from growing unbounded.
6. **Avoid heavy work in callbacks.** Callbacks run in the event-consumption pipeline; performing I/O, network calls, or heavy analysis there can degrade event delivery speed. You can forward data to a bounded queue for separate consumption, along with a drop policy.
7. **Do not log secrets or PII** in custom event fields. JFR events can be saved and inspected with other diagnostic tools, so consider payload sensitivity.
8. **Close the stream** at the end of a task, test, or application lifecycle.

Choosing between **enabling by name** and **enabling by class** affects *which target is selected*; thresholds, stack traces, periods, and retention affect *how much data is collected*.

## 11. Common Mistakes and Fixes

| Mistake or Misconception | Issue | Correct Approach |
| --- | --- | --- |
| Calling only `onEvent(name, callback)` and waiting for events | Callback does not automatically enable a disabled event type | Call `enable(name/class)` and start the stream |
| Calling only `enable` and waiting for the console to print events | No callback registered or consumer started | Register `onEvent` and call `start/startAsync` |
| Assuming `enable` returns `boolean` | API actually returns `EventSettings` | Use the object to configure further; test events with a consumer |
| Assuming `disable` closes the stream | It only disables one event type | Use `close()` to end the stream |
| Using `OrderChecked.class.getSimpleName()` to look up the event | JFR name may be `demo.OrderChecked` | Use `@Name`/`EventType.getName()` |
| Selecting by name when multiple class loaders share an event name | May affect multiple event types | Choose `Class` or type ID |
| Passing a non-`Event` class via raw reflection | Invalid per API, may throw exception | Keep generic type `Class<? extends Event>` |
| Changing config after `startAsync` and expecting callbacks to stop immediately | Old events may still be in buffers | Design time boundaries and test async behavior properly |
| Seeing `Event.isEnabled() == true` and inferring stream A alone enabled it | Another recording may enable the same event | Check status on the right recording/consumer |
| Enabling `jdk.CPULoad` and expecting an event immediately | Periodic events depend on time and runtime | Configure period, allow time to emit, handle timeout |
| Forgetting `withoutThreshold` when expecting ultra-short events | Events may fall below threshold | Pick an appropriate threshold and test on a real runtime |
| Using `setSettings` thinking it only adds one setting | It can replace existing configuration | Build the full map or use targeted `enable/disable` |
| Not closing the stream in workers/tests | Resource leaks, prolonged background processing | Use `try-with-resources` |
| Using events containing passwords/tokens for debugging | Sensitive data can be written into JFR | Collect only truly necessary fields |

## 12. Project Adoption Workflow

When adding an event type to a JVM observability system:

1. **Identify the event source.** Is it a JDK event like `jdk.CPULoad` or a custom event extending `jdk.jfr.Event`?
2. **Choose the right identifier.** If the class is in code, use `EventClass.class`; if only the name comes from config, use `String`. Check for potential name collisions in apps with plugins/class loaders.
3. **Define the stream lifecycle.** Use `try-with-resources` or manage `close()` at service shutdown.
4. **Enable purposefully.** Call `enable(...)`; add threshold, period, or stack trace only if required and supported by the event.
5. **Register callbacks with the exact name.** Ensure `onEvent` matches the event to be emitted and happens before start.
6. **Start receiving events.** Use `start()` when you want to block the current thread; `startAsync()` when the app must continue other work.
7. **Verify received data.** For custom events, emit `Event.commit()` and use a latch/timeout in tests; do not guess flush timing.
8. **Disable when no longer needed.** Use `disable(name/class)` for the right type, accepting that buffered events may still be dispatched.
9. **Monitor cost.** Limit retention and keep callbacks lean; disable overly expensive event groups.
10. **Check JVM permissions/capabilities.** If creating `RecordingStream` fails due to missing JFR support or repository access, report a clear environment error instead of blaming `enable`.

### Self-Check Exercises

**1. How do name and class differ when enabling an event?** By name can enable all event types sharing that name; by class targets only the passed event class.

**2. Does calling `stream.disable("demo.OrderChecked")` remove the `onEvent("demo.OrderChecked", ...)` callback?** No. It adjusts event recording, without unregistering existing actions.

**3. Why cannot `stream.enable(OrderChecked.class)` be assigned to a `boolean`?** Because the API returns `EventSettings`, used for additional configuration.

**4. Does re-enabling an event after `startAsync()` take effect instantaneously at every callback?** It cannot be treated as an instantaneous absolute boundary; already-recorded/buffered events and asynchronous processing must be accounted for.

**5. What is the benefit of `EventType.getEventType(...).getName()`?** It retrieves the exact event name declared to JFR, avoiding guessing from class or package names.

**6. When should you use `withoutThreshold()`?** When you want even short events to be recorded; keep in mind this can increase data volume to process.

**7. Why does `event.isEnabled()` not always reflect a single `RecordingStream`?** Because a JVM can have multiple recordings enabling the same event type; producer state can be affected by those recordings.

## 13. Current Official Documentation

- [Oracle Java 25 API — RecordingStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): four `enable/disable` overloads, event recording, callbacks, and stream lifecycle.
- [Oracle Java 17 API — RecordingStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): cross-reference for APIs usable with JDK 17.
- [Oracle Java 25 API — EventSettings](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withThreshold`, `withoutThreshold`, `withPeriod`, `withStackTrace`, and `withoutStackTrace`.
- [Oracle Java 25 API — EventType](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventType.html): querying event type names and identifiers.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): JFR streaming foundation added in Java 14.

**Takeaway:** `RecordingStream.enable(String/Class)` and `disable(String/Class)` are how you **enable or disable recording a JFR event type** in a stream by **name** or **class**. All four return `EventSettings`; handling events requires `onEvent` and `start/startAsync`. Pick the right event scope, test asynchronously, bound overhead, and always close the stream when done.