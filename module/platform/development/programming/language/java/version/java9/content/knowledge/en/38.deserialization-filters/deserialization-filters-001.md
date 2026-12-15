# The Current Defensive Role of ObjectInputFilter

## 1. What Risks Does ObjectInputFilter Address?

Java Serialization can reconstruct an object graph from a byte stream using `ObjectInputStream`. This process can instantiate objects, restore reference relationships, and execute hooks such as `readObject`, `readResolve`, or logic defined in the deserialized class. Therefore, accepting a serialized stream from an external source is equivalent to allowing external data to participate in the application's object creation process.

`ObjectInputFilter` is a filtering mechanism introduced in Java 9 via JEP 290. The filter is invoked while reading objects to decide:

- Which classes are permitted to appear in the object graph.
- Whether an array exceeds a size limit.
- Whether the object graph is too deep or contains too many references.
- Whether the consumed byte stream exceeds a budget.

The goal is to narrow the set of deserialized classes to fit the context and limit graph complexity. Filters help improve an application's defense and resilience, but they do not turn Java Serialization into a safe format for accepting untrusted data.

Whenever possible, avoid deserializing untrusted data. Prefer data formats with an explicit schema and an appropriate parser such as JSON or Protocol Buffers, and validate the data before using it. If Java Serialization is still required, use a stream-specific filter and perform business-logic validation after deserialization.

## 2. When Is the Filter Invoked and What Can It Check?

An `ObjectInputFilter` has the method:

~~~java
ObjectInputFilter.Status checkInput(
        ObjectInputFilter.FilterInfo filterInfo);
~~~

`FilterInfo` provides the following information:

| Method | Meaning |
|---|---|
| `serialClass()` | The class being checked; may be `null` when checking only metrics/references |
| `arrayLength()` | The length of the array being created; `-1` if not an array |
| `depth()` | The current depth of the object graph |
| `references()` | The cumulative number of objects/references read, including the current element |
| `streamBytes()` | The number of stream bytes consumed as reported by the ObjectInputStream implementation |

The filter is invoked when reading objects, classes, and arrays. It may also be invoked when the stream references an already-read object to update metrics. Primitives and `String` values encoded directly in the stream do not invoke the class filter; therefore, you must limit total bytes and validate `String`/primitive values yourself after reading.

Metric values are snapshots taken during reading. `streamBytes()` is the number of bytes consumed so far, not the exact final size of the entire stream. `depth()` starts at 1 at the root object and increases with nested object reads.

The filter does not automatically validate field contents. For example, allowing the `UserMessage` class does not mean its internal `role` string can only be `"reader"` or `"writer"`. The application must still verify invariants, string lengths, enums, ownership, and business constraints after reading.

## 3. The Three Statuses: ALLOWED, REJECTED, and UNDECIDED

Each check must return one of three statuses:

| Status | Meaning |
|---|---|
| `ALLOWED` | The filter confirms the current class/graph is permitted |
| `REJECTED` | The filter rejects; the current read operation is aborted |
| `UNDECIDED` | The filter makes no conclusion for this information |

A very important point: `UNDECIDED` does not mean rejected. If no other filter returns `REJECTED`, `ObjectInputStream` may still proceed with deserialization. A filter that only returns `UNDECIDED` for all classes does not create an allowlist.

When building an allowlist, return `REJECTED` for classes outside the allowed set. From Java 17 onward, `ObjectInputFilter.rejectUndecidedClass(filter)` can convert undecided results into rejected for classes, with special rules for primitive arrays and object arrays.

If the filter returns `REJECTED`, returns `null`, or throws a `RuntimeException`, the running `readObject()`/`readUnshared()` operation fails with `InvalidClassException`. Handle this error as an invalid or disallowed stream.

## 4. Building an Allowlist Based on the Actual Object Graph

A proactive defense is to specify the exact data types that a deserialization point needs to accept. For example, an endpoint that only accepts `Message` can allow that exact class and any necessary array types; another endpoint can have its own allowlist.

A class-based filter can be written as follows:

~~~java
ObjectInputFilter filter = info -> {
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

When building an allowlist, account for all classes that appear in the graph:

- The root class written to the stream.
- `Serializable` classes referenced via fields.
- `Serializable` superclasses and interfaces explicitly recorded in the stream.
- Array types created during object graph reconstruction.
- Proxy classes or replacement classes returned by `readResolve`/`resolveObject` if used by the use case.

Do not expand an allowlist merely to make an arbitrary stream deserialize successfully. If an unexpected class appears, review the data contract and stream origin before deciding to allow it.

For generic types such as `List<T>`, the actual element types still appear in the stream and must be evaluated. Allowing `ArrayList` does not mean every object type stored inside it is safe.

## 5. Resource Limits: depth, references, bytes, and array

A class allowlist alone is not sufficient. A graph composed solely of allowed classes can still be too deep, too large, or consume abnormal amounts of resources.

Four commonly used limits:

- `maxdepth`: limits the object graph depth.
- `maxrefs`: limits the number of objects/references.
- `maxbytes`: limits the number of bytes read from the stream.
- `maxarray`: limits the length of each array.

Custom filter example:

~~~java
private static final long MAX_DEPTH = 8;
private static final long MAX_REFERENCES = 100;
private static final long MAX_STREAM_BYTES = 16_384;
private static final long MAX_ARRAY_LENGTH = 64;

ObjectInputFilter filter = info -> {
    if (info.depth() > MAX_DEPTH
            || info.references() > MAX_REFERENCES
            || info.streamBytes() > MAX_STREAM_BYTES
            || info.arrayLength() > MAX_ARRAY_LENGTH) {
        return ObjectInputFilter.Status.REJECTED;
    }

    // Continue class allowlist checks here.
    return ObjectInputFilter.Status.UNDECIDED;
};
~~~

The numbers are only examples. Derive limits from valid business graph sizes, measure real data, and set a safe margin. Do not use one shared set of numbers for every deserialization stream.

Graph limits do not replace transport-layer limits. You should limit request size before feeding bytes into `ObjectInputStream`, apply timeouts to data reception, and limit concurrent requests. `maxbytes` checks bytes consumed during deserialization and does not replace HTTP/socket upload limits.

## 6. Pattern Filters and JVM-Wide Configuration

Java 9 allows creating a filter from a pattern string via:

~~~java
ObjectInputFilter filter =
        ObjectInputFilter.Config.createFilter(
                "maxdepth=8;maxrefs=100;maxbytes=16384;maxarray=64;"
                + "com.example.dto.*;!*");
~~~

Patterns are separated by semicolons:

- `maxdepth=n`, `maxrefs=n`, `maxbytes=n`, `maxarray=n` set resource limits.
- A class or package name allows the matching classes.
- Prefixing a pattern with `!` rejects matching classes/packages.
- `!*` at the end rejects classes not allowed by preceding patterns.

The example above is only an illustrative template for a DTO package; when applying it, include all valid classes and array types of the actual graph. Patterns may include a module name to narrow the scope.

A JVM-wide filter can be installed via a system property at startup:

~~~bash
java -Djdk.serialFilter="maxdepth=20;maxrefs=1000;maxbytes=1000000;maxarray=100000;com.example.dto.*;!*" com.example.Main
~~~

Or configured via the API before any `ObjectInputStream` instances are created:

~~~java
ObjectInputFilter globalFilter =
        ObjectInputFilter.Config.createFilter(
                "maxdepth=20;maxrefs=1000;maxbytes=1000000;maxarray=100000;"
                + "com.example.dto.*;!*");

ObjectInputFilter.Config.setSerialFilter(globalFilter);
~~~

The JVM-wide filter serves as a process-wide baseline. It only takes effect when configured; Java does not enable a safe default allowlist for all applications. Configuration should be established early during startup and only once.

## 7. Stream-Specific Filters for Each ObjectInputStream

When each stream has its own data contract, set the filter directly on the stream:

~~~java
try (ObjectInputStream in =
        new ObjectInputStream(inputStream)) {
    in.setObjectInputFilter(filter);
    Object value = in.readObject();
}
~~~

`setObjectInputFilter` must be called before the first object read and can only be set once per stream. Set the filter immediately after creating the `ObjectInputStream`, before calling `readObject()` or `readUnshared()`.

This is the appropriate place to attach allowlists per endpoint, message type, file format, or library. Each entry point should have a clear policy and dedicated tests.

### Notes When Combining a Global Filter with a Stream Filter

Do not assume that a JVM-wide filter and a stream-specific filter are always automatically merged into a single policy. With the built-in filter factory, the global filter is used when `ObjectInputStream` is created; if the application subsequently calls `setObjectInputFilter`, the stream-specific filter replaces the current global filter.

If the application needs both the global baseline and a stream-specific allowlist enforced together, configure a custom filter factory on Java 17 or later to compose the filters. Do not allow a stream-specific filter to accidentally drop the process-wide protection baseline.

## 8. Java 17+: Context-Specific Filter Factory (JEP 415)

JEP 415 was introduced in Java 17 so applications can select or combine filters based on the context of each `ObjectInputStream`. A filter factory is a `BinaryOperator<ObjectInputFilter>` invoked when a stream is created and when a stream-specific filter is set.

The factory can choose a policy based on information such as:

- Thread-local context or request scope.
- Call stack/caller of the deserialization site.
- Module, library, or class loader.
- The global filter and the requested stream-specific filter.

Configuring the factory can only be done once and must happen before any `ObjectInputStream` is created. The example below combines global resource limits with a stream-specific allowlist, then rejects any remaining undecided classes:

~~~java
ObjectInputFilter.Config.setSerialFilterFactory((current, requested) -> {
    if (current == null) {
        return requested;
    }
    if (requested == null) {
        return current;
    }
    return ObjectInputFilter.rejectUndecidedClass(
            ObjectInputFilter.merge(current, requested));
});
~~~

In this factory:

- When the constructor runs, `current` may be `null` and `requested` is the global filter.
- When the application calls `setObjectInputFilter`, `current` is the current filter and `requested` is the stream's filter.
- `merge` returns `REJECTED` if either filter rejects; returns `ALLOWED` if neither rejects and at least one allows; otherwise returns `UNDECIDED`.
- `rejectUndecidedClass` prevents classes outside the allowlist from slipping through just because every filter was undecided.

The factory must maintain a consistent policy and not return `null` to accidentally remove an existing filter. If using a `ThreadLocal` to choose a filter, restore the context in a `finally` block so the next request on the same thread does not receive the wrong policy.

## 9. Filter Helpers Added in Java 17

Java 17 added helpers to create and combine filters:

~~~java
ObjectInputFilter allowDto = ObjectInputFilter.allowFilter(
        type -> type == Message.class,
        ObjectInputFilter.Status.REJECTED);

ObjectInputFilter denyProxy = ObjectInputFilter.rejectFilter(
        type -> java.lang.reflect.Proxy.isProxyClass(type),
        ObjectInputFilter.Status.UNDECIDED);

ObjectInputFilter combined =
        ObjectInputFilter.merge(allowDto, denyProxy);

ObjectInputFilter strict =
        ObjectInputFilter.rejectUndecidedClass(combined);
~~~

- `allowFilter(predicate, otherStatus)`: returns `ALLOWED` when the predicate is true; otherwise returns `otherStatus`; if the class is `null`, returns `UNDECIDED`.
- `rejectFilter(predicate, otherStatus)`: returns `REJECTED` when the predicate is true; otherwise returns `otherStatus`; if the class is `null`, returns `UNDECIDED`.
- `merge(first, second)`: combines two results according to reject-takes-precedence rules.
- `rejectUndecidedClass(filter)`: converts an undecided class result into rejected, with special handling for arrays.

These helpers do not automatically choose the right allowlist for the application. Predicates must still be designed from the actual object graph contract.

## 10. Runnable Java Example: Allowlist and Graph Limits

The program below allows `Message`, `ArrayBox`, `Node`, and `int[]`. The filter rejects classes not in the allowlist, arrays longer than 64 elements, graphs deeper than 8, more than 100 references, or streams exceeding 16 KiB.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InvalidClassException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;

public class ObjectInputFilterDemo {
    private static final class Message implements Serializable {
        private static final long serialVersionUID = 1L;
        private final String text;

        Message(String text) {
            this.text = text;
        }
    }

    private static final class ArrayBox implements Serializable {
        private static final long serialVersionUID = 1L;
        private final int[] values;

        ArrayBox(int[] values) {
            this.values = values;
        }
    }

    private static final class Node implements Serializable {
        private static final long serialVersionUID = 1L;
        private final Node next;

        Node(Node next) {
            this.next = next;
        }
    }

    private static final class Unexpected implements Serializable {
        private static final long serialVersionUID = 1L;
        private final String value = "not allowed";
    }

    private static ObjectInputFilter messageFilter() {
        return info -> {
            if (info.depth() > 8
                    || info.references() > 100
                    || info.streamBytes() > 16_384
                    || info.arrayLength() > 64) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }
            if (type == Message.class || type == ArrayBox.class
                    || type == int[].class || type == Node.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };
    }

    private static byte[] serialize(Serializable value) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(value);
        }
        return bytes.toByteArray();
    }

    private static Object deserialize(byte[] bytes, ObjectInputFilter filter)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            in.setObjectInputFilter(filter);
            return in.readObject();
        }
    }

    private static boolean rejected(byte[] bytes) throws Exception {
        try {
            deserialize(bytes, messageFilter());
            return false;
        } catch (InvalidClassException ex) {
            return true;
        }
    }

    private static Node chain(int length) {
        Node node = null;
        for (int i = 0; i < length; i++) {
            node = new Node(node);
        }
        return node;
    }

    public static void main(String[] args) throws Exception {
        Message accepted = (Message) deserialize(
                serialize(new Message("hello")), messageFilter());
        System.out.println("accepted message = " + accepted.text);
        System.out.println("rejected class = "
                + rejected(serialize(new Unexpected())));
        System.out.println("rejected array length = "
                + rejected(serialize(new ArrayBox(new int[128]))));
        System.out.println("rejected graph depth = "
                + rejected(serialize(chain(12))));
    }
}
~~~

Save as `ObjectInputFilterDemo.java`, compile, and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all ObjectInputFilterDemo.java
java ObjectInputFilterDemo
~~~

Output:

~~~text
accepted message = hello
rejected class = true
rejected array length = true
rejected graph depth = true
~~~

The example is also compatible with the Java 9 API and has been verified with:

~~~bash
javac --release 9 -Xlint:all ObjectInputFilterDemo.java
java ObjectInputFilterDemo
~~~

The output above confirms that the filter permits declared types, rejects unknown classes, rejects oversized arrays, and rejects overly deep object graphs. The example does not rely on `System.gc()` or timing for verification; the filter conditions are triggered directly by known serialized data.

## 11. What ObjectInputFilter Does Not Guarantee

A filter is a defensive layer, not a complete validator:

- **Does not validate field values:** Strings, primitives, and business values must be checked after deserialization.
- **Does not guarantee allowed classes are safe:** `readObject`, `readResolve`, proxy handlers, or code inside a class can still have side effects.
- **Does not eliminate all gadget chains:** a graph containing only allowed classes can still be dangerous if those classes perform sensitive actions during restoration.
- **Does not replace transport limits:** request bytes, timeouts, and concurrency must be limited prior to deserialization.
- **Not enabled by default:** if the application does not configure a filter, there is no automatic allowlist.
- **Does not apply to all serializers:** `ObjectInputFilter` protects Java Object Serialization via `ObjectInputStream`; third-party JSON/XML/binary libraries require their own policies.
- **Does not replace access control:** deserialize in a process with least privilege; avoid letting input data dictate privileged actions.

If data originates externally, consider avoiding native Java serialization. If you must use it, restrict data sources, define per-entry-point allowlists, enforce resource limits, and validate results before use.

## 12. Common Configuration Mistakes

- **Using only a blacklist:** a deny list cannot cover every dangerous class; prefer use-case-specific allowlists.
- **Returning UNDECIDED for unknown classes:** `ObjectInputStream` may continue reading that class; a strict allowlist must reject unrecognized classes.
- **Checking only classes while ignoring metrics:** allowed classes can still build very deep graphs, many references, or huge arrays.
- **Setting the filter after readObject:** the first object has already been restored before the filter takes effect.
- **Assuming global and stream filters are always merged:** the built-in factory may replace the global filter when a stream filter is set; use a custom factory if composition is required.
- **Configuring the factory after an ObjectInputStream has been created:** JDK 17 requires the factory to be set before the first stream is created and only once.
- **Using overly broad package patterns:** adding `.*` or broad modules without inventorying the object graph can widen the attack surface.
- **Assuming an allowlist equals business validation:** you still must validate field values, invariants, and ownership.
- **Using the same filter for every context:** different entry points may have different object graphs and resource limits.

## 13. Deployment Checklist

1. Can native Java deserialization be avoided for untrusted data?
2. Does each entry point have an inventory of valid classes?
3. Does the filter allowlist valid classes and reject classes outside the contract?
4. Are depth, references, bytes, and array limits set according to real data?
5. Is the filter attached before the first object read?
6. Are global and stream filters replacing or composing according to the intended policy?
7. If using the Java 17 filter factory, is the factory configured before any `ObjectInputStream` is created?
8. Are deserialized results validated for field values and business invariants?
9. Are there tests for unknown classes, large arrays, deep graphs, and streams exceeding byte limits?
10. Are there logs/metrics for rejected attempts without logging sensitive data?

## 14. References

- [ObjectInputFilter — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/io/ObjectInputFilter.html)
- [ObjectInputFilter — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputFilter.html)
- [ObjectInputStream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputStream.html)
- [Java Serialization Filters — Oracle Java SE 25](https://docs.oracle.com/en/java/javase/25/core/java-serialization-filters.html)
- [JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415)
- [Secure Coding Guidelines for Java SE — Serialization and Deserialization](https://www.oracle.com/java/technologies/javase/seccodeguide.html)