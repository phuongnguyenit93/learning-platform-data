# Defining Allowed Data Types Before Accepting Input

## Objectives

After this lesson, you will be able to:

- Explain why Java Serialization data must be filtered before restoring objects.
- Use `ObjectInputFilter` to build an allowlist of classes permitted for deserialization.
- Limit object graph depth, reference count, stream size, and array length.
- Distinguish between `ALLOWED`, `REJECTED`, and `UNDECIDED`.
- Attach a filter to an individual `ObjectInputStream` or configure a JVM-wide filter.
- Understand the role of a filter factory in applications with multiple contexts.
- Recognize the limitations of serialization filtering and validate data after deserialization.

## 1. Why Must Allowed Data Types Be Defined?

Java Serialization can restore an object graph from a byte stream using `ObjectInputStream`. When reading the stream, the runtime may have to load classes, allocate objects, and execute serialization hooks defined by classes, such as `readObject`, `readExternal`, or `readResolve`.

If an application receives serialized data from an untrusted source, letting the stream decide which classes are restored can open the door to gadget chains, unintended behavior execution, or excessive resource consumption.

A defensive approach is to define the data contract of each receiving point up front: which classes that endpoint or component actually needs, what structure the object graphs have, and what resource limits are reasonable. While reading the stream, the filter checks classes and object graph metrics against this policy.

Java 9 added `ObjectInputFilter` (JEP 290) to filter data during deserialization. This API remains present in current JDKs. Java 17 added filter factories per JEP 415 to select or combine filters by context.

**Note:** The filter is invoked while `ObjectInputStream` is reading and restoring the object graph. It is not a network filter running before bytes are received from a socket. If you need to limit total request size before reading the stream, enforce limits at the transport layer or with a dedicated input stream.

## 2. What Does ObjectInputFilter Check?

`ObjectInputFilter` belongs to package `java.io` and is a functional interface. An application provides a `checkInput(FilterInfo)` function to decide whether a class or object graph state is allowed to proceed.

Information the filter receives through `ObjectInputFilter.FilterInfo`:

| Method | Meaning |
|---|---|
| `serialClass()` | The class being checked; may be `null` on a metric-only callback |
| `arrayLength()` | Array length; negative value if the check is not for an array |
| `depth()` | Depth of the object graph at the time of the check |
| `references()` | Number of objects/references already read from the stream |
| `streamBytes()` | Number of stream bytes consumed at the time of the check |

As a result, the filter can check both **data types** and **resource consumption**. A class on the allowlist can still be rejected if the graph is too deep, has too many references, has an oversized array, or exceeds the stream limit.

The filter does not check all business field values. For instance, it does not automatically verify `quantity > 0`, order code format, or whether a string is domain-valid. Those conditions must be checked after the object has been deserialized.

## 3. The Three Filter Statuses

`checkInput` returns one of three values:

| Status | Meaning |
|---|---|
| `ALLOWED` | This filter approves the class or metric under evaluation |
| `REJECTED` | Rejected; the object read operation will fail |
| `UNDECIDED` | This filter makes no decision |

A common point of confusion is that `UNDECIDED` **is not equivalent to rejection**. If the only active filter returns `UNDECIDED` for a class, deserialization can continue.

For a strict allowlist:

- Return `ALLOWED` for explicitly listed classes.
- Return `REJECTED` for other classes.
- When `serialClass()` is `null`, there is no class to compare; you may return `UNDECIDED` after checking metrics.

If the filter returns `REJECTED`, `ObjectInputStream.readObject()` throws `InvalidClassException`. Do not catch the error and continue reading objects from the same stream as if the graph were still trustworthy.

## 4. Building an Allowlist From the Data Contract

An allowlist should enumerate the exact data types the receiving component actually requires. For example, an endpoint that only accepts `InputRecord` should not allow an entire application package or every class on the classpath.

~~~java
Set<Class<?>> allowed = new HashSet<>();
allowed.add(InputRecord.class);
~~~

When an object has fields referencing another class, that class may also appear in the object graph and must be evaluated separately. For arrays, the filter receives the array class and length; only allow arrays whose component type fits the data contract.

Do not add a broad package to the allowlist just to make deserialization errors go away. Every added class increases the surface area of behavior that can be triggered during object restoration. Exercise particular caution with classes that have custom serialization hooks, complex collections, or library dependencies.

Primitive fields do not create separate object classes in the graph. In current `ObjectInputStream` implementations, `String` is handled like a primitive with respect to filtering and does not trigger a `checkInput` callback. Therefore, an allowlist does not inspect the contents or length of individual strings; use `streamBytes` to limit total bytes read and validate strings against business rules after deserialization.

## 5. Combining an Allowlist With Object Graph Limits

Checking classes alone is not enough. A graph containing only valid classes can still consume excessive memory or time.

Commonly used limits:

- **Depth:** limits the number of nested object levels.
- **References:** limits the total number of objects/references in the graph.
- **Stream bytes:** limits the number of bytes read.
- **Array length:** limits the number of elements in each array.

Policy example:

~~~java
private static final long MAX_DEPTH = 8;
private static final long MAX_REFERENCES = 100;
private static final long MAX_STREAM_BYTES = 64 * 1024;
private static final long MAX_ARRAY_LENGTH = 256;
~~~

These numbers are examples only. Choose them based on your schema, valid request sizes, and the application's resource limits. There is no single set of limits suitable for every system.

If the filter detects a metric exceeding its threshold, return `REJECTED` even when the class being checked is on the allowlist.

## 6. Attaching a Filter to an ObjectInputStream

For a receiving point with its own contract, it is usually easiest to control by attaching the filter immediately after creating `ObjectInputStream` and before the first `readObject()` call:

~~~java
try (ObjectInputStream input =
        new ObjectInputStream(source)) {

    input.setObjectInputFilter(filter);
    Object value = input.readObject();
}
~~~

`setObjectInputFilter` can only be called once per stream and must be called before reading objects. Therefore, establish the policy as soon as you create the stream, before passing the stream to other code.

You can read back the current filter using `getObjectInputFilter()` for diagnostics. If a filter factory is configured for the JVM, the effective filter of the stream is the result returned by the factory.

## 7. Complete Example: Accepting Only InputRecord and Limiting the Graph

Create the file **SerializationAllowListDemo.java**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InvalidClassException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

public class SerializationAllowListDemo {

    private static final long MAX_DEPTH = 4;
    private static final long MAX_REFERENCES = 32;
    private static final long MAX_BYTES = 4096;
    private static final long MAX_ARRAY_LENGTH = 16;

    private static final Set<Class<?>> ALLOWED_CLASSES =
            Collections.unmodifiableSet(
                    new HashSet<>(Arrays.<Class<?>>asList(
                            InputRecord.class)));

    private static final class InputRecord implements Serializable {
        private static final long serialVersionUID = 1L;

        private final String id;
        private final int quantity;
        private final InputRecord child;

        InputRecord(String id, int quantity, InputRecord child) {
            this.id = id;
            this.quantity = quantity;
            this.child = child;
        }
    }

    private static final class UnexpectedPayload
            implements Serializable {
        private static final long serialVersionUID = 1L;
        private final String value = "unexpected";
    }

    private static ObjectInputFilter allowListedFilter() {
        return info -> {
            if (info.depth() > MAX_DEPTH
                    || info.references() > MAX_REFERENCES
                    || info.streamBytes() > MAX_BYTES
                    || (info.arrayLength() >= 0
                        && info.arrayLength() > MAX_ARRAY_LENGTH)) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }

            return ALLOWED_CLASSES.contains(type)
                    ? ObjectInputFilter.Status.ALLOWED
                    : ObjectInputFilter.Status.REJECTED;
        };
    }

    private static byte[] serialize(Object value) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream output =
                new ObjectOutputStream(bytes)) {
            output.writeObject(value);
        }
        return bytes.toByteArray();
    }

    private static Object deserialize(byte[] bytes)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            // Set the filter before the first readObject call.
            input.setObjectInputFilter(allowListedFilter());
            return input.readObject();
        }
    }

    private static InputRecord chain(int count) {
        InputRecord result = null;
        for (int i = count; i >= 1; i--) {
            result = new InputRecord("node-" + i, i, result);
        }
        return result;
    }

    private static boolean rejected(Object value)
            throws IOException, ClassNotFoundException {
        try {
            deserialize(serialize(value));
            return false;
        } catch (InvalidClassException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        Object accepted = deserialize(serialize(
                new InputRecord("order-17", 3, null)));

        System.out.println("allowed type = "
                + accepted.getClass().getSimpleName());

        System.out.println("unexpected type rejected = "
                + rejected(new UnexpectedPayload()));

        System.out.println("excessive depth rejected = "
                + rejected(chain(8)));
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out SerializationAllowListDemo.java
java -cp out SerializationAllowListDemo
~~~

Exact output:

~~~text
allowed type = InputRecord
unexpected type rejected = true
excessive depth rejected = true
~~~

The example demonstrates three cases:

1. `InputRecord` is on the allowlist and the graph is within limits, so it is accepted.
2. `UnexpectedPayload` is not on the allowlist, so it is rejected.
3. The nested `InputRecord` chain exceeds `MAX_DEPTH`, so it is rejected even though every node belongs to an allowed class.

The same example is compatible with Java 9 because `ObjectInputFilter` and `ObjectInputStream.setObjectInputFilter` have existed since Java 9:

~~~bash
javac --release 9 -Xlint:all -d out9 SerializationAllowListDemo.java
java -cp out9 SerializationAllowListDemo
~~~

## 8. Pattern Filters and JVM-Wide Configuration

For simple policies, a filter can be created from a pattern string via:

~~~java
ObjectInputFilter filter =
        ObjectInputFilter.Config.createFilter(
                "com.example.dto.*;maxdepth=8;maxrefs=100;"
                + "maxbytes=65536;maxarray=256;!*");
~~~

A pattern filter can specify:

- Allowed class or package names.
- Patterns rejecting specific classes.
- `maxdepth`, `maxrefs`, `maxbytes`, and `maxarray`.
- `!*` to reject classes not matched by preceding allow patterns.

Pattern ordering must be designed carefully. Broad package patterns can inadvertently permit unnecessary classes. For small allowlists or custom logic checks, a custom filter is often clearer.

A JVM-wide filter can be configured via a system property at startup:

~~~bash
java -Djdk.serialFilter="com.example.dto.*;maxdepth=8;maxrefs=100;maxbytes=65536;maxarray=256;!*" -jar app.jar
~~~

Or set in code before streams are created:

~~~java
ObjectInputFilter.Config.setSerialFilter(filter);
~~~

The JVM-wide filter can only be configured once. Filtering is not enabled automatically if the application does not configure a filter or filter factory.

## 9. Filter Factory and Context-Specific Policies

An application may have multiple deserialization points with different contracts. For example, one module accepts `OrderRequest`, while another accepts `AuditEvent`. A single JVM-wide allowlist may be too broad for each individual context or too narrow for certain libraries.

Java 17 added the filter factory API via `ObjectInputFilter.Config.setSerialFilterFactory` and the `jdk.serialFilterFactory` property (JEP 415). The factory is invoked when an `ObjectInputStream` is created and when the stream's filter is set. It receives the current filter and the requested filter, then decides the final filter for the stream.

The factory can use application context—such as thread-local, module, class loader, or caller—to choose a policy. When you need to ensure both the JVM-wide filter and stream-specific filters are applied, design the factory to combine them explicitly.

Do not assume the JVM-wide filter and a filter attached via `setObjectInputFilter` are always automatically merged. The default built-in factory supplies the static filter on stream creation and can replace it when a stream-specific filter is attached. If the system requires a combined policy, configure an appropriate factory and test that path.

Java 17 also added utilities such as `ObjectInputFilter.merge(...)` and `ObjectInputFilter.rejectUndecidedClass(...)`. They assist in building composite filters and policies that reject undecided classes, but they do not select the allowlist on behalf of the application.

## 10. What Serialization Filters Do Not Guarantee

Serialization filtering is an important defensive layer, but it is not a sandbox and does not make deserializing untrusted data completely safe.

- Filters do not validate business contents of fields. Validate data after deserialization.
- Filters do not replace byte limits at the network or file layer prior to reading.
- Filters do not prevent dangerous behavior inside classes you have allowed. Only allow classes whose serialization hooks have been audited.
- Filters do not guarantee that all vulnerabilities in libraries or the application are prevented.
- Filters apply only to Java Object Serialization via `ObjectInputStream`; they do not automatically filter JSON, XML, YAML, or other protocols.
- Filters do not replace sender authentication, integrity checks, authorization, or transport encryption.

When designing new protocols, prefer data formats with an explicit schema and bounded parsers. Avoid accepting Java serialized objects from users or external systems when there is no genuine compatibility reason.

## 11. Common Mistakes

### Assuming Filtering Is Enabled by Default

Without a configured filter, `ObjectInputStream` does not automatically have an application allowlist. Configure a stream-specific or JVM-wide policy.

### Returning UNDECIDED for Unrecognized Classes

`UNDECIDED` is not rejection. For a strict allowlist, classes outside the list must return `REJECTED`.

### Checking Only Classes While Ignoring Graph Size

A graph containing only valid classes can still be too deep, have too many references, or contain oversized arrays. Always set appropriate resource limits.

### Allowing an Entire Package to Fix Deserialization Errors

A package may contain unnecessary classes or classes with complex serialization hooks. Allow only the specific DTOs required.

### Attaching the Filter After the First readObject

`setObjectInputFilter` must be called before reading objects and can only be called once per stream. Attach it immediately after creating the stream.

### Assuming Filters Validate Every Field Value

Filters check classes and graph metrics; they do not replace domain validation. Check ranges, lengths, formats, and invariants after deserialization.

### Assuming Stream Filters Always Combine With Global Filters

Combination behavior depends on the filter factory. Configure a factory and test explicitly if both policies must be enforced.

### Treating an Allowlist as an Absolute Safety Guarantee

Allowed classes may still contain custom serialization logic. Minimize the number of allowed classes, review hooks, and avoid deserializing untrusted data when possible.

## 12. Checklist

- [ ] Identified the exact DTOs and classes that need to be restored at the receiving point.
- [ ] Created a small allowlist matching the data contract.
- [ ] Returned `REJECTED` for classes outside the allowlist.
- [ ] Handled `serialClass() == null` as a metric callback rather than mistaking it for an allowed class.
- [ ] Set limits for depth, references, stream bytes, and array length.
- [ ] Called `setObjectInputFilter` before the first object read.
- [ ] Verified that a JVM-wide filter is not enabled automatically unless configured.
- [ ] Understood the Java 17+ filter factory and filter combination policy.
- [ ] Validated field values and invariants after deserialization.
- [ ] Audited serialization hooks of every allowed class.
- [ ] Avoided deserializing untrusted data when an appropriate alternative format is available.
- [ ] Compiled and ran the example with Java 9+.

## 13. References

- [Java SE 25 API: ObjectInputFilter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectInputFilter.html)
- [Java SE 25 API: ObjectInputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ObjectInputStream.html)
- [Java SE 25 Guide: Java Serialization Filters](https://docs.oracle.com/en/java/javase/25/core/java-serialization-filters.html)
- [JEP 290: Filter Incoming Serialization Data](https://openjdk.org/jeps/290)
- [JEP 415: Context-Specific Deserialization Filters](https://openjdk.org/jeps/415)
