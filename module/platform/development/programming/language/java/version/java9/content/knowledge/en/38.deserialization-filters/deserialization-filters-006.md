# Stream-Specific Filters and jdk.serialFilter Configuration

## Objectives

Java Serialization can restore an object graph from binary data using `ObjectInputStream`. If the data comes from an untrusted source, restoring objects can instantiate unexpected types or consume excessive resources.

Since Java 9, Java provides **Serialization Filtering** via `java.io.ObjectInputFilter` (JEP 290). The filter checks the classes being read and certain object graph metrics before deserialization proceeds.

There are two primary configuration scopes:

- **Stream-specific filter:** attached to an `ObjectInputStream` using `setObjectInputFilter()`. Used when each stream has its own class list or limits.
- **JVM-wide filter:** configured via the `jdk.serialFilter` system property, the Security Property of the same name, or `ObjectInputFilter.Config.setSerialFilter()`. Used as a common policy for streams in the process.

Filters are not enabled by default. The application must actively configure them before reading data. Design the policy for the exact object graph the application genuinely needs.

## 1. What Does ObjectInputFilter Check?

`ObjectInputFilter` receives a `FilterInfo` while `ObjectInputStream` reads objects. Information available for deciding whether to allow or reject includes:

| Information | Meaning |
|---|---|
| `serialClass()` | The class being checked; may be `null` on callbacks checking only resources or references |
| `arrayLength()` | Array length; negative value if the current callback does not represent an array |
| `depth()` | Current depth of the object graph |
| `references()` | Total number of objects/references encountered in the stream |
| `streamBytes()` | Number of bytes consumed from the serialization stream |

The filter may be invoked when encountering a new class, array, or reference to check graph limits. Class checking occurs before an object of that class is restored. A class is typically checked on its first appearance in the stream; do not treat the filter as a business callback that runs for every instance.

The filter is not invoked for primitive data and `String` values encoded directly according to the serialization format. Therefore, the filter does not replace validating field contents, business rules, or data validity after reading.

## 2. The Three Filter Statuses

`ObjectInputFilter.checkInput(FilterInfo)` returns one of three statuses:

| Status | Meaning |
|---|---|
| `ALLOWED` | The filter accepts the class or state being checked |
| `REJECTED` | Rejected; deserialization is stopped, typically throwing `InvalidClassException` |
| `UNDECIDED` | The filter makes no decision for this information |

`UNDECIDED` does not mean `REJECTED`. If a filter only rejects dangerous classes, it may return `UNDECIDED` for other classes. To build a strict allowlist, reject all non-permitted classes—for example, using a trailing `!*` pattern, or using `ObjectInputFilter.rejectUndecidedClass(...)` on JDK 17+.

With a custom-written filter, it is usually best to handle resource limits first and then decide by class:

~~~java
ObjectInputFilter filter = info -> {
    if (info.depth() > 10
            || info.references() > 1_000
            || info.streamBytes() > 1_000_000
            || (info.arrayLength() >= 0 && info.arrayLength() > 100_000)) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();
    if (type == null) {
        return ObjectInputFilter.Status.UNDECIDED;
    }

    if (type == Message.class) {
        return ObjectInputFilter.Status.ALLOWED;
    }

    return ObjectInputFilter.Status.REJECTED;
};
~~~

This example allows only the `Message` class and rejects other classes. When used in a real application, add the dependent types that the application's valid object graph genuinely requires.

## 3. Setting a Dedicated Filter for an ObjectInputStream

Create a filter from a pattern:

~~~java
ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
        "maxdepth=10;maxrefs=1000;maxbytes=1000000;"
        + "maxarray=100000;com.example.dto.**;!*"
);
~~~

Attach the filter to the stream before calling `readObject()` or `readUnshared()`:

~~~java
try (ObjectInputStream input = new ObjectInputStream(source)) {
    input.setObjectInputFilter(filter);
    Object value = input.readObject();
}
~~~

Key points:

- Attach the filter immediately after creating `ObjectInputStream`, before reading the first object.
- `setObjectInputFilter()` may only be called once per stream and must be called before the first object read.
- A filter attached to a stream affects only that stream.
- If the filter rejects a class or limit, reading fails; handle `InvalidClassException` as a disallowed data error.
- Do not wait until after `readObject()` to check the class, because the object may already have been instantiated and restored.

### When Should You Use a Stream-Specific Filter?

Use a stream-specific filter when the application reads multiple kinds of data, for example:

- A configuration stream containing only a small group of DTOs.
- A data import stream with its own size and depth limits.
- A stream from a partner permitted to contain only an agreed-upon set of classes.
- A component reading legacy data that requires a stricter policy than the rest of the application.

Do not share one broad allowlist across all data sources if each source has a different type contract.

## 4. JVM-Wide Configuration via jdk.serialFilter

You can configure a process-wide filter without modifying every place where an `ObjectInputStream` is created.

### System Property on the Command Line

Example allowing only DTO classes in the application's package while enforcing resource limits:

~~~bash
java '-Djdk.serialFilter=maxdepth=20;maxrefs=2000;maxbytes=5000000;maxarray=100000;com.example.dto.**;!*' -jar app.jar
~~~

The system property applies only to the Java process launched with that command. This is a clean way to attach a policy to a single application run.

### Security Property for Applications Sharing the Same JDK

`jdk.serialFilter` can be configured in the file:

~~~text
$JAVA_HOME/conf/security/java.security
~~~

Example:

~~~properties
jdk.serialFilter=maxdepth=20;maxrefs=2000;maxbytes=5000000;maxarray=100000;com.example.dto.**;!*
~~~

The Security Property applies to processes using that JDK configuration. If the `jdk.serialFilter` system property is also present, the system property overrides the Security Property.

### Configuration via API

A JVM-wide filter can be set using the API:

~~~java
ObjectInputFilter globalFilter = ObjectInputFilter.Config.createFilter(
        "maxdepth=20;maxrefs=2000;maxbytes=5000000;"
        + "maxarray=100000;com.example.dto.**;!*"
);

ObjectInputFilter.Config.setSerialFilter(globalFilter);
~~~

Set the filter early during startup, before components create `ObjectInputStream` instances. The JVM-wide filter can only be set once; if it has already been configured via a property or the API, a subsequent attempt may fail.

`ObjectInputFilter.Config.getSerialFilter()` returns the current JVM-wide filter or `null` if none is configured.

## 5. Pattern Syntax of jdk.serialFilter

A pattern consists of multiple parts separated by semicolons `;`. Whitespace is part of the pattern, so avoid inserting unintended spaces around delimiters.

### Resource Limits

| Pattern | Limit |
|---|---|
| `maxdepth=20` | Maximum depth of the object graph |
| `maxrefs=2000` | Maximum number of references |
| `maxbytes=5000000` | Maximum number of bytes read from the stream |
| `maxarray=100000` | Maximum array length |

Limits are checked before class patterns, regardless of their position in the string. If any limit is exceeded, the result is `REJECTED`.

Values should be chosen based on real valid data. Setting them too low will reject normal data; setting them too high reduces protection against overly deep, overly large, or reference-heavy graphs.

### Class, Package, and Module Patterns

| Pattern | Meaning |
|---|---|
| `com.example.Message` | Matches a specific class |
| `com.example.dto.*` | Matches classes directly in that package |
| `com.example.dto.**` | Matches classes in that package and all subpackages |
| `com.example.*` | Matches class names with the corresponding prefix |
| `java.base/java.util.ArrayList` | Matches the class in the specified module |
| `!com.example.internal.Secret` | Rejects classes matching the pattern |
| `!*` | Rejects all classes not allowed by preceding patterns |

A `!` placed at the beginning of a pattern indicates rejection. Class patterns are evaluated from left to right; the first matching class pattern determines `ALLOWED` or `REJECTED`.

Example of an allowlist with default rejection:

~~~text
com.example.dto.Message;com.example.dto.Address;!*
~~~

The pattern above permits the two listed classes and rejects other classes. For a package containing many valid classes, `com.example.dto.**` can be used, but widen the scope only when the application genuinely requires it.

For arrays, class patterns are matched against the array's element type. The `maxarray` limit checks array length separately.

## 6. Runnable Example of Stream-Specific and JVM-Wide Configuration

The example creates a `Message` object, serializes it into a byte array, and reads it back. The program has two modes:

- Default: uses a stream-specific filter on `ObjectInputStream`, then demonstrates that the `!*` filter rejects the class.
- `--global` argument: attaches no stream-specific filter; the program uses the JVM-wide filter passed via `-Djdk.serialFilter`.

File `SerialFilterDemo.java`:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InvalidClassException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;

public class SerialFilterDemo {
    private static final class Message implements Serializable {
        private static final long serialVersionUID = 1L;
        private final String text;

        Message(String text) {
            this.text = text;
        }
    }

    private static byte[] serialize(Message message) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream output = new ObjectOutputStream(bytes)) {
            output.writeObject(message);
        }
        return bytes.toByteArray();
    }

    private static Message read(byte[] bytes, ObjectInputFilter filter)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            if (filter != null) {
                input.setObjectInputFilter(filter);
            }
            return (Message) input.readObject();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes = serialize(new Message("hello"));

        if (args.length > 0 && "--global".equals(args[0])) {
            Message restored = read(bytes, null);
            System.out.println("global filter restored: " + restored.text);
            return;
        }

        String allowPattern =
                "maxdepth=5;maxrefs=20;maxbytes=65536;maxarray=1000;"
                + "SerialFilterDemo$Message;!*";
        ObjectInputFilter allowFilter =
                ObjectInputFilter.Config.createFilter(allowPattern);

        Message restored = read(bytes, allowFilter);
        System.out.println("stream filter restored: " + restored.text);

        ObjectInputFilter rejectAll =
                ObjectInputFilter.Config.createFilter("!*");
        try {
            read(bytes, rejectAll);
            throw new AssertionError("Reject-all filter did not reject Message");
        } catch (InvalidClassException expected) {
            System.out.println("stream filter rejected: true");
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~bash
javac --release 9 -Xlint:all SerialFilterDemo.java
java SerialFilterDemo
~~~

Stdout:

~~~text
stream filter restored: hello
stream filter rejected: true
~~~

Run the same program with a JVM-wide filter:

~~~bash
java '-Djdk.serialFilter=maxdepth=5;maxrefs=20;maxbytes=65536;maxarray=1000;SerialFilterDemo$Message;!*' SerialFilterDemo --global
~~~

Stdout:

~~~text
global filter restored: hello
~~~

The example uses a nested class name in the default package so it is easy to run standalone. In a real application, replace the pattern with the full module/package/class names of the permitted DTO types.

## 7. Distinguishing JVM-Wide Filters From Stream-Specific Filters

If an `ObjectInputStream` has no stream-specific filter, the JVM-wide filter is chosen for that stream. When the application calls `setObjectInputFilter()`, the filter factory decides which filter will be active.

On JDK 9 through JDK 16, there is no JEP 415 filter factory. A stream-specific filter can replace the JVM-wide policy for that stream. Therefore, do not assume the two filters automatically stack.

Starting in JDK 17, JEP 415 added the **deserialization filter factory**. The factory is invoked when an `ObjectInputStream` is created and when a stream-specific filter is attached; it receives the current filter and the requested filter, then decides how to select or combine them.

You can configure the factory via `ObjectInputFilter.Config.setSerialFilterFactory(...)` or the `jdk.serialFilterFactory` property. The factory can only be set once. The following example illustrates combining two filters under a strict allowlist policy:

~~~java
ObjectInputFilter.Config.setSerialFilterFactory((current, requested) -> {
    if (current == null) {
        return requested == null
                ? null
                : ObjectInputFilter.rejectUndecidedClass(requested);
    }
    if (requested == null) {
        return current;
    }

    ObjectInputFilter strictCurrent =
            ObjectInputFilter.rejectUndecidedClass(current);
    ObjectInputFilter strictRequested =
            ObjectInputFilter.rejectUndecidedClass(requested);

    return ObjectInputFilter.merge(strictCurrent, strictRequested);
});
~~~

The snippet above is for a policy where each filter is an allowlist: classes not confirmed by that filter are rejected. Do not mechanically apply `rejectUndecidedClass` to a filter that serves only as a reject-list, because `UNDECIDED` may be an intentional result.

`ObjectInputFilter.merge(a, b)` returns `REJECTED` if either filter rejects; returns `ALLOWED` if one allows (and neither rejects); otherwise returns `UNDECIDED`. Therefore, if you need the intersection of two allowlists, convert `UNDECIDED` into rejection for each allowlist before merging. Merely returning the requested filter from the factory can inadvertently drop the JVM-wide policy.

## 8. Protection Limits and Safe Practices

Serialization filtering is a defensive layer for object restoration, not a comprehensive data validation mechanism.

- Filters check classes and resource limits; they do not verify all field values against business rules.
- Filters are not invoked for directly encoded primitives and `String` values; do not rely on them to inspect the content of these values.
- An allowed class may still have `readObject`, `readResolve`, or other behavior that must be audited. Allow only genuinely needed types.
- Filters do not verify sender identity, signatures, or data integrity.
- Do not use a standalone reject-list as a complete solution for untrusted data; prefer explicit allowlists and resource limits.
- Check dependent types in the object graph as well, including superclasses, interfaces, collections, and array element types.
- Choose `maxdepth`, `maxrefs`, `maxbytes`, and `maxarray` based on valid data, then test with the largest acceptable case.
- Log and monitor rejection errors to distinguish invalid data from overly low configured limits.
- Whenever possible, use an exchange format with an explicit schema such as JSON, CBOR, or Protocol Buffers instead of deserializing native Java objects from untrusted sources.

## 9. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Assuming filters are enabled by default | Java does not enable serialization filtering by default | Configure JVM-wide or attach a filter to each stream |
| Attaching the filter after readObject | Objects have already been restored before the filter is set | Attach immediately after creating `ObjectInputStream` |
| Assuming UNDECIDED means reject | UNDECIDED only means the filter makes no decision | Use an allowlist ending with `!*` or `rejectUndecidedClass` where appropriate |
| Setting only maxdepth | The graph can still have too many references, bytes, or huge arrays | Consider all four resource limits |
| Using `pkg.*` to allow subpackages | `.*` matches only classes directly in the package | Use `.**` if subpackages are genuinely needed |
| Placing `!*` before allowed classes | The first matching class pattern decides the outcome | Place allow patterns before reject-all |
| Assuming a stream filter always stacks with the JVM-wide filter | The default filter factory may replace the current filter with the requested filter | Design a clear filter factory or composition |
| Assuming the filter validates fields and business data | Filters focus on classes and graph metrics | Validate objects after reading and verify data provenance |
| Allowing an overly broad package | The package may contain classes not needed by the protocol | Allowlist specific classes or narrow packages |
| Thinking setObjectInputFilter can be called multiple times | Each stream can have its filter set only once before reading objects | Construct the complete filter before starting to read |

## 10. Implementation Checklist

- Determine whether the data genuinely requires Java native serialization.
- If deserialization is required, identify the set of valid classes for each source.
- Set a stream-specific filter immediately after creating `ObjectInputStream`.
- Configure `jdk.serialFilter` for the process-wide baseline policy.
- Set `maxdepth`, `maxrefs`, `maxbytes`, and `maxarray` limits according to valid workloads.
- Use an allowlist with default reject-all when strict class control is required.
- Verify `UNDECIDED` handling and filter combination rules.
- If both global and stream-specific policies are needed, define filter factory behavior explicitly; on JDK 17+, JEP 415 can be used.
- Handle `InvalidClassException` and log rejection decisions.
- Test valid data, classes outside the allowlist, and graphs exceeding limits.
- Validate field values and business invariants after reading.
- Do not treat serialization filters as a substitute for sender authentication, integrity checks, or secure protocol design.

## 11. References

- [JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290)
- [JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415)
- [ObjectInputFilter — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectInputFilter.html)
- [ObjectInputStream — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectInputStream.html)
- [Serialization Filtering — Java SE 17 Guide](https://docs.oracle.com/en/java/javase/17/core/serialization-filtering1.html)

Stream-specific filters suit distinct data contracts; `jdk.serialFilter` establishes a process-wide policy. Combining allowlists, graph limits, and proper composition rules helps reduce risks when an application must read Java serialized objects.