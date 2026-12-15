# Filtering Classes, Array Length, Depth, and Reference Count

Java Serialization Filtering is a mechanism for controlling incoming object graphs during deserialization via `ObjectInputStream`. This mechanism was introduced in JDK 9 via JEP 290 to reduce risks when reading serialization data while limiting the resources a stream can consume.

A filter can inspect the class being read, the length of each array, the depth of the graph, the total number of object references, and the number of bytes consumed. These limits complement one another: an allowlist restricts object types, while size and complexity limits prevent a type-valid graph from being too large or too deep.

## 1. Why Is Serialization Filtering Needed?

`ObjectInputStream` can reconstruct an entire object graph written by `ObjectOutputStream`. An object can reference other objects, arrays, collections, or a nested chain of classes. When reading untrusted data, an application has no control over which graph will appear unless a policy is enforced.

Key risks include:

- **Unexpected class:** the stream contains a class the application component does not intend to handle.
- **Large array:** a very large array creates memory pressure.
- **Deep graph:** many nested objects increase stack depth and processing cost.
- **Too many references:** a graph with a large number of objects/references consumes significant CPU and memory.
- **Large stream:** large input data increases read time and required resources.

Serialization Filtering allows setting policies per `ObjectInputStream` or JVM-wide. The filter is invoked while reading the object graph to decide whether to allow, reject, or defer the decision to another filter.

**Note:** filters are not enabled by default. If the application does not configure a filter via a system/security property or the `ObjectInputFilter` API, `ObjectInputStream` does not automatically apply a filtering policy.

## 2. ObjectInputFilter and FilterInfo

`ObjectInputFilter` is a functional interface with one method:

~~~java
ObjectInputFilter.Status checkInput(
        ObjectInputFilter.FilterInfo filterInfo
);
~~~

`FilterInfo` provides information at the moment the stream is being deserialized:

| Method | Meaning |
|---|---|
| serialClass() | The class being read; may be null when processing a reference to an already-read object |
| arrayLength() | Number of elements of the array being read; -1 if not an array |
| depth() | Current depth of the object graph |
| references() | Total number of objects and references read, including the current item |
| streamBytes() | Number of bytes consumed from the stream |

### serialClass()

If a class is being checked, `serialClass` returns the corresponding `Class`. For an array, the result is the array type, such as `int[]` or `Node[]`.

To check the element type of a multidimensional array, traverse `getComponentType()` until it is no longer an array:

~~~java
Class<?> component = filterInfo.serialClass();

while (component != null && component.isArray()) {
    component = component.getComponentType();
}
~~~

`serialClass` may be `null` when the stream references an object that was already read earlier. In that case, the filter still receives `depth`, `references`, and `streamBytes` to evaluate graph complexity.

`String` is treated as primitive data by serialization and does not invoke the filter. Primitive values are also not filtered as object classes; primitive arrays are still checked as arrays.

### arrayLength()

`arrayLength` returns the number of elements of the current array. A value of `-1` means the callback is not related to an array.

Array limits should be checked before accepting an array:

~~~java
if (info.arrayLength() >= 0 && info.arrayLength() > MAX_ARRAY_LENGTH) {
    return ObjectInputFilter.Status.REJECTED;
}
~~~

`maxarray` is the length limit for each individual array, not the total number of elements across all arrays in the graph. A graph with many small arrays can still be very large; combine `maxarray` with `maxrefs`, `maxdepth`, and `maxbytes` for overall bounds.

### depth()

`depth` is the current depth of the graph being read. The value starts at 1 at the root object and increases during nested object reads; when an object completes, the depth decreases again.

Limiting `depth` helps block overly deep nested structures:

~~~java
if (info.depth() > MAX_DEPTH) {
    return ObjectInputFilter.Status.REJECTED;
}
~~~

Depth is not the number of objects in the graph. A wide graph can have low depth yet very many references; therefore, a `references` limit is also needed.

### references()

`references` is the number of objects and references read from the stream, including the current object. This counter also increments when the stream encodes a reference to an object read earlier.

Limiting `references` helps control graphs with too many nodes or too many links:

~~~java
if (info.references() > MAX_REFERENCES) {
    return ObjectInputFilter.Status.REJECTED;
}
~~~

This is not merely the count of distinct classes or unique objects. A graph can reuse the same object many times while still creating additional references in the stream.

### streamBytes()

`streamBytes` reports the number of bytes consumed from the input stream. This is an implementation-defined metric; it does not necessarily correspond directly to the byte size of the specific object triggering the callback.

Use `streamBytes` to set a byte budget for the stream, but do not interpret it as the exact size of the individual object:

~~~java
if (info.streamBytes() > MAX_STREAM_BYTES) {
    return ObjectInputFilter.Status.REJECTED;
}
~~~

## 3. The Three Filter Statuses

`checkInput` must return one of three values:

| Status | Meaning |
|---|---|
| ALLOWED | The filter accepts the class/object and current limits |
| REJECTED | The filter rejects; object reading is aborted |
| UNDECIDED | The filter makes no conclusion for this case |

`REJECTED` causes `readObject` or `readUnshared` to throw `InvalidClassException`. If the filter returns `null` or throws a `RuntimeException`, reading is also rejected.

`UNDECIDED` does not mean rejected. It lets another filter make a decision; if no filter rejects, deserialization can proceed. Therefore, a filter intended to enforce a strict allowlist must return `REJECTED` for classes not on the list, or be combined with `rejectUndecidedClass` on JDK 17+.

When combining two filters with `ObjectInputFilter.merge`:

- If either filter returns `REJECTED`, the result is `REJECTED`.
- If neither filter rejects and at least one returns `ALLOWED`, the result is `ALLOWED`.
- If both are `UNDECIDED`, the result is `UNDECIDED`.

Do not return `null` from `checkInput`.

## 4. Creating a Custom Filter by Class and Graph Metrics

A custom filter lets you combine an allowlist and thresholds:

~~~java
private static final long MAX_ARRAY = 1000;
private static final long MAX_DEPTH = 20;
private static final long MAX_REFERENCES = 5000;
private static final long MAX_STREAM_BYTES = 1_000_000;

static ObjectInputFilter createFilter() {
    return info -> {
        if (info.arrayLength() >= 0
                && info.arrayLength() > MAX_ARRAY) {
            return ObjectInputFilter.Status.REJECTED;
        }

        if (info.depth() > MAX_DEPTH
                || info.references() > MAX_REFERENCES
                || info.streamBytes() > MAX_STREAM_BYTES) {
            return ObjectInputFilter.Status.REJECTED;
        }

        Class<?> type = info.serialClass();
        if (type == null) {
            return ObjectInputFilter.Status.UNDECIDED;
        }

        while (type.isArray()) {
            type = type.getComponentType();
        }

        if (type.isPrimitive()
                || type == CustomerRecord.class
                || type == Address.class) {
            return ObjectInputFilter.Status.ALLOWED;
        }

        return ObjectInputFilter.Status.REJECTED;
    };
}
~~~

Key points to note:

1. Check metrics before handling `serialClass`, because `serialClass` can be `null`.
2. For arrays, inspect the component type to identify the element type.
3. Allow only the classes that the application component genuinely needs.
4. Limits must be based on the normal graph size of the use case, with a reasonable safety margin.
5. Do not allow every class merely because it belongs to the JDK or the same broad package if the application does not need it.

In the example, primitive arrays are allowed after unwrapping the component type to a primitive. `String` does not invoke the filter under the current serialization mechanism.

## 5. Pattern Filters

For simple policies, a filter can be created from a pattern string via:

~~~java
ObjectInputFilter filter =
        ObjectInputFilter.Config.createFilter(
                "com.example.dto.**;"
                + "maxdepth=20;"
                + "maxrefs=5000;"
                + "maxarray=1000;"
                + "maxbytes=1000000;"
                + "!*"
        );
~~~

Components:

- Class/package patterns allow or reject classes.
- A leading `!` in a pattern means reject matching classes.
- `.*` matches classes directly in the package.
- `.**` matches the package and its subpackages.
- A trailing `*` matches class names by prefix.
- A module name can be prepended before `/` to restrict by module.
- Limits `maxdepth`, `maxrefs`, `maxarray`, and `maxbytes` set graph thresholds.

Patterns are separated by semicolons; whitespace is part of the pattern. Class patterns are evaluated left to right, and the first matching pattern determines `ALLOWED` or `REJECTED`. If no pattern matches, the result is `UNDECIDED`.

For arrays, patterns match the element type rather than the array type name. Limits are still checked before evaluating class patterns. If a limit is exceeded, the filter returns `REJECTED`.

The example above is a package-based allowlist template with a catch-all reject. In a real application, you must include every required class in the object graph, including subclasses, component classes, and supporting types written to the stream by serialization. Avoid overly broad wildcards that render the allowlist meaningless.

## 6. Installing a Filter per ObjectInputStream

A stream-specific filter is appropriate when each read point has its own data contract:

~~~java
try (ObjectInputStream input =
        new ObjectInputStream(source)) {

    input.setObjectInputFilter(createFilter());

    Object value = input.readObject();
}
~~~

`setObjectInputFilter` must be called exactly once and before the first object read via `readObject` or `readUnshared`. You cannot read part of the graph first and install the filter afterward.

You can use `getObjectInputFilter()` to inspect the current filter. If a stream already has a non-null filter, you cannot replace it with `null`. When a filter rejects an object, `readObject` throws `InvalidClassException` and the stream is in a state from which reading cannot reliably continue; close the stream and handle the error at the calling layer.

## 7. Installing a JVM-Wide Filter

If an application has a common policy for most deserialization, a JVM-level filter can be installed:

~~~java
ObjectInputFilter globalFilter =
        ObjectInputFilter.Config.createFilter(
                "com.example.dto.**;"
                + "maxdepth=20;"
                + "maxrefs=5000;"
                + "maxarray=1000;"
                + "maxbytes=1000000;"
                + "!*"
        );

ObjectInputFilter.Config.setSerialFilter(globalFilter);
~~~

It can also be configured via a system property when launching the JVM:

~~~bash
java -Djdk.serialFilter="com.example.dto.**;maxdepth=20;maxrefs=5000;maxarray=1000;maxbytes=1000000;!*" Application
~~~

`Config.setSerialFilter` sets the JVM-wide filter only once. If a filter has already been configured via the system property or set previously, another call may throw `IllegalStateException`. Configure it during the bootstrap phase before the application begins processing serialization data.

Do not call `System.setProperty("jdk.serialFilter", ...)` after `ObjectInputFilter.Config` has initialized and expect the filter to be installed; the system property must be supplied when launching the JVM.

JVM-wide filters and stream-specific filters can be combined. Combination behavior depends on the active filter factory; do not assume the two filters are automatically intersected in the way the application desires. If both the global policy and the stream policy must be preserved simultaneously, explicitly define how they combine and ensure `REJECTED` is always respected.

## 8. Context-Specific Filter Factory Since Java 17

JEP 415 added context-specific filter factories in JDK 17. A factory is a `BinaryOperator<ObjectInputFilter>` invoked when an `ObjectInputStream` is created and when a stream-specific filter is set.

The factory receives the current filter and the requested filter, then selects or combines the appropriate filter. It can use contextual information such as `ThreadLocal`, caller, module, or class loader to choose a distinct policy for each application component.

~~~java
ObjectInputFilter.Config.setSerialFilterFactory(
        (current, requested) -> {
            ObjectInputFilter combined =
                    ObjectInputFilter.merge(current, requested);

            return combined == null
                    ? null
                    : ObjectInputFilter.rejectUndecidedClass(combined);
        }
);
~~~

This snippet illustrates a factory that merges the current filter and the new filter, then rejects any remaining `UNDECIDED` classes. This is an example of a strict policy; the application must ensure all valid classes are allowed by one of the filters.

The factory can only be configured once and must be set before any `ObjectInputStream` is created. The APIs `allowFilter`, `rejectFilter`, `merge`, and `rejectUndecidedClass` were also added in Java 17. When Java 9 compatibility is needed, do not call these APIs in Java 9 baseline code; use `checkInput` and Java 9 APIs such as `createFilter`, `setSerialFilter`, and `setObjectInputFilter`.

## 9. Runnable Example With Java 9+

Create the file **SerializationFilterDemo.java**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InvalidClassException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;

public class SerializationFilterDemo {
    static final class SafeRecord implements Serializable {
        private static final long serialVersionUID = 1L;
        final String name;
        final int[] values;
        final Node child;
        final Node[] links;

        SafeRecord(String name, int[] values, Node child, Node[] links) {
            this.name = name;
            this.values = values;
            this.child = child;
            this.links = links;
        }
    }

    static final class Node implements Serializable {
        private static final long serialVersionUID = 1L;
        final Node next;

        Node(Node next) {
            this.next = next;
        }
    }

    static final class DeniedRecord implements Serializable {
        private static final long serialVersionUID = 1L;
        final String value = "not allowed";
    }

    static ObjectInputFilter filter(
            long maxArray,
            long maxDepth,
            long maxReferences,
            long maxBytes) {
        return info -> {
            if (info.arrayLength() >= 0
                    && info.arrayLength() > maxArray) {
                return ObjectInputFilter.Status.REJECTED;
            }
            if (info.depth() > maxDepth
                    || info.references() > maxReferences
                    || info.streamBytes() > maxBytes) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }
            while (type.isArray()) {
                type = type.getComponentType();
            }
            if (type.isPrimitive()
                    || type == SafeRecord.class
                    || type == Node.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };
    }

    static byte[] serialize(Object value) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream output = new ObjectOutputStream(bytes)) {
            output.writeObject(value);
        }
        return bytes.toByteArray();
    }

    static Object deserialize(
            byte[] bytes,
            long maxArray,
            long maxDepth,
            long maxReferences,
            long maxBytes) throws IOException, ClassNotFoundException {
        try (ObjectInputStream input =
                     new ObjectInputStream(new ByteArrayInputStream(bytes))) {
            input.setObjectInputFilter(
                    filter(maxArray, maxDepth, maxReferences, maxBytes)
            );
            return input.readObject();
        }
    }

    static void expectRejected(
            String label,
            Object value,
            long maxArray,
            long maxDepth,
            long maxReferences,
            long maxBytes) throws Exception {
        try {
            deserialize(
                    serialize(value),
                    maxArray,
                    maxDepth,
                    maxReferences,
                    maxBytes
            );
            throw new AssertionError(label + " should have been rejected");
        } catch (InvalidClassException expected) {
            System.out.println(label + " rejected");
        }
    }

    static Node chain(int count) {
        Node node = null;
        for (int i = 0; i < count; i++) {
            node = new Node(node);
        }
        return node;
    }

    public static void main(String[] args) throws Exception {
        Node shared = new Node(null);
        SafeRecord safe = new SafeRecord(
                "safe",
                new int[] {1, 2, 3},
                shared,
                new Node[] {shared, shared}
        );
        SafeRecord accepted = (SafeRecord) deserialize(
                serialize(safe), 8, 10, 100, 4096
        );
        System.out.println("accepted: " + accepted.name);

        expectRejected(
                "class",
                new DeniedRecord(),
                8, 10, 100, 4096
        );

        expectRejected(
                "array",
                new SafeRecord(
                        "large",
                        new int[20],
                        null,
                        new Node[0]
                ),
                8, 10, 100, 4096
        );

        expectRejected(
                "depth",
                new SafeRecord(
                        "deep",
                        new int[] {1},
                        chain(8),
                        new Node[0]
                ),
                8, 4, 100, 4096
        );

        expectRejected(
                "references",
                new SafeRecord(
                        "many references",
                        new int[] {1},
                        shared,
                        new Node[] {
                                shared, shared, shared, shared,
                                shared, shared, shared, shared
                        }
                ),
                8, 10, 5, 4096
        );
    }
}
~~~

Compile and run:

~~~bash
javac SerializationFilterDemo.java
java SerializationFilterDemo
~~~

Exact stdout output:

~~~text
accepted: safe
class rejected
array rejected
depth rejected
references rejected
~~~

Explanation:

- `SafeRecord` and `Node` are on the allowlist; the small graph is accepted.
- `DeniedRecord` is not on the allowlist, so it is rejected.
- `int[20]` exceeds `maxArray = 8`, so it is rejected.
- The nested `Node` chain exceeds `maxDepth = 4`, so it is rejected.
- The `Node[]` array containing many references to the same object exceeds `maxReferences = 5`, so it is rejected.

The program uses a per-stream filter and sets the filter before `readObject`. The example was compiled using the Java 9 API with `javac --release 9` and run on JDK 24.0.2.

## 10. What Filters Do Not Do

Serialization Filtering is a defensive layer for deserialization, not a complete sandbox.

Filters do not replace:

- Validating business data after objects are created.
- Checking field values, ownership, transaction state, or multi-field invariants.
- Verifying signatures, provenance, or integrity of the file/stream.
- Bounding all CPU costs or arbitrary behavior in deserialization code.
- Completely eliminating the risks of Java native serialization.

Methods such as `readObject`, `readExternal`, `readResolve`, and related code can still execute application logic. Allow only necessary classes, set reasonable graph limits, and validate data after reading.

When designing new protocols, prefer data formats with a clear schema and parsers built for untrusted data. If you must read Java serialization from external sources, do not use a standalone reject-list as the primary control; a context-specific allowlist is generally safer.

## 11. Common Mistakes

**Assuming filters are enabled by default:** there is no filter if neither the application nor the JVM has configured one. Install a filter before starting deserialization.

**Checking only classes while ignoring graph metrics:** valid classes can still appear in an oversized array or an overly deep graph. Combine class policies with `maxarray`, `maxdepth`, `maxrefs`, and `maxbytes`.

**Confusing references with the number of distinct object classes:** `references` is the counter of objects/references in the stream, including back-references; it is not just the count of unique classes.

**Ignoring null serialClass:** callbacks can be invoked for references to already-read objects. When the class is `null`, you must still check `depth`, `references`, and `streamBytes`.

**Allowing every class in java.base:** this module contains a vast number of types. Allow only the classes actually needed by the graph.

**Using UNDECIDED as rejection:** `UNDECIDED` does not mean `REJECTED`. For a strict allowlist, return `REJECTED` for unrecognized classes or use `rejectUndecidedClass` on Java 17+.

**Setting the filter after readObject:** `setObjectInputFilter` can only be called once before the first object read. Setting it after the stream has read throws `IllegalStateException`.

**Calling setSerialFilter multiple times:** the JVM-wide filter can be configured only once. Set it during bootstrap or via `jdk.serialFilter` at launch.

**Assuming global and stream filters are always combined:** combination behavior depends on the filter factory. Verify and design the factory if multiple policies must be applied simultaneously.

**Treating the filter as complete data validation:** the filter checks classes and resource metrics; business data must still be validated after deserialization.

## 12. Design Checklist

- Identify the exact classes permitted in each deserialization context.
- Prefer small, specific class/package allowlists.
- Check array element types, including multidimensional arrays.
- Set `maxarray` for each array.
- Set `maxdepth` for nested graphs.
- Set `maxrefs` for the total number of objects/references.
- Set `maxbytes` for the stream data budget.
- Handle a `null` `serialClass` by still checking graph metrics.
- Return `ALLOWED`, `REJECTED`, or `UNDECIDED`; never return `null`.
- Install the filter before the first `readObject`/`readUnshared` call.
- Configure the JVM-wide filter once and verify the filter factory when multiple contexts exist.
- Use a JEP 415 factory from Java 17+ when per-context policies are needed.
- Validate fields and invariants after the object graph is reconstructed.
- Do not treat Java native serialization as a safe format for untrusted data.

## References

- [JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290)
- [JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415)
- [ObjectInputFilter — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/ObjectInputFilter.html)
- [ObjectInputFilter.Config — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/ObjectInputFilter.Config.html)
- [ObjectInputStream — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/ObjectInputStream.html)
- [Java Serialization Filters — Java SE 24 Guide](https://docs.oracle.com/en/java/javase/24/core/java-serialization-filters.html)