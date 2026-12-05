# Converting the Result to a String

## 1. Why convert StringBuilder to String?

`StringBuilder` is suitable when a program needs to build text across multiple `append()`, `insert()`, `delete()`, or `replace()` operations. This object can mutate content in place, avoiding creating a new string for each concatenation.

`StringBuilder` was added in Java 5 and remains the standard API used in modern Java. This lesson focuses on how to export builder content into a String and choosing the right time to perform the conversion.

After building is complete, many APIs or business components need to receive a stable `String`: returning a result from a method, storing in an immutable model, using as a key, passing to an API that only accepts String, or writing into a format requiring String.

The standard method to convert the current content of StringBuilder into a String is:

```java
String result = builder.toString();
```

This is the transition step from a still-mutable data region to an immutable string value. It should be performed at the boundary where the application needs a String, instead of converting after every append.

## 2. toString() creates a String representation of the current content

`StringBuilder.toString()` returns a String representing the character sequence currently in the builder at the time of the call.

```java
StringBuilder builder = new StringBuilder();
builder.append("Java");
builder.append(" ");
builder.append("modern");

String result = builder.toString();

System.out.println(result); // Java modern
```

The result has type `String`, so it can be assigned to a String variable, returned from a method, or passed to an API accepting String.

Key points about semantics:

- The resulting String is not a view that changes along with the builder.
- Subsequent changes to the builder do not change the received String.
- The builder can still continue to be edited independently.
- Content is preserved as the character sequence at the time of conversion.

There is no need to call another String constructor after `toString()`. The result is already a String.

## 3. The resulting String is an immutable snapshot

The following example shows that the builder and the resulting String have independent content lifecycles:

```java
StringBuilder builder = new StringBuilder("draft");

String snapshot = builder.toString();

builder.append("-updated");

System.out.println(builder);  // draft-updated
System.out.println(snapshot); // draft
```

`snapshot` keeps the converted content. `builder` continues receiving modifications.

This is why converting to String is useful when needing to:

- Save a result at a point in time.
- Return data out of a component building the string.
- Share content after building is finished.
- Use text as a key or value in a data structure.
- Ensure published data is not altered by subsequent appends.

The snapshot is only stable after it is created. If multiple threads concurrently modify the builder while `toString()` runs, the result has no synchronization guarantee; coordinate access before converting.

## 4. Converting when returning a result from a method

A method can use StringBuilder internally to join multiple parts, then return a String:

```java
public static String createSummary(String name, int score) {
    StringBuilder builder = new StringBuilder();

    builder.append("Name: ")
           .append(name)
           .append(", score: ")
           .append(score);

    return builder.toString();
}
```

The caller receives a String without needing to know how the method built it.

This approach encapsulates text-building details:

- Inside the method, use a builder to update content efficiently.
- At the API boundary, return an immutable String type.
- The caller can store, compare, pass, or share the result.

If a method only joins a few simple strings, manually creating a StringBuilder is not necessarily required. Use a builder when there are multiple building steps, loops, or formatting logic requiring content accumulation.

## 5. Converting before passing to an API that only accepts String

Not every API accepts `CharSequence`. Some APIs declare the parameter specifically as String.

```java
import java.nio.file.Path;
import java.nio.file.Paths;

StringBuilder builder = new StringBuilder();
builder.append("report-");
builder.append(2026);

String fileName = builder.toString();

Path path = Paths.get(fileName);
```

In the example, the result is converted to String before being passed to an API requiring a concrete string type.

Another example:

```java
import java.net.URI;

StringBuilder endpoint = new StringBuilder("https://example.com");

URI uri = URI.create(endpoint.toString());
```

If an API only accepts String, `toString()` is a clear and readable conversion. Avoid creating intermediate Strings at places where the API already accepts CharSequence directly.

## 6. Conversion to String is not always needed: StringBuilder is a CharSequence

`StringBuilder` implements the `CharSequence` interface. Many APIs accepting CharSequence can use the builder directly without creating an intermediate String.

Example with regex:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

StringBuilder input = new StringBuilder("user-2048");

Pattern pattern = Pattern.compile("user-[0-9]+");
Matcher matcher = pattern.matcher(input);

if (matcher.matches()) {
    System.out.println("valid");
}
```

`Pattern.matcher(CharSequence)` accepts CharSequence so StringBuilder is passed directly.

An example with Writer:

```java
import java.io.StringWriter;

StringBuilder builder = new StringBuilder("line one");
builder.append(System.lineSeparator()).append("line two");

try (StringWriter writer = new StringWriter()) {
    writer.append(builder);
    String output = writer.toString();
}
```

`Appendable.append(CharSequence)` and appropriate inheriting APIs allow writing builder content directly.

Selection rules:

- Parameter requires String: call `toString()`.
- Parameter accepts CharSequence: you can pass the builder directly if the API does not need a separate snapshot.
- API retains the CharSequence reference for later use: do not modify the builder while the API still uses that reference, or pass a String snapshot to stabilize content.

## 7. Distinguishing String and CharSequence at API boundaries

`String` is an immutable string type. `CharSequence` is an abstraction for a character sequence whose content can come from multiple different types.

| Type | Can mutate content? | Can be passed to a CharSequence parameter? |
|---|---:|---:|
| `String` | No | Yes |
| `StringBuilder` | Yes | Yes |
| `StringBuffer` | Yes | Yes |
| `CharBuffer` | Depends on buffer state | Yes |

If an API only reads content immediately during the call and accepts CharSequence, passing the builder can avoid a conversion step.

If an API needs to keep content stable, store it long-term, or pass it through multiple processing layers, String is usually the clearer choice. Read the API contract to know whether it retains the reference or consumes content immediately.

## 8. String.valueOf() and Objects.toString()

An object can be converted to a string via utility APIs:

```java
import java.util.Objects;

StringBuilder builder = new StringBuilder("ready");

String first = builder.toString();
String second = String.valueOf(builder);
String third = Objects.toString(builder);

System.out.println(first);
System.out.println(second);
System.out.println(third);
```

For a non-null StringBuilder, all three ways above give the corresponding text representation.

An important difference appears when the builder reference is null:

```java
import java.util.Objects;

StringBuilder builder = null;

// builder.toString();          // NullPointerException
String a = String.valueOf(builder); // "null"
String b = Objects.toString(builder); // "null"
String c = Objects.toString(builder, ""); // ""
```

`toString()` is an instance call so it cannot be invoked on null. `String.valueOf(Object)` and `Objects.toString(Object)` handle null by returning the string `"null"`. The overload with a default value lets you choose how null is represented as needed.

Do not use these utility functions to mask an unexpected null builder. If a builder is required to exist, validate and report an error where the data is received.

## 9. An empty StringBuilder converts to an empty String

If the builder contains no characters, `toString()` returns an empty string:

```java
StringBuilder builder = new StringBuilder();

String result = builder.toString();

System.out.println(result.isEmpty()); // true
System.out.println(result.length());  // 0
```

Do not confuse an empty string with null:

- An empty string is a valid String with length equal to 0.
- null means there is no reference to a String.
- An empty builder is still a valid StringBuilder object.

When a business API distinguishes "no content" from "no value", apply a clear convention: return an empty string, null, or a dedicated result type expressing the state.

## 10. Convert only once after building is complete

You should not call `toString()` repeatedly inside a loop if the purpose is only to get the final result.

Inefficient approach:

```java
StringBuilder builder = new StringBuilder();

for (int i = 0; i < 1000; i++) {
    builder.append(i).append(',');
    System.out.println(builder.toString());
}
```

Each iteration creates a String representation of the entire current content. As the builder grows longer, the total amount of data to convert grows rapidly.

If only the final result is needed:

```java
StringBuilder builder = new StringBuilder();

for (int i = 0; i < 1000; i++) {
    builder.append(i).append(',');
}

String result = builder.toString();
System.out.println(result);
```

If step-by-step logging is needed, consider logging the newly appended element, or only creating snapshots at points where observation is genuinely needed. Do not convert the entire builder to a String on every iteration when unnecessary.

The exact cost depends on length, JDK, and usage. In principle, creating a String representation for the entire content usually costs time and memory proportional to the number of characters to represent.

## 11. Converting does not discard or alter the builder

`toString()` is not an ownership-transfer operation and does not transform the builder into a String. It returns a String value; the builder still exists.

```java
StringBuilder builder = new StringBuilder("header");

String header = builder.toString();

builder.setLength(0);
builder.append("body");

String body = builder.toString();

System.out.println(header); // header
System.out.println(body);   // body
```

A builder can be reused after taking a snapshot, but consider the lifetime and intended use of the old snapshot.

If a builder is only used to create one result, it is usually best to let the builder's lifecycle end after conversion. If reusing a builder in a loop, ensure no consumer still holds a reference to the builder expecting the old content.

## 12. StringBuilder.toString() and StringBuilder.substring()

If the entire content is needed, use `toString()`. If only a slice is needed, use `substring(start, end)`:

```java
StringBuilder builder = new StringBuilder("prefix:payload");

String all = builder.toString();
String payload = builder.substring(7);

System.out.println(all);     // prefix:payload
System.out.println(payload); // payload
```

`substring()` returns a String for the selected slice. There is no need to convert the whole builder to a String first and then slice it if only one region is needed.

start/end indices follow StringBuilder's character indexing rules: start is inclusive, end is exclusive. Indices outside the valid range will cause `StringIndexOutOfBoundsException`.

## 13. getChars() when the destination needs char[]

Some APIs or algorithms work directly with character arrays. In those cases `getChars()` can be used instead of converting through String and then getting a char array:

```java
StringBuilder builder = new StringBuilder("hello");

char[] destination = new char[5];
builder.getChars(0, builder.length(), destination, 0);

System.out.println(new String(destination));
```

`getChars(srcBegin, srcEnd, dst, dstBegin)` copies a character slice from the builder into the destination array. It does not return a String.

Comparison:

| Goal | Appropriate approach |
|---|---|
| Need an immutable string value | `toString()` |
| Need a slice as a String | `substring()` |
| Need data in a char array | `getChars()` |
| API accepts CharSequence and reads immediately | Pass the builder directly |

Do not create a String only to immediately turn it into a char array if the API can receive character data in a more suitable way.

## 14. Converting StringBuilder to byte[] requires a charset

`toString()` converts the builder to a String, not directly to a byte array. When bytes are needed for writing files, sending over a network, or computing checksums, characters must be encoded according to a charset.

```java
import java.nio.charset.StandardCharsets;

StringBuilder builder = new StringBuilder("Xin chao");

String text = builder.toString();
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
```

The charset determines how characters map to bytes. Explicitly specify UTF-8 or the charset required by the protocol/file rather than depending on the default charset.

Do not confuse:

- `toString()`: character sequence → String.
- `getBytes(charset)`: String → byte array according to charset.
- These two steps have different purposes and result types.

If data has strict encoding requirements, handle malformed/unmappable input errors under the CharsetEncoder contract instead of relying on the default replacement behavior of `String.getBytes()`.

## 15. Writing to a Writer without an intermediate String

`Writer` implements `Appendable` and can accept CharSequence. Because StringBuilder is also a CharSequence, it can be written directly:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class WriteBuilder {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("report.txt");

        StringBuilder builder = new StringBuilder();
        builder.append("Report").append(System.lineSeparator());
        builder.append("Status: ready");

        try (BufferedWriter writer =
                     Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
            writer.append(builder);
        }
    }
}
```

Here there is no need to create an intermediate String just to pass into Writer. Writer writes the character sequence through the CharSequence interface.

If an API only accepts String, convert at that exact boundary. If an API accepts Appendable/CharSequence, consider passing the builder directly.

## 16. Writing files with APIs accepting CharSequence

`Files.writeString()` was added in Java 11 and accepts `CharSequence`, so a StringBuilder can be passed directly without calling `toString()`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class WriteStringResult {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("report.txt");

        StringBuilder builder = new StringBuilder();
        builder.append("Report").append(System.lineSeparator());
        builder.append("Status: ready");

        Files.writeString(path, builder, StandardCharsets.UTF_8);
    }
}
```

This example shows not to convert mechanically. Check the parameter type of the specific API: if it accepts CharSequence, you can pass the builder directly; if it accepts String or requires an immutable snapshot, call `toString()`.

## 17. Using String as values in collections and maps

String is typically suitable as a key or immutable value in collections. You should not use a builder as a key if the goal is comparing keys by text content.

```java
import java.util.HashMap;
import java.util.Map;

StringBuilder builder = new StringBuilder("user-1");
String key = builder.toString();

Map<String, String> users = new HashMap<>();
users.put(key, "Lan");

builder.append("-changed");

System.out.println(users.get("user-1")); // Lan
```

A String key retains its content and hash code after being placed in a map. `StringBuilder` does not implement content-based equality/hash code; it uses identity semantics inherited from Object. Therefore, another builder with the same characters is not treated as an equal key in a HashMap. Converting content to a String before storing gives text-value key semantics.

If using a builder directly as a key, looking up with another builder having the same content will not match because the two objects have different identities. Even if a builder's content changes, the hash code inherited from Object does not become a content-based hash. Use a String snapshot when a key compared by text is needed.

Example illustrating identity semantics:

```java
Map<StringBuilder, String> builderKeys = new HashMap<>();
builderKeys.put(new StringBuilder("user-1"), "Lan");

String value = builderKeys.get(new StringBuilder("user-1"));
System.out.println(value); // null: hai builder khác identity
```

## 18. StringBuilder is not thread-safe: conversion also requires coordination

`StringBuilder` does not synchronize its operations. If multiple threads concurrently read and modify one builder without synchronization, the application has a data race.

Do not assume `toString()` automatically creates a consistent snapshot while another thread is calling append, delete, or setLength.

A safer design example is letting one thread own the builder and only publishing the String after completion:

```java
public static String buildMessage() {
    StringBuilder builder = new StringBuilder();

    builder.append("task=");
    builder.append("completed");

    return builder.toString();
}
```

If sharing a builder is unavoidable, synchronize both updates and conversion on the same lock:

```java
public final class SharedBuilder {
    private final Object lock = new Object();
    private final StringBuilder shared = new StringBuilder();

    public void appendPart(String part) {
        synchronized (lock) {
            shared.append(part);
        }
    }

    public String snapshot() {
        synchronized (lock) {
            return shared.toString();
        }
    }
}
```

A better approach in many designs is not sharing a mutable builder; each thread creates its own builder and publishes an immutable String.

## 19. Does StringBuffer replace StringBuilder when sharing is needed?

`StringBuffer` is a mutable string with synchronization on its operations. `StringBuilder` is unsynchronized and is usually appropriate when the builder belongs to a single thread.

However, do not infer that using StringBuffer makes every sequence of business operations automatically atomic. A sequence of multiple calls such as checking length and then appending may still need external synchronization to ensure overall logic consistency.

| Need | Choice |
|---|---|
| Building strings locally within a method/thread | StringBuilder |
| Needing a stable result value to share | Convert to String after completion |
| Having a shared mutable buffer and needing per-operation synchronization | StringBuffer or an external lock can be used |
| Needing multi-step updates as one transaction | Synchronize the entire sequence of operations with an appropriate lock |

StringBuffer remains a valid Java API. In new designs, prefer clear ownership and immutable Strings at sharing boundaries rather than a shared mutable buffer when unnecessary.

## 20. Cost and memory when converting

Converting a builder to a String generally needs to create a String representation for the current content. For long strings, this can be a significant operation in time and memory.

Some principles:

- Convert only when a String value is needed.
- Avoid calling toString in every loop iteration if only the final result is needed.
- Do not create a String and then create another String with `new String(result)` without reason.
- If an API accepts CharSequence, consider passing the builder directly when reference lifetime is safe.
- If a snapshot needs to be kept long-term, String is the appropriate type.
- Do not keep many large unnecessary snapshots if the application processes very long content.

Exact complexity and storage representation are JDK implementation details; do not rely on zero-copy assumptions or a specific memory layout. Measure with real workloads if conversion lies on a hot path.

## 21. Using StringBuilder.toString() in logging and formatting

Many logging or formatting APIs can accept Object and invoke the object's string representation. You can pass a builder directly if the API only needs the content at the moment of the call.

```java
// logger là instance của logging framework đã được cấu hình.
StringBuilder message = new StringBuilder("user=");
message.append("lan");

logger.info("{}", message);
```

However, if the logger processes asynchronously and retains the Object reference to format later, modifying the builder after the call can cause the observed content to no longer be the snapshot at log time.

To ensure a stable message, convert beforehand:

```java
String messageSnapshot = message.toString();
logger.info("{}", messageSnapshot);
```

Exact behavior depends on the logging framework and synchronous/asynchronous configuration. When an exact snapshot is needed, pass an immutable String.

Similarly, with `String.format()` or Formatter, a builder can be passed as Object for appropriate conversion, though converting to String beforehand is better if content must be fixed or the result reused in multiple places.

## 22. Do not create unnecessary intermediate Strings

Some ways of writing make conversion intent less clear:

```java
StringBuilder builder = new StringBuilder("result=");
builder.append(42);

String a = builder.toString();
String b = new String(builder.toString());
String c = builder + "";
```

`a` is the needed result. `b` creates another String from an existing String, usually providing no benefit. `c` relies on string concatenation to force representation and makes code less expressive of its purpose.

Use `builder.toString()` when a String is genuinely needed. If an API accepts CharSequence, pass the builder directly; if an API requires String, convert once and name the variable according to its business meaning.

## 23. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking the resulting String changes with the builder | Snapshot data is misunderstood | String is independent and immutable after creation |
| Calling toString() in every loop iteration | Creates many snapshots and increases cost | Convert once after building finishes |
| Calling toString() on a null builder | NullPointerException | Check null or use String.valueOf/Objects.toString when null semantics fit |
| Using new String(builder.toString()) | Creates a redundant object | Use toString() directly |
| Converting to String even though the API accepts CharSequence | Creates an unnecessary copy | Pass the builder directly if lifecycle is safe |
| Passing a mutable builder to an API that retains references | Consumer may observe mutated content | Pass a String snapshot |
| Sharing a builder across multiple threads | Data race and inconsistent results | Thread confinement or synchronize both reads/writes |
| Using a builder as a map key expecting value equality | StringBuilder uses identity equality, not content equality | Use a String snapshot as the key |
| Thinking toString() encodes to bytes | Confusing characters with bytes | Use getBytes(charset) or CharsetEncoder |
| Thinking every file API requires String | Unnecessary conversion | Check whether the API accepts CharSequence |
| Not specifying a charset when producing bytes | Result depends on environment | Use an explicit charset such as UTF-8 |
| Logging a mutable builder via an async logger | Log content may be altered before formatting | Create a String snapshot before logging |

## 24. Practice exercises

**Context:** A service generates a report from multiple data parts. A builder is used to assemble content; the result must be returned to the caller, written to a file, and stored as a value in a map.

### Exercise A — Basic conversion

1. Create a StringBuilder and append several fields.
2. Call toString to obtain a String.
3. Modify the builder after conversion.
4. Verify the old String did not change.
5. Try with an empty builder.

### Exercise B — Conversion at the API boundary

1. Write a method returning a String while building it with StringBuilder.
2. Pass the result to a method accepting only String.
3. Pass the builder directly to an API accepting CharSequence.
4. Compare the number of conversions and code clarity.
5. Identify where an immutable snapshot is required.

### Exercise C — Conversion and encoding

1. Build a string containing Vietnamese characters.
2. Convert to String.
3. Encode with UTF-8 into byte[].
4. Decode back with the same charset.
5. Verify the data does not depend on the default charset.

### Exercise D — Snapshots and multithreading

1. Create a builder owned by one thread.
2. Create a String snapshot and publish it to another thread.
3. Try modifying the builder after publication.
4. Verify the String does not change.
5. Design a variant sharing the builder with a lock and explain why both reads and writes must be synchronized.

### Exercise E — Performance and collections

1. Create a long builder using a loop.
2. Compare converting once vs converting on every iteration.
3. Use a String snapshot as a HashMap key.
4. Try modifying the builder after creating the key.
5. Measure time/memory on a representative workload if conversion is a hotspot.

**Completion criteria:** explain the snapshot semantics of toString, choose the right conversion timing, distinguish String from CharSequence, handle null/charset/thread safety, and avoid creating unnecessary intermediate Strings.

## 25. Key takeaways

- `StringBuilder.toString()` returns a String representing the builder's current content.
- The resulting String is an immutable value independent of subsequent builder changes.
- Use toString when returning results or passing into APIs requiring String.
- StringBuilder implements CharSequence; APIs accepting CharSequence can use the builder directly if no snapshot is needed.
- Convert once after building finishes; avoid repeated toString inside loops.
- String.valueOf(Object) and Objects.toString handle null differently from an instance toString call.
- `substring()` returns a String for a slice; `getChars()` copies into a char array.
- toString does not encode into bytes; use an explicit charset when byte[] is needed.
- Writer/Appendable can accept CharSequence so an intermediate String is not necessarily needed.
- StringBuilder is not thread-safe; synchronize both mutations and snapshots if sharing is unavoidable.
- Use immutable Strings as keys or long-term shared data.
- Do not depend on internal JDK copy/zero-copy details; optimize by API contract and measure real workloads.

### Standard references

- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html)
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [Java SE API — CharSequence](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html)
- [Java SE API — Appendable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Appendable.html)
- [Java SE API — Writer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Writer.html)
- [Java SE API — StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE API — Objects.toString](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#toString(java.lang.Object))
