# Designing Immutable Classes and Defensive Copying

> Scope: designing Java 27 data types whose state remains stable after initialization, protecting mutable data at API boundaries, and sharing objects safely. Examples use current Java and require no preview features.

## 1. What is an immutable class?

An object is considered **immutable** when its observable state cannot change after initialization completes. Every public method only reads state or creates a new object to represent the modified result.

For example, `String`, `BigInteger`, `BigDecimal`, and the date/time types in `java.time` are immutable types. When calling `String.replace` or `BigDecimal.add`, the original object is not modified; the method returns a new value.

Immutable classes are useful because:

- State does not change unexpectedly due to another piece of code holding a reference to the same data.
- Objects are easy to share across multiple threads once properly initialized.
- They can serve as keys in `HashMap` or elements in `HashSet` if `equals` and `hashCode` are designed consistently.
- Testing and debugging are easier because created values are never mutated during use.
- APIs have clear contracts: callers can read and pass objects without coordinating state-updating operations.

An immutable class does not have to contain only primitives. It can hold collections, arrays, or other objects, provided all observable state is protected against external modification.

## 2. Distinguishing immutable, unmodifiable, and read-only

These three concepts are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Immutable object | The object's state cannot change after creation | `String`, `LocalDate`, a custom class designed properly under immutability rules |
| Unmodifiable collection | The holder of the collection cannot invoke mutating operations through that reference | `Collections.unmodifiableList(list)` |
| Read-only view | A read-only view over data; the underlying data can still be mutated via another reference | An unmodifiable wrapper over a mutable list |

For example, an unmodifiable wrapper does not automatically create a snapshot:

~~~java
var source = new ArrayList<String>();
source.add("Java");

var view = Collections.unmodifiableList(source);

source.add("JDK 27");
System.out.println(view); // [Java, JDK 27]
~~~

A caller invoking `view.add(...)` will receive `UnsupportedOperationException`, yet mutations on `source` still show up in the view. Thus, an unmodifiable view alone is insufficient to guarantee an immutable object.

When a snapshot collection is needed, the factories `List.copyOf`, `Set.copyOf`, and `Map.copyOf` create collections that cannot be mutated through the collection API and structurally decouple from the source collection:

~~~java
var source = new ArrayList<String>();
source.add("Java");

var snapshot = List.copyOf(source);
source.add("JDK 27");

System.out.println(snapshot); // [Java]
~~~

The `copyOf` factories do not allow null elements or null keys/values. They make a shallow copy: the collection structure is decoupled, yet the objects inside may still be mutable. Therefore, deep immutability requires controlling nested elements and state as well.

## 3. Principles for designing an immutable class

A common design follows these principles:

1. **Restrict inheritance**: use `final class` if the class is not designed for subclassing. This prevents subclasses from adding mutable state or overriding methods to alter expected behavior.
2. **Hide all fields**: declare fields `private`; do not directly expose internal data structures.
3. **Initialize completely and once**: use `final` fields and assign values in the constructor. Do not provide setters or state-mutating methods.
4. **Validate invariants in the constructor**: reject null, invalid value ranges, and inconsistent field combinations at object creation time.
5. **Copy mutable input data**: do not retain direct references to arrays, collections, or mutable objects passed in by callers.
6. **Do not expose internal mutable data**: accessors return immutable values or defensive copies; never return internal mutable arrays or collections directly.
7. **Do not let `this` escape the constructor**: do not register listeners, store `this` in static variables, or invoke external callbacks before the object has finished initializing.
8. **Ensure immutability at every level**: objects referenced by fields must also be immutable or be copied and protected.

`final` on a field only prevents reassigning the reference after initialization. It does not make the referenced object immutable:

~~~java
private final List<String> names = new ArrayList<>();

public void addName(String name) {
    names.add(name); // still mutates the list contents
}
~~~

Similarly, `private final byte[] data` still allows mutating individual array elements. Hence, combine `final` fields with data ownership, defensive copying, and APIs that do not expose mutable state.

## 4. What is defensive copying?

**Defensive copying** means creating a copy of data at the boundary where an object accepts or returns mutable data. The goal is to prevent callers from altering internal state through a still-shared reference.

There are two main directions:

- **Copy on input**: copy data immediately when received from the caller, before storing it in a field.
- **Copy on output**: copy data before returning it to the caller, so the caller cannot directly mutate internal state.

For immutable data such as `String`, `LocalDate`, or `BigDecimal`, copying is normally unnecessary because the object itself cannot change. For arrays, mutable collections, or custom objects with setters, evaluate copying.

### 4.1. Risk of keeping the input array directly

The following example is unsafe:

~~~java
public final class UnsafePacket {
    private final byte[] payload;

    public UnsafePacket(byte[] payload) {
        this.payload = payload;
    }

    public byte[] payload() {
        return payload;
    }
}
~~~

The caller still holds a reference to the original array and can change its contents after creating the object:

~~~java
byte[] bytes = {1, 2, 3};
var packet = new UnsafePacket(bytes);

bytes[0] = 99; // changes the observable state of packet
packet.payload()[1] = 88; // also directly mutates internal data
~~~

The `payload` field is `private final`, yet the object remains mutable because the array is shared.

### 4.2. Copying in both constructor and accessor

Use `clone()` or `Arrays.copyOf` to copy primitive arrays:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class Packet {
    private final byte[] payload;

    public Packet(byte[] payload) {
        this.payload = Objects.requireNonNull(
                payload, "payload").clone();
    }

    public byte[] payload() {
        return payload.clone();
    }

    public int size() {
        return payload.length;
    }
}
~~~

The two copies serve distinct purposes:

- The constructor keeps its own copy, independent of the array still held by the caller.
- The accessor returns a fresh copy, preventing the caller from mutating the internal array.

You can use `Arrays.copyOf(payload, payload.length)` instead of `clone()` when you want to express the copy operation explicitly. For primitive arrays, both create a new array with identical element values.

~~~java
byte[] source = {1, 2, 3};
var packet = new Packet(source);

source[0] = 9;

byte[] returned = packet.payload();
returned[1] = 8;

System.out.println(Arrays.toString(packet.payload())); // [1, 2, 3]
~~~

This is an important pattern for byte arrays containing data, checksums, signatures, public keys, or protocol payloads. For sensitive data like secrets, copying also creates extra copies in memory; design lifecycle and zeroization according to system security requirements rather than assuming defensive copying handles secret management on its own.

## 5. Copying collections properly

### 5.1. Using List.copyOf for non-null snapshots

When a collection holds immutable elements, `List.copyOf` is usually a clear choice:

~~~java
import java.util.List;
import java.util.Objects;

public final class Course {
    private final String name;
    private final List<String> topics;

    public Course(String name, List<String> topics) {
        this.name = Objects.requireNonNull(name, "name");
        this.topics = List.copyOf(
                Objects.requireNonNull(topics, "topics"));
    }

    public String name() {
        return name;
    }

    public List<String> topics() {
        return topics;
    }
}
~~~

Because `String` is immutable, a snapshot of the `String` list suffices here to protect state. Callers can retain the original list or try calling `course.topics().add(...)`; neither can alter the internal collection.

### 5.2. Using Map.copyOf and Set.copyOf

The same principle applies to maps and sets:

~~~java
public final class Configuration {
    private final Map<String, String> properties;
    private final Set<String> enabledFeatures;

    public Configuration(
            Map<String, String> properties,
            Set<String> enabledFeatures) {
        this.properties = Map.copyOf(properties);
        this.enabledFeatures = Set.copyOf(enabledFeatures);
    }

    public Map<String, String> properties() {
        return properties;
    }

    public Set<String> enabledFeatures() {
        return enabledFeatures;
    }
}
~~~

The returned collections do not support update operations. The iteration order of `Map.copyOf` and `Set.copyOf` should not be relied upon as an ordering contract unless the API specifies it. If preserving order is needed, choose an ordered representation and design the return strategy accordingly while still protecting the internal copy.

### 5.3. When null elements must be allowed

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` reject nulls. If the data contract allows nulls, you can create a snapshot using a new collection and wrap it as unmodifiable:

~~~java
var snapshot = Collections.unmodifiableList(
        new ArrayList<>(input));
~~~

Here the new `ArrayList` decouples the structure from the input, while the wrapper prevents callers from mutating the collection through the returned reference. However, if elements are mutable, you must still copy each element or convert them to immutable types. Only allow null when it has a clear meaning in the data model; otherwise, checking and rejecting null generally makes the API easier to understand.

## 6. Shallow copy vs. deep copy

A shallow copy creates a new container while keeping references to the inner elements intact. A deep copy duplicates nested mutable objects to the depth required by the model.

For example, copying an object array with `clone()` or `Arrays.copyOf` copies only the outer array:

~~~java
var names = new StringBuilder[] {
    new StringBuilder("Java")
};

var copy = names.clone();
copy[0].append(" 27");

System.out.println(names[0]); // Java 27
~~~

The two arrays are distinct, yet both reference the same `StringBuilder`.

If elements can be mutable, convert them to immutable types or copy each element. Example using a record holding only primitives:

~~~java
record Coordinate(int x, int y) {}

public final class Route {
    private final List<Coordinate> points;

    public Route(List<Coordinate> points) {
        this.points = List.copyOf(points);
    }

    public List<Coordinate> points() {
        return points;
    }
}
~~~

In this example, `Coordinate` is a record with two primitive components, so elements have no mutable state to copy. If `Coordinate` contained a `byte[]`, `List`, or another mutable object, that record would not automatically be deeply immutable; those components would need to be copied and protected.

A practical rule: trace the entire object graph reachable from fields. Every path from the public API to mutable state must be closed using immutable types, defensive copies, or genuinely safe read-only abstractions.

## 7. Records do not automatically guarantee deep immutability

Records have explicitly declared components and `private final` component fields. They are convenient for describing data carriers, yet records only enforce constraints at the component reference level; they do not automatically copy mutable arrays or collections.

An insufficiently safe example:

~~~java
public record ImageData(byte[] bytes) {}
~~~

This record retains the array passed by the caller, and the `bytes()` accessor returns that exact array. You can write a compact canonical constructor and override the accessor to protect the data:

~~~java
import java.util.Objects;

public record ImageData(byte[] bytes) {
    public ImageData {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

In the compact constructor, reassign the component parameter before the constructor ends; the compiler assigns the final parameter value to the component field. The overridden accessor returns a copy so the array is not exposed.

For collection components containing immutable types, you can snapshot right inside the compact constructor:

~~~java
public record SearchResult(
        String query,
        List<String> matches) {

    public SearchResult {
        Objects.requireNonNull(query, "query");
        matches = List.copyOf(matches);
    }
}
~~~

If the collection holds mutable elements, `List.copyOf` copies only the structure. Copy each element or switch the element model to an immutable type.

## 8. Complete immutable class: document snapshot example

The following example combines final fields, input validation, array defensive copying, and collection snapshotting:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class DocumentSnapshot {
    private final String id;
    private final String title;
    private final byte[] content;
    private final List<String> labels;
    private final Instant createdAt;

    public DocumentSnapshot(
            String id,
            String title,
            byte[] content,
            List<String> labels,
            Instant createdAt) {

        this.id = requireText(id, "id");
        this.title = requireText(title, "title");
        this.content = Objects.requireNonNull(
                content, "content").clone();
        this.labels = List.copyOf(
                Objects.requireNonNull(labels, "labels"));
        this.createdAt = Objects.requireNonNull(
                createdAt, "createdAt");
    }

    private static String requireText(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    name + " must not be blank");
        }
        return value;
    }

    public String id() {
        return id;
    }

    public String title() {
        return title;
    }

    public byte[] content() {
        return content.clone();
    }

    public List<String> labels() {
        return labels;
    }

    public Instant createdAt() {
        return createdAt;
    }

    public int contentSize() {
        return content.length;
    }
}
~~~

Design decisions:

- `String` and `Instant` are immutable, so their references can be retained directly.
- `byte[]` is mutable, so it is copied on input and output.
- `List<String>` is snapshotted via `List.copyOf`; `String` elements are also immutable.
- Invariants such as non-blank ID/title are checked before the instance can be used.
- The class is `final`, fields are `private final`, and there are no setters or state-mutating methods.

When a method needs to update a document, create a new `DocumentSnapshot` with the new data instead of mutating the existing object. For example, you can provide `withTitle(String newTitle)` returning a new instance, preserving the other components by passing them through the constructor; the constructor continues to perform defensive copying for the array.

## 9. Builders can still produce immutable objects

Builders are typically mutable so callers can configure them in multiple steps. That does not make the resulting object mutable if `build()` creates an independent snapshot:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Query {
    private final List<String> filters;

    private Query(List<String> filters) {
        this.filters = List.copyOf(filters);
    }

    public List<String> filters() {
        return filters;
    }

    public static final class Builder {
        private final List<String> filters = new ArrayList<>();

        public Builder addFilter(String filter) {
            filters.add(Objects.requireNonNull(filter));
            return this;
        }

        public Query build() {
            return new Query(filters);
        }
    }
}
~~~

After calling `build()`, the caller can continue using the builder to build another query; the already built query keeps its own snapshot. The `Query` constructor is where invariants are finalized and data is copied, so every path creating an instance goes through the same rules.

If a builder holds arrays or mutable objects, the final constructor still needs defensive copying. Do not transfer a mutable reference straight from the builder to the immutable object assuming the builder is done being used.

## 10. Immutability and multithreading safety

Immutable objects offer a major advantage in multithreaded environments: once created, there are no internal state updates requiring locks. Multiple threads can read the same instance without contention on that instance's own state.

The Java Memory Model defines special semantics for `final` fields: if an object is properly constructed and `this` does not escape the constructor, other threads receiving a reference to the object are guaranteed to observe the final field values after construction finishes. Even so, designs should still use explicit safe publication mechanisms—such as a final field of a safely initialized holder, `volatile`, synchronized, or concurrent collections—when sharing across threads.

Points to remember:

- A `final` field does not turn a mutable array or collection into an immutable one.
- If a nested child object is mutated after publication, the parent class is no longer deeply immutable.
- Do not invoke callbacks or register `this` externally inside a constructor.
- If an object manages lifecycle-bound resources such as sockets, streams, or file handles, do not call it immutable merely because its reference fields are declared final.
- Immutable objects do not automatically make external operations like writing to a database or sending requests thread-safe.

Immutable design reduces synchronization overhead for data state. It does not replace designing synchronization for mutable services or resources the object may interact with.

## 11. Built-in immutable types to prefer

When modeling values, prefer immutable types already built into Java:

| Need | Usually suitable type | Notes |
| --- | --- | --- |
| Text | `String` | Contents cannot be modified |
| Date without time | `LocalDate` | Immutable type in `java.time` |
| Instant in time | `Instant` | Immutable, suitable for storing UTC timestamps |
| Date-time with time zone | `ZonedDateTime` | Immutable; time zone rules come from zone rules data |
| Large integers | `BigInteger` | Immutable, arbitrary magnitude |
| Decimal numbers | `BigDecimal` | Immutable; scale is part of its representation |
| Small set of values | `enum` | Constants are singleton instances; immutable only if they hold no mutable state and expose no mutators |
| Data carrier | `record` | Mutable reference components still require protection |

For new date/time code, use types in `java.time` rather than building new APIs on legacy mutable date/time classes. If integrating an external API that uses mutable types, convert at the boundary adapter and keep mutable references from leaking deep into the immutable model.

## 12. equals, hashCode, and immutable values

An object used as a key in a hash-based collection must keep the fields participating in `equals` and `hashCode` stable for the entire time it resides in the collection. If a mutable key changes after being inserted into a `HashMap`, lookups or removals may fail to locate the entry in its original bucket.

Immutable value objects keep this contract stable. When implementing `equals`/`hashCode` manually, use only the components that represent identity/value per the type's contract. For records, the compiler auto-generates `equals`, `hashCode`, and `toString` from components; if a component is an array, note that default array equality compares by identity, not content. Define content-based comparison yourself when that is the meaning of the value object.

For `BigDecimal`, `equals` considers scale as well: `2.0` and `2.00` differ under `equals`, even though `compareTo` reports they have the same numeric value. If using `BigDecimal` as part of a value object, decide whether scale is meaningful in the domain or needs normalization before comparison.

## 13. Cost and copying strategies

Defensive copying adds CPU and memory overhead, especially for large payloads or high-frequency APIs. Do not omit data protection based on guessed performance; first identify which data is mutable and where copying is truly required.

Ways to control cost:

- Prefer small immutable types for well-structured data.
- Use `List.copyOf`/`Map.copyOf` for collection snapshots when nulls are not needed.
- Copy only at ownership boundaries; do not copy repeatedly across every layer once the data is exclusively owned and internal contracts guarantee it.
- For large payloads, consider streaming read APIs, slice-based access, or a read-only abstraction backed by a store with no remaining mutable aliases.
- Do not return an internal array merely to save one copy if callers could mutate it.
- Measure with representative benchmarks before optimizing; keep invariants and API contracts as the baseline criteria.

An API can provide read methods such as `size()`, `byteAt(index)`, or `writeTo(OutputStream)` to avoid returning the entire array. For large data, designing an appropriate access interface is usually better than exposing mutable structures.

## 14. Testing immutable classes and defensive copying

Tests should verify both input mutation and mutation via returned values.

Example using JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class PacketTest {
    @Test
    void copiesInputAndOutputArray() {
        byte[] source = {1, 2, 3};
        var packet = new Packet(source);

        source[0] = 9;
        byte[] returned = packet.payload();
        returned[1] = 8;

        assertArrayEquals(new byte[] {1, 2, 3}, packet.payload());
    }

    @Test
    void snapshotsCollectionInput() {
        var source = new ArrayList<>(List.of("Java"));
        var course = new Course("Java 27", source);

        source.add("Changed");

        // Course retains the snapshot created when the constructor ran.
        assertEquals(List.of("Java"), course.topics());
        assertThrows(
                UnsupportedOperationException.class,
                () -> course.topics().add("Another"));
    }
}
~~~

During review, also check:

- Does the constructor directly store a reference to mutable input?
- Does any accessor return an internal mutable field?
- Is the collection copy shallow or deep?
- Can nested elements be mutated from elsewhere?
- Does any method update fields via callbacks, lazy caches, or internal operations?
- Does a builder still retain mutable references after building?
- Are `equals`/`hashCode` based on stable state?
- Could the object be published before construction completes?

## 15. Common design pitfalls

| Mistake | Why it is unsafe | Resolution |
| --- | --- | --- |
| Only marking a field `final` | The reference cannot change, yet the referenced object remains mutable | Copy and protect mutable state |
| Returning an array directly from an accessor | Callers can mutate internal data | Return a copy or an appropriate read-only API |
| Using `Collections.unmodifiableList(input)` as a snapshot | Mutations via input still appear in the view | Copy input before wrapping, or use `List.copyOf` |
| Using `List.copyOf` with mutable elements | Only list structure is protected | Copy/convert each element to an immutable type |
| Assuming records are always deeply immutable | Components can be arrays or mutable objects | Copy in compact constructor and protect accessors |
| Builder transferring the list reference directly to the result object | The builder can continue mutating that list | Have the result constructor create a snapshot |
| Allowing arbitrary subclassing | Subclasses can add mutable state or alter behavior | Use `final` or design a sealed hierarchy with clear contracts |
| Using mutable objects as hash collection keys | Mutating fields breaks lookup capability | Use immutable keys and stable equals/hashCode |
| Letting `this` escape inside a constructor | Other threads may see an incomplete instance | Finish construction before publishing |

## 16. Immutable class design checklist

- [ ] Identified which state is part of the object's value.
- [ ] Inheritance is appropriately restricted, typically `final` if extension is not needed.
- [ ] All fields are `private final` and fully initialized in the constructor.
- [ ] Constructor checks nulls, value ranges, and invariants.
- [ ] Mutable input data is defensively copied.
- [ ] Accessors do not expose internal arrays, collections, or mutable objects.
- [ ] Collections are snapshotted; mutable elements are also protected.
- [ ] Mutable record components are copied in constructors and appropriate accessors.
- [ ] Builders create a fresh snapshot on build.
- [ ] No setters or methods mutate state after initialization.
- [ ] `this` does not escape the constructor; objects are safely published.
- [ ] `equals` and `hashCode` rely on stable state and obey their contracts.
- [ ] Tests cover input mutation, output mutation, and unmodifiable collections.
- [ ] Copy overhead is measured and optimized at the proper ownership boundaries.

## 17. Official references

- [Java Language Specification, Java SE 27 — Classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html) — classes, fields, constructors, final, and inheritance.
- [Java Language Specification, Java SE 27 — Records](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10) — record declarations, components, and constructors.
- [Java Language Specification, Java SE 27 — Memory Model](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html) — synchronization, visibility, and final field semantics.
- [Java SE 27 API — List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html) — `copyOf`, collection factories, and unmodifiable contracts.
- [Java SE 27 API — Set](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html) — `copyOf` and unmodifiable sets.
- [Java SE 27 API — Map](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html) — `copyOf` and unmodifiable maps.
- [Java SE 27 API — Collections](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html) — unmodifiable wrappers and collection utilities.
- [Java SE 27 API — Arrays](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html) — `copyOf` and array operations.
- [Java SE 27 API — java.time](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/package-summary.html) — immutable date and time types.

A class is truly immutable only when callers cannot alter its observable state through any reference. Control data ownership at constructors, accessors, and every API boundary to uphold that contract.
