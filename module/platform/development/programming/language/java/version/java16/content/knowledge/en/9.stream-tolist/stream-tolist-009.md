# Creating an `ArrayList` Copy When the Recipient Truly Needs a Mutable List

`Stream.toList()` returns an unmodifiable `List`. If the recipient needs to add, remove, replace, or sort elements, you can create a mutable copy using the `new ArrayList<>(result)` constructor. This creates a new list structure independent of the original result's structure.

Creating a copy should correspond to a concrete need: the recipient requires ownership of an editable list. If no modification operations occur, keeping the result from `toList()` avoids an unnecessary allocation and copy. If an `ArrayList` is needed from the start of the pipeline, you can collect directly using `Collectors.toCollection(ArrayList::new)`.

## 1. Why create a copy?

`Stream.toList()` has been available since Java 16 and returns an unmodifiable list. Read operations still work, but any mutator method—such as `add`, `remove`, `set`, `clear`, `replaceAll`, or `sort`—throws `UnsupportedOperationException`.

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream().toList();

System.out.println(names.get(0)); // An
names.add("Dung"); // UnsupportedOperationException
```

If business requirements involve further editing the result, create a new `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> readOnlyNames = List.of("An", "Bình", "Chi").stream().toList();
List<String> editableNames = new ArrayList<>(readOnlyNames);

editableNames.add("Dung");
editableNames.set(0, "Anh");
editableNames.remove("Bình");

System.out.println(readOnlyNames); // [An, Bình, Chi]
System.out.println(editableNames); // [Anh, Chi, Dung]
```

`editableNames` can change structure without altering the element count or order in `readOnlyNames`. This is the primary reason to use the copy constructor at boundaries where a component needs its own editing rights.

## 2. What does `ArrayList(Collection)` copy?

The constructor `ArrayList(Collection<? extends E>)` creates a new `ArrayList` containing the elements of the input collection in the order returned by that collection's iterator. When the source is a `List`, element order is preserved.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = List.of("Java", "Stream", "API");
List<String> copy = new ArrayList<>(source);

System.out.println(copy); // [Java, Stream, API]
```

After creating the copy:

- The two lists have separate structures. Adding or removing elements in `copy` does not change the size of `source`.
- `copy` is a mutable `ArrayList`, so mutator methods supported by `ArrayList` can be called on it.
- Elements are copied by reference. The constructor does not automatically create new objects for each element.
- Duplicate elements and `null` from the source are preserved because `ArrayList` allows both.

Thus, this is a **shallow copy**. The collection structure is separated, while element objects may still be shared.

## 3. Shallow copy and mutable objects inside

With immutable elements like `String`, sharing references causes no state changes. With mutable objects, both lists can reference the same object; modifying that object through one list is visible when reading through the other.

```java
import java.util.ArrayList;
import java.util.List;

StringBuilder first = new StringBuilder("Java");
List<StringBuilder> source = List.of(first);
List<StringBuilder> copy = new ArrayList<>(source);

copy.add(new StringBuilder("Stream"));
copy.get(0).append(" 16");

System.out.println(source.size());       // 1
System.out.println(copy.size());         // 2
System.out.println(source.get(0));       // Java 16
System.out.println(copy.get(0));         // Java 16
```

`copy.add(...)` only changes the structure of `copy`, so `source.size()` stays 1. However, `copy.get(0)` and `source.get(0)` both reference `first`; calling `append()` mutates the object visible to both lists.

If you need a copy that is independent in element state as well, create new objects for each element according to the rules of its data type. For example, transform a mutable entity into a snapshot record containing immutable values:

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
    void changePrice(BigDecimal newPrice) { this.price = newPrice; }
}

record ProductSnapshot(String code, BigDecimal price) {}

class ProductSnapshots {
    static List<ProductSnapshot> create(List<MutableProduct> products) {
        return products.stream()
            .map(product -> new ProductSnapshot(product.code(), product.price()))
            .toList();
    }

    public static void main(String[] args) {
        MutableProduct product = new MutableProduct("SP-01", new BigDecimal("120.00"));
        List<ProductSnapshot> snapshots = create(List.of(product));

        product.changePrice(new BigDecimal("150.00"));
        System.out.println(snapshots.get(0).price()); // 120.00
        System.out.println(product.price());          // 150.00
    }
}
```

`String` and `BigDecimal` are immutable, so the snapshot does not share mutable state with `MutableProduct`. This is a domain-level data transformation, distinct from simply copying a collection.

## 4. Where to make the copy: producer or consumer?

Where the copy is created depends on the method's contract and callers' needs.

**Producer returns a read-only result:** if most callers only need to read, the method can return the `toList()` result. Callers that truly need to modify it create a copy themselves:

```java
import java.util.List;

class NameService {
    List<String> findNames(List<String> source) {
        return source.stream()
            .filter(name -> !name.isBlank())
            .map(String::trim)
            .toList();
    }
}

class NameEditor {
    void edit(NameService service, List<String> source) {
        List<String> editable = new java.util.ArrayList<>(
            service.findNames(source)
        );
        editable.add("Dung");
    }
}
```

This keeps a read-only result contract at the service and pays the copy cost only where modification is actually required.

**Producer commits to returning a mutable list:** if all callers need to edit the result, the service can collect directly into an `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

class EditableNameService {
    List<String> findNames(List<String> source) {
        return source.stream()
            .filter(name -> !name.isBlank())
            .map(String::trim)
            .collect(Collectors.toCollection(ArrayList::new));
    }
}
```

There is no need to create `toList()` and then copy into an `ArrayList` in this case, because the pipeline can collect straight into the target collection.

**Receiving a `List` of unknown mutability:** if a method receives a `List<T>` from a caller but needs to modify it internally, make a copy before operating on it. The `List` interface does not tell you whether the concrete collection is mutable:

```java
import java.util.ArrayList;
import java.util.List;

class NameTools {
    static List<String> appendDefault(List<String> input) {
        List<String> result = new ArrayList<>(input);
        result.add("Default");
        return result;
    }
}
```

This method does not mutate the collection passed by the caller. It returns a new list that the caller can continue editing.

## 5. Do not copy if the recipient only needs to read

Creating a copy incurs memory and time costs proportional to the number of elements. With `ArrayList(Collection)`, element references are placed into a new backing array. If the list is large and needs no modification, copying only adds extra allocation and work.

```java
import java.util.List;

List<String> source = List.of("An", "Bình", "Chi");

List<String> names = source.stream()
    .filter(name -> !name.isBlank())
    .toList();

// Read directly; no need to create another ArrayList.
names.forEach(System.out::println);
```

If sorting or ordering transformations are needed, prefer doing them inside the pipeline before calling `toList()`:

```java
import java.util.List;

List<String> source = List.of("An", "Bình", "Chi");

List<String> sortedNames = source.stream()
    .filter(name -> !name.isBlank())
    .map(String::trim)
    .sorted()
    .toList();
```

Create an `ArrayList` only when modification is required after collection, or when a target API specifically requires a mutable collection.

## 6. The copy preserves order, duplicates, and null

`ArrayList(Collection)` preserves the source collection's iterator order and does not remove duplicates. It also accepts null:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

List<String> source = Stream.of("An", null, "An", "Bình").toList();
List<String> copy = new ArrayList<>(source);

System.out.println(copy); // [An, null, An, Bình]
copy.add(null);            // Valid
```

If data must not contain null, validate or filter before copying. If business logic needs to retain null, `ArrayList` can store them. Creating a copy does not automatically sanitize, sort, or deduplicate data.

## 7. Defensive copying in API design

A class may want to retain control over an internal collection. When accepting a collection from a caller, make a copy so the caller cannot mutate internal structure through the original reference. When returning data externally, you can return a mutable copy if the contract permits callers to edit independently.

Example of a class storing an internal mutable list without sharing that reference directly:

```java
import java.util.ArrayList;
import java.util.List;

class Playlist {
    private final List<String> tracks;

    Playlist(List<String> tracks) {
        this.tracks = new ArrayList<>(tracks);
    }

    List<String> editableTracks() {
        return new ArrayList<>(tracks);
    }

    List<String> readOnlyTracks() {
        return List.copyOf(tracks);
    }
}
```

- The constructor copies the input so structural changes to the original list by the caller do not affect the internal `tracks` structure.
- `editableTracks()` returns a mutable copy. Modifying the copy does not modify the internal `tracks`.
- `readOnlyTracks()` returns an unmodifiable list copy that does not accept null; suitable when the component guarantees no nulls and the caller only needs to read.

These examples are still shallow defensive copies. If elements are mutable objects, callers can change object state through returned element references. When deep encapsulation is required, use immutable elements or copy each element on both input and output.

## 8. A mutable copy does not imply thread-safety

A mutable `ArrayList` does not automatically synchronize operations. Making a copy separates list structure from the source, but does not make element objects thread-safe and does not allow multiple threads to mutate the same `ArrayList` safely.

If the copy belongs exclusively to a single thread, `ArrayList` is usually appropriate. If shared across multiple threads, clearly define the access model: read-only after safe publication, synchronized on writes, or a concurrent collection if business logic genuinely requires concurrent operations.

## 9. How to choose in practice

| Recipient need | Appropriate approach | Why |
| --- | --- | --- |
| Only iterate, look up, or display results | Use `stream.toList()` directly | No need to allocate an extra list. |
| Need to add, remove, replace, or sort after receiving results | `new ArrayList<>(result)` | Creates an independent mutable structure. |
| Pipeline must return a mutable `ArrayList` from the start | `collect(Collectors.toCollection(ArrayList::new))` | Collects directly into the target collection type. |
| Receive a `List` from a caller but need to modify it internally | Copy into `new ArrayList<>(input)` | Independent of argument mutability and avoids mutating the original list structure. |
| Need to isolate mutable object state as well | Copy each element or create immutable snapshots | The copy constructor only copies element references. |

Before creating a copy, answer three questions: does the recipient genuinely need to change the list structure; can the pipeline collect directly into the target collection; and do element object states need isolation or only the list structure? These answers determine the right copying approach and where to perform it.

## References

- [ArrayList(Collection) – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html#%3Cinit%3E(java.util.Collection))
- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors.toCollection() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toCollection(java.util.function.Supplier))
- [List.copyOf() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
