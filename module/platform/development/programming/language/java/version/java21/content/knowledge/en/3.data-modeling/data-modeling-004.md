# Distinguishing shallowly immutable records from truly immutable data

## Objectives

In Java 21, `record` is a concise way to declare a data type that carries components and provides value semantics. Record components are stored in `final` fields, but that does not mean every object a record references is immutable. A record containing a `List`, `Map`, array, or mutable object can still observe a different state after being created.

This lesson distinguishes the shallow immutability of records from true immutability of the entire data structure, and presents how to design constructors, accessors, and data structures to avoid leaking mutable references.

## 1. What does a record guarantee?

Consider a simple record example:

```java
public record Customer(String id, String name) {
}
```

When declaring a record, Java automatically provides key members:

- A `private final` field for each component (`id` and `name`).
- A canonical constructor to initialize the components.
- Accessors with the same names as the components, such as `id()` and `name()`.
- Implementations of `equals()`, `hashCode()`, and `toString()` based on the components.
- The record type itself is `final`, so it cannot be subclassed.

After initialization, a record's component fields cannot be reassigned. In the example above, `String` is also an immutable type, so `Customer` does not expose mutable state through these two components.

However, `final` only fixes the reference value stored in the field. It does not lock the object behind that reference. If a component is a mutable object, that object can still change state.

## 2. Why can a record be only shallowly immutable?

Consider a record containing a list:

```java
import java.util.List;

record Team(String name, List<String> members) {
}
```

This record does not automatically copy or lock the list. The following snippet illustrates two ways state can change:

```java
import java.util.ArrayList;
import java.util.List;

public class ShallowRecordDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("An", "Binh"));
        var team = new Team("Platform", source);

        source.add("Chi");
        System.out.println(team.members()); // [An, Binh, Chi]

        team.members().add("Dung");
        System.out.println(team.members()); // [An, Binh, Chi, Dung]
    }
}
```

Both operations change the data observed by `team`:

1. External code retains `source`, meaning it still holds a reference to the exact list passed into the constructor.
2. The `members()` accessor returns a reference to the internal list, so callers can modify that list.

The fields of `Team` remain `final`; the `members` reference is not reassigned. Yet the state of the `List` object the field points to has changed. This is **shallow immutability**: the class or record keeps its own references fixed, while the referenced objects can still mutate.

**True immutability at the data level (deep immutability)** requires that the observable state of the entire object graph owned by the data cannot be modified after creation. To achieve that, components must be immutable types or be protected by appropriate defensive copying at every access boundary.

## 3. Starting from immutable data types

The easiest design to control uses components that are already immutable. Suitable types typically include:

- Primitive types such as `int`, `long`, `boolean`.
- Wrapper types such as `Integer`, `Long`, `Boolean`.
- `String` and enum types.
- `BigInteger`, `BigDecimal`.
- Modern date/time types in `java.time`, such as `LocalDate`, `Instant`, and `LocalDateTime`.
- Other records if the components inside them are also immutable.

For example, the following records form a data structure containing only immutable values:

```java
import java.math.BigDecimal;
import java.util.Objects;

record Price(BigDecimal amount, String currencyCode) {
    Price {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currencyCode, "currencyCode");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
        if (currencyCode.isBlank()) {
            throw new IllegalArgumentException("currencyCode must not be blank");
        }
    }
}

record Product(String sku, String name, Price price) {
    Product {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(price, "price");
    }
}
```

`Price` validates input data in its compact canonical constructor. `BigDecimal` and `String` do not allow mutating the state of an existing value. `Product` references `Price`, a record that itself contains only immutable values. Therefore, users cannot alter the price of a `Product` through its accessors.

The key point is to inspect each component recursively. A record containing another record does not automatically become immutable if the nested record contains a mutable list or object.

## 4. Protecting collections with unmodifiable copies

Java provides factory methods such as `List.copyOf`, `Set.copyOf`, and `Map.copyOf`. They create collections that cannot be modified through standard collection APIs. With records, you can normalize and copy inputs directly inside the compact canonical constructor.

```java
import java.util.List;
import java.util.Objects;

record Team(String name, List<String> members) {
    public Team {
        Objects.requireNonNull(name, "name");
        members = List.copyOf(members);
    }
}
```

Now, `Team` does not hold a reference to the mutable list passed in by the caller. Example:

```java
import java.util.ArrayList;
import java.util.List;

public class TeamCopyDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("An", "Binh"));
        var team = new Team("Platform", source);

        source.add("Chi");
        System.out.println(team.members()); // [An, Binh]

        team.members().add("Dung"); // throws UnsupportedOperationException
    }
}
```

`List.copyOf` creates an unmodifiable snapshot of the input list's structure. Adding or removing elements in the source list afterward does not alter the list structure held by the record. Corresponding factory methods can be applied to `Set` and `Map`:

```java
import java.util.Map;
import java.util.Set;

record Permissions(Set<String> values) {
    public Permissions {
        values = Set.copyOf(values);
    }
}

record Configuration(Map<String, String> values) {
    public Configuration {
        values = Map.copyOf(values);
    }
}
```

The `copyOf` methods reject a `null` input collection; they also reject `null` elements for `List` and `Set`, and reject `null` keys or values for `Map`. If your data model permits `null`, define that rule explicitly and choose an appropriate representation instead of inadvertently relying on these factory methods.

### An unmodifiable collection does not mean immutable elements

`List.copyOf` only protects the collection structure. This is a shallow copy: the elements remain the same objects referenced from the original list. If an element is mutable, anyone holding a reference to that element can still alter the state observed by the record.

Example:

```java
import java.util.List;

final class MutableMember {
    private String name;

    MutableMember(String name) {
        this.name = name;
    }

    void rename(String newName) {
        this.name = newName;
    }

    String name() {
        return name;
    }
}

record Group(List<MutableMember> members) {
    public Group {
        members = List.copyOf(members);
    }
}
```

Elements cannot be added to or removed from the list inside `Group`, yet a `MutableMember` object can still be renamed. Therefore, `List.copyOf` is not enough to make `Group` deeply immutable.

Prefer converting elements into immutable types whenever possible:

```java
import java.util.List;

record Member(String name) {
}

record Group(List<Member> members) {
    public Group {
        members = List.copyOf(members);
    }
}
```

With `Member` containing only `String`, the list is unmodifiable and the elements are also immutable. Thus, the data structure no longer has any path to mutate state through exposed references.

### Distinguishing a snapshot from an unmodifiable view

`Collections.unmodifiableList(source)` creates a view that disallows modifying the list through that view, yet the view is still backed by the source list. If other code modifies `source`, readers of the view will see those changes.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class CollectionViewDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A"));
        var view = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);

        source.add("B");

        System.out.println(view);     // [A, B]
        System.out.println(snapshot); // [A]
    }
}
```

When you need to store state independent of a mutable collection owned by the caller, `copyOf` is usually more appropriate than an unmodifiable view. Regardless of which option you choose, you still need to consider the mutability of each element.

## 5. Protecting arrays and mutable objects

Arrays in Java always allow their elements to be modified. A record that accepts an array and returns it directly exposes internal state:

```java
record Digest(byte[] bytes) {
}
```

To protect an array, copy it when receiving input and copy it again when returning data externally:

```java
import java.util.Objects;

public record Digest(byte[] bytes) {
    public Digest {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

- `clone()` in the constructor prevents callers from modifying the source array to affect the record.
- Overriding the accessor ensures each read receives a copy rather than the internal array.
- Calling code can modify the copy it receives without affecting `Digest`.

For other mutable classes, the principle is similar: copy the input object before storing it and do not return a direct reference to the internal object. The copy must be deep enough so that no nested mutable objects remain shared. If that type does not provide a reliable copying mechanism, design a dedicated immutable value type or convert the data to an immutable representation.

### Note on `equals()` and `hashCode()` with arrays

The `equals()` and `hashCode()` methods generated by a record are based on comparing its components. For an array component, standard array comparison does not compare element contents like `Arrays.equals`; two different arrays with identical contents are still not considered equal under default reference comparison.

If a record containing an array requires value semantics by content, consider another representation or explicitly implement `equals()` and `hashCode()` appropriately, such as using `Arrays.equals()` and `Arrays.hashCode()`. Defensive copying protects immutability, but by itself does not change array equality semantics.

## 6. Rules for designing records with composite data

When a record has a component referencing mutable data, examine both directions of reference leakage:

1. **Ingress (defensive copy on ingress):** does the caller still hold a reference to the object passed in? If so, create a copy or convert to an immutable type before storing.
2. **Egress (defensive copy on egress):** does the accessor return a direct reference to internal mutable state? If so, return a copy or an unmodifiable representation unaffected by external mutable sources.

You can apply the following guidelines:

- Prefer components that are primitives, `String`, enums, or immutable value types.
- Use a compact canonical constructor to check for `null`, validate conditions, and normalize input data.
- For collections, use `List.copyOf`, `Set.copyOf`, or `Map.copyOf` when the data contract fits; also ensure elements, keys, and values are immutable.
- For arrays, copy in the constructor and override the accessor to return a copy.
- For custom mutable objects, clearly define deep-copying rules and avoid exposing references to internal state.
- Check nested components as well. A record is truly deeply immutable only when all mutable data it owns is protected.

## 7. Combined example: immutable product catalog

You can combine records, immutable value types, and collection copies to build a data model that can be safely shared across many parts of an application:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record Price(BigDecimal amount, String currencyCode) {
    Price {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currencyCode, "currencyCode");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
    }
}

record Product(String sku, String name, Price price) {
    Product {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(price, "price");
    }
}

record Catalog(List<Product> products) {
    Catalog {
        products = List.copyOf(products);
    }
}

public class CatalogExample {
    public static void main(String[] args) {
        var products = List.of(
                new Product("KB-01", "Keyboard",
                        new Price(new BigDecimal("49.90"), "USD")),
                new Product("MS-02", "Mouse",
                        new Price(new BigDecimal("19.50"), "USD"))
        );

        var catalog = new Catalog(products);
        System.out.println(catalog.products());
    }
}
```

In this model:

- `Price` contains `BigDecimal` and `String`, both of which are immutable types.
- `Product` contains `String` and an immutable `Price`.
- `Catalog` holds an unmodifiable list created with `List.copyOf`.
- The elements in the list are also immutable, so products cannot be modified through references obtained from the accessor.

Therefore, the entire data structure is composed of immutable values and an unmodifiable collection. If the model later adds a mutable component, re-evaluate copying and accessor rules instead of assuming `record` has already solved immutability.

## 8. How to self-check immutability

When reviewing a record, try answering the following questions:

1. Can the record's state be modified through an input reference still held by the caller?
2. Does any accessor return an internal collection, array, or mutable object?
3. Has the collection been copied, and are its inner elements immutable?
4. Are nested mutable objects deeply copied or converted to immutable types?
5. Do the `equals()` and `hashCode()` rules match the component representation, especially when arrays are present?

A useful practical test is to construct the record from mutable source data, then modify the source data and try modifying the data read from accessors. If the state exposed by the record changes unexpectedly, the data structure still has a mutable reference leak.

## Conclusion

Records in Java 21 fix component fields after initialization, yet provide only shallow immutability when components reference mutable objects. To create truly immutable data, prefer immutable value types, copy collections and arrays at the constructor/accessor boundaries, and check all nested elements and objects. Immutability comes from the design of the entire data graph, not merely from the `record` or `final` keywords.
