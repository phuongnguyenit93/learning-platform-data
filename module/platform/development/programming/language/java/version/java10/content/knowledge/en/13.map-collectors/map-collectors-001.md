# `Collectors.toUnmodifiableMap` with Key and Value Mapping Functions (Java 10+)

## 1. Lesson Objectives

Since **Java 10**, `java.util.stream.Collectors` has provided the `toUnmodifiableMap(keyMapper, valueMapper)` method to collect the elements of a `Stream<T>` into an **unmodifiable `Map<K,V>`** (*unmodifiable map*, whose mappings cannot be changed).

The core point is that you must specify **two mapping functions**:

- **`keyMapper`**: takes each input element and produces the **key** `K` of the map.
- **`valueMapper`**: takes the same input element and produces the **value** `V` of the map.

For example, from products with an ID and a name, we create a lookup map of names by ID:

~~~java
Map<Integer, String> namesById = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getId,
                Product::getName
        ));
~~~

This is an illustrative snippet inside a method, assuming `Product` has `getId()`, `getName()`, `products` is a `List<Product>`, and `java.util.Map` and `java.util.stream.Collectors` have been imported. A complete program is in Section 9.

**Contract to keep in mind:**
1. Each element of the stream provides one `keyMapper(element)` → `valueMapper(element)` pair.
2. If **two elements produce equal keys** according to `equals()`, the **two-argument** overload throws `IllegalStateException`; it does not silently overwrite.
3. If `keyMapper` or `valueMapper` returns `null`, the collector throws `NullPointerException`.
4. The result is an **unmodifiable** `Map`, which does not support `put`, `remove`, `replace`, or modifying mappings through entries.
5. **The iteration order of the resulting map is not guaranteed**; do not rely on it as an ordered list.

This knowledge still applies in modern JDKs. This lesson uses syntax compatible with JDK 17+, while clearly noting that the `toUnmodifiableMap` API was introduced in **Java 10**.

## 2. Syntax and Inferred Types

Abbreviated signature of the basic overload:

~~~java
static <T, K, U> Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper)
~~~

Meaning of the type parameters:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `T` | Input element type of `Stream<T>` | `Product` |
| `K` | Key type produced by `keyMapper` | `Integer` |
| `U` | Value type produced by `valueMapper` | `String` |
| `Collector<T, ?, Map<K,U>>` | Collector that creates a map from the stream | `Collector<Product, ?, Map<Integer,String>>` |

Example:

~~~java
var namesById = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getId,       // T -> K: Product -> Integer
                Product::getName      // T -> U: Product -> String
        ));
~~~

When `getId()` returns `int`, the value is boxed to `Integer`, and `getName()` returns `String`. Therefore, the variable `namesById` is inferred with the static type **`Map<Integer,String>`**. `var` only omits the type declaration on the left-hand side; it does **not** make the map dynamically typed.

If the type at the declaration site needs to be explicit, you can write:

~~~java
Map<Integer, String> namesById = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getId, Product::getName));
~~~

Both approaches are valid and produce the same unmodifiable map contract.

## 3. How Are the Two Mapper Functions Applied?

Suppose a stream consists of three products:

| `id` | `name` | `price` |
| --- | --- | --- |
| 101 | Paper | 20 |
| 102 | Pencil | 8 |
| 103 | Bag | 60 |

If you write:

~~~java
var names = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getId,
                Product::getName
        ));
~~~

The output in terms of **key–value relationships** is:

~~~text
101 -> Paper
102 -> Pencil
103 -> Bag
~~~

This describes the relationship, **not** a guarantee that `names.toString()` or `entrySet()` will display in that order. Looking up `names.get(101)` returns `"Paper"` and `names.get(103)` returns `"Bag"`.

`valueMapper` does not have to be just a getter. It can compute a new value:

~~~java
var doublePrices = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getId,
                p -> p.getPrice() * 2
        ));

System.out.println(doublePrices.get(103)); // 120
~~~

`p -> p.getPrice() * 2` produces an `Integer` from the primitive `int` price, so the map type is `Map<Integer,Integer>`.

`keyMapper` can also transform data, such as normalizing an email:

~~~java
var byEmail = users.stream()
        .collect(Collectors.toUnmodifiableMap(
                u -> u.getEmail().toLowerCase(Locale.ROOT),
                Function.identity()
        ));
~~~

This is a **non-standalone illustrative snippet**; `User` needs `getEmail()`, along with imports for `Locale` and `Function`. `Function.identity()` returns the `User` object itself as the value, with the lowercased email as the key. Normalizing keys can **turn two differently cased emails into a duplicate key**; the two-argument overload will detect this by throwing an exception.

**Recommendation:** mappers should be clear functions without unnecessary side effects; the collector can work with parallel streams, so do not rely on the invocation order of mappers to mutate external state.

## 4. Duplicate Keys: `IllegalStateException` in the Two-Argument Overload

Every key in a map must be unique according to `equals()`. If two different elements produce the same key:

~~~java
var records = List.of(
        new Product(101, "Paper", 20),
        new Product(101, "Notebook", 30)
);

var names = records.stream().collect(
        Collectors.toUnmodifiableMap(
                Product::getId, Product::getName
        )
);
// At runtime: IllegalStateException because both elements have key 101.
~~~

The code above is an example that **intentionally throws an exception**; it is not part of the runnable example in Section 9 without a `try/catch`.

There is no "last element overwrites first element" rule in this overload. You must explicitly resolve conflicts using one of these approaches:
- **Guarantee unique keys** by data constraint; when duplicates indicate invalid data, keep the two-argument overload to fail fast.
- **Use the three-argument overload** with `mergeFunction` if multiple elements with the same key are a valid business case.
- **Use `groupingBy`** if each key needs to map to a **list of all elements**, instead of just a single value.
- **Filter/select before collecting** if business policy requires excluding records that do not meet a condition.

You must check the uniqueness of **the values returned by `keyMapper`**, not just the source objects themselves. For example, if `keyMapper` always returns `"constant"`, every element shares the same key even if product IDs differ.

## 5. Three-Argument Overload: Handling Intentional Duplicate Keys

Java 10 also has the overload:

~~~java
static <T, K, U> Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction)
~~~

`mergeFunction` combines **two `U` values that share the same key** into a single representative value.

Example of summing product quantities by SKU:

~~~java
var lines = List.of(
        new LineItem("A", 2),
        new LineItem("A", 3),
        new LineItem("B", 4)
);

Map<String, Integer> quantities = lines.stream()
        .collect(Collectors.toUnmodifiableMap(
                LineItem::getSku,
                LineItem::getQuantity,
                Integer::sum
        ));

System.out.println(quantities.get("A")); // 5
System.out.println(quantities.get("B")); // 4
~~~

`LineItem` is an illustrative type with `getSku()` returning `String` and `getQuantity()` returning `int`; the complete program in Section 9 defines this class.

Explanation of each function:
1. `keyMapper = LineItem::getSku` maps the lines to keys `"A"`, `"A"`, `"B"`.
2. `valueMapper = LineItem::getQuantity` maps each line to `2`, `3`, `4`.
3. `mergeFunction = Integer::sum` merges the two values for key `"A"` into `5`.
4. The final map is still **unmodifiable**. The merge function only resolves conflicts **during map creation**; it does not grant permission to modify the map afterward.

In parallel pipelines, the merge function should be *associative* as appropriate for result reduction; if the result must be independent of processing order, prefer order-independent merge operations such as integer addition within a non-overflowing range. `Integer::sum` illustrates the idea clearly; consider the possibility of `int` overflow for very large quantities.

### When should you avoid arbitrarily "picking the first or last record"?

Writing:

~~~java
(a, b) -> a
~~~

allows keeping one value when keys collide. However, if you need the "first record according to business data order," you must clearly define the ordering and how data is processed. Avoid relying on an arbitrary keep-first/keep-last policy with parallel/unordered streams. A safer approach can be to **sort or select the desired record before collecting** using a deterministic criterion.

**Note:** `toUnmodifiableMap` only has two-argument and three-argument overloads. There is no four-argument overload taking a `mapFactory` to choose `LinkedHashMap`. If you need an ordered map or a specific implementation, use an appropriate collector such as `toMap(..., mergeFunction, mapFactory)` and then decide how to publish an unmodifiable map; `Map.copyOf` itself does not guarantee preserving the source iteration order.

## 6. `null` in `keyMapper` and `valueMapper` Is Rejected

Both overloads of `toUnmodifiableMap` **disallow `null` keys or values**.

If either mapper returns `null`, the `collect` operation throws `NullPointerException`. This differs from some mutable implementations such as `HashMap` that may permit `null` keys/values.

Example:

~~~java
var products = List.of(new Product(201, null, 5));

products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getId,
                Product::getName
        ));
// Throws NullPointerException because valueMapper returns null.
~~~

This is an example that **intentionally causes an error**, not code that runs successfully when placed directly in `main` without `try/catch`.

If the **key** returns `null`, the result is also `NullPointerException`. This condition should be handled in data design:
- If a record missing a key/value is **invalid**, validate or explicitly reject it before building the map.
- If you want to exclude records with missing data, use `filter` **before** `collect`, only when business rules allow dropping them.
- If you need to replace `null` with a meaningful default value, use a mapper with a **non-null** default, such as `p -> Objects.requireNonNullElse(p.getName(), "Unknown")`. `Objects.requireNonNullElse` has been supported since Java 9.
- Do not silently replace `null` with an empty string or sentinel if doing so violates the data contract.

To filter properly:

~~~java
var safeNames = products.stream()
        .filter(p -> p.getName() != null)
        .collect(Collectors.toUnmodifiableMap(
                Product::getId, Product::getName));
~~~

When filtering, remember that **duplicate keys** can still exist among the remaining elements; filtering out nulls does not automatically resolve all conflicts.

## 7. An Unmodifiable Map Differs from Immutable Objects Inside

The returned map does not support modifying **its mappings**:

~~~java
var names = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getId, Product::getName));

// names.put(104, "Ruler"); // Throws UnsupportedOperationException.
// names.remove(101);       // Throws UnsupportedOperationException.
// names.replace(101,"Other"); // Throws UnsupportedOperationException.
~~~

The call syntax is still valid according to the `Map` interface; the returned implementation does not support modification. Entries obtained via `names.entrySet()` also cannot use `setValue` to bypass the unmodifiable contract.

However, an unmodifiable map **does not mean key/value objects are deep-copied or frozen**.

Example:

~~~java
var box = new MutableBox(5);

Map<Integer, MutableBox> byId = Stream.of(box)
        .collect(Collectors.toUnmodifiableMap(
                value -> 7,
                Function.identity()
        ));

box.add(2);
System.out.println(byId.get(7).get()); // 7
~~~

This is an illustrative snippet; `MutableBox` has `add(int)` and `get()`, and the complete program in Section 9 defines it. The map did not change the mapping `7 -> box`; only **the internal state of `box` changed**, so reading through the map observes the new value.

**Design implications:**
- If you want an independent snapshot, use immutable value objects or copy the mutable state before collecting.
- If a mutable object is used as a **key**, mutating fields involved in `equals()` or `hashCode()` after creating the map can make lookups unreliable. Use immutable keys.
- An unmodifiable map does not automatically provide thread safety for the entire object graph; shared mutable data still requires proper coordination.

With immutable `String` and `Integer` values as in the product example, sharing value references is generally safe because the state of those objects themselves cannot be changed.

## 8. Comparing `toUnmodifiableMap`, `toMap`, `Map.copyOf`, and `groupingBy`

| Requirement | Appropriate Tool | Points to Remember |
| --- | --- | --- |
| Collect a stream into an **unmodifiable** map, non-null keys/values | `Collectors.toUnmodifiableMap(keyMapper, valueMapper)` | Duplicate keys throw `IllegalStateException` |
| Collect into an unmodifiable map when duplicate keys are valid | `Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)` | Merges values according to the defined policy |
| Need control over a mutable map implementation, such as `LinkedHashMap` | `Collectors.toMap(keyMapper, valueMapper, merge, LinkedHashMap::new)` | Can specify `mapFactory`; there is no 4-argument `toUnmodifiableMap` |
| Already have a `Map<K,V>` and want a snapshot with unmodifiable mappings | `Map.copyOf(existingMap)` | Java 10+; does not deep-copy values |
| One key must hold a **list of multiple values** | `Collectors.groupingBy(keyMapper, ...)` | Do not force 1-to-many data into a 1-to-1 map by discarding values |
| Want an unmodifiable view that always reflects the source map | `Collections.unmodifiableMap(source)` | It is a view, unlike a snapshot |

**Do not assert that `Collectors.toMap` always returns a mutable `HashMap`** as an API guarantee: documentation for the common overloads does not guarantee a specific implementation or mutability. If you need to be certain the map is a mutable `LinkedHashMap`, use the overload with a **supplier** as shown in the table.

`Map.copyOf(existingMap)` creates an unmodifiable map from an existing map; `toUnmodifiableMap` operates **directly during Stream collection**. They are two paths to an unmodifiable map, but their input sources differ.

## 9. Complete Java 17+ Program

Create the file **ToUnmodifiableMapDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ToUnmodifiableMapDemo {
    static final class Product {
        private final int id;
        private final String name;
        private final int price;

        Product(int id, String name, int price) {
            this.id = id;
            this.name = name;
            this.price = price;
        }

        int getId() {
            return id;
        }

        String getName() {
            return name;
        }

        int getPrice() {
            return price;
        }
    }

    static final class LineItem {
        private final String sku;
        private final int quantity;

        LineItem(String sku, int quantity) {
            this.sku = sku;
            this.quantity = quantity;
        }

        String getSku() {
            return sku;
        }

        int getQuantity() {
            return quantity;
        }
    }

    static final class MutableBox {
        private int count;

        MutableBox(int count) {
            this.count = count;
        }

        void add(int extra) {
            count += extra;
        }

        int get() {
            return count;
        }
    }

    public static void main(String[] args) {
        var products = List.of(
                new Product(101, "Paper", 20),
                new Product(102, "Pencil", 8),
                new Product(103, "Bag", 60)
        );

        // Each Product produces an ID -> name pair.
        Map<Integer, String> names = products.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Product::getId, Product::getName));
        System.out.println("names size = " + names.size());
        System.out.println("name 101 = " + names.get(101));

        // valueMapper computes a new price.
        var doubledPrices = products.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Product::getId,
                        p -> p.getPrice() * 2));
        System.out.println("price 103 x2 = " + doubledPrices.get(103));

        // Cannot update mappings of the resulting map.
        try {
            names.put(104, "Ruler");
        } catch (UnsupportedOperationException ex) {
            System.out.println("map update = blocked");
        }

        // Also cannot update value through Map.Entry.
        var entry = names.entrySet().iterator().next();
        try {
            entry.setValue("Changed");
        } catch (UnsupportedOperationException ex) {
            System.out.println("entry update = blocked");
        }

        // Two Products with the same id -> error with two-argument overload.
        var duplicates = List.of(
                new Product(101, "Paper", 20),
                new Product(101, "Notebook", 30)
        );
        try {
            duplicates.stream().collect(
                    Collectors.toUnmodifiableMap(
                            Product::getId, Product::getName));
        } catch (IllegalStateException ex) {
            System.out.println("duplicate key = rejected");
        }

        // Three-argument overload merges values on duplicate keys.
        var merged = duplicates.stream().collect(
                Collectors.toUnmodifiableMap(
                        Product::getId,
                        Product::getName,
                        (left, right) -> left + " / " + right));
        System.out.println("merged 101 = " + merged.get(101));

        var lines = List.of(
                new LineItem("A", 2),
                new LineItem("A", 3),
                new LineItem("B", 4)
        );
        var quantities = lines.stream().collect(
                Collectors.toUnmodifiableMap(
                        LineItem::getSku,
                        LineItem::getQuantity,
                        Integer::sum));
        System.out.println("quantity A = " + quantities.get("A"));
        System.out.println("quantity B = " + quantities.get("B"));

        // null value is rejected.
        var missingName = List.of(new Product(201, null, 5));
        try {
            missingName.stream().collect(
                    Collectors.toUnmodifiableMap(
                            Product::getId, Product::getName));
        } catch (NullPointerException ex) {
            System.out.println("null value = rejected");
        }

        // null key is also rejected.
        try {
            Stream.of("item").collect(
                    Collectors.toUnmodifiableMap(
                            value -> (String) null,
                            Function.identity()));
        } catch (NullPointerException ex) {
            System.out.println("null key = rejected");
        }

        // Stream is collected once; adding to the source afterward
        // does not change the resulting map.
        var mutableSource = new ArrayList<>(products);
        var snapshot = mutableSource.stream().collect(
                Collectors.toUnmodifiableMap(
                        Product::getId, Product::getName));
        mutableSource.add(new Product(104, "Ruler", 5));
        System.out.println("source size after add = " + mutableSource.size());
        System.out.println("snapshot size after add = " + snapshot.size());

        // Unmodifiable mappings do not make mutable values immutable.
        var box = new MutableBox(5);
        var boxes = Stream.of(box).collect(
                Collectors.toUnmodifiableMap(
                        value -> 7,
                        Function.identity()));
        box.add(2);
        System.out.println("mutable value via map = " + boxes.get(7).get());
    }
}
~~~

Run in the directory containing the file with **JDK 17 or later**:

~~~bash
javac ToUnmodifiableMapDemo.java
java ToUnmodifiableMapDemo
~~~

**Exact output:**

~~~text
names size = 3
name 101 = Paper
price 103 x2 = 120
map update = blocked
entry update = blocked
duplicate key = rejected
merged 101 = Paper / Notebook
quantity A = 5
quantity B = 4
null value = rejected
null key = rejected
source size after add = 4
snapshot size after add = 3
mutable value via map = 7
~~~

### Output Explanation

1. `names` has three pairs because each `Product` produces a distinct `id` key.
2. `doubledPrices` uses a lambda in `valueMapper` to compute price `120` for the product with ID `103`.
3. Both `names.put` and `entry.setValue` are rejected with `UnsupportedOperationException`. This is **runtime behavior**, not a Java syntax error.
4. Two products with the same ID `101` cause the two-argument overload to throw `IllegalStateException`.
5. The three-argument overload merges the two names into `"Paper / Notebook"` in an **ordered sequential stream**; the example only looks up key `101`, without relying on map iteration order.
6. `Integer::sum` sums the two quantities for SKU `"A"` to `5`.
7. `null` from either `keyMapper` or `valueMapper` is rejected.
8. Adding a new element to `mutableSource` after `collect` completes does not automatically update the created snapshot.
9. `MutableBox` is a mutable object; the map holds a reference to it, so reading through the map observes the value `7` after `box.add(2)`.

The program has no logic depending on `entrySet()` order: the first entry fetched is only used to verify that **every entry of an unmodifiable map** rejects `setValue`. Product names and SKUs are retrieved by **deterministic keys**, so stdout can be verified reliably.

## 10. Common Pitfalls in Projects

### Pitfall 1 — Swapping `keyMapper` and `valueMapper`

~~~java
Collectors.toUnmodifiableMap(
        Product::getName,
        Product::getId
)
~~~

This creates **`Map<String,Integer>`** (name → ID), not **`Map<Integer,String>`** (ID → name). The syntax may be valid, but the lookup design is reversed.

**Fix:** first decide "what key are we looking up by?" and then determine `keyMapper`. Name variables meaningfully, such as `nameById` or `idByName`.

### Pitfall 2 — Assuming duplicate keys overwrite automatically

The two-argument overload **throws `IllegalStateException`** when two keys are equal according to `equals`. If you want to merge, use the overload with `mergeFunction`; if you want one key for multiple records, consider `groupingBy`.

### Pitfall 3 — Assuming an unmodifiable map makes inner objects immutable

An unmodifiable map prevents changing **mappings**. If a value is a mutable object, code can still mutate that object via its reference. When publishing data externally, consider immutable DTOs or defensive copies.

### Pitfall 4 — Assuming `collect` can never throw because the source is a `List`

The source can contain valid objects while a mapper returns **`null`**, or different objects can share the same key after normalization. Both cases throw an exception right at the `collect` terminal operation.

### Pitfall 5 — Printing a map directly and assuming an order

`toUnmodifiableMap` does not guarantee iteration order. When deterministic output is needed, **sort the keys** for display, or use a data structure with an appropriate ordering contract.

### Pitfall 6 — Using `toUnmodifiableMap(...)` and calling `put` in a later step

If the workflow needs to continue editing mappings, collect into a controlled mutable map first, and then create an unmodifiable snapshot at the publication boundary.

Example using a mutable map with a deterministic implementation:

~~~java
var editable = products.stream().collect(
        Collectors.toMap(
                Product::getId,
                Product::getName,
                (existing, incoming) -> incoming,
                LinkedHashMap::new
        ));

editable.put(104, "Ruler");
var published = Map.copyOf(editable);
~~~

This illustrative snippet requires importing `LinkedHashMap` and `Map`. `editable` is modifiable because the supplier creates a `LinkedHashMap`. `published` is an unmodifiable map under the Java 10 API; do not rely on it preserving the order of `LinkedHashMap`.

### Pitfall 7 — Trying to use the Java 10 API in a Java 8 environment

`Collectors.toUnmodifiableMap` **does not exist in Java 8**, even though Stream and `Collectors.toMap` already existed. When a project sets `--release 8`, this code does not compile. If using Java 10+, the API is supported; the examples in this lesson use JDK 17+.

### Pitfall 8 — Misunderstanding `Function.identity()`

`Function.identity()` returns **the input element itself**, without copying the element. If you use:

~~~java
var productsById = products.stream().collect(
        Collectors.toUnmodifiableMap(
                Product::getId,
                Function.identity()
        ));
~~~

The value is the `Product` object, and the result type is **`Map<Integer, Product>`**. If `Product` is mutable, the map can share mutable objects with the source; `Function.identity()` itself performs no defensive copy.

## 11. Self-Check Questions

**1. Where does `Collectors.toUnmodifiableMap(Product::getId, Product::getName)` get the keys and values from?**  
`getId()` is the **keyMapper**, and `getName()` is the **valueMapper**. Each product produces an ID → name pair.

**2. If `getId()` of two products both return `101`, what will the two-argument overload do?**  
Throw `IllegalStateException` during `collect` because the keys are duplicates according to `equals`.

**3. If you want to sum the quantities of multiple lines with the same SKU, which overload should you use?**  
Use `Collectors.toUnmodifiableMap(LineItem::getSku, LineItem::getQuantity, Integer::sum)` — the **three-argument** overload.

**4. If `getName()` returns `null`, will the resulting map contain `101 -> null`?**  
No. `toUnmodifiableMap` does not accept `null` keys or values and will throw `NullPointerException`.

**5. Can you call `put`, `replace`, or `entry.setValue` to modify the resulting map?**  
No. The resulting map is unmodifiable; operations that modify mappings are rejected with `UnsupportedOperationException`.

**6. When using `Function.identity()` as `valueMapper`, what is the value?**  
The stream element itself, e.g., `Product`; it does not automatically create a copy.

**7. Does this call guarantee that the map iterates in the order of `products`?**

~~~java
products.stream().collect(
        Collectors.toUnmodifiableMap(
                Product::getId, Product::getName))
~~~

No. Map iteration order is not guaranteed by `toUnmodifiableMap`.

**8. What is the fundamental difference between `Collectors.toMap` and `Collectors.toUnmodifiableMap`?**  
`toUnmodifiableMap` guarantees that the returned map cannot be modified. The common `toMap` overloads do not guarantee a specific map type or mutability; there is a `toMap` overload with `mapFactory` if you need to control the implementation.

**9. If the source `List<Product>` has a product added after `collect` finishes, does the resulting map update automatically?**  
No. The collector has finished collecting. However, if a value is a shared mutable object, mutating that object's state can be observed through the map.

**10. When should you use `groupingBy` instead of `toUnmodifiableMap`?**  
When a key needs to hold **multiple elements**, rather than a single value or merged value. `groupingBy` expresses a one-to-many relationship more clearly.

## 12. Key Takeaways

- `toUnmodifiableMap(keyMapper, valueMapper)` is a **Java 10+ Collector** that turns a `Stream<T>` into a `Map<K,U>` whose mappings cannot be modified.
- `keyMapper` produces the **key**, `valueMapper` produces the **value**; the map type is inferred from the return types of both functions.
- The **two-argument** overload disallows duplicate keys: `IllegalStateException`. The **three-argument** overload uses `mergeFunction` to resolve them.
- Both keys and values **must not be `null`**; a mapper returning `null` causes `NullPointerException`.
- The resulting map is **unmodifiable, does not guarantee iteration order, and does not deep-copy key/value objects**.
- Choose `toUnmodifiableMap` when publishing a finalized one-to-one map; use `groupingBy`, the merge overload, or a mutable map when data requirements differ.

**Official Oracle Documentation:**
- [Java SE 10 — `Collectors.toUnmodifiableMap`](https://docs.oracle.com/javase/10/docs/api/java/util/stream/Collectors.html#toUnmodifiableMap-java.util.function.Function-java.util.function.Function-).
- [Java SE 17 — `Collectors`, both `toUnmodifiableMap` overloads](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html).
- [Java SE 17 — Unmodifiable Maps and `Map.copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html).
