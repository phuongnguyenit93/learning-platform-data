# Replacing Configuration via `RecordingStream.setSettings(Map<String,String>)` (Java 14+)

> This lesson belongs to the Java Flight Recorder (JFR) `RecordingStream` group. The focus is that **`setSettings` replaces the entire set of settings**, rather than adding or modifying only a few keys; and how to preserve needed settings when switching configurations even while the stream is running. The API has existed since Java 14 and remains present in Java SE 17/21/26; the examples compile on JDK 17+ without legacy techniques or preview features.

## 1. What Do `RecordingStream` and Settings Control?

`jdk.jfr.consumer.RecordingStream` is an API in the `jdk.jfr` module that lets an application **monitor JFR events from the current JVM** and receive them via `onEvent(...)` callbacks. Those events can be GC, CPU load, method profiling, monitor contention, or custom events emitted by the application.

There are two separate aspects to remember:

- **Recording settings** decide which event types are enabled, recording frequency, thresholds, stack traces, and options supported individually by each event.
- **Event handlers** registered via `onEvent(...)` decide which callback processes an event emitted by the stream. Registering a callback does not automatically enable that event type.

Each JFR setting is represented as **a String–String pair** in `Map<String,String>`. A setting name has the form:

```text
<event-name>#<setting-name> = <setting-value>
```

Example:

```java
Map<String, String> settings = Map.of(
    "jdk.CPULoad#enabled", "true",
    "jdk.CPULoad#period", "1 s",
    "jdk.JavaMonitorEnter#enabled", "false"
);
```

This is an **illustrative snippet** requiring `import java.util.Map;` inside a method. `jdk.CPULoad` and `jdk.JavaMonitorEnter` are standard JFR event names present in common JDKs. Settings such as `enabled`, `period`, and `threshold` should only be applied to events that support them; not every event has `period` or `threshold`.

**The `Map` holds configuration strings**, not a list of callbacks, not a list of all collected events, and not global JVM configuration.

## 2. Exact Contract of `setSettings`

API signature:

```java
void setSettings(Map<String, String> settings)
```

Oracle's JavaDoc defines `setSettings` as **“Replaces all settings for this recording stream”** — meaning it replaces **all** settings of that stream itself.

This has important consequences:

1. A call to `stream.setSettings(newSettings)` establishes a **new settings set** for the stream, rather than appending key–value pairs to the old set.
2. **Explicit settings** present in the previous set yet **absent from the new map** are not automatically preserved.
3. If you want to keep needed settings, you must **build a complete map** including them and pass the entire map to `setSettings`.
4. The replacement set applies only to the **current recording stream**. It does not modify the source `Configuration` on disk, does not reconfigure other recordings, and does not change `onEvent` callbacks.
5. Do not infer that **every event absent from the new map is necessarily disabled**. When no explicit configuration is present, the effective state still depends on event/JFR defaults and setting specs. What is guaranteed by the API contract is that **old entries are not automatically merged**.

### Before and After: Map Illustration

```text
Call 1:
  jdk.CPULoad#enabled    = true
  jdk.CPULoad#period     = 1 s

Call 2:
  jdk.JavaMonitorEnter#enabled   = true
  jdk.JavaMonitorEnter#threshold = 0 ms

After Call 2, the old map is not merged into the new map.
```

Do not think Call 2 acts like `putAll` into Call 1's map. `setSettings` has no parameter indicating “merge” or “patch”; the signature and documentation describe **replacement** only.

## 3. Coding Patterns: Replacing Everything vs. Changing One Setting

### 3.1. Wanting a **Complete Replacement**: Use `setSettings`

```java
stream.setSettings(Map.of(
    "jdk.CPULoad#enabled", "true",
    "jdk.CPULoad#period", "1 s"
));

// Later, switch to a different settings set:
stream.setSettings(Map.of(
    "jdk.JavaMonitorEnter#enabled", "true",
    "jdk.JavaMonitorEnter#threshold", "0 ms"
));
```

This is a snippet inside a method that already has a `RecordingStream stream` variable. The second call **does not inherit** the `jdk.CPULoad#period` entry from the first call. Even though the initial map had `enabled=true`, you should not assume CPULoad remains enabled under the old setting after replacing the set.

**Do not use `setSettings` as a “change a single key” API** if your goal is to preserve all current options.

### 3.2. Wanting to Adjust One Event in the Stream: `enable`/`disable`

`RecordingStream` also provides dedicated methods to change event controls:

```java
stream.enable("jdk.CPULoad")
      .withPeriod(java.time.Duration.ofSeconds(2));
stream.disable("jdk.JavaMonitorEnter");
```

`enable` returns `EventSettings` to further configure properties supported by the event; `disable` is also a dedicated API. This is a readable way to make targeted settings for **one event** without manually building a full map. **Do not call `setSettings` with a small map right afterward expecting all settings created by `enable` to survive.**

Callbacks such as `stream.onEvent("jdk.CPULoad", event -> {...})` belong to the stream's data-handling side; calling `disable` or `setSettings` does not automatically unregister that listener.

### 3.3. Wanting to “Merge Changes” When Only a Replacement API Exists

Because `RecordingStream` does not expose a public getter named `getSettings()` to retrieve all currently active settings, the application should **maintain a configuration map that it manages itself**:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, String> current = new HashMap<>();
current.put("jdk.CPULoad#enabled", "true");
current.put("jdk.CPULoad#period", "1 s");
stream.setSettings(current);

// Create a new desired-state copy:
Map<String, String> next = new HashMap<>(current);
next.put("jdk.CPULoad#period", "2 s");
next.put("jdk.JavaMonitorEnter#enabled", "true");

// Call again with the ENTIRE map, not just the changed keys:
stream.setSettings(next);
current = next;
```

This is an **algorithmic snippet**: imports belong at the top of the file, and statements must sit inside a method with variable `stream`. If you need an immutable configuration across threads, store a snapshot via `Map.copyOf(next)` (only when there are no null keys/values) and synchronize state updates/applications according to your application's strategy.

**Important distinction:** using `new HashMap<>(current)` creates a new Java map and `put`s changes; **`setSettings` itself is still a replacement**. Merging happens in **your code before the call**, not inside the `RecordingStream` API.

## 4. Switching Between JFR `default` and `profile` Configurations

`jdk.jfr.Configuration` represents a named JFR configuration with settings. JDKs typically ship standard `default` and `profile` configurations, which differ in volume, overhead, and types of observed data. Settings can be read via `Configuration.getSettings()`:

```java
import jdk.jfr.Configuration;
import jdk.jfr.consumer.RecordingStream;

Configuration defaultConfig = Configuration.getConfiguration("default");
Configuration profileConfig = Configuration.getConfiguration("profile");

try (RecordingStream stream = new RecordingStream(defaultConfig)) {
    stream.onEvent("jdk.CPULoad", event -> {
        // Process event with RecordedEvent API as needed.
    });
    stream.startAsync();
    Thread.sleep(1_000);
    stream.setSettings(profileConfig.getSettings());
    Thread.sleep(1_000);
}
```

This is a **snippet inside a method with `throws Exception` or handling `IOException`, `ParseException`, `InterruptedException`**; a complete standalone program appears in Section 7.

- The `RecordingStream(defaultConfig)` constructor initializes the stream with the `default` profile's settings.
- `startAsync()` starts asynchronous processing so control code continues running on the calling thread.
- `setSettings(profileConfig.getSettings())` **replaces the entire** settings set of the active stream with the `profile` set; there is no need to close and recreate the stream to switch profiles.
- `Thread.sleep(...)` in the snippet only keeps the program alive to observe the switch; it is **not a synchronization mechanism guaranteeing all events were consumed**.
- `try-with-resources` automatically calls `close()` to free JFR resources after the experiment.

**You can modify a standard profile before applying it** by copying settings into a `HashMap`:

```java
Map<String, String> profileWithExtra =
    new java.util.HashMap<>(profileConfig.getSettings());
profileWithExtra.put("jdk.CPULoad#enabled", "true");
stream.setSettings(profileWithExtra);
```

`Configuration.getSettings()` returns the profile's settings; modifying the returned Map object alone **does not alter the `Configuration` object**. Creating a copy with `HashMap` makes intent clear and avoids assuming the source map is mutable.

### Do Not Confuse a JFR Profile with a Single Setting

A map containing only `"jdk.CPULoad#enabled"` **is not equivalent** to the `default` or `profile` presets, which contain many entries for many events. If you need to keep all preset settings and tweak only one condition, start from the preset's `getSettings()` and add/modify entries before calling `setSettings`.

**Do not call `setSettings(Map.of())` to “restore defaults”.** The contract is to replace the settings set with an empty map; it does not promise to reload `default.jfc`. To return to the preset, explicitly call `setSettings(defaultConfig.getSettings())`.

## 5. Details on Keys and Values in `Map<String,String>`

| Component | Meaning / Example | Notes |
| --- | --- | --- |
| `jdk.CPULoad` | JFR event name | Use a real JFR-supported name; custom events can set it with `@Name` |
| `#enabled` | Enable/disable event, e.g. `"true"`, `"false"` | A setting, not a handler call |
| `#period` | Sampling period, e.g. `"1 s"` | Use only with events that have a period setting |
| `#threshold` | Duration threshold, e.g. `"0 ms"` | Fits events supporting threshold |
| `#stackTrace` | Whether to collect stack traces | Can increase storage and overhead |
| `Map<String,String>` | String keys/values | `setSettings` requires a **non-null** map argument |

You can discover exact event names and supported settings via `jdk.jfr.FlightRecorder.getFlightRecorder().getEventTypes()` and `EventType.getSettingDescriptors()` when dynamic configuration is needed; for duplicate names across class loaders, the `enable(Class)` API or event IDs can avoid ambiguity.

**Do not invent arbitrary settings for an event** and expect them to always take effect. An event like `jdk.CPULoad` may support `period` while another mainly has `threshold`. When implementing, verify on the **actual JDK** and use existing JFR configurations or `EventSettings` to minimize typos.

The passed `Map` is a settings set, **not** an “upsert” command. JavaDoc requires `settings != null`; never call `setSettings(null)`. Keys/values should be valid strings per JFR descriptors (time units, boolean values, event and setting names), and avoid passing untrusted user data into profiling configuration.

## 6. Changing Settings While the Stream Is Running: Effects and Limits

Oracle demonstrates switching `default` to `profile` **after `startAsync()`**, so updating settings while a stream is running is a supported scenario.

However, you must distinguish **changing recording configuration** from **when events reach callbacks**:

1. `setSettings` replaces the settings for recording events; new events can then be produced under the new configuration.
2. JFR writes into buffers and transfers data to the stream asynchronously. The `onEvent` callback can still receive events **recorded before the configuration switch**.
3. There is no guarantee that once `setSettings` returns, every subsequent callback belongs strictly to the “new phase”, or that an exact number of events arrives within a few hundred milliseconds.
4. If precise measurement phase separation is needed, the application must design appropriate timestamp/phase identification and verifiable synchronization contracts, rather than using `Thread.sleep` alone as a “barrier”.
5. The `profile` configuration can collect significantly more data and increase overhead compared to `default`; consider CPU, buffers, storage, event frequency, and security when enabling deep profiling in production.

`setSettings` **does not change** callbacks previously registered via `onEvent` and does not close the stream. Follow the proper `close()` or `try-with-resources` lifecycle. Conversely, seeing no events after a configuration change **does not prove** the listener was removed; the event may simply be disabled, not have occurred, or not have flushed to the stream yet.

## 7. Complete, Deterministic, Verified Java 17+ Example

The following **`RecordingStreamSettingsDemo.java`** runs on HotSpot OpenJDK 24 and uses standard modern APIs. The program builds two disjoint settings sets, calls `setSettings` twice **on the same stream**, and prints **the keys from the maps passed by the application** to avoid confusing them with asynchronous JFR event counts.

```java
import java.util.Map;
import java.util.TreeSet;
import jdk.jfr.consumer.RecordingStream;

public class RecordingStreamSettingsDemo {
    public static void main(String[] args) throws Exception {
        Map<String, String> first = Map.of(
            "jdk.CPULoad#enabled", "true",
            "jdk.CPULoad#period", "1 s"
        );
        Map<String, String> second = Map.of(
            "jdk.JavaMonitorEnter#enabled", "true",
            "jdk.JavaMonitorEnter#threshold", "0 ms"
        );
        try (RecordingStream stream = new RecordingStream()) {
            stream.onEvent("jdk.CPULoad", event -> {});
            stream.onEvent("jdk.JavaMonitorEnter", event -> {});
            stream.setSettings(first);
            stream.startAsync();
            Thread.sleep(350);
            stream.setSettings(second);
            Thread.sleep(350);
            System.out.println("firstKeys=" + new TreeSet<>(first.keySet()));
            System.out.println("secondKeys=" + new TreeSet<>(second.keySet()));
            System.out.println("oldKeyInSecond=" +
                second.containsKey("jdk.CPULoad#enabled"));
            System.out.println("sameStream=true");
        }
    }
}
```

Compile and run (JDK 17+ with `jdk.jfr` module):

```bash
javac -encoding UTF-8 RecordingStreamSettingsDemo.java
java RecordingStreamSettingsDemo
```

**Exact stdout verified on OpenJDK 24**:

```text
firstKeys=[jdk.CPULoad#enabled, jdk.CPULoad#period]
secondKeys=[jdk.JavaMonitorEnter#enabled, jdk.JavaMonitorEnter#threshold]
oldKeyInSecond=false
sameStream=true
```

**Accurate interpretation of the result:**

- `firstKeys` are the two initial `jdk.CPULoad` keys passed by the program to `setSettings(first)`.
- `secondKeys` are the two `jdk.JavaMonitorEnter` keys passed to `setSettings(second)`.
- `oldKeyInSecond=false` confirms **the new map in code** does not contain the `jdk.CPULoad#enabled` entry, because `Map.of(...)` creates two separate maps.
- Per **Oracle's `setSettings` contract**, the second call uses the `second` map as the **replacement settings set** for the stream, without merging with `first`.
- `sameStream=true` is an explicit status label printed by the example showing the code uses the same `stream` variable in both calls; it is **not a runtime measurement of the event stream**.
- The program intentionally uses empty callbacks; it tests the API call path and map contents deterministically, **without** asserting that a specific number of events were captured or dropped.

`Thread.sleep(350)` merely keeps the stream alive long enough to demonstrate switching settings while active. In CI or JFR-restricted container environments, if the JVM does not support Flight Recorder or cannot create a repository, the constructor may fail; this is an **environment requirement**, not a compilation issue. For real business testing, use a JVM that supports JFR.

## 8. Common Mistakes When Using `setSettings`

### Mistake 1 — Thinking the New Map Is a Small Patch

```java
stream.enable("jdk.CPULoad").withPeriod(java.time.Duration.ofSeconds(1));
stream.setSettings(Map.of("jdk.JavaMonitorEnter#enabled", "true"));
```

If the intent was to preserve `jdk.CPULoad` enable/period, this is **wrong in intent**: the final `setSettings` call **replaced the entire** settings set and is not guaranteed to keep the old CPULoad settings. Fix it by constructing the complete desired map and calling `setSettings` once, or using `enable`/`disable` for targeted changes.

### Mistake 2 — Keeping Only Part of a Profile

```java
Configuration profile = Configuration.getConfiguration("profile");
stream.setSettings(Map.of("jdk.CPULoad#enabled", "true"));
```

This does not apply the `profile` configuration. Merely holding a `profile` variable is not enough: you passed a map with only **one** entry. Fix:

```java
Map<String, String> desired =
    new java.util.HashMap<>(profile.getSettings());
desired.put("jdk.CPULoad#enabled", "true");
stream.setSettings(desired);
```

All three snippets in this section are **illustrative code** inside a method with a `stream` variable and corresponding imports; they are not standalone programs.

### Mistake 3 — Thinking an Empty `Map.of()` Means `default.jfc`

```java
stream.setSettings(Map.of());
```

An empty map is **not** defined by the API as a request to load a preset. Use `Configuration.getConfiguration("default").getSettings()` if you want to replace with the exact JFR `default` configuration.

### Mistake 4 — Trying to Measure the Exact Switch Point Using Only `Thread.sleep`

After `setSettings`, previously generated events can still be delivered to callbacks. Do not use a single `sleep(100)` and conclude that every subsequent callback reflects only the new settings set. Tag business events with timestamps/correlation IDs and use a proper measurement approach.

### Mistake 5 — Calling `getSettings()` Thinking It Is a Getter on `RecordingStream`

`Configuration` has `getSettings()`; `jdk.jfr.Recording` also has its own settings getter API. **`RecordingStream` does not expose `getSettings()` in the corresponding JDK 17/26 APIs**. For controlled updates, maintain the desired configuration map in your application, or read from `Configuration` and build a new map as in Section 3.

### Mistake 6 — Confusing Configuration with Callbacks

`stream.onEvent("jdk.CPULoad", consumer)` registers **how to handle** the event. To see events, JFR must also record them and they must actually occur. `setSettings` is the mechanism for configuring **what/how to record**; it does not register or unregister a `consumer`.

### Mistake 7 — Applying Overly Expensive Settings in Production

Enabling too many events, lowering thresholds, or setting overly frequent periods can raise recording cost, data size, and callback processing pressure. Benchmark first, tune `setMaxAge`/`setMaxSize` when appropriate, and protect sensitive data inside recordings. Do not run heavy profiling indefinitely just because settings can be changed dynamically.

## 9. Checklist Before Applying to a Running Service

1. Clarify whether the goal is **replacing the entire settings set** or modifying one event. For the latter, consider `enable()`/`disable()` or merging the map in application code.
2. Ensure the map passed to `setSettings` contains **every entry you want to keep**; do not expect the API to retain old entries automatically.
3. Use valid event name + `#setting` keys and `String` values formatted as expected by JFR on the target JDK.
4. When starting from `default`/`profile`, obtain `Configuration.getSettings()` and edit via a `HashMap` copy if needed.
5. Avoid passing `Map.of()` expecting it to restore a preset; to restore, explicitly pass `defaultConfig.getSettings()`.
6. Configure `onEvent` callbacks separately; do not assume they enable events or that `setSettings` removes listeners.
7. If using `startAsync` and updating settings while running, distinguish events recorded **before** and **after** the change, accounting for buffering.
8. During testing, do not assert an exact event count based on a fixed `sleep`; test settings structure and callback flow separately with proper synchronization.
9. Ensure handling of JFR environment errors, callback exceptions, `close()` lifecycle, and stream cleanup.
10. Monitor CPU overhead, event throughput, repository/buffers, and data-protection policies when switching profiles.
11. Use modern JDK APIs (`jdk.jfr`, JDK 17+) rather than relying on preview docs or obsolete JFR tools.

## Official References

- Oracle Java SE 26 API, `jdk.jfr.consumer.RecordingStream` — `setSettings`: https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- Oracle Java SE 17 API, `RecordingStream` — `enable`, `disable`, `startAsync`, `setSettings`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- Oracle Java SE 17 API, `jdk.jfr.Configuration` — `getConfiguration`, `getSettings`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Configuration.html
- Oracle Java SE 17 API, `jdk.jfr.Recording` — `getSettings` and `setSettings` of a regular recording: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html
- Oracle Java SE 17 API, `EventSettings` — per-event configuration: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/EventSettings.html