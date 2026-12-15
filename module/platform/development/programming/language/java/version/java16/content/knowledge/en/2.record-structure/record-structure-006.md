# `private final` Fields and the Shallow Immutability Limit of Records

## 1. Records Have `final` Fields, but What Does That Guarantee?

Since Java 16, `record` has been an official feature for declaring data-carrier classes with components described right in the header. Each component corresponds to an instance field with two characteristics: `private` and `final`.

Example:

```java
record Student(String name, int completedLessons) {}
```

From the header above, Java generates semantically corresponding fields:

- `private final String name`
- `private final int completedLessons`

External code cannot access the fields directly because they are `private`. Once the constructor finishes initialization, component fields cannot be reassigned because they are `final`. You read the data through the accessors `name()` and `completedLessons()`.

However, two things must be distinguished:

1. **Cannot replace the reference stored in the field:** you cannot assign a different object to the component field after the record is created.
2. **Cannot mutate the object the field references:** this is not guaranteed by `final` alone.

If a component is a mutable object such as an `ArrayList`, `HashMap`, array, or an application-defined class with setters, that object's contents can still change. Therefore, a record by default provides only **shallow immutability**.

Lesson objectives:

- Understand the meaning of `private final` component fields.
- Distinguish reassigning a reference from mutating the state of a referenced object.
- Recognize shallow immutability and deep immutability.
- Protect collections, arrays, and nested objects with defensive copying.
- Understand the impact of mutable components on `equals()`, `hashCode()`, and using records as keys.
- Design records that hold stable data snapshots in modern Java applications.

## 2. Reassigning a Reference and Mutating an Object Are Two Different Operations

Consider a record with a list component:

```java
import java.util.ArrayList;
import java.util.List;

record Team(List<String> members) {}

List<String> source = new ArrayList<>(List.of("An", "Binh"));
Team team = new Team(source);
```

The `members` field inside `team` is `final`. This prevents assigning a different list to the field after the constructor completes. However, the original list is still a mutable `ArrayList`.

```java
source.add("Chi");
System.out.println(team.members()); // [An, Binh, Chi]

team.members().add("Dung");
System.out.println(source);         // [An, Binh, Chi, Dung]
```

Both expressions mutate the **same list object**. Neither expression reassigns the `members` field. Therefore, they do not violate the `final` property of the field.

You can visualize it as:

```text
team.members ─────┐
                  ├──> Mutable ArrayList
source ───────────┘
```

The record's field holds a fixed reference to the list, yet the list retains its mutable state. This is the most important limitation to remember when putting collections or mutable objects into a record.

### Comparison with Primitive and `String` Components

```java
record Measurement(int value) {}
record PersonName(String value) {}
```

- `int` is a primitive; no mutable object is referenced.
- `String` is an immutable type; string operations produce new `String` values rather than modifying the current object's contents.
- `List`, `Map`, arrays, and many application-defined types can be mutable; you must check the contract of the specific type.

Hence, records containing only primitives and immutable types generally achieve deep immutability more easily than records containing collections or mutable objects.

## 3. Shallow Immutability vs. Deep Immutability

**Shallow immutability** means component fields cannot be reassigned, yet the state of referenced objects can change.

**Deep immutability** means the observable state of an object and all objects it owns or exposes references to cannot be unintentionally modified after initialization. Achieving this requires combining immutable data types, defensive copying, and restricting exposure of mutable references.

| Characteristic | Shallow Immutability | Deep Immutability |
| --- | --- | --- |
| Component fields | Cannot be reassigned. | Cannot be reassigned. |
| Primitive components | Unchanging after initialization. | Unchanging after initialization. |
| Immutable components like `String` | Values do not change. | Values do not change. |
| Mutable collection components | Can be modified through references. | Structure is protected; elements must also be immutable or deep-copied. |
| Array components | Contents can be modified through references. | Input array, output array, and elements (if mutable objects) must be protected. |
| Nested objects | Internal state can change. | Must be immutable or recursively defensively copied according to the data structure. |

A record does not automatically become deeply immutable just because its component fields are `final`. To guarantee deep protection, you must inspect every access path to mutable data, including both constructors and accessors.

## 4. Defensively Copying Collections in the Constructor

For collection components, a common approach is creating an unmodifiable copy in the canonical constructor. Java provides methods such as `List.copyOf()`, `Set.copyOf()`, and `Map.copyOf()`.

Example with a list:

```java
import java.util.List;
import java.util.Objects;

record CourseSnapshot(String code, List<String> topics) {
    CourseSnapshot {
        code = Objects.requireNonNull(code, "code").strip();
        topics = List.copyOf(Objects.requireNonNull(topics, "topics"));
    }
}
```

`List.copyOf()` creates a structurally unmodifiable list containing the elements of the input collection at copy time. Once the record is initialized:

- Subsequent changes to the source list do not alter the structure of the list inside the record.
- Callers cannot add or remove elements through the `topics()` accessor.
- `List.copyOf()` rejects `null` collections and `null` elements.

Example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(List.of("record", "stream"));
CourseSnapshot snapshot = new CourseSnapshot("JAVA-16", input);

input.add("external-change");
System.out.println(snapshot.topics()); // [record, stream]
```

Calling mutating methods on the returned list is also rejected:

```java
snapshot.topics().add("new-topic");
// UnsupportedOperationException
```

### Structural Copying Does Not Mean Deep Copying

`List.copyOf()` protects the list structure, but **does not copy individual elements**. If an element is a mutable object, callers can still mutate that object.

```java
import java.util.List;

record TopicLabels(List<StringBuilder> labels) {
    TopicLabels {
        labels = List.copyOf(labels);
    }
}

StringBuilder label = new StringBuilder("Java");
TopicLabels topics = new TopicLabels(List.of(label));

topics.labels().get(0).append(" 16");
System.out.println(topics.labels().get(0)); // Java 16
```

The list does not allow adding or removing elements, yet the `StringBuilder` inside remains mutable. Therefore, using `List.copyOf()` alone is insufficient if the application requires deep immutability.

If elements are records or immutable types such as `String`, structural copying typically meets the snapshot goal. If elements are mutable, you must copy each element or convert them into immutable value types.

### Distinguishing `List.copyOf` and `Collections.unmodifiableList`

`Collections.unmodifiableList(list)` creates a view that disallows modification through that view, yet the view still reflects changes to the underlying list. If the underlying list is still held elsewhere, it can still change.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("java"));
List<String> view = Collections.unmodifiableList(source);

source.add("record");
System.out.println(view); // [java, record]
```

If you need an unmodifiable view over an independent copy, you must copy first and then create the view. For typical collection snapshots, `List.copyOf()` usually expresses intent more clearly.

## 5. Defensively Copying `Map` and `Set`

The same principle applies to other collections:

```java
import java.util.Map;
import java.util.Objects;
import java.util.Set;

record Configuration(Map<String, String> properties) {
    Configuration {
        properties = Map.copyOf(
            Objects.requireNonNull(properties, "properties")
        );
    }
}

record PermissionSet(Set<String> permissions) {
    PermissionSet {
        permissions = Set.copyOf(
            Objects.requireNonNull(permissions, "permissions")
        );
    }
}
```

After creating the record:

- Entries cannot be added, removed, or replaced in the map via the accessor.
- Elements cannot be added or removed in the set via the accessor.
- Modifying the source map or set does not alter the snapshot structure.
- These copy methods disallow `null` keys, values, or elements.

As with `List`, collection copy methods perform a **shallow copy**. If values in a `Map` or elements in a `Set` are mutable objects, those objects can still change. You must consider the element types, not just the outer collection type.

## 6. Defensively Copying Arrays: Input and Output

Arrays in Java are mutable. An array component field is `private final`, yet if the default accessor returns the exact stored array, callers can modify its contents.

```java
record Payload(byte[] bytes) {}

byte[] input = {1, 2, 3};
Payload payload = new Payload(input);

input[0] = 9;
System.out.println(payload.bytes()[0]); // 9

payload.bytes()[1] = 8;
System.out.println(payload.bytes()[1]); // 8
```

To protect an array, copy it both when receiving data and when returning data:

```java
import java.util.Objects;

record PayloadSnapshot(byte[] bytes) {
    PayloadSnapshot {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }
}
```

- The constructor uses `clone()` to create its own array, holding no reference to the input array.
- The explicit accessor uses `clone()` to return a copy; callers cannot modify the internal array via the returned result.
- For `byte[]`, each element is primitive, so cloning the array also copies all byte values.
- For object arrays such as `StringBuilder[]`, `clone()` only copies the outer array; element objects remain the same references.

If an array contains mutable objects, you must copy each element in a manner appropriate for that type. There is no single generic clone command that automatically deep-copies all objects in an array.

### Note on `equals` and `hashCode` of Array Components

Copying the array on input and output protects state, but does not change the record's default equality semantics. Java arrays do not override `equals()` and `hashCode()` by content; therefore, two distinct array objects with identical elements are still not equal according to `equals()`.

```java
record Digest(byte[] bytes) {}

Digest first = new Digest(new byte[] {1, 2});
Digest second = new Digest(new byte[] {1, 2});

System.out.println(first.equals(second)); // false
```

If business logic requires content-based comparison, you must define consistent `equals()` and `hashCode()` methods yourself (for instance using `Arrays.equals()` and `Arrays.hashCode()`), or choose a component type with suitable value semantics. Do not assume defensive copying automatically changes how a record compares data.

## 7. Protecting Nested Mutable Objects

Collections and arrays are just two common cases. A component can be any object with mutable state, such as an internal address class:

```java
final class MutableAddress {
    private String city;

    MutableAddress(String city) {
        this.city = city;
    }

    String city() {
        return city;
    }

    void changeCity(String city) {
        this.city = city;
    }

    MutableAddress copy() {
        return new MutableAddress(city);
    }
}
```

A record holding a direct reference to this object can still be affected externally:

```java
record CustomerProfile(String name, MutableAddress address) {}

MutableAddress address = new MutableAddress("Ha Noi");
CustomerProfile profile = new CustomerProfile("An", address);

address.changeCity("Da Nang");
System.out.println(profile.address().city()); // Da Nang
```

You can protect it by copying on both receipt and return:

```java
import java.util.Objects;

record CustomerProfileSnapshot(String name, MutableAddress address) {
    CustomerProfileSnapshot {
        name = Objects.requireNonNull(name, "name");
        address = Objects.requireNonNull(address, "address").copy();
    }

    public MutableAddress address() {
        return address.copy();
    }
}
```

This example illustrates the principle: the constructor does not retain a mutable object owned by the caller; the accessor does not expose the internal object. In real applications, prefer returning an immutable type such as `AddressSnapshot` instead of returning a mutable copy if callers only need to read data.

### Deep Copying Must Match the Object Structure

If an object contains further mutable child objects, `copy()` needs to copy those child objects as well. Copying only one outer layer while preserving references to inner mutable objects is merely a shallow copy.

Do not blindly deep-copy every object via reflection or serialization. Define clearly:

- Which objects are owned by the record.
- Which objects can be shared because they are immutable.
- Which objects require independent copies.
- Whether an immutable type can replace the mutable structure.

For business data, nested records with immutable components are usually simpler and safer than one large mutable object.

## 8. Default Accessors Can Expose Mutable State

Auto-generated accessors return the stored component. For primitives and immutable types, this behavior is usually appropriate. For mutable objects, it can expose internal references.

```java
record Settings(List<String> enabledFeatures) {}
```

Without protection, calling code can modify the list via:

```java
settings.enabledFeatures().clear();
```

There are two points of protection:

1. **In the constructor:** copy input data so the record does not depend on a mutable collection held by the caller.
2. **In the accessor:** return an unmodifiable view or an appropriate copy, so callers cannot modify the internal object.

For a list of immutable elements, an unmodifiable copy in the constructor is usually enough:

```java
record SafeSettings(List<String> enabledFeatures) {
    SafeSettings {
        enabledFeatures = List.copyOf(enabledFeatures);
    }
}
```

The default accessor now returns a structurally unmodifiable list. If the accessor needs to return an independent copy, you can declare it explicitly:

```java
record SettingsCopy(List<String> enabledFeatures) {
    SettingsCopy {
        enabledFeatures = List.copyOf(enabledFeatures);
    }

    public List<String> enabledFeatures() {
        return List.copyOf(enabledFeatures);
    }
}
```

When a `List` is already unmodifiable, an accessor making an extra copy is usually unnecessary. Only do so when the API contract demands a fresh copy or when a mutable component requires dedicated protection. Avoid redundant copies on every read if they offer no real protective benefit.

## 9. How Do Mutable Components Affect `equals` and `hashCode`?

A record's default `equals()` and `hashCode()` methods are based on its components. If a mutable component changes, equality or hash code results can change according to that component type's semantics.

Example with a mutable list:

```java
import java.util.ArrayList;
import java.util.List;

record TeamKey(List<String> members) {}

List<String> names = new ArrayList<>(List.of("An"));
TeamKey key = new TeamKey(names);

int before = key.hashCode();
names.add("Binh");
int after = key.hashCode();

System.out.println(before == after); // false in this example
```

`List.equals()` and `List.hashCode()` depend on the current elements and their order. Therefore, mutating the list alters the results of record methods generated from components.

If that object is used as a `HashMap` key or `HashSet` element and a component affecting `hashCode()` is later modified, looking up the object again may fail:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record LookupKey(List<String> parts) {}

List<String> parts = new ArrayList<>(List.of("A"));
LookupKey key = new LookupKey(parts);

Map<LookupKey, String> map = new HashMap<>();
map.put(key, "value");

parts.add("B"); // The key's hash code changes along with the List.
System.out.println(map.get(key)); // Entry is no longer guaranteed to be found.
```

This is why keys used in hash-based structures need stable equality state throughout their storage lifetime. For records used as keys:

- Prefer primitive or immutable components.
- If a component is a collection, create an unmodifiable snapshot in the constructor.
- Ensure elements inside the collection also have stable equality semantics.
- Do not expose mutable references via accessors.

For arrays, note a difference: default array `equals()` and `hashCode()` are identity-based, so mutating array contents does not change the identity hash code. Still, the contents can change, causing the record to no longer represent the expected data snapshot. If you implement content-based array comparison yourself, mutating the array can alter equality and hash codes; thus arrays still require protection.

## 10. Immutability and Thread Safety

`final` fields help build objects with fixed component state after initialization. However, **`final` does not automatically make mutable objects inside thread-safe**.

For example, a record holding an `ArrayList` can be mutated by any thread holding a reference to the list. The component field being `final` does not automatically synchronize operations on the list.

To share records more safely across multiple threads:

- Prefer primitive and immutable components.
- Make defensive copies before storing collections or arrays.
- Do not let internal mutable references leak out.
- If a component must be mutable and shared, use appropriate synchronization or concurrent data structures matching the requirements.
- Ensure objects are safely published according to the Java Memory Model rules.

A record containing solely immutable components is generally easier to share, yet you should not conclude that every record is automatically thread-safe. Thread safety depends on the entire object graph and how the application shares data.

## 11. Complete Example: A Course Snapshot with a Collection and Array

The following example creates a snapshot consisting of a course code, a topic list, and a byte array. The constructor copies input data; the array accessor returns a copy. The list contains `String`s, so a structural copy suffices for the elements in this example.

Save to **`Demo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class Demo {
    record CourseSnapshot(String code, List<String> topics, byte[] digest) {
        CourseSnapshot {
            code = Objects.requireNonNull(code, "code").strip();
            if (code.isEmpty()) {
                throw new IllegalArgumentException("code must not be blank");
            }

            topics = List.copyOf(Objects.requireNonNull(topics, "topics"));
            digest = Objects.requireNonNull(digest, "digest").clone();
        }

        public byte[] digest() {
            return digest.clone();
        }
    }

    public static void main(String[] args) {
        List<String> inputTopics =
            new ArrayList<>(List.of("record", "immutability"));
        byte[] inputDigest = {10, 20, 30};

        CourseSnapshot snapshot =
            new CourseSnapshot(" JAVA-16 ", inputTopics, inputDigest);

        inputTopics.add("external-change");
        inputDigest[0] = 99;

        System.out.println(snapshot.code());   // JAVA-16
        System.out.println(snapshot.topics()); // [record, immutability]
        System.out.println(Arrays.toString(snapshot.digest())); // [10, 20, 30]

        byte[] exposed = snapshot.digest();
        exposed[1] = 88;
        System.out.println(Arrays.toString(snapshot.digest())); // [10, 20, 30]

        try {
            snapshot.topics().add("new-topic");
        } catch (UnsupportedOperationException exception) {
            System.out.println("Topics are unmodifiable");
        }
    }
}
```

Compile and run on JDK 16 or later:

```bash
javac --release 16 Demo.java
java Demo
```

What this example demonstrates:

1. `code` is an immutable `String` and is normalized in the compact constructor.
2. `topics` is copied with `List.copyOf()`; its `String` elements are also immutable.
3. `digest` is a byte array, cloned on input.
4. The `digest()` accessor is explicitly declared to return a copy.
5. Modifying the source collection and array after creating the snapshot does not alter internal data.
6. Modifying the array returned by the accessor also does not affect the internal array.

Note that `CourseSnapshot`'s default `equals()` and `hashCode()` still compare the array component by identity. The example focuses on protecting array state; if equality by digest content is needed, design and separately test `equals()`/`hashCode()` using `Arrays.equals()` and `Arrays.hashCode()`.

## 12. Checklist When Designing Records with Mutable Components

Before exposing a record in an API or using it as a value object, check:

- [ ] Does the component genuinely need to be mutable? Can it be replaced with `String`, a primitive, enum, nested record, or immutable type?
- [ ] Does the constructor hold a direct reference to a collection or array owned by the caller?
- [ ] Is the collection copied into an unmodifiable snapshot?
- [ ] Are elements in the collection mutable? Do elements need to be deep-copied individually?
- [ ] Is the array cloned on input?
- [ ] Does the accessor expose an internal mutable reference?
- [ ] If the accessor returns a copy, does that copy adequately copy nested objects?
- [ ] Can the component cause `equals()` or `hashCode()` to change over time?
- [ ] Will the record be used as a `HashMap` key or `HashSet` element?
- [ ] If shared across threads, does mutable data have appropriate synchronization?

## Key Takeaways

Record component fields are `private final`: external code cannot access fields directly and cannot reassign references after object initialization. Yet if a component points to a mutable object, that object's state can still change. Hence records are shallowly immutable by default. To create stable snapshots, copy collections in the constructor, protect arrays on both input and output, and copy nested mutable objects according to their structure. `List.copyOf()` protects list structure without deep-copying elements; array `clone()` likewise only shallow-copies object arrays. Finally, consider the impact on `equals()`, `hashCode()`, using records as keys, and sharing across threads. These design principles continue to apply to records in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java API – List.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Java API – Map.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map))
- [Java API – Set.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection))
- [Java API – Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List))
