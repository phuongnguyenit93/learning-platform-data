# Protection Limits and Avoiding Deserialization of Untrusted Data

Deserialization via **ObjectInputStream** can recreate an entire object graph from a byte stream. If the data originates from users, networks, or untrusted sources, the stream can instruct the JVM to instantiate unexpected classes, allocate huge arrays, or construct overly deep, resource-intensive object graphs.

Java 9 introduced **ObjectInputFilter** via JEP 290 to filter classes and limit resources during deserialization. This is an important defensive layer when an application must read Java serialization. However, filters do not make arbitrary data safe. The safest approach remains avoiding Java native serialization for untrusted data; if you must use it, apply narrow allowlists, enforce size limits, and validate data after reading.

## 1. Why Is Deserializing Untrusted Data Dangerous?

`ObjectInputStream` does not merely read a sequence of bytes into simple fields. `readObject()` can restore an entire object graph, load required classes, and invoke deserialization logic defined by those classes.

Common risks include:

- **Unexpected class:** the stream requests restoring a class the application did not intend to permit.
- **Gadget chain:** a chain of classes already present on the classpath combines deserialization hooks to produce unintended effects, such as command execution or resource access.
- **Denial of service:** overly deep graphs, too many references, huge arrays, or very long streams spike CPU and memory usage.
- **Malformed data:** an object has the right Java type, yet its fields contain values violating business rules.
- **Custom logic during reading:** `readObject()`, `readExternal()`, or `readResolve()` on an allowed class can still execute custom logic.

Casting after `readObject()` is not a protection measure:

~~~java
Message message = (Message) input.readObject();
~~~

If an unwanted object has already been instantiated and its deserialization logic has run, having the cast fail afterward is too late. You must decide which classes are allowed before `ObjectInputStream` creates the objects.

## 2. Where Does ObjectInputFilter Operate?

**ObjectInputFilter** belongs to package `java.io` and has existed since Java 9. A filter is attached to `ObjectInputStream` and invoked during `readObject()` or `readUnshared()` to inspect classes, arrays, and metrics of the graph being restored.

General sequence:

1. Create `ObjectInputStream` from a byte source.
2. Attach the filter before the first object read.
3. When the stream requests creating an object or array, the filter receives `FilterInfo`.
4. The filter returns `ALLOWED`, `REJECTED`, or `UNDECIDED`.
5. If `REJECTED`, the active read operation stops with `InvalidClassException`.

Filters can be attached to an individual stream via `setObjectInputFilter()`, or configured JVM-wide via `jdk.serialFilter` / `Config.setSerialFilter()`.

The filter must be configured before `readObject()` or `readUnshared()` reads an object. For a given `ObjectInputStream`, `setObjectInputFilter()` can only be called once.

## 3. What Information Does FilterInfo Provide?

`FilterInfo` describes the class or stream state at the time the filter is invoked:

| Property | Meaning | Used To |
|---|---|---|
| serialClass() | Class of the object or array being processed | Allowlist or reject classes |
| arrayLength() | Number of array elements; -1 if not an array | Block oversized arrays |
| depth() | Current depth of the object graph | Block overly deep nested structures |
| references() | Number of object references read so far | Block graphs with too many objects/references |
| streamBytes() | Number of bytes consumed from the stream | Limit amount of data read |

Depth starts at 1 when reading the root object and increases on nested `readObject()` calls. References is a cumulative counter of objects and references read, including the current object.

There are two cases to handle properly:

- `serialClass()` can be `null` when the stream is reading a back-reference to an already-read object. In that case, the filter can still check `depth`, `references`, and `streamBytes`.
- `arrayLength()` is `-1` when the element under check is not an array.

**Strings and primitives encoded directly in the stream do not invoke the filter.** Arrays of `String` are still checked as arrays, including the array class and length. Therefore, you cannot rely on a class filter to cap the length of an individual `String`; you must limit input bytes and validate field lengths after deserialization.

## 4. The Three Filter Statuses

| Status | Meaning | When to Use |
|---|---|---|
| ALLOWED | The filter confirms the class/array or current state is permitted | The class is on the allowlist and limits are not exceeded |
| REJECTED | The filter rejects the data being read | The class is outside the allowlist or limits are exceeded |
| UNDECIDED | The filter makes no conclusion | A specialized filter checks only a subset; another filter can continue deciding |

For an allowlist filter dedicated to a single stream, return `REJECTED` for all unlisted classes. Returning `UNDECIDED` for an unknown class only means the filter has no opinion; that status is not equivalent to default deny.

You may return `UNDECIDED` when `serialClass()` is `null` since there is no new class to evaluate, but you must still check numeric limits before returning the status.

If the filter returns `REJECTED`, returns `null`, or throws a `RuntimeException`, `ObjectInputStream` stops the read with `InvalidClassException`. After a deserialization error, the stream is in an indeterminate state; close and discard that stream rather than continuing to read as if the data were valid.

## 5. Resource Limits to Configure

Four limits are built into the filter pattern syntax:

| Limit | Meaning | Risk Mitigated |
|---|---|---|
| maxdepth | Maximum depth of the object graph | Overly deep nesting and resource-heavy recursion |
| maxrefs | Maximum number of references | Excessive objects/references |
| maxbytes | Maximum input stream bytes per filter metrics | Oversized streams |
| maxarray | Maximum number of elements per array | Oversized array allocations |

Limit values must be chosen based on the application's actual valid data. Do not copy one generic set of numbers for every system.

For example, if valid messages contain only a few DTOs and small arrays, depth, references, and array limits should be low enough to block abnormal structures. If normal payloads can be larger, measure valid sizes and set boundaries with reasonable headroom.

`streamBytes()` is specified as an implementation-dependent metric and does not necessarily correspond directly to the single object that triggered the callback. In addition, `String` and primitives do not invoke the filter. For data arriving from untrusted sockets or files, cap total bytes at the `InputStream` or transport protocol layer before feeding data into `ObjectInputStream`.

## 6. Writing an Allowlist Filter for Each ObjectInputStream

An explicit filter lets you declare accepted classes and bound the graph:

~~~java
private static final long MAX_DEPTH = 10;
private static final long MAX_REFERENCES = 50;
private static final long MAX_STREAM_BYTES = 16_384;
private static final long MAX_ARRAY_LENGTH = 1_024;

private static final ObjectInputFilter FILTER = info -> {
    if (info.depth() > MAX_DEPTH
            || info.references() > MAX_REFERENCES
            || info.streamBytes() > MAX_STREAM_BYTES
            || info.arrayLength() > MAX_ARRAY_LENGTH) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();
    if (type == null) {
        return ObjectInputFilter.Status.UNDECIDED;
    }

    if (type == Message.class || type == byte[].class) {
        return ObjectInputFilter.Status.ALLOWED;
    }

    return ObjectInputFilter.Status.REJECTED;
};
~~~

The allowlist above accepts only the exact `Message` class and `byte[]` arrays. Other classes are rejected. If a DTO requires additional data types, review each type individually and add only the exact required classes.

Do not allow an entire broad package or every class in `java.util` just to make an example run. An allowed class can have fields referencing other classes; nested classes inside the graph must also be included in the allow policy.

Attach the filter to the stream before reading:

~~~java
try (ObjectInputStream input =
        new ObjectInputStream(sourceInputStream)) {
    input.setObjectInputFilter(FILTER);
    Object value = input.readObject();
}
~~~

If the application has configured a JVM-level filter or filter factory, understand the active composition policy. Do not assume a stream-specific filter automatically merges with the global filter across all configurations; default behavior and factories can change how filters are selected.

## 7. Configuring a Filter Using a Pattern String

Java 9 provides `ObjectInputFilter.Config.createFilter(String)`. Patterns consist of semicolon-separated parts. Graph limits and class patterns can be placed in the same string:

~~~java
ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
        "maxdepth=10;"
      + "maxrefs=50;"
      + "maxbytes=16384;"
      + "maxarray=1024;"
      + "com.example.dto.**;"
      + "!*");
~~~

Meaning:

- `maxdepth=10` limits graph depth.
- `maxrefs=50` limits reference count.
- `maxbytes=16384` limits byte count per the filter's counter.
- `maxarray=1024` limits elements per array.
- `com.example.dto.**` allows classes in the DTO package and its subpackages.
- `!*` rejects any class not matched by preceding patterns.

Key pattern rules:

- Patterns are evaluated left to right; the first matching class pattern decides `ALLOWED` or `REJECTED`.
- Limits are checked before class patterns, regardless of position in the string.
- Spaces are significant characters; avoid adding unintended whitespace.
- `pkg.*` matches classes directly in that package; `pkg.**` matches the package and subpackages.
- For arrays, class patterns match the element type instead of the array type name.

A trailing `!*` establishes a default-deny policy for all classes not previously allowed. This structure is easier to audit than a long denylist, because a denylist struggles to cover every dangerous class that may exist on the classpath.

## 8. JVM-Level Filters and Startup Configuration

A process-wide filter can be set via the `jdk.serialFilter` system property at JVM startup:

~~~bash
java -Djdk.serialFilter="maxdepth=10;maxrefs=50;maxbytes=16384;maxarray=1024;com.example.dto.**;!*" Application
~~~

Or configured via the API before `ObjectInputStream` instances are used:

~~~java
ObjectInputFilter globalFilter = ObjectInputFilter.Config.createFilter(
        "maxdepth=10;maxrefs=50;maxbytes=16384;maxarray=1024;"
      + "com.example.dto.**;!*");

ObjectInputFilter.Config.setSerialFilter(globalFilter);
~~~

`Config.setSerialFilter()` sets the JVM-level filter only if it has not already been configured or set earlier. Since this is a process-wide policy, configure it centrally at startup rather than letting libraries alter it arbitrarily.

The JVM-level filter applies to `ObjectInputStream` instances that have no stream-specific filter. In a Java 9 configuration, `setObjectInputFilter()` can set a filter for a specific stream. If an application needs to combine multiple policies, proactively design the combination rather than assuming all filters are merged by default.

## 9. Java 17+: Context-Specific Filter Factories

Java 17 added **JEP 415 — Context-Specific Deserialization Filters**. Starting in this version, applications can register a JVM-wide filter factory via `ObjectInputFilter.Config.setSerialFilterFactory()`.

The factory is invoked when an `ObjectInputStream` is created and when a stream-specific filter is set. It receives the current filter and the requested filter, then decides the effective filter to apply. The factory can choose or combine policies based on thread context, caller, module, class loader, or execution context.

This mechanism is useful for large applications with multiple libraries or multiple tenants, where each deserialization stream needs its own allowlist. For example:

- A session reader may restore only defined session classes.
- An import component may accept only import DTOs.
- An internal library may accept only a published group of data types.
- The JVM-level filter remains combined with context-specific filters to preserve a common protective layer.

The factory is a JVM-level configuration and should only be set by the application's orchestration layer. Filter factory APIs, `allowFilter()`, `rejectFilter()`, `merge()`, and `rejectUndecidedClass()` belong to Java 17 and later; they do not exist in the Java 9 baseline.

## 10. Limits That Filters Cannot Replace

`ObjectInputFilter` checks classes and certain resource metrics. It is not a full validator for business contents.

Limitations to remember:

- Filters are not invoked for directly encoded primitives and `String` values. Limit total bytes at the input layer and validate `String` length after reading.
- Filters do not check all field values. A class-valid `Message` can still contain invalid names, paths, amounts, or states.
- Allowed classes can still define `readObject()`, `readExternal()`, or `readResolve()` with custom logic. Allow only simple DTOs and audited classes.
- Filters do not replace sender authentication, signature/MAC verification, access control, or business validation.
- Filters do not eliminate all gadget chains if the allowlist is too broad or an allowed class has dangerous behavior.
- The `maxbytes` limit relies on filter metrics; cap raw bytes at the transport/input layer if an absolute ceiling is required.

After reading an object, check the root type and every field against the business schema. Do not treat a successful cast as proof of trustworthy data.

## 11. Complete Example: Allowlist, Array Limits, and Post-Read Validation

The following example allows only `Message` and `byte[]`. The filter blocks oversized arrays, classes outside the allowlist, overly deep graphs, or too many references. Because `String` is not filtered directly, the program additionally checks `text` length after reading.

Save the program as **SerialFilterDemo.java**.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InvalidClassException;
import java.io.InvalidObjectException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;
import java.util.Date;

public class SerialFilterDemo {
    private static final long MAX_DEPTH = 10;
    private static final long MAX_REFERENCES = 50;
    private static final long MAX_STREAM_BYTES = 16_384;
    private static final long MAX_INPUT_BYTES = 16_384;
    private static final long MAX_ARRAY_LENGTH = 1_024;
    private static final int MAX_TEXT_LENGTH = 256;

    private static final class Message implements Serializable {
        private static final long serialVersionUID = 1L;
        private final String text;
        private final byte[] payload;

        Message(String text, byte[] payload) {
            this.text = text;
            this.payload = payload;
        }

        String getText() {
            return text;
        }

        int getPayloadLength() {
            return payload.length;
        }
    }

    private static final ObjectInputFilter FILTER = info -> {
        if (info.depth() > MAX_DEPTH
                || info.references() > MAX_REFERENCES
                || info.streamBytes() > MAX_STREAM_BYTES
                || info.arrayLength() > MAX_ARRAY_LENGTH) {
            return ObjectInputFilter.Status.REJECTED;
        }

        Class<?> type = info.serialClass();
        if (type == null) {
            return ObjectInputFilter.Status.UNDECIDED;
        }
        if (type == Message.class || type == byte[].class) {
            return ObjectInputFilter.Status.ALLOWED;
        }
        return ObjectInputFilter.Status.REJECTED;
    };

    private static byte[] serialize(Object value) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream output = new ObjectOutputStream(bytes)) {
            output.writeObject(value);
        }
        return bytes.toByteArray();
    }

    private static Object deserialize(byte[] bytes)
            throws IOException, ClassNotFoundException {
        if (bytes.length > MAX_INPUT_BYTES) {
            throw new IOException("serialized input exceeds byte limit");
        }
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            input.setObjectInputFilter(FILTER);
            return input.readObject();
        }
    }

    private static Message readMessage(byte[] bytes) throws Exception {
        Object value = deserialize(bytes);
        if (!(value instanceof Message)) {
            throw new InvalidObjectException("unexpected root type");
        }
        Message message = (Message) value;
        if (message.text == null || message.text.length() > MAX_TEXT_LENGTH) {
            throw new InvalidObjectException("text length is outside the schema");
        }
        return message;
    }

    public static void main(String[] args) throws Exception {
        Message valid = readMessage(
                serialize(new Message("hello", new byte[] {1, 2, 3})));
        System.out.println("accepted message: " + valid.getText());
        System.out.println("payload bytes: " + valid.getPayloadLength());

        try {
            readMessage(serialize(
                    new Message("too large", new byte[2_048])));
            throw new AssertionError("oversized array was accepted");
        } catch (InvalidClassException expected) {
            System.out.println("oversized array: rejected");
        }

        try {
            readMessage(serialize(new Date()));
            throw new AssertionError("unexpected class was accepted");
        } catch (InvalidClassException expected) {
            System.out.println("unexpected class: rejected");
        }

        String longText = new String(new char[300]).replace('\0', 'x');
        try {
            readMessage(serialize(new Message(longText, new byte[0])));
            throw new AssertionError("oversized text was accepted");
        } catch (InvalidObjectException expected) {
            System.out.println("oversized text: rejected");
        }
    }
}
~~~

Compile and run on Java 9 or later:

~~~bash
javac --release 9 SerialFilterDemo.java
java SerialFilterDemo
~~~

Stdout output:

~~~text
accepted message: hello
payload bytes: 3
oversized array: rejected
unexpected class: rejected
oversized text: rejected
~~~

Because the example uses an in-memory `byte[]`, it checks `bytes.length` before creating `ObjectInputStream`. For sockets or streams not already buffered in memory, use a byte-limiting `InputStream` or enforce message length limits directly in the transport protocol.

## 12. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
|---|---|---|
| Only casting the result of readObject() | Unwanted classes may already be restored before the cast fails | Attach the filter before reading objects |
| Using only a denylist | May miss new gadget classes or classes added to the classpath | Prefer use-case-specific allowlists |
| Allowing an overly broad package | Dangerous classes within the allowed package can also be read | List narrow DTO packages or specific classes |
| Limiting only classes without graph limits | Attackers can still construct deep graphs, many references, or huge arrays | Set `maxdepth`, `maxrefs`, `maxbytes`, and `maxarray` |
| Assuming String is filtered | Directly encoded Strings and primitives do not trigger callbacks | Cap input bytes and validate String values |
| Assuming UNDECIDED means reject | The filter made no conclusion; deserialization may proceed | Return `REJECTED` for classes outside the allowlist |
| Attaching the filter after readObject() | The object has already been created and read logic may have executed | Attach the filter right after creating `ObjectInputStream` |
| Calling setObjectInputFilter() multiple times | May throw `IllegalStateException` | Set exactly once before the first object read |
| Believing maxbytes is an absolute byte ceiling across all implementations | `streamBytes` is implementation-dependent and Strings do not invoke the filter | Limit raw input at the transport layer |
| Skipping post-read data checks | A class-valid object can still contain business-invalid values | Validate schema, lengths, ranges, and access rights |
| Continuing to read the stream after InvalidClassException | The stream may be in an indeterminate state | Close and discard the stream after a deserialization error |

## 13. Key Takeaways

- `ObjectInputFilter` was introduced in Java 9 via JEP 290.
- Filters check classes, array length, depth, references, and `streamBytes` during deserialization.
- Prefer narrow allowlists and reject undeclared classes.
- Set the filter before `readObject()` and configure it only once per stream.
- Use `maxdepth`, `maxrefs`, `maxbytes`, and `maxarray` based on valid data limits.
- Directly encoded `String` and primitive values do not invoke the filter; limit input bytes and validate values after reading.
- Filters do not validate fields, do not guarantee every allowed class is safe, and do not replace business validation.
- Java 17 added context-specific filter factories via JEP 415.
- Avoid Java native deserialization for untrusted data whenever possible; prefer formats with explicit schemas and strictly configured parsers.
- When reading Java serialization is unavoidable, combine allowlists, resource limits, raw byte limits, and post-read validation.

## References

- [JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290)
- [ObjectInputFilter — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/io/ObjectInputFilter.html)
- [ObjectInputFilter.Config — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/io/ObjectInputFilter.Config.html)
- [ObjectInputStream — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/io/ObjectInputStream.html)
- [ObjectInputFilter — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputFilter.html)
- [ObjectInputStream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputStream.html)
- [JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415)
- [JDK 17 Release Notes — JEP 415](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html)
- [Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html)