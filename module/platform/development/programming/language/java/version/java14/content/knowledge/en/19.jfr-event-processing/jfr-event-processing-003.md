# Checking Field Existence Before Reading Dynamic JFR Data

## 1. Why Check Fields Before Reading?

In **Java Flight Recorder (JFR)**, events are structured: each event carries an event type name, metadata, and data fields. When processing events from a `.jfr` file or a JFR stream, we typically use `RecordedEvent` (package `jdk.jfr.consumer`) to read data.

For example, an event might carry fields `orderId`, `amount`, and `note`. However, a JFR analysis application does not always control the **schema** of every event type: the file may come from a different JDK, another application version, another plugin, or another event type. Calling a getter for a field that does not exist can throw an exception.

The safe way to read is to **verify the field before accessing it**:

```java
if (event.hasField("orderId")) {
    String id = event.getString("orderId");
    System.out.println(id);
}
```

The snippet above is **illustrative code**, assuming `event` is a valid `RecordedEvent`. The `hasField("orderId")` method only checks whether the field exists according to the event's schema/field path, while `getString(...)` performs the value read.

**Key rule:** *Field existence* does not imply *non-null value*, nor does it automatically guarantee *the data type matches the getter*. A resilient consumer must handle all three concerns.

**Versions:** `RecordedEvent`, `RecordedObject.hasField(...)`, and the getters belong to the JFR API currently supported in Java 17+; this is not Java 14 preview syntax. This lesson uses official APIs and avoids internal/legacy approaches.

## 2. APIs You Need to Know

`RecordedEvent` extends `RecordedObject`. `RecordedObject` itself provides the field-checking and field-reading APIs usable across many JFR recorded objects.

| API | Purpose | What to remember |
| --- | --- | --- |
| `event.hasField(String name)` | Checks whether that field/field path exists | Returns `true`/`false`; does not guarantee reading the value via a getter succeeds |
| `event.getFields()` | Gets the list of `ValueDescriptor` describing the fields | Useful for schema discovery and type checking |
| `event.getValue(String name)` | Gets the value in generic form | Returns a value that may be `null`; throws `IllegalArgumentException` if the field does not exist |
| `event.getString(String name)` | Reads a `String` field | May return `null`; throws `IllegalArgumentException` if the field is missing/wrong type |
| `event.getLong(String name)` | Reads a `long`-compatible integer field | Allows widening of some primitive types to `long`, not all types |
| `event.getDouble(String name)` | Reads a `double`-compatible numeric field | Check schema and conversion rules before use |
| `event.getEventType()` | Gets event type metadata | Use `getName()` to filter event types before reading specific fields |
| `ValueDescriptor.getName()` | Described field name | Matches exact name, case-sensitive |
| `ValueDescriptor.getTypeName()` | Field type name in JFR | Useful for choosing getters and detecting schema changes |
| `ValueDescriptor.getFields()` | Describes subfields of a complex type | Useful when reading nested objects |

`hasField` accepts a **non-null** string field name. Cases like `hasField(null)` are not valid checks: the Javadoc requires `name` to be non-null.

### Do not confuse `getFields()` with the values of each field

`event.getFields()` returns **metadata** (a list of `ValueDescriptor`), not the list of actual values.

```java
for (ValueDescriptor field : event.getFields()) {
    System.out.println(field.getName() + " : " + field.getTypeName());
}
```

This is an illustrative snippet requiring `import jdk.jfr.ValueDescriptor;` and a valid `event` variable. To obtain **values**, you still must use `getValue(name)` or a typed getter such as `getString` or `getLong`. Iterating over metadata does not guarantee that values are non-null.

## 3. Three Easily Confused States: Missing Field, Null Field, Wrong Type

Suppose event `demo.DynamicOrder` has the schema:

| Field | Type | Actual value |
| --- | --- | --- |
| `orderId` | `java.lang.String` | `"ORD-42"` |
| `amount` | `long` | `150` |
| `note` | `java.lang.String` | `null` |
| `discountCode` | *Does not exist* | No data |

These represent four distinct states:

### 3.1. Field genuinely does not exist

```java
boolean exists = event.hasField("discountCode"); // false
```

Attempting to read:

```java
event.getValue("discountCode");
```

will throw `IllegalArgumentException` when the field is absent from the event. This is the basic error that `hasField` helps avoid.

Solution:

```java
String discount = event.hasField("discountCode")
        ? event.getString("discountCode")
        : "not recorded";
```

This is illustrative code assuming `discountCode` is known to be of type `String` **if it exists**. If the schema is not controlled, you should check the **type** before calling `getString`.

### 3.2. Field exists, but its value is `null`

```java
boolean hasNote = event.hasField("note");   // true
Object value = event.getValue("note");      // null
```

This is **not** a "missing field" error. The `note` field is declared in the schema, but this specific event has no value for it. `getString("note")` can also return `null`.

If business logic distinguishes "field absent" from "field has value `null`," separate branches are required:

```java
if (!event.hasField("note")) {
    System.out.println("No note field in schema");
} else {
    String note = event.getString("note");
    if (note == null) {
        System.out.println("Note field exists but its value is null");
    } else {
        System.out.println("Note: " + note);
    }
}
```

### 3.3. Field exists, but getter has the wrong type

```java
boolean hasAmount = event.hasField("amount"); // true
String text = event.getString("amount");       // IllegalArgumentException
```

`amount` has type `long`, not `String`. `hasField("amount") == true` **does not guarantee** `getString("amount")` is valid.

Correct read:

```java
long amount = event.getLong("amount");
```

When working with changing event schemas, check `ValueDescriptor.getTypeName()` first if the getter depends on type. Some numeric getters support **primitive widening** as specified by the API (for example, an `int` can be read via `getLong`); do not assume all numeric types convert automatically.

## 4. Safe Dynamic Data Reading Workflow

A JFR consumer may process multiple event types. Proceed **from the outside in**:

1. **Check the event type name** using `event.getEventType().getName()`. Do not read `orderId` from a GC event or a CPU event.
2. **Check field existence** via `hasField(name)` before accessing.
3. If the schema is not fixed, **inspect metadata types** from `getFields()` / `ValueDescriptor`.
4. Use the **corresponding typed getter**, e.g., `getString` for `String` or `getLong` for `long`.
5. If the field type is a reference type, **check for `null`** after reading.
6. When an optional field is missing, **choose an explicit fallback**: skip, record schema absence, or use an intentional default value.
7. Close `RecordingFile`/`EventStream` according to resource lifecycle; do not rely on callbacks to hold resources indefinitely.

For a field meaningful only to a single event type:

```java
if ("demo.DynamicOrder".equals(event.getEventType().getName())
        && event.hasField("orderId")) {
    String id = event.getString("orderId");
    if (id != null) {
        System.out.println(id);
    }
}
```

This style **does not depend on event order** in the JFR file, which can contain many system as well as application events.

### Checking type with `ValueDescriptor`

```java
ValueDescriptor amountField = event.getFields().stream()
        .filter(field -> field.getName().equals("amount"))
        .findFirst()
        .orElse(null);

if (amountField != null
        && "long".equals(amountField.getTypeName())) {
    long amount = event.getLong("amount");
    System.out.println(amount);
}
```

This is an **illustrative code snippet**; it requires `import jdk.jfr.ValueDescriptor;` and a valid `event`. In examples with a known schema, you can immediately use `getLong("amount")` after `hasField`. With dynamic data sources, checking `getTypeName()` is more useful because events can share a field name with **different types**.

**Note:** Do not attempt to "coerce" JFR types by casting the result of `getValue` if you are uncertain of the schema. An unexpected type can cause `ClassCastException` on the application side. The API's typed getters provide clearer error diagnostics.

## 5. Complete Java 17+ Example: Present, Missing, and Null Fields

This example creates a JFR event, writes it to a `.jfr` file, reads it back, and inspects the actual schema. No external sample recordings or additional libraries are required. Save the entire code as **`DynamicJfrFieldsDemo.java`**.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.ValueDescriptor;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class DynamicJfrFieldsDemo {
    @Name("demo.DynamicOrder")
    static final class DynamicOrder extends Event {
        String orderId;
        long amount;
        String note;
    }

    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("JFR unavailable");
            return;
        }

        Path file = Files.createTempFile("dynamic-jfr-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(DynamicOrder.class)
                         .withThreshold(Duration.ZERO)
                         .withoutStackTrace();
                recording.start();

                DynamicOrder order = new DynamicOrder();
                order.orderId = "ORD-42";
                order.amount = 150L;
                order.note = null;
                order.commit();

                recording.stop();
                recording.dump(file);
            }

            int matched = 0;
            try (RecordingFile recording = new RecordingFile(file)) {
                while (recording.hasMoreEvents()) {
                    RecordedEvent event = recording.readEvent();
                    if (!"demo.DynamicOrder".equals(event.getEventType().getName())) {
                        continue;
                    }
                    matched++;
                    System.out.println("hasOrderId=" + event.hasField("orderId"));
                    System.out.println("hasAmount=" + event.hasField("amount"));
                    System.out.println("hasNote=" + event.hasField("note"));
                    System.out.println("hasDiscount=" + event.hasField("discountCode"));
                    System.out.println("noteIsNull=" + (event.getValue("note") == null));
                    System.out.println("orderId=" + event.getString("orderId"));
                    System.out.println("amount=" + event.getLong("amount"));

                    String typeName = event.getFields().stream()
                            .filter(descriptor -> descriptor.getName().equals("amount"))
                            .findFirst().map(ValueDescriptor::getTypeName)
                            .orElse("missing");
                    System.out.println("amountType=" + typeName);

                    String discount = event.hasField("discountCode")
                            ? event.getString("discountCode")
                            : "not recorded";
                    System.out.println("discount=" + discount);

                    try {
                        event.getValue("discountCode");
                        System.out.println("missingRead=unexpected");
                    } catch (IllegalArgumentException expected) {
                        System.out.println("missingRead=IllegalArgumentException");
                    }

                    try {
                        event.getString("amount");
                        System.out.println("wrongType=unexpected");
                    } catch (IllegalArgumentException expected) {
                        System.out.println("wrongType=IllegalArgumentException");
                    }
                }
            }
            System.out.println("matched=" + matched);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac --release 17 DynamicJfrFieldsDemo.java
java DynamicJfrFieldsDemo
```

**Verified output on OpenJDK with JFR:**

```text
hasOrderId=true
hasAmount=true
hasNote=true
hasDiscount=false
noteIsNull=true
orderId=ORD-42
amount=150
amountType=long
discount=not recorded
missingRead=IllegalArgumentException
wrongType=IllegalArgumentException
matched=1
```

Explanation of each output group:

- `hasOrderId=true`, `hasAmount=true`: both fields exist in the event schema; the consumer can read them using their known types.
- `hasNote=true` along with `noteIsNull=true`: **the field exists, but its reference value is `null`**; the two conditions do not contradict each other.
- `hasDiscount=false`: `discountCode` is **not defined** in this event type, so the fallback `"not recorded"` is chosen.
- `orderId=ORD-42` and `amount=150`: typed getters return actual data; `getLong` fits the `long` field.
- `amountType=long`: `ValueDescriptor` metadata confirms the field type before selecting a getter in a dynamic consumer.
- `missingRead=IllegalArgumentException` and `wrongType=IllegalArgumentException`: demonstrate two errors that production code should **prevent by checking beforehand** rather than catching exceptions as normal control flow.
- `matched=1`: the file contains exactly one custom event recorded in the example; any other JFR event types present were filtered out.

**Why use `try-with-resources`?** `Recording` and `RecordingFile` manage resources and must be closed even on error. `finally` deletes the temporary file so the example leaves no JFR data behind. In a real application, if you need to keep the file for investigation, **do not delete it immediately**; apply appropriate retention and access permission rules instead.

**Why not print all events?** A JFR file can contain JVM events whose count and order vary across runs. The program **filters by `@Name("demo.DynamicOrder")`** so the lesson's output does not depend on unrelated events.

## 6. Nested Fields: Dotted Paths

`RecordedObject` can represent a nested structure. The Javadoc allows specifying **dotted paths** in `hasField` and the getters:

```java
if (event.hasField("eventThread.javaName")) {
    String threadName = event.getString("eventThread.javaName");
    System.out.println(threadName);
}
```

This is **illustrative code**. Exact nested field names depend on the event's schema and the JFR version being read; do not assume every event has `eventThread.javaName`.

For a path such as `outer.inner.value`, you must distinguish:

1. Whether the `outer` field is in the schema.
2. Whether the `inner` subfield exists in the nested structure.
3. That the value of `outer` or `inner` in an event **may be `null`**.
4. Whether the `value` field has a compatible type/value.

According to the API, `hasField("a.b")` can return `false` if a required nested object is `null`. Meanwhile, **directly reading** a nested path containing a `null` component can throw `NullPointerException`. Therefore, checking the path before reading is particularly useful, though it **does not eliminate the need to check the final result itself for null**.

Example using a nested structure present in an event:

```java
if (event.hasField("sampledThread.javaName")) {
    String javaName = event.getString("sampledThread.javaName");
    if (javaName != null) {
        System.out.println(javaName);
    }
}
```

This is illustrative code and **does not claim the application event in section 5 has a `sampledThread` field**. Field names and structures must be discovered via `getFields()` or event type documentation. Do not hardcode a nested path for all events.

## 7. Reading Across Multiple Versions or Multiple Event Types

When processing JFR in practice, a pipeline may read files from multiple JDKs, multiple application versions, or plugins. An event type may **add, rename, or remove fields** across versions. Therefore, consumer logic should be divided:

**Event type identification part**

```java
if (!"demo.DynamicOrder".equals(event.getEventType().getName())) {
    return;
}
```

This is an **illustrative code snippet inside a method handling a single event** (not code placed directly in `main`); `return` exits the single-event handler method, not intending to skip the rest of a recording file in a complete example.

**Required data reading part**

If `orderId` is a required field for business logic to operate, do not silently substitute a default that produces wrong results:

```java
if (!event.hasField("orderId")) {
    throw new IllegalArgumentException("Unsupported JFR schema: no orderId");
}
String orderId = event.getString("orderId");
if (orderId == null) {
    throw new IllegalArgumentException("Invalid event: orderId is null");
}
```

This illustrative snippet clarifies that **depending on business requirements**, a missing field is a schema error to report, rather than always falling back.

**Optional data reading part**

```java
String note = event.hasField("note")
        ? event.getString("note")
        : null;

if (note != null) {
    // Use note if available.
}
```

If logic needs to distinguish "no field" from "field has null value," **do not collapse both into a single null variable** like the abbreviated example above. Keep a separate `hasField` flag or represent the result state with a suitable data type.

### A safer String-reading helper when the schema is not fixed

```java
static String optionalString(RecordedEvent event, String fieldName,
                             String fallback) {
    if (!event.hasField(fieldName)) {
        return fallback;
    }

    boolean isString = event.getFields().stream()
            .anyMatch(descriptor ->
                    descriptor.getName().equals(fieldName)
                    && "java.lang.String".equals(descriptor.getTypeName()));

    if (!isString) {
        return fallback;
    }

    String value = event.getString(fieldName);
    return value != null ? value : fallback;
}
```

This is an **illustrative method** for top-level fields, to be placed in a class with `RecordedEvent` imported; do not use it as-is for dotted nested paths because the `ValueDescriptor` search above only examines **direct field names**. The helper distinguishes **existence + matching type + non-null value** before returning data.

In large systems, establish a consistent fallback policy: classify "optional absent," "required absent," "wrong type," and "null value" separately in schema validation reporting.

## 8. Usage in `RecordingStream` and Callback Handling

For real-time consumers, `jdk.jfr.consumer.RecordingStream` delivers `RecordedEvent` instances to the `onEvent` callback. The field-checking rules **do not change**:

```java
import jdk.jfr.consumer.RecordingStream;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad");
    stream.onEvent("jdk.CPULoad", event -> {
        if (event.hasField("machineTotal")) {
            double load = event.getDouble("machineTotal");
            System.out.println(load);
        }
    });
    stream.startAsync();

    // Perform work to monitor while the stream is alive.
}
```

This is **illustrative code**, to be placed in a suitable method, and does not guarantee receiving a CPU event within a short timeframe. Do not rely on `close()` to assert that all pending callbacks have finished running. If events must be processed in a timely manner, design the run duration, synchronization mechanism, and error handling accordingly.

**Why is `hasField` still needed in streaming?** If a callback processes events from multiple JDKs/sources, or consumer code may encounter differing schemas, field presence still needs verification. However, for a standard event type and a **fixed JDK version**, a typed getter after selecting the exact event type may suffice; you do not necessarily have to re-check a mandatory field everywhere if the code enforces clear schema constraints.

## 9. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Reading every event as the same type | Getter accesses a field absent from other events | Filter `getEventType().getName()` first |
| Calling `getValue("unknown")` hoping for `null` | Missing field throws `IllegalArgumentException` | `hasField` first, or explicit schema-error policy |
| Assuming `hasField(name) == true` means non-null value | Reference values can be `null` | Check the getter's return value |
| Assuming `hasField(name) == true` means any getter works | Getter might have the wrong type | Check `ValueDescriptor.getTypeName()` or know the schema beforehand |
| Using `getString` for `long` | `IllegalArgumentException` | Use the appropriate `getLong` |
| Using `getValue` and casting arbitrarily | Prone to `ClassCastException` | Prefer typed getters and metadata |
| Matching field names with wrong casing | Reported as field missing | Use the exact name published by the schema |
| Using `event.getFields()` as actual values | Yields metadata only, not payload | Call getters by name |
| Reading `a.b.c` when `a` or `a.b` is null | Possible `NullPointerException` | Check nested paths and data |
| Using a helper checking `getFields()` directly for nested paths | Cannot find subfields from top-level list alone | Traverse nested metadata or use `hasField` with path |
| Using a silent fallback for a required field | Masks schema errors and causes corrupt business data | Throw an error / log schema incompatibility |
| Calling `readAllEvents` on an entire large file | May consume excessive memory | Use `RecordingFile` sequentially |
| Logging all JFR payloads indiscriminately | Risks exposing sensitive data | Log only necessary fields, enforce permissions |
| Using `jdk.jfr.internal.*` APIs to read fields | Not a stable public API | Use `jdk.jfr.consumer` |

## 10. Self-Practice and Answers

**Question 1.** `event.hasField("note")` returns `true` but `event.getValue("note")` returns `null`. Is this a missing-field error?  
**Answer:** No. The field exists in the schema; only this event's value is `null`.

**Question 2.** If `event.hasField("discountCode")` is `false`, can you call `getValue("discountCode")` and expect `null`?  
**Answer:** No. The getter will throw `IllegalArgumentException` when the field does not exist.

**Question 3.** `event.hasField("amount")` is `true` for a `long` field. Is `getString("amount")` valid?  
**Answer:** No. The field exists, but the getter has the wrong type; use `getLong("amount")`.

**Question 4.** How do you read the names and types of all top-level fields?  
**Answer:** Iterate over `event.getFields()` and call `ValueDescriptor.getName()` and `ValueDescriptor.getTypeName()`.

**Question 5.** When reading `jdk.CPULoad` events, can you assume every event in the file has `machineTotal`?  
**Answer:** No. A file contains multiple event types; you must filter by event type first, then read the appropriate field.

**Question 6.** `hasField("a.b")` returns `false` when nested object `a` is null. Can you conclude the schema **does not define** `b`?  
**Answer:** Not necessarily. This could be a **null intermediate value**, rather than the subfield being absent from the schema; inspect metadata if you need to tell them apart.

**Question 7.** Why is calling `event.hasField("fieldName")` alone insufficient to read dynamic data safely?  
**Answer:** Because it does not guarantee a compatible type or a non-null value. You must inspect the descriptor and check the read result.

**Question 8.** In a JFR file from multiple application versions, a new field `discountCode` is present only on some events. How should you handle it?  
**Answer:** Check field existence and type before reading; if it is optional use an intentional fallback, and if required report a clear schema error.

## 11. Summary and Official Documentation

**A resilient mental model for reading dynamic events** is:

**Select the right event type → check field existence → verify type if schema is not fixed → read with the appropriate getter → handle null values and business fallbacks.**

Key points to remember:

- `hasField` answers whether **the field is available**, not whether **the field has a non-null value**.
- `getValue` can return null for an **existing field**, yet throw `IllegalArgumentException` if the **field is missing**.
- `getString`, `getLong`, `getDouble`, and other getters have specific **type rules**; they do not automatically convert arbitrary data.
- With dotted nested paths, a null intermediate object can cause checks/reads to behave differently from top-level fields; do not confuse a missing schema with a null value.
- With JFR from multiple JDKs/application versions, **`ValueDescriptor` metadata** is an essential tool for writing compatible consumers.

These are public APIs that **still apply in Java 17+**, without needing internal libraries or legacy workarounds.

Official documentation:

- [Oracle Java SE 17 — `RecordedObject`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `hasField`, `getFields`, `getValue`, typed getters, and nested paths.
- [Oracle Java SE 17 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): recorded event info, `getEventType`, and inherited APIs.
- [Oracle Java SE 17 — `ValueDescriptor`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/ValueDescriptor.html): names, types, and subfields of event data.
- [Oracle Java SE 17 — `RecordingFile`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading JFR files sequentially.
- [Oracle Java SE 17 — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): consuming live events.