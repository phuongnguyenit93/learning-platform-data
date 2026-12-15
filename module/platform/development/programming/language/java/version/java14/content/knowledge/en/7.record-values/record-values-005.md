# Component Objects Mutating After Record Creation

## 1. Records Hold Fixed References, Not Automatically Frozen Referents

A `record` is a class used to describe a set of values via **record components**. Since Java 16, records have been a stable feature; the examples in this lesson run on **Java 17+**. Records were introduced earlier in the language roadmap, but here we use only standardized behavior that still applies today.

Consider the declaration:

~~~java
record Cart(List<String> items) {}
~~~

The compiler generates a `private final List<String> items` field, a `public List<String> items()` accessor, a canonical constructor, and `equals`, `hashCode`, and `toString` methods. The **`final` keyword applies only to the reference-holding field**, meaning once initialized, that field cannot be reassigned to point to a different `List`. It does **not** make the referenced `List` object itself immutable.

Distinguish three levels:

| Level | Guaranteed by default record? | Meaning |
| --- | --- | --- |
| Component field cannot be reassigned after construction | **Yes** | The record's field is `private final` |
| State of the object stored in the field cannot change | **No** | `ArrayList`, arrays, `StringBuilder`, and mutable domain objects can still change |
| Objects nested inside a collection cannot change | **No** | Even if the collection forbids `add/remove`, mutable elements inside can still change |

For instance, the `List<String> items` field cannot be reassigned inside the record after construction, yet `cart.items().add("B")` still executes if `items()` returns a mutable `ArrayList`. By contrast, `String` and other immutable types offer no external mutation operations. When a **stable value object** is needed, you must pick appropriate component types and actively defend against mutable data.

Central lesson: **a record provides shallow immutability on its component references, not automatic deep immutability across the entire object graph.**

## 2. Three Ways Observable "Record State" Can Change

For a record holding a reference to a mutable object, mutations can come from multiple places:

1. **Pre-existing alias before creation:** code calling the constructor retains a variable pointing to the passed-in object and later mutates it. Because the record stores the same reference by default, the mutation shows up when reading the component.
2. **Accessor exposing the reference:** the default generated accessor returns the exact stored reference. Callers retrieve it and call `add`, `remove`, mutate array elements, or invoke state-changing methods.
3. **Alias to a nested element:** even if the record holds a `List` whose elements cannot be added or removed, an element itself may be a mutable object modified through a reference elsewhere.

Simple alias diagram:

~~~text
Caller variable: original ─────────┐
                                   ├──> [ mutable ArrayList ]
Record: cart.items (final) ────────┘

original.add("S2")  ───────────────> mutates the same ArrayList
cart.items()        ───────────────> reads ["S1", "S2"]
~~~

Only a single **`List` object** is shared between both references; a record does not generate copies in its default canonical constructor. The same applies to array components such as `int[]`: the `final int[]` field holds a fixed reference, while array elements can still be altered via `array[i] = value`.

## 3. Java 17+ Example: Mutation via Input Alias and Accessor

Create **`MutableRecordDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class MutableRecordDemo {
    record Cart(List<String> lines) {}
    record Samples(int[] values) {}

    public static void main(String[] args) {
        List<String> original = new ArrayList<>(List.of("S1"));
        Cart cart = new Cart(original);
        Cart baseline = new Cart(List.of("S1"));

        int initialHash = cart.hashCode();
        System.out.println("equalBefore=" + cart.equals(baseline));

        original.add("S2");
        System.out.println("viaOriginal=" + cart.lines());
        System.out.println("equalAfter=" + cart.equals(baseline));
        System.out.println("hashChanged="
                + (initialHash != cart.hashCode()));

        cart.lines().add("S3");
        System.out.println("viaAccessor=" + original);

        int[] numbers = {1, 2};
        Samples samples = new Samples(numbers);
        System.out.println("arrayBefore="
                + Arrays.toString(samples.values()));
        numbers[0] = 7;
        System.out.println("arrayAfter="
                + Arrays.toString(samples.values()));
        System.out.println("arrayEquals="
                + samples.equals(new Samples(new int[]{7, 2})));
    }
}
~~~

Compile with JDK 17 or newer. The `--release 17` flag ensures the example uses only Java 17 APIs and syntax:

~~~bash
javac --release 17 -encoding UTF-8 MutableRecordDemo.java
java MutableRecordDemo
~~~

Verified stdout when running the example:

~~~text
equalBefore=true
viaOriginal=[S1, S2]
equalAfter=false
hashChanged=true
viaAccessor=[S1, S2, S3]
arrayBefore=[1, 2]
arrayAfter=[7, 2]
arrayEquals=false
~~~

Interpretation in order:

- `cart` and `baseline` initially both hold lists containing `"S1"`. `List.equals` compares elements in order, so `cart.equals(baseline)` is `true`.
- After `original.add("S2")`, `cart.lines()` observes `[S1, S2]` because both share the same `ArrayList`. At this point `cart.equals(baseline)` becomes `false` even though no new record was created and no field was reassigned.
- `hashChanged=true` is the outcome for **this sample data and tested JDK**; never claim every mutation is guaranteed to change the hash code, since hash collisions can happen. The key point is that a record's `hashCode()` depends on component values and **can change** when a mutable component mutates.
- `cart.lines().add("S3")` demonstrates that the default generated accessor exposes the mutable reference; `original` observes the new data too.
- With `Samples`, modifying `numbers[0]` changes the array inside the record from `[1, 2]` to `[7, 2]`.
- Two records holding **two distinct array objects** with identical element values still produce `equals == false` under the generated method, because `int[]` does not provide content-based `equals`. This rule differs from `List.equals`.

**Do not infer "records are immutable" simply because a record declaration has no setters.** Sometimes mutation comes from an old variable; sometimes the accessor itself allows direct mutation; sometimes nested elements change.

## 4. Why Can `equals`, `hashCode`, and `toString` Be Affected?

The compiler-generated methods of a record read from the **component fields** to determine the record's value:

- **`equals(Object)`:** compares component values. For reference components, the logic corresponds to the reference type's `equals`, handling `null` appropriately. If a `List` changes elements, record equality outcomes can change.
- **`hashCode()`:** combines the hashes of the components. If a component such as `ArrayList` has a content-dependent hash, the record's hash can change with its contents. The exact combining algorithm is chosen by the JDK; never rely on a fixed record hash formula.
- **`toString()`:** builds a representation from the record name and its components. When a component is a mutable `List`, the record's string representation can differ before and after mutation.

In particular, **records do not automatically make array `equals` compare element by element**:

~~~java
record Numbers(int[] values) {}

Numbers x = new Numbers(new int[]{1, 2});
Numbers y = new Numbers(new int[]{1, 2});
System.out.println(x.equals(y)); // false: two distinct array references
~~~

This is an **illustrative snippet inside a method** with the record declared in an enclosing scope; it is not a standalone file with `main`. Use `Arrays.equals` for 1D primitive arrays, and `Arrays.deepEquals` for appropriate nested arrays, if business semantics truly require **element-value** comparison.

### Risk When Using a Record as a `HashMap` Key or `HashSet` Element

Hash-based structures expect `equals` and `hashCode` of keys/elements to stay **stable** while stored. If a record has a mutable `List` component, adding or removing elements after inserting the record into a `HashMap` or `HashSet` can alter its hash, causing lookups or removals with the original key to fail to behave as expected. Avoid using records with mutable state as value keys.

However, **not every mutation changes the hash**, and you must never treat any specific hash value as a business contract. The risk lies in the fact that the value and hash can change over time.

## 5. Creating a Safe Snapshot for `List<String>`

When a record represents data at **construction time**, use a **defensive copy** when passing a collection into the record. A concise, clear way for `List<String>` is:

~~~java
record SafeOrder(List<String> skus) {
    SafeOrder {
        skus = List.copyOf(skus);
    }
}
~~~

This is a **compact canonical constructor**: `skus` inside the constructor body is the parameter. Reassigning the parameter to an immutable snapshot ensures that once the constructor body finishes, Java assigns the final parameter value to the corresponding `private final` field. Inside a compact constructor, **do not write `this.skus = ...` directly**.

`List.copyOf(skus)` has these characteristics:

1. Creates or reuses a **structurally unmodifiable `List`** containing the elements in their current order; add, remove, and replace operations are rejected.
2. Mutating the **input collection** afterwards does not alter the elements in the resulting `List`.
3. If the input is already a suitable unmodifiable `List`, the implementation may **reuse the same instance**; do not require a distinct object identity—rely on the snapshot contract.
4. `List.copyOf` **does not deep-copy individual elements**. It only protects collection structure. With `List<String>`, since `String` is immutable, this is usually sufficient to keep data unchanged.
5. `List.copyOf(null)` or an input containing a `null` element throws `NullPointerException`. Decide your null policy explicitly; do not pass null elements when using `List.copyOf`.

Do not confuse `List.copyOf(source)` with `Collections.unmodifiableList(source)`: the latter creates only a **view** forbidding mutations through the view, so if the mutable `source` is modified elsewhere, the view reflects those changes. `List.copyOf` is the straightforward choice for an independent structural snapshot.

## 6. Arrays Need Protection in Both Constructor and Accessor

There is no `List.copyOf` for primitive arrays. For a 1D `int[]`, use `clone()` or `Arrays.copyOf(...)` to detach the array on input and when returning it externally. If you clone **only in the constructor**, the default accessor still returns the internal array for callers to mutate; if you clone **only in the accessor**, the caller still retains control over the input array. Thus, you must address **both directions**.

If a record uses an array to represent a **content-based value**, you must also specify `equals`, `hashCode`, and `toString`. Defensive array copying alone does **not** automatically turn default `equals` into content comparison.

The full example below demonstrates both cases. Create **`DefensiveRecordDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class DefensiveRecordDemo {
    record SafeOrder(List<String> skus) {
        SafeOrder {
            skus = List.copyOf(skus);
        }
    }

    record ClonedArray(int[] values) {
        ClonedArray {
            values = values.clone();
        }
        @Override public int[] values() {
            return values.clone();
        }
    }

    record ValueArray(int[] values) {
        ValueArray {
            values = values.clone();
        }
        @Override public int[] values() {
            return values.clone();
        }
        @Override public boolean equals(Object other) {
            return other instanceof ValueArray that
                    && Arrays.equals(values, that.values);
        }
        @Override public int hashCode() {
            return Arrays.hashCode(values);
        }
        @Override public String toString() {
            return "ValueArray[values=" + Arrays.toString(values) + "]";
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("S1"));
        SafeOrder order = new SafeOrder(source);
        source.add("S2");
        System.out.println("snapshot=" + order.skus());
        try {
            order.skus().add("S3");
        } catch (UnsupportedOperationException ex) {
            System.out.println("readonly=UnsupportedOperationException");
        }

        int[] input = {1, 2};
        ValueArray value = new ValueArray(input);
        input[0] = 9;
        System.out.println("afterInputChange=" + Arrays.toString(value.values()));
        int[] exported = value.values();
        exported[1] = 8;
        System.out.println("afterAccessorChange=" + Arrays.toString(value.values()));
        System.out.println("valueCopyEqual="
                + value.equals(new ValueArray(value.values())));
        System.out.println("valueHashEqual="
                + (value.hashCode()
                    == new ValueArray(new int[]{1, 2}).hashCode()));
        System.out.println("value=" + value);

        ClonedArray cloned = new ClonedArray(new int[]{1, 2});
        System.out.println("defaultArrayEqual="
                + cloned.equals(new ClonedArray(cloned.values())));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 DefensiveRecordDemo.java
java DefensiveRecordDemo
~~~

Verified stdout:

~~~text
snapshot=[S1]
readonly=UnsupportedOperationException
afterInputChange=[1, 2]
afterAccessorChange=[1, 2]
valueCopyEqual=true
valueHashEqual=true
value=ValueArray[values=[1, 2]]
defaultArrayEqual=false
~~~

Key milestones:

- `SafeOrder` preserved a snapshot of `[S1]`; `source.add("S2")` could not alter the record's internal data. Calling `add("S3")` through the accessor throws `UnsupportedOperationException`.
- `ValueArray` clones the array at construction, so mutating `input[0]` has no effect. The accessor returns a clone, so mutating `exported[1]` has no effect either.
- `ValueArray.equals` uses `Arrays.equals`; `hashCode` uses `Arrays.hashCode` with matching value semantics. Hence, two records holding `[1, 2]` are equal and have the same hash.
- `ValueArray.toString` is overridden purely to print array elements clearly instead of the array's default `toString()`.
- `ClonedArray` clones in both directions yet **does not override `equals`**. Two instances created from fresh arrays with identical contents still evaluate as **unequal** under default `equals`. Defensive copying and value equality are two independent requirements.

**Note:** For multidimensional arrays such as `int[][]`, `clone()` on the outer array is only a **shallow copy**; inner arrays can still be shared. For a deeper snapshot, clone each inner array and define matching content-comparison semantics. If array characteristics are unnecessary, consider using a `List` of immutable elements to simplify the contract.

### Connection to the Record Copy Invariant

A design rule noted in the `java.lang.Record` documentation is: when creating a new record from the values returned by an existing record's accessors, the new record should equal the original under `equals`. With arrays, overriding the accessor to clone while leaving default reference-based `equals` **breaks** that property. `ValueArray` solves this with `Arrays.equals` and `Arrays.hashCode`, staying consistent with its defensive constructor and accessor.

Also remember: the default generated `equals` inspects **component fields**, rather than calling an overridden accessor. Thus, changing what an accessor returns alone is not enough to fix a record's comparison semantics.

## 7. `List.copyOf` Still Does Not Protect Nested Mutable Elements

This is the easiest bug to miss. A `List` that forbids adding/removing elements can still contain objects whose methods mutate state. Consider a `MutableItem` with a `rename` setter:

- `ShallowCatalog` uses `List.copyOf` to block structural collection edits via aliases.
- Yet external code can still retain a reference to `MutableItem`, so an element's contents can still change.
- To store a value snapshot, **convert each element into an immutable object** before calling `List.copyOf`.

Complete illustrative program. Create **`NestedMutationDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class NestedMutationDemo {
    static final class MutableItem {
        private String sku;

        MutableItem(String sku) {
            this.sku = Objects.requireNonNull(sku);
        }

        String sku() {
            return sku;
        }

        void rename(String newSku) {
            sku = Objects.requireNonNull(newSku);
        }
    }

    record ShallowCatalog(List<MutableItem> items) {
        ShallowCatalog {
            items = List.copyOf(items);
        }
    }

    record ItemValue(String sku) {
        ItemValue {
            Objects.requireNonNull(sku, "sku");
        }
    }

    record CapturedCatalog(List<ItemValue> items) {
        CapturedCatalog {
            items = List.copyOf(items);
        }

        static CapturedCatalog capture(List<MutableItem> source) {
            List<ItemValue> snapshots = source.stream()
                    .map(item -> new ItemValue(item.sku()))
                    .toList();
            return new CapturedCatalog(snapshots);
        }
    }

    public static void main(String[] args) {
        MutableItem item = new MutableItem("OLD");
        List<MutableItem> original = new ArrayList<>(List.of(item));

        ShallowCatalog shallow = new ShallowCatalog(original);
        CapturedCatalog captured = CapturedCatalog.capture(original);

        original.clear();
        item.rename("NEW");

        System.out.println("listSize=" + shallow.items().size());
        System.out.println("shallowSku=" + shallow.items().get(0).sku());
        System.out.println("capturedSku=" + captured.items().get(0).sku());
        System.out.println("captured=" + captured);
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 NestedMutationDemo.java
java NestedMutationDemo
~~~

Verified stdout:

~~~text
listSize=1
shallowSku=NEW
capturedSku=OLD
captured=CapturedCatalog[items=[ItemValue[sku=OLD]]]
~~~

Explanation:

1. `original.clear()` does not empty the list inside either `shallow` or `captured`; both took a structural snapshot.
2. `item.rename("NEW")` **still affects the element held by `ShallowCatalog`** because `List.copyOf` does not clone elements. Result: `shallowSku=NEW`.
3. `CapturedCatalog.capture` maps each element's data to `ItemValue(String sku)`. Because `String` is immutable and `List.copyOf` blocks collection edits, the `OLD` snapshot stays stable.

This is a **deliberate value-based snapshot**, not a generic "universal deep copy" for arbitrary object graphs. If an element contains a nested `List`, `Map`, array, or other mutable object, identify and snapshot those levels too according to your data contract.

## 8. When to Keep Live References vs. When to Snapshot

Not every record with a mutable component is a language mistake. Java allows it; the question is **business semantics**.

| Purpose | Design approach to consider |
| --- | --- |
| Representing an order state snapshot at creation time | Record containing numbers, strings, immutable timestamps, copied lists, immutable elements |
| Accepting a list from external code without allowing later structural edits | `List.copyOf` when data has no `null`s and elements are suitable |
| Accepting a primitive array while needing element-based value equality | Clone on input/output; consider overriding `equals`/`hashCode`/`toString` consistently |
| Accepting `List<MutableItem>` while needing a fully independent snapshot | Snapshot each element into an immutable value object, then copy the list |
| Modeling an entity that continuously changes over time with its own updates and lifecycle | Usually use a regular business class, or a record holding only a well-defined ID/snapshot |
| Storing objects stably as `HashMap` keys or `HashSet` elements | Prefer components whose `equals`/`hashCode` are stable and immutable over time |

Regarding **concurrency**, `final` on a record field does not synchronize mutations on the referenced object. One thread adding elements to an `ArrayList` while another thread reads via the accessor still suffers `ArrayList` thread-safety bugs; records do not replace locks, concurrent structures, or safe snapshot publication. When taking a snapshot from a mutable source undergoing concurrent updates, coordinate synchronization at the collection boundary to ensure a consistent snapshot.

Regarding **performance**, defensive copying carries memory and CPU costs proportional to data size. Do not skip copying just to save resources when the contract requires a snapshot; instead, choose an appropriate representation and copy timing, copying only the mutable parts that genuinely need isolation.

## 9. Common Misunderstandings

1. **"Records have no setters, so the object is immutable."** False: accessors can expose a mutable `ArrayList` or array; input aliases can also mutate the object.
2. **"`final` fields make every element in an array `final`."** False: `final` only blocks reassigning the reference field, not `array[i] = ...`.
3. **"`Collections.unmodifiableList(original)` creates an independent copy."** False: it is a view unmodifiable via the view; mutating `original` remains visible through the view.
4. **"`List.copyOf` makes every element immutable."** False: a `MutableItem` inside can still call `rename`; it is a shallow copy.
5. **"Cloning the array in the constructor is enough."** False if the default accessor returns the internal array and callers can mutate it through the accessor.
6. **"Overriding the accessor to clone the array fixes `equals` too."** False: default `equals` inspects component fields and compares arrays by reference. Element-based value equality requires designing `equals`/`hashCode` explicitly.
7. **"Every data mutation changes the hash."** There is no such guarantee; hashes can collide. Yet the mere fact that the hash **can change** makes the record unsafe as a durable key.
8. **"`List.copyOf` allows null elements."** False: `null` elements are rejected. If your domain allows missing items, choose another contract and storage representation.
9. **"Records are automatically thread-safe."** False when components reference mutable structures that are not thread-safe.

## 10. Practical Checklist

Before exposing a record as a stable value, answer:

- Which components are primitives or immutable types (e.g., `String`, `LocalDate`)? Which have mutable state (arrays, collections, custom mutable classes)?
- Does anyone retain an **alias to the input data** after the constructor finishes? Did you copy at the construction boundary?
- Does the accessor return an internal mutable object directly? Arrays need copying on read; already-snapshotted unmodifiable collections can be returned if their elements are also immutable.
- If a collection holds mutable elements, did you snapshot each element or only copy the container structure?
- Do `equals` and `hashCode` genuinely express the intended value semantics, especially with arrays? Do results remain stable after being used as a map key or set element?
- Could unintended mutations affect `toString`, logs, caches, comparisons, or displayed data?
- Could the data source be mutated concurrently during copying, and is a consistent snapshot mechanism in place?

If the intent is a **data snapshot**, enforce that immutability at **constructor and access boundaries**; do not rely solely on the `record` keyword. If the intent is a **live reference**, document the contract clearly that observable state may change and avoid treating it as a stable value object.

## Official Java Sources

- Java Language Specification, Java SE 27, §8.10 *Record Classes*: `private final` component fields, accessors, and `equals`/`hashCode`/`toString` mechanics: https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10
- Java SE 17 API, `java.lang.Record`: semantic copy constraint, canonical constructor, and defensive accessors: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html
- Java SE 17 API, `List.copyOf` and *Unmodifiable Lists*: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)
- Java SE 17 API, `Collection`, *Unmodifiable Collections*: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html
- OpenJDK JEP 395, *Records* (standard feature since Java 16): https://openjdk.org/jeps/395