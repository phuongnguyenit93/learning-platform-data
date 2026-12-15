# Registering `onEvent` for a Single Type or All Events with `RecordingStream`

## 1. Context: Receiving JFR Events from the Running JVM

**Java Flight Recorder (JFR)** is a mechanism for collecting JVM and application events to observe runtime behavior. `jdk.jfr.consumer.RecordingStream` provides a stream of events recorded from the **current JVM**, allowing you to register handler functions (callbacks) and receive events while the stream runs.

Two overloads to master:

~~~java
void onEvent(String eventName, Consumer<RecordedEvent> action);
void onEvent(Consumer<RecordedEvent> action);
~~~

Both belong to the `jdk.jfr.consumer.EventStream` interface and are implemented by `RecordingStream`.

- **By event type name:** `stream.onEvent("jdk.GarbageCollection", event -> { ... })` invokes that callback only for `RecordedEvent` instances whose **event type name** matches `"jdk.GarbageCollection"`.
- **For all events in the stream:** `stream.onEvent(event -> { ... })` invokes the callback for **every event dispatched by the stream**. “All” here means every **event recorded, available, and reaching this stream**—**not** every event type that could exist in the JVM or every application action.
- You can register **both overloads on the same stream**. An event matching the name can be delivered to **both the named callback and the general callback**. The two callbacks are two independent registrations.

To receive events, **registering a callback is not enough**. The event must be **enabled for recording** (or enabled by configuration), must actually occur and be recorded, and the stream must be started.

Standard structural example:

~~~java
try (var stream = new RecordingStream()) {
    stream.enable("jdk.GarbageCollection");
    stream.onEvent("jdk.GarbageCollection", event -> {
        System.out.println(event.getEventType().getName());
    });
    stream.startAsync();
    // Application operations run while the stream remains active.
}
~~~

This snippet **illustrates structure** and does not guarantee a GC occurs during the stream's lifetime; if the application has no recorded GC, the callback may not run. In the two complete programs below, this lesson uses **custom-defined JFR events** and synchronizes with `CountDownLatch` to verify results clearly.

**Versions:** `RecordingStream` and `EventStream.onEvent(...)` have existed since **Java 14** and remain supported in Java 17, 21, 26, and modern JDKs. Examples compile with **`javac --release 17`**; no deprecated APIs or preview syntax are used.

## 2. Distinguishing the Two `onEvent` Overloads

| Goal | Syntax | When does the callback run? |
| --- | --- | --- |
| Track one JFR type name | `onEvent("lesson.Payment", handler)` | When a dispatched event has type name **`lesson.Payment`** |
| Receive all events dispatched by the stream | `onEvent(handler)` | Every event the stream provides, of any recorded type name |
| Track several known types | Call `onEvent(name, handler)` multiple times for each name | Each callback receives only its registered type |
| Broad observation and custom routing | `onEvent(event -> { String n = event.getEventType().getName(); ... })` | Callback receives all, chooses handling by name |

The **event name** is `event.getEventType().getName()`, which does not necessarily match the simple class name `Payment`. With an annotated event class:

~~~java
@jdk.jfr.Name("lesson.Payment")
static class Payment extends jdk.jfr.Event {
    long amount;
}
~~~

the JFR type name is **`lesson.Payment`**; therefore register:

~~~java
stream.onEvent("lesson.Payment", event -> {
    long value = event.getLong("amount");
    System.out.println(value);
});
~~~

Both snippets are **illustrative code placed inside an appropriate class/method**, not standalone runnable files. Writing `onEvent("Payment", ...)` does not match the event name published in `@Name`. For built-in JDK events, names typically take forms like `jdk.CPULoad`, `jdk.GarbageCollection`, or `jdk.ThreadSleep`.

If you want to **receive only one or a few types**, the Javadoc recommends considering the name-based overload instead of letting a general callback receive every event and filtering manually, because stream-side filtering by name is generally more efficient when event volume is high.

## 3. `enable(...)` Is Completely Different from `onEvent(...)`

This is the most important point when you do not see callbacks being invoked:

- **`stream.enable("lesson.Payment")`** or **`stream.enable(Payment.class)`**: configures **the event type to be allowed for recording**. It does not attach a handler and does not itself emit an event.
- **`stream.onEvent("lesson.Payment", handler)`**: registers an action only for **events with that name** received by the stream. It **does not automatically enable** recording that event type.
- **`stream.onEvent(handler)`**: registers a general action for events arriving at the stream; it does not implicitly enable the entire list of JFR event types in the JVM.
- **`stream.start()`** or **`stream.startAsync()`**: starts recording/consuming and dispatching events to registered callbacks.
- **Event actually recorded**: a custom JFR event must be instantiated and have `commit()` called (or a built-in event must actually occur); threshold, period, and enabled settings can prevent certain events from entering the stream.

Example operation sequence:

~~~text
1. Instantiate RecordingStream
2. Enable event types to monitor with enable(...)
3. Register onEvent("name", handler) or onEvent(handler)
4. Call startAsync() / start()
5. JVM or application records events of enabled types
6. Stream reads events and runs matching callbacks
7. Close stream with close() / try-with-resources
~~~

Do not confuse the two filters:

| Mechanism | Effect |
| --- | --- |
| `enable/disable` and `EventSettings` | Which event types can be **recorded** in the recording |
| `onEvent("name", ...)` | Which callback is **invoked** for events that appeared |
| `onEvent(event -> if (...) ...)` | Receives every event and **filters manually in the callback** |

If an event is disabled or not recorded due to a threshold, adding `onEvent("name", ...)` cannot “rescue” that event. Conversely, an event may still be recorded in the stream even when you only registered a callback by name for a different event.

### Enable by Class or by String Name?

`stream.enable(Payment.class)` is convenient when code has the `Payment extends Event` class. `stream.enable("lesson.Payment")` is convenient when only the event name is known, such as monitoring built-in events. To avoid name mismatches, you can use `Payment.class` when enabling and the name defined by `@Name` when registering the handler.

For ultra-fast events in examples, `stream.enable(Payment.class).withoutThreshold()` ensures the event **is not dropped merely because its duration is shorter than the threshold**. In real applications, thresholds are a useful tool for reducing data and overhead; you should not automatically disable thresholds on every event in production monitoring.

## 4. Runnable Program: One Stream, Two Event Types, Both Named and General Callbacks

Create file **`RecordingStreamOnEventDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class RecordingStreamOnEventDemo {
    @Name("lesson.Payment")
    static class Payment extends Event {
        long amount;
    }

    @Name("lesson.Audit")
    static class Audit extends Event {
        String action;
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger namedPayment = new AtomicInteger();
        AtomicInteger allPayment = new AtomicInteger();
        AtomicInteger allAudit = new AtomicInteger();
        AtomicReference<Throwable> callbackError = new AtomicReference<>();
        CountDownLatch callbacks = new CountDownLatch(3);

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(Payment.class).withoutThreshold();
            stream.enable(Audit.class).withoutThreshold();

            stream.onEvent("lesson.Payment", event -> {
                if (event.getLong("amount") != 450L) {
                    throw new AssertionError("Wrong amount");
                }
                namedPayment.incrementAndGet();
                callbacks.countDown();
            });

            stream.onEvent(event -> {
                String name = event.getEventType().getName();
                if (name.equals("lesson.Payment")) {
                    allPayment.incrementAndGet();
                    callbacks.countDown();
                } else if (name.equals("lesson.Audit")) {
                    allAudit.incrementAndGet();
                    callbacks.countDown();
                }
            });
            stream.onError(callbackError::set);
            stream.startAsync();

            Payment payment = new Payment();
            payment.amount = 450L;
            payment.commit();

            Audit audit = new Audit();
            audit.action = "created";
            audit.commit();

            if (!callbacks.await(12, TimeUnit.SECONDS)) {
                throw new AssertionError("Timed out waiting for events");
            }
            if (callbackError.get() != null) {
                throw new AssertionError("Callback failed", callbackError.get());
            }
            System.out.println("namedPayment=" + namedPayment.get());
            System.out.println("allPayment=" + allPayment.get());
            System.out.println("allAudit=" + allAudit.get());
            System.out.println("bothCallbacksForPayment="
                    + (namedPayment.get() == 1 && allPayment.get() == 1));
        }
    }
}
~~~

Compile and run with JDK 17+ supporting the `jdk.jfr` module:

~~~bash
javac --release 17 -encoding UTF-8 RecordingStreamOnEventDemo.java
java RecordingStreamOnEventDemo
~~~

**Stdout in an actual test run:**

~~~text
namedPayment=1
allPayment=1
allAudit=1
bothCallbacksForPayment=true
~~~

### Milestone Analysis

1. The two classes extending `jdk.jfr.Event` define **two distinct types**: `lesson.Payment` and `lesson.Audit`. `@Name` is the JFR type name used when filtering and querying metadata.
2. The two calls to `enable(Class)` allow recording both types. `withoutThreshold()` ensures short events can still be recorded.
3. The named callback only has:
   `stream.onEvent("lesson.Payment", ...)`.
   It is invoked only for Payment; it accesses the `amount` field via `RecordedEvent.getLong("amount")`.
4. The general callback:
   `stream.onEvent(event -> { ... })`.
   It is invoked for events dispatched by the stream, which may include other built-in events. The example **counts only the two custom names** using `event.getEventType().getName()` to keep stdout deterministic.
5. The Payment event triggers **two callbacks**: one named callback and one general callback. The Audit event enters only the general callback among the two handlers we registered. Hence there are three decrements of `CountDownLatch(3)`.
6. `CountDownLatch.await(12, TimeUnit.SECONDS)` gives asynchronous callbacks a chance to run and fails the test if not enough arrive within the wait window. This is the **example's wait limit**, not a promise that every JVM and system load always emits events within 12 seconds.
7. `AtomicInteger` and `AtomicReference` are used because callbacks execute on a different thread from `main` when calling `startAsync()`. Do not rely on plain `int` variables mutated concurrently without synchronization.
8. `try-with-resources` guarantees calling `close()` upon exiting the block, even on error. The test prints results only after receiving the expected callbacks; it does not use `Thread.sleep(...)` as a guarantee that events were definitely received.

**Do not infer** that every event goes to both callbacks. Only events matching `lesson.Payment` enter the dedicated named callback; the general callback is a separate channel for all events the stream provides.

**Execution constraint:** the program requires a JVM with active JFR and permission to create a repository. When the environment lacks support or blocks Flight Recorder access, constructing `RecordingStream` may fail. That is an environment limitation, not a syntax error.

## 5. Second Program: Registering Only One Event Type, Even Though Another Is Still Recorded

This example proves **choosing a callback does not disable recording other types**. We enable both types, yet register only one named callback for `lesson.Sensor`.

Create file **`RecordingStreamNamedOnlyDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class RecordingStreamNamedOnlyDemo {
    @Name("lesson.Sensor")
    static class Sensor extends Event {
        int temperature;
    }

    @Name("lesson.Debug")
    static class DebugEvent extends Event {
        String detail;
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger selected = new AtomicInteger();
        AtomicInteger lastTemperature = new AtomicInteger();
        CountDownLatch delivered = new CountDownLatch(1);

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(Sensor.class).withoutThreshold();
            stream.enable(DebugEvent.class).withoutThreshold();

            stream.onEvent("lesson.Sensor", event -> {
                lastTemperature.set(event.getInt("temperature"));
                selected.incrementAndGet();
                delivered.countDown();
            });

            stream.startAsync();

            DebugEvent debug = new DebugEvent();
            debug.detail = "ignored";
            debug.commit();

            Sensor sensor = new Sensor();
            sensor.temperature = 24;
            sensor.commit();

            if (!delivered.await(12, TimeUnit.SECONDS)) {
                throw new AssertionError("Sensor event not received");
            }
            System.out.println("selectedCount=" + selected.get());
            System.out.println("lastTemperature=" + lastTemperature.get());
            System.out.println("namedOnly=true");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 RecordingStreamNamedOnlyDemo.java
java RecordingStreamNamedOnlyDemo
~~~

Verified stdout:

~~~text
selectedCount=1
lastTemperature=24
namedOnly=true
~~~

In the example:

- `lesson.Sensor` and `lesson.Debug` are both enabled via `enable(Class)`, and we explicitly call `commit()` for one event of each type.
- There is no `onEvent("lesson.Debug", ...)` or general callback, so the code **does not process Debug**. The Debug event does not trigger the callback meant for Sensor.
- `lastTemperature=24` is read from the **RecordedEvent** inside the callback via `getInt("temperature")`, not directly from the `sensor` object's field in `main`.
- Only one callback was registered, so `selectedCount=1` in the test run.
- The line `namedOnly=true` is a label printed by the program to illustrate the named-callback-only case; it is not an automatic property of `RecordingStream`.

If you want to stop **recording** Debug events, you must use `disable(DebugEvent.class)` or leave that event disabled depending on applied settings; omitting a callback only decides **who processes** the event.

## 6. General Callback: Reading the Type Name and Filtering Intentionally

The overload:

~~~java
stream.onEvent(event -> {
    String name = event.getEventType().getName();
    System.out.println("type=" + name);
});
~~~

registers a callback for **every `RecordedEvent` in the stream**. This is an illustrative snippet inside code that has a `stream` variable, not a standalone program.

When event volume is large, printing every event to the console can create substantial overhead; each event also has different metadata and fields, so you must not assume all of them have an `"amount"` or `"temperature"` field.

Classification pattern:

~~~java
stream.onEvent(event -> {
    String type = event.getEventType().getName();

    if (type.equals("lesson.Payment")) {
        long amount = event.getLong("amount");
        processPaymentAmount(amount);
    } else if (type.equals("lesson.Audit")) {
        String operation = event.getString("action");
        processAuditAction(operation);
    }
});
~~~

This is **illustrative code**, where `processPaymentAmount` and `processAuditAction` are undefined business functions. It demonstrates the idea of reading metadata before accessing type-specific fields.

**Which overload should you choose?**

- If you only need a few known types: **`onEvent(name, action)`** is usually simpler and avoids running a general callback for unrelated events. It can be registered multiple times for different names.
- If you need to count statistics across **all recorded events**, explore event types experimentally, or write a generic collector: **`onEvent(action)`** fits well. When using it to classify events, avoid heavy work inside the callback.
- If you need **both general metrics and type-specific handling**: you can use **both**, but understand that a single event can trigger two independent code paths, easily causing **double counting** if you sum the results of both handlers.

For data inside callbacks, `event.getEventType().getName()` directly identifies the type name. Getters like `getInt("temperature")`, `getLong("amount")`, or `getString("action")` require the corresponding field to actually exist with a compatible type; if missing or mismatched, the program may throw an exception.

## 7. Timing of Registration, Starting, and Stopping the Stream

### `start()` and `startAsync()`

- `stream.start()` runs callback processing on the **calling thread**, and typically **blocks** until the stream ends. If called from `main` without a suitable stream-closing mechanism, the program may keep waiting for events.
- `stream.startAsync()` creates **asynchronous** processing. Callbacks execute on a separate processing thread, so code after `startAsync()` can continue generating events.
- Clear practice: **enable events and register callbacks before starting**, then create or wait for events afterward. This avoids reasoning about events that occurred before handlers were ready.
- `close()` closes and releases stream resources. Use `try (RecordingStream stream = ...) { ... }` so closing is not skipped when exceptions occur.
- `RecordingStream.stop()` is a different API from `close()` and, per documentation, waits for recorded events to be consumed; **do not call `stop()` directly inside an `onEvent` callback**, because it can block indefinitely when the processing thread waits on itself. If you need to stop from a callback, consider using `close()` or signaling the controlling thread.

### Do Not Expect Callbacks to Fire Instantaneously

JFR transfers events in **batches**. There can be latency between `commit()` and callback invocation. Do not write:

~~~java
stream.startAsync();
event.commit();
System.out.println(counter.get()); // not guaranteed to have incremented
~~~

This is **illustrative code with placeholder variables** intentionally demonstrating an asynchronous testing bug. Immediately after `commit()`, the JFR processing thread may not have received the batch yet.

A more reliable approach for tests is using `CountDownLatch` or an equivalent synchronization mechanism with a **timeout**, as in the two complete programs. Do not rely on `Thread.sleep(100)` as a guarantee that events are delivered on time; it produces flaky tests on slow machines or under high load.

### `onError` and Exceptions in Callbacks

`stream.onError(action)` registers an action if an unexpected error occurs inside a callback. Without a handler, the runtime may print a stack trace to stderr. While learning or building a test harness, handle callback errors visibly, such as storing into an `AtomicReference<Throwable>` or logging. Do not assume an exception thrown in an async callback will surface intact on the `main` thread.

**Note:** if a callback throws an exception before decrementing `CountDownLatch`, the test may time out; reporting callback errors clearly helps find the root cause instead of seeing only a timeout.

## 8. `RecordedEvent` Is Stream Data, Not the Original `Event` Object

Two easily confused classes:

| Type | Where is it used? | Meaning |
| --- | --- | --- |
| `jdk.jfr.Event` | Application defines custom events | Create event, populate fields, call `commit()` to record |
| `jdk.jfr.consumer.RecordedEvent` | `onEvent(...)` callback | Consumed record; read metadata and fields via getters |
| `jdk.jfr.EventType` | `event.getEventType()` | Metadata of the event **type**, including name |
| `Consumer<RecordedEvent>` | `onEvent` parameter | Handler function for each dispatched event |

For example: `Payment payment = new Payment(); payment.amount = 450; payment.commit();` on the event-producing side; the handler receives `RecordedEvent event` and uses `event.getLong("amount")` on the consuming side.

An important `EventStream` detail: when **reusing `RecordedEvent` instances** is enabled (`setReuse(true)`), the event object can be reused across subsequent dispatches. In that mode, do not retain a `RecordedEvent` reference after the callback finishes. In the demo programs, handlers read the name and primitive values **right inside the callback**, writing them into `AtomicInteger`; this avoids holding onto the event reference. If you truly need to keep `RecordedEvent` for processing after the callback, consider `setReuse(false)`, memory requirements, and proper thread safety.

## 9. Registering Multiple Handlers, Unregistering, and Performance

`onEvent` can be called multiple times; each call is a new registration. For example:

~~~java
java.util.function.Consumer<jdk.jfr.consumer.RecordedEvent> handler =
        event -> System.out.println(event.getEventType().getName());

stream.onEvent("lesson.Payment", handler);
stream.onEvent(handler);
~~~

This is illustrative code within a scope that has variable `stream`. If one Payment is recorded and dispatched, **the two registrations** above may invoke the same handler twice. That is registration behavior, not the JVM duplicating events.

To remove a callback, `EventStream.remove(Object action)` can unregister the corresponding action. To do so, **keep a reference to the handler object**:

~~~java
boolean removed = stream.remove(handler);
~~~

Remember: `remove(...)` removes the handler; **it does not disable recording the JFR type**. If the same action object was registered multiple times, `remove` removes all registrations of that action per the API docs. Define handler lifecycles clearly to avoid accidental duplicate registrations.

Regarding performance and reliability:

1. **Prefer filtering by name early** if only a small subset of events is needed: `onEvent("name", action)` avoids running a general callback on every event type.
2. **Enable only necessary events:** recorded event volume, thresholds, and metadata can create notable observation overhead.
3. **Callbacks should execute quickly:** if I/O, network calls, or heavy computation is required, consider forwarding needed data to a bounded queue and processing elsewhere.
4. **Thread safety:** with `startAsync()`, callbacks do not run on the main thread; use synchronization primitives like `AtomicInteger`, `CountDownLatch`, or thread-safe collections when sharing state.
5. **Do not rely on relative callback ordering as a business invariant:** events are processed in batches, and flush schedules can affect arrival timing. When ordering or completeness across stream shutdown must be guaranteed, design explicit synchronization.
6. **Check JFR availability:** VMs lacking JFR support, insufficient permissions, or failures creating a repository can cause initialization/execution failures; manage operational errors cleanly.

## 10. Common Mistakes and Fixes

**Mistake 1 — Thinking `onEvent("jdk.CPULoad", ...)` automatically enables CPU Load.**  
False. `onEvent` only registers a callback; if the event is not enabled in the recording, you need `enable("jdk.CPULoad")` or a configuration that already enables it.

**Mistake 2 — Thinking `onEvent(action)` automatically enables all JVM events.**  
False. It receives only **every event currently dispatched in the stream**. Which types are recorded depends on configuration and which events actually occur.

**Mistake 3 — Using the simple class name instead of the JFR name.**  
With `@Name("lesson.Payment")`, the right registration is `onEvent("lesson.Payment", ...)`. If unsure of the name, check the annotation or `event.getEventType().getName()` in a general callback.

**Mistake 4 — Reading a field that does not exist on all event types.**  
A general callback can receive `lesson.Payment`, `lesson.Audit`, or built-in events. Do not unconditionally call `event.getLong("amount")` for every type.

**Mistake 5 — Calling `onEvent(...)` without starting.**  
Successful registration does not start running handlers. You must call `start()` or `startAsync()`.

**Mistake 6 — Committing events before ready to record/receive.**  
If an event occurs before the stream is configured/started, you cannot assume it will appear in the stream. Register and start before creating events in examples.

**Mistake 7 — Testing with a short `sleep` and concluding events were lost.**  
JFR uses batches and asynchronous callback delivery can be delayed. Use a latch/timeout or a synchronization mechanism designed for streams.

**Mistake 8 — Printing/counting twice when using both overloads.**  
An event matching the name can pass through both the named callback **and** the general callback. If both increment the same metric, totals will double-count.

**Mistake 9 — Retaining `RecordedEvent` directly past the callback in reuse mode.**  
When reuse is enabled, the object's contents can change after the callback. Copy needed values or configure reuse appropriately.

**Mistake 10 — Forgetting to close the stream.**  
Use `try-with-resources`; for long-term monitoring, manage the lifecycle explicitly. Do not call `stop()` from the callback itself and cause the stream to wait on itself.

## 11. Project Workflow for Choosing an Overload

| Question | Decision |
| --- | --- |
| Only want to monitor `jdk.GarbageCollection`? | Enable that type if needed, then `onEvent("jdk.GarbageCollection", handler)` |
| Want to monitor `jdk.CPULoad` and `jdk.GarbageCollection` separately? | Two named callbacks, or one general callback with filter branches if justified |
| Want statistics on every event type the stream receives? | `onEvent(handler)` and read `event.getEventType().getName()` |
| Want both general stats and Payment-specific handling? | Combine both overloads, watching out that one event can trigger both |
| Callback never runs? | Check event name, `enable`, threshold, whether the event actually committed, whether stream started and is still open, and callback errors |
| Callback tests flaky? | Create custom events to commit explicitly; use a latch with timeout instead of relying on GC/CPU events appearing |
| Need to reduce overhead? | Enable only needed types, use sensible thresholds, named callbacks, fast processing |
| Need to remove a handler? | Hold the `Consumer<RecordedEvent>` reference and call `remove(handler)` |

## 12. Practice Questions

**Question 1.** What is the difference between `onEvent("lesson.A", handler)` and `onEvent(handler)`?  
**Answer:** The first invokes the handler only for events with type name `lesson.A`; the second invokes the handler for every event dispatched in the stream.

**Question 2.** If you only call `onEvent("lesson.A", handler)` without enabling recording for event A, is the callback guaranteed to run?  
**Answer:** No. The event must be recorded in the recording, actually occur, and be processed by the stream; calling `enable(...)` may be required.

**Question 3.** Can both overloads be used on one `RecordingStream`?  
**Answer:** Yes. When event A matches the name, it can be dispatched to both the named callback and the general callback.

**Question 4.** Does `onEvent(handler)` mean all JFR types in the JVM are enabled for recording?  
**Answer:** No. “All” is scoped to **events already dispatched**, unrelated to enabling recording of other types.

**Question 5.** Can `event.getLong("amount")` be called inside a general callback for all events?  
**Answer:** No. Read a field only after verifying the event's type and schema contain that field with a compatible type.

**Question 6.** Why is testing with `Thread.sleep(100)` after `commit()` unreliable?  
**Answer:** The stream runs asynchronously and events arrive in batches; dispatch timing is not guaranteed within 100 ms. Use a latch with a timeout.

**Question 7.** If you want to use event values after the callback finishes, what must you watch out for?  
**Answer:** `RecordedEvent` instances can be reused depending on configuration; read/copy needed values inside the callback or consider `setReuse(false)`.

**Question 8.** Does `remove(handler)` disable recording that event type?  
**Answer:** No. It only unregisters the callback; enabling/disabling recording belongs to `enable/disable` and event settings.

## Official Java References

- Oracle Java SE 17 — `jdk.jfr.consumer.RecordingStream`, two `onEvent` overloads, `enable`, `startAsync`, and `close`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- Oracle Java SE 17 — `jdk.jfr.consumer.EventStream`, callback rules, `remove`, `setReuse`, `onError`, and event batches: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 26 — `jdk.jfr.consumer.EventStream` (modern API, `onEvent` overloads remain supported): https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 17 — `jdk.jfr.Event`, creating and committing custom events: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Event.html
- Oracle Java SE 17 — `jdk.jfr.consumer.RecordedEvent`, reading fields and metadata: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html
- Oracle Java Flight Recorder API Programmer's Guide — RecordingStream and `onEvent` actions: https://docs.oracle.com/en/java/javase/17/jfapi/