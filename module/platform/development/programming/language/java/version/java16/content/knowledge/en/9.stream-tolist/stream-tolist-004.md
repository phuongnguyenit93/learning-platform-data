# Mutable Elements Can Still Change Inside an Unmodifiable List

`Stream.toList()` returns an *unmodifiable list*, but that only protects the structure of the list. If an element is a mutable object, the internal state of that object can still be changed through a reference retrieved from the list or another reference pointing to the same object.

Therefore, distinguish between two things: modifying the list—such as adding or replacing elements—and modifying an object referenced by the list. `toList()` prevents the former; it does not automatically perform a deep copy or turn elements into immutable objects.

## 1. An unmodifiable list does not make elements immutable

A simple example with `StringBuilder`:

```java
import java.util.List;
import java.util.stream.Stream;

StringBuilder message = new StringBuilder("Hello");
List<StringBuilder> messages = Stream.of(message).toList();

messages.get(0).append(" Java");
System.out.println(messages.get(0)); // Hello Java

messages.add(new StringBuilder("Other")); // UnsupportedOperationException
```

Calling `append()` modifies the `StringBuilder` object referenced by element 0. The list still contains the exact same single element in the exact same position. In contrast, `add()` attempts to change the list structure and is rejected.

You can think of this as structural unmodifiability (*shallow unmodifiable*): the list prevents changing the element references stored inside it, but it does not control any state reachable through those references.

## 2. Modification via an external reference (aliasing)

An object can be referenced by multiple variables. `toList()` does not automatically clone objects when collecting a stream; if the pipeline emits a reference to an object, the resulting list holds that element. Code sharing the same reference will observe the modified state within the same thread of execution; across multiple threads, proper visibility and synchronization must also be ensured.

```java
import java.util.List;
import java.util.stream.Stream;

StringBuilder status = new StringBuilder("Pending");

List<StringBuilder> result = Stream.of(status).toList();
status.replace(0, status.length(), "Completed");

System.out.println(result.get(0)); // Completed
```

The modification is made through the `status` variable, yet it is observable via `result.get(0)` because both point to the same object.

The reverse is also true: if you retrieve an element from the list and modify the object, the external variable also sees the change:

```java
result.get(0).append("!");
System.out.println(status); // Completed!
```

This is normal behavior of Java's reference model. A collection being unmodifiable does not alter these aliasing rules.

## 3. Nested arrays and collections can also be mutable

An element does not have to be a class with setters. Arrays and collections can both change state after being placed into the list.

**Arrays:**

```java
import java.util.List;
import java.util.stream.Stream;

byte[] payload = { 10, 20, 30 };
List<byte[]> packets = Stream.of(payload).toList();

packets.get(0)[1] = 99; // Valid: modifies array contents
System.out.println(packets.get(0)[1]); // 99

packets.set(0, new byte[] { 1, 2 }); // UnsupportedOperationException
```

The list prevents replacing the array stored at index 0, but it does not prevent writing to a slot inside that array.

**Nested collections:**

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

List<String> tags = new ArrayList<>(List.of("java", "stream"));
List<List<String>> groups = Stream.of(tags).toList();

groups.get(0).add("java16"); // Valid: inner List is mutable
System.out.println(groups); // [[java, stream, java16]]

groups.add(new ArrayList<>()); // UnsupportedOperationException
```

Here there are two structural layers: the outer list is unmodifiable, while `tags` is a mutable `ArrayList`. If elements of an outer collection are themselves collections, you must determine the contract for each nested layer separately.

## 4. Records are also only shallowly immutable

Records are very useful for representing data, but record components are not automatically deep-copied. The generated fields are `final`, meaning the component reference cannot be reassigned after construction; the object that reference points to can still be mutable.

For example, the following record contains a mutable `List`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

record Team(String name, List<String> members) {}

List<String> members = new ArrayList<>(List.of("An", "Bình"));
Team team = new Team("Platform", members);
List<Team> teams = Stream.of(team).toList();

teams.get(0).members().add("Chi"); // Valid
System.out.println(teams.get(0).members()); // [An, Bình, Chi]

teams.set(0, new Team("Other", List.of())); // UnsupportedOperationException
```

`teams` does not allow replacing the record at index 0. However, the `members()` accessor returns the exact reference to the mutable list passed into the constructor, so callers can modify the component list.

### Protecting collection components with a defensive copy

If a component only needs to hold immutable values such as `String`, the record can copy the input collection into an unmodifiable list in its compact constructor:

```java
import java.util.List;

record Team(String name, List<String> members) {
    Team {
        members = List.copyOf(members);
    }
}
```

`List.copyOf()` returns an unmodifiable list and rejects `null` elements; the implementation may reuse an already unmodifiable list. Since `String` is immutable, this example protects both the component's structure and the member name values. If the component contains mutable objects, `List.copyOf()` only protects the list structure; the objects inside still need to be copied or designed as immutable separately.

## 5. Distinguishing shallow copy and deep copy

When you need to decouple results from source data, determine how deep the copy needs to be:

| Approach | New list structure | Element objects | When appropriate |
| --- | --- | --- | --- |
| `stream.toList()` | Unmodifiable result | Keeps the objects emitted by the stream; no deep copy | When you need a list result for reading. |
| `new ArrayList<>(result)` | Mutable and structurally independent | Still uses the existing element references | When you only need to add, remove, or sort the list. |
| `List.copyOf(result)` | Unmodifiable | Still uses the existing element references | When you need an unmodifiable list structure from an input collection. |
| Copying each element | Depends on the created collection | Creates distinct objects according to copying logic | When you need to isolate mutable element state from the source. |

For example, creating snapshots containing only immutable values instead of sharing mutable objects:

```java
import java.math.BigDecimal;
import java.util.List;

class MutableProduct {
    private final String code;
    private BigDecimal price;

    MutableProduct(String code, BigDecimal price) {
        this.code = code;
        this.price = price;
    }

    String code() { return code; }
    BigDecimal price() { return price; }
    void changePrice(BigDecimal newPrice) { price = newPrice; }
}

record ProductSnapshot(String code, BigDecimal price) {}

class SnapshotExample {
    static List<ProductSnapshot> snapshots(List<MutableProduct> products) {
        return products.stream()
            .map(product -> new ProductSnapshot(product.code(), product.price()))
            .toList();
    }
}
```

`ProductSnapshot` holds only `String` and `BigDecimal`, both of which are immutable types. The resulting list is unmodifiable, and the snapshot does not share `MutableProduct` objects with the source. If another mutable element type is used, you must write appropriate copying logic instead of merely copying the collection.

## 6. Creating results with nested unmodifiable structures

If the data consists of multiple sublists and the elements are immutable, you can protect each level by copying each sublist first, then collecting the outer list with `toList()`:

```java
import java.util.List;
import java.util.Map;

Map<String, List<String>> source = Map.of(
    "backend", List.of("Java", "SQL"),
    "frontend", List.of("HTML", "CSS")
);

List<List<String>> groupedValues = source.values().stream()
    .map(List::copyOf)
    .toList();
```

In this example, the element values are immutable `String` instances, the sublists from `List.copyOf()` are unmodifiable, and the outer list from `toList()` is also unmodifiable. If the inner elements are mutable objects, you must copy or transform them into immutable values in the `map` step.

With arrays, you need to clone the contents if you want to isolate the array from the source:

```java
import java.util.List;

List<byte[]> sourcePackets = List.of(
    new byte[] { 1, 2, 3 },
    new byte[] { 4, 5, 6 }
);

List<byte[]> copiedPackets = sourcePackets.stream()
    .map(packet -> packet.clone())
    .toList();
```

Here `clone()` creates a new `byte[]` array and copies the byte values. If the array contains references to mutable objects, cloning the array is still only a shallow copy of the elements inside.

## 7. Risks when sharing lists across multiple threads

An unmodifiable list does not automatically make the objects inside it thread-safe. If multiple threads access a mutable element simultaneously, race conditions can still occur when one thread writes while another reads or writes concurrently.

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger counter = new AtomicInteger(0);
List<AtomicInteger> counters = Stream.of(counter).toList();

counters.get(0).incrementAndGet(); // Valid; AtomicInteger supports atomic updates
```

`AtomicInteger` is used here because it provides atomic update operations itself. If replaced by an ordinary mutable object, you need synchronization or an appropriate concurrency mechanism for that object. The list being unmodifiable only protects the list's element structure; it does not replace thread-safety design.

## 8. Checklist when designing list results

- Determine whether elements are immutable or mutable; do not infer this from the list being unmodifiable.
- Check whether any external references also point to the element objects.
- For nested arrays or collections, determine the mutability contract at each level.
- Records with mutable components need defensive copies or conversion of components to immutable types.
- Use `List.copyOf()` to protect component structure when elements are suitable; remember this is a shallow copy.
- If an independent snapshot is needed, create new element objects or deep-copy according to the data model.
- When sharing across multiple threads, evaluate the thread-safety of element objects separately.

`Stream.toList()` protects the structure of the resulting list. For data to be genuinely stable, you must design the element objects, nested components, and reference-sharing rules as well. Decide clearly whether you need an unmodifiable list, an independent snapshot, or a deeply immutable data model; each goal requires a different construction approach.

## References

- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [List.copyOf() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Record Classes – Java Language Specification](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10)
- [AtomicInteger – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
