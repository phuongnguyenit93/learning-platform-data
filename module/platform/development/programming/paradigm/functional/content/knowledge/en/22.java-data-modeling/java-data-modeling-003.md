# Defensive Copying for Arrays, Lists, and Nested Properties

A Java class with `private final` fields is not necessarily immutable. If a field points to an **array**, a **modifiable list**, or a **nested object with setters**, external code can still modify the data held by the class. **Defensive copying** is the technique of creating independent data at reference ingress and egress boundaries to prevent unintended modifications from breaking an object's invariants.

This lesson belongs to the **Java Data Modeling** chapter in the **`FUNCTIONAL_PROGRAMMING`** module. From a functional programming perspective, keeping data immutable makes transformations, pure functions, and composition easier to reason about: if a function receives an order record, it can trust that the order will not silently change state mid-processing. Defensive copying is a practical tool for achieving that immutability when working with Java structures that natively allow mutation.

After this lesson, you will be able to:

- Identify **reference leaks** in constructors, setters, accessors/getters, and nested objects.
- Know when to use `clone()`/`Arrays.copyOf` for arrays, `List.copyOf` for lists, and when **model-aware deep copying** is needed.
- Distinguish a **data copy**, an **unmodifiable view**, and a truly **deeply immutable** object.
- Build a Java 17 object containing arrays, lists, and nested properties that cannot be mutated through incoming or outgoing references.
- Understand the limits of `record`, `final`, `List.copyOf`, and the performance costs of copying.

## 1. Root of the Problem: References Can Be Shared

In Java, variables of reference types hold **references to objects**, rather than automatically copying entire objects on assignment or argument passing.

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("A"));
List<String> alias = original;

alias.add("B");

System.out.println(original); // [A, B]
System.out.println(alias == original); // true
```

Both `original` and `alias` point to the same `ArrayList`. Changes through either name are visible through the other. This is **aliasing**.

Visualization:

```mermaid
flowchart LR
    A["Variable original"] --> L["Modifiable ArrayList"]
    B["Variable alias"] --> L
    L --> X["A"]
    L --> Y["B"]
```

When a constructor stores a passed-in reference directly, it inadvertently keeps an **access path to caller-owned state**:

```java
final class UnsafeOrder {
    private final List<String> itemCodes;

    UnsafeOrder(List<String> itemCodes) {
        this.itemCodes = itemCodes; // Copies only the reference!
    }

    List<String> itemCodes() {
        return itemCodes; // Returns the internal reference!
    }
}
```

Test it:

```java
List<String> supplied = new ArrayList<>(List.of("BOOK"));
UnsafeOrder order = new UnsafeOrder(supplied);

supplied.add("PEN");            // Mutated after construction
order.itemCodes().clear();      // Mutated through accessor

System.out.println(supplied); // []
```

Even though `itemCodes` is `private final`, the list's contents still changed. The `final` keyword only prevents **reassigning the field** to a different list; it does not prevent `add`, `remove`, or `clear` operations on the referenced object.

## 2. Four Common Reference Leak Paths

| Boundary | How Data Leaks | Remedy |
| --- | --- | --- |
| **Received in constructor** | Stores caller-supplied array or list directly | Copy before storing |
| **Received via setter/update** | Overwrites field with externally mutable object | Copy input, or return a new instance |
| **Returned via getter/accessor** | Exposes internal mutable reference | Return a copy, or an unmodifiable view if elements are already safe |
| **Through nested structures** | List has mutable elements; map has mutable list values | Copy every layer holding mutable data |

A class immutable in **observable behavior** must guard every path that can alter its state. Protecting only the constructor while forgetting getters, or wrapping only the outer list while leaving inner elements with setters, is insufficient.

The two-way principle can be pictured as:

```text
Caller's data                      Stored object
      │                                 │
      └── incoming copy ──────────────► │
                                        │
      ◄────────── outgoing copy ────────┘
               (when data is mutable)
```

**Not every value needs copying.** `String`, `Integer`, `LocalDate`, and many other immutable value types can share references safely because the objects themselves cannot be mutated. The goal is protecting **mutable state**, not mechanically cloning every field.

## 3. Arrays: Copy on Input and on Output

Java array elements can be mutated even when the reference variable is declared `final`:

```java
final byte[] signature = {1, 2, 3};
signature[0] = 99; // Valid
```

Therefore, a class holding an array needs to copy in **both the constructor and the accessor**.

```java
import java.util.Arrays;
import java.util.Objects;

public final class DocumentDigest {
    private final byte[] digest;

    public DocumentDigest(byte[] source) {
        Objects.requireNonNull(source, "source");
        this.digest = source.clone();
        // Or: Arrays.copyOf(source, source.length)
    }

    public byte[] digest() {
        return digest.clone();
        // Do not return the digest field directly.
    }

    public int size() {
        return digest.length;
    }
}
```

Try it:

```java
byte[] input = {1, 2, 3};
DocumentDigest saved = new DocumentDigest(input);

input[0] = 9;                  // Does not affect saved
byte[] extracted = saved.digest();
extracted[1] = 8;              // Does not affect saved

System.out.println(Arrays.toString(saved.digest()));
// [1, 2, 3]
```

Here `clone()` creates a **new array** containing the elements of the old array. For primitive arrays like `byte[]`, this copy suffices to isolate element state because the elements are primitive values.

### 3.1. How Do `Arrays.copyOf` and `clone()` Differ?

```java
import java.util.Arrays;

int[] numbers = {10, 20, 30};

int[] copied1 = numbers.clone();
int[] copied2 = Arrays.copyOf(numbers, numbers.length);

System.out.println(Arrays.equals(numbers, copied1)); // true
System.out.println(numbers == copied1);              // false
```

- `clone()` copies the array into an array of **the same type and length**.
- `Arrays.copyOf(array, length)` allows specifying the target length; if longer, extra slots receive the element type's default value.
- Both copy **one array level**; for arrays of references, elements may still point to the same objects.

When no length adjustment is needed, `array.clone()` is concise. When intentionally resizing, `Arrays.copyOf` expresses that clearly.

### 3.2. Object Arrays: A Single-Level Copy Is Not Enough

```java
import java.util.Arrays;

StringBuilder[] builders = {
    new StringBuilder("A"),
    new StringBuilder("B")
};

StringBuilder[] shallowCopy = builders.clone();
builders[0].append("!");

System.out.println(shallowCopy[0]); // A!
System.out.println(shallowCopy == builders); // false
System.out.println(shallowCopy[0] == builders[0]); // true
```

The outer arrays differ, yet each `StringBuilder` is still shared. If the model requires an **independent snapshot**, each element must be copied appropriately:

```java
String[] snapshot = Arrays.stream(builders)
        .map(StringBuilder::toString)
        .toArray(String[]::new);

// Every snapshot element is now an immutable String.
System.out.println(Arrays.toString(snapshot)); // [A!, B]
```

This is not just swapping `clone()` for a generic "deepClone" helper. We intentionally **convert from a mutable type to an immutable value type** according to business needs.

### 3.3. Multidimensional Arrays

```java
int[][] matrix = {
    {1, 2},
    {3, 4}
};

int[][] shallow = matrix.clone();
matrix[0][0] = 99;

System.out.println(shallow[0][0]); // 99
```

`int[][]` is an array of references to `int[]`. Copying the outer array does not copy the rows. For a 2D array whose rows are `int[]`, a snapshot can be built as follows:

```java
int[][] deep = Arrays.stream(matrix)
        .map(int[]::clone)
        .toArray(int[][]::new);

matrix[0][0] = 7;
System.out.println(deep[0][0]); // 99: preserves value at copy time
```

The example assumes non-null rows. For deeper nested structures, explicitly identify which levels hold mutable values and copy them accordingly.

## 4. Lists: `List.copyOf` and `Collections.unmodifiableList`

Java has two operations that are easily confused:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));

List<String> snapshot = List.copyOf(source);
List<String> unmodifiableView = Collections.unmodifiableList(source);

source.add("B");

System.out.println(snapshot);         // [A]
System.out.println(unmodifiableView); // [A, B]
```

**`List.copyOf(source)`** returns an unmodifiable list representing a **snapshot of the elements at the time of the call**. Java may reuse a list object that is already unmodifiable; what is guaranteed is snapshot behavior for **element references**, not always allocating a new object.

**`Collections.unmodifiableList(source)`** returns a **view that disallows modification through the view**. If code still holds `source` and continues mutating it, the view reflects those changes. Therefore, simply wrapping an external reference with `unmodifiableList` is **not defensive copying**.

A safe snapshot-and-view can also be built manually:

```java
List<String> safeView = Collections.unmodifiableList(
        new ArrayList<>(source)
);
```

Here `new ArrayList<>(source)` creates a new outer list, and `unmodifiableList` blocks mutation through the published reference. Condition: do not let any reference to the new `ArrayList` escape.

### 4.1. `List.copyOf` Does Not Deep Copy

```java
import java.util.ArrayList;
import java.util.List;

StringBuilder item = new StringBuilder("book");
List<StringBuilder> source = new ArrayList<>(List.of(item));

List<StringBuilder> snapshot = List.copyOf(source);

source.clear();     // Does not change snapshot size
item.append("-new"); // Still mutates the shared element!

System.out.println(snapshot.get(0)); // book-new
```

`snapshot` itself rejects `add` or `remove`, yet the `StringBuilder` element remains mutable. For a genuinely stable snapshot, convert elements into immutable types:

```java
List<String> itemNames = source.stream()
        .map(StringBuilder::toString)
        .toList();
```

In this snippet `source` was already cleared so `itemNames` would be empty; in a real application, mapping must occur **before outside code mutates the source**, and synchronization may be needed when multiple threads are involved. The lesson here is the principle of **copying mutable elements**, not the exact statement order of isolated snippets.

### 4.2. Nulls and Element Order

`List.copyOf` rejects `null` elements and throws `NullPointerException` if the source contains `null`. If the business contract allows missing elements, design an explicit representation rather than passing `null` into `List.copyOf`.

Element order in `List.copyOf` matches the source's iteration order at copy time. With `Map.copyOf` and `Set.copyOf`, **do not rely on iteration order** as there is no such guarantee; pick a different structure if ordering is part of business data.

## 5. Nested Properties: Shallow Copies Are a Common Bug Source

Consider a profile whose address is represented by a mutable object:

```java
final class MutableAddress {
    private String city;

    MutableAddress(String city) {
        this.city = city;
    }

    String city() {
        return city;
    }

    void setCity(String city) {
        this.city = city;
    }
}
```

If a class stores `MutableAddress` and its getter returns that same object, the nested property can change at any time:

```java
final class UnsafeProfile {
    private final MutableAddress address;

    UnsafeProfile(MutableAddress address) {
        this.address = address;
    }

    MutableAddress address() {
        return address;
    }
}

MutableAddress input = new MutableAddress("Hà Nội");
UnsafeProfile profile = new UnsafeProfile(input);

input.setCity("Đà Nẵng");
System.out.println(profile.address().city()); // Đà Nẵng

profile.address().setCity("Huế"); // Mutated via getter
```

A good solution is usually **converting the mutable object into an immutable value** at the boundary:

```java
import java.util.Objects;

record AddressSnapshot(String city) {
    AddressSnapshot {
        Objects.requireNonNull(city, "city");
    }
}

AddressSnapshot snapshot = new AddressSnapshot(input.city());
// The snapshot object has no setters.
```

In Java 17, `record` helps create data-carrying classes with `final` fields, accessors, and standard value methods. When all record components are immutable values (`String` in this example), the snapshot is far more stable than storing an object with setters directly.

Still, **`record` does not automatically make all components deeply immutable**. If a record holds `List<MutableAddress>`, `Date`, or `byte[]`, those references can still point to mutable objects. Defensive copying is needed per the contract.

## 6. Records with Arrays: Fix Both Constructor and Accessor

A `record` is not safe enough if declared merely as:

```java
record UnsafePayload(byte[] bytes) {}
```

External code can mutate the data from both ends:

```java
byte[] raw = {1, 2};
UnsafePayload payload = new UnsafePayload(raw);

raw[0] = 9;           // Mutated via passed-in variable
payload.bytes()[1] = 8; // Mutated via record-generated accessor

System.out.println(Arrays.toString(payload.bytes()));
// [9, 8]
```

To make a record protect an array component, use a **compact canonical constructor** and override the accessor:

```java
import java.util.Arrays;
import java.util.Objects;

record SafePayload(byte[] bytes) {
    SafePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}

byte[] raw = {1, 2};
SafePayload payload = new SafePayload(raw);

raw[0] = 9;
payload.bytes()[1] = 8;

System.out.println(Arrays.toString(payload.bytes())); // [1, 2]
```

In the **compact constructor**, `bytes = bytes.clone()` reassigns **the parameter**; after the constructor body, Java uses that parameter to initialize the record's final field. Thus the object stores a copy rather than retaining the original reference. The `bytes()` accessor returns **another copy** to avoid exposing the internal array.

### 6.1. Watch `equals` and `hashCode` on Records with Arrays

Reference protection and **equality semantics** are two separate concerns. By default, records do not compare array elements like `Arrays.equals`:

```java
record RawArrayValue(byte[] bytes) {}

RawArrayValue a = new RawArrayValue(new byte[] {1, 2});
RawArrayValue b = new RawArrayValue(new byte[] {1, 2});

System.out.println(a.equals(b)); // false
System.out.println(Arrays.equals(a.bytes(), b.bytes())); // true
```

Because array fields are compared by reference in a record's default `equals`, two arrays with identical data can still be treated as unequal. With `SafePayload` above, cloning also means two separately created instances typically hold arrays with distinct references, even with identical contents.

If **array-content equality** is a business requirement, implement `equals`/`hashCode` consistently with `Arrays.equals`/`Arrays.hashCode` or switch to a data type with an appropriate value contract. Do not assume records automatically provide deep comparison for every component.

## 7. Multi-Level Problem: An Order with Arrays, Lists, and Nested Properties

Let us build a self-contained Java 17 example combining all principles. An order arriving from an outer layer has:

- `byte[] proof`: a byte checksum/proof, mutable by index.
- `List<MutableLine>`: a list allowing additions/removals where each line item can mutate its quantity.
- `Map<String, List<String>>`: extended attributes holding tag lists; both the map and value lists are mutable.
- `MutableAddress`: a shipping address with setters.

The goal is creating `OrderSnapshot` such that any mutation via input data or getters **cannot alter the recorded state** of the snapshot.

### 7.1. Complete Example

Place the following code in `DefensiveCopyDemo.java`. Helper classes are nested so the example is self-contained:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class DefensiveCopyDemo {

    // DTO at the external boundary: mutable.
    static final class MutableLine {
        private final String sku;
        private int quantity;

        MutableLine(String sku, int quantity) {
            this.sku = sku;
            this.quantity = quantity;
        }

        String sku() {
            return sku;
        }

        int quantity() {
            return quantity;
        }

        void setQuantity(int quantity) {
            this.quantity = quantity;
        }
    }

    static final class MutableAddress {
        private String city;
        private String street;

        MutableAddress(String city, String street) {
            this.city = city;
            this.street = street;
        }

        String city() {
            return city;
        }

        String street() {
            return street;
        }

        void setCity(String city) {
            this.city = city;
        }
    }

    // Internal value types: all components are immutable.
    record LineSnapshot(String sku, int quantity) {
        LineSnapshot {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record AddressSnapshot(String city, String street) {
        AddressSnapshot {
            Objects.requireNonNull(city, "city");
            Objects.requireNonNull(street, "street");
        }
    }

    static final class OrderSnapshot {
        private final byte[] proof;
        private final List<LineSnapshot> lines;
        private final Map<String, List<String>> attributes;
        private final AddressSnapshot shippingAddress;

        OrderSnapshot(
                byte[] proof,
                List<MutableLine> sourceLines,
                Map<String, List<String>> sourceAttributes,
                MutableAddress sourceAddress
        ) {
            // Primitive array: clone upon receipt.
            this.proof = Objects.requireNonNull(
                    proof, "proof"
            ).clone();

            // List and mutable elements:
            // convert to immutable values before storing.
            this.lines = Objects.requireNonNull(
                    sourceLines, "sourceLines"
            ).stream()
             .map(line -> new LineSnapshot(
                     line.sku(),
                     line.quantity()
             ))
             .toList();

            // Copy both the Map and each value List.
            Map<String, List<String>> copy =
                    new LinkedHashMap<>();

            for (var entry : Objects.requireNonNull(
                    sourceAttributes, "sourceAttributes"
            ).entrySet()) {
                String key = Objects.requireNonNull(
                        entry.getKey(), "attribute key"
                );
                List<String> value = List.copyOf(
                        Objects.requireNonNull(
                                entry.getValue(),
                                "attribute value"
                        )
                );
                copy.put(key, value);
            }

            // Wrap the new map, never wrap the input map directly.
            this.attributes = Collections.unmodifiableMap(copy);

            // Convert mutable address DTO into an immutable record.
            MutableAddress address = Objects.requireNonNull(
                    sourceAddress, "sourceAddress"
            );
            this.shippingAddress = new AddressSnapshot(
                    address.city(),
                    address.street()
            );
        }

        byte[] proof() {
            return proof.clone();
        }

        // LineSnapshot contains only immutable String and int.
        List<LineSnapshot> lines() {
            return lines;
        }

        // Unmodifiable Map; every List inside is unmodifiable;
        // String is immutable.
        Map<String, List<String>> attributes() {
            return attributes;
        }

        AddressSnapshot shippingAddress() {
            return shippingAddress;
        }
    }

    public static void main(String[] args) {
        byte[] proof = {1, 2};
        MutableLine line = new MutableLine("BOOK", 2);
        List<MutableLine> lines = new ArrayList<>(List.of(line));

        List<String> tags = new ArrayList<>(List.of("priority"));
        Map<String, List<String>> attributes = new LinkedHashMap<>();
        attributes.put("tags", tags);

        MutableAddress address =
                new MutableAddress("Hà Nội", "Phố A");

        OrderSnapshot snapshot =
                new OrderSnapshot(proof, lines, attributes, address);

        // Caller mutates all source data after creating the snapshot.
        proof[0] = 9;
        line.setQuantity(99);
        lines.clear();
        tags.add("changed");
        attributes.put("other", List.of("extra"));
        address.setCity("Đà Nẵng");

        // Snapshot still reflects the locked-in values.
        System.out.println(Arrays.toString(snapshot.proof()));
        // [1, 2]

        System.out.println(snapshot.lines());
        // [LineSnapshot[sku=BOOK, quantity=2]]

        System.out.println(snapshot.attributes());
        // {tags=[priority]}

        System.out.println(snapshot.shippingAddress().city());
        // Hà Nội

        // Caller tries mutating the copy returned from getter.
        byte[] returned = snapshot.proof();
        returned[1] = 8;

        System.out.println(Arrays.toString(snapshot.proof()));
        // [1, 2]
    }
}
```

### 7.2. Why Copy in Some Places and Return Directly in Others?

The table below explains **decisions based on mutability at each level**, rather than copying everything indiscriminately:

| Field | Copy Strategy on Construction | Getter | Why? |
| --- | --- | --- | --- |
| `byte[] proof` | `clone()` | `clone()` | Each array element can be overwritten |
| `List<MutableLine>` | Convert each element to `LineSnapshot`, `toList()` | Returns unmodifiable list | Snapshot contains immutable elements |
| `Map<String, List<String>>` | Copy Map, copy each List, wrap new Map | Returns safe map | Map and Lists are unmodifiable; Strings are immutable |
| `MutableAddress` | Create new `AddressSnapshot` from fields | Returns record | Record holds only immutable Strings |

`Stream.toList()` in Java 17 returns an unmodifiable list. That fits because `LineSnapshot` elements have no mutable state. If `MutableLine` were kept, `toList()` would **not** suffice: callers could still mutate `quantity` through the shared element itself.

For `attributes`, using `LinkedHashMap` followed by `Collections.unmodifiableMap(copy)` preserves key insertion order in the example while leaking no reference to `copy`. If iteration order is unnecessary, alternatives like `Map.copyOf` after copying the values can be used; do not assume stable iteration order from `Map.copyOf`.

### 7.3. What Is Still Not Guaranteed?

`OrderSnapshot` protects against **mutation via references** for the captured data. It does not solve:

- **Concurrent mutation during copying:** if another thread modifies `lines`, `tags`, or `address` while the constructor runs, inconsistent data or collection exceptions can occur. An atomic snapshot requires locking, copy-on-write, or a state-capture mechanism with appropriate guarantees.
- **Missing business constraints:** for instance, max line count, SKU format, or tag contents are not validated here. Add those checks if part of the contract.
- **External mutation prior to copying:** the copy only preserves the state observed at the moment copying runs.
- **Security and memory hygiene:** array data is not automatically encrypted or securely zeroed from memory just because it is copied.

Specifically, defensive copying keeps models stable for pure functions and composition, but it is not a full transactional or multithreaded synchronization mechanism.

## 8. Deep Copying Must Be Understood by Model, Not by Fixed Depth

The term **shallow copy** usually refers to creating a new container while keeping the same references to elements. **Deep copy** means no longer sharing **mutable objects that the boundary must protect**.

Example:

```text
List<MutableLine>
  ├── MutableLine("A", 1)
  └── MutableLine("B", 2)
```

Using only `new ArrayList<>(source)` produces a distinct outer list, yet both `MutableLine` instances remain shared. To make an order snapshot stable, there are two options:

1. **Copy mutable objects:** create `new MutableLine(old.sku(), old.quantity())` per element, and continue defending in getters if needed.
2. **Convert to an immutable model:** create `new LineSnapshot(old.sku(), old.quantity())` per element and store them in an unmodifiable list.

The second option is usually cleaner when building value models in functional programming. A `LineSnapshot` can be shared safely when all of its components are immutable and no external path can mutate its state.

For `Map<String, List<MutableLine>>`, we must traverse **at least** three mutable levels: the map, each list, and each line item. For `Map<String, List<String>>`, protecting the map and each list suffices because `String` is immutable.

Hence, there is no universal deep-copy function always right for every model. Data may contain reference cycles, non-copyable resource objects (sockets, transactions), or require preserving identity relationships among objects. Clearly define **ownership**, what may be shared, and what must remain independent.

## 9. Constructors, Setters, Getters: Which Boundary Matters Most?

Copying in the constructor prevents callers from mutating data **after passing it in**. Copying in the accessor prevents callers from **receiving a path to mutate internal data**.

If a class has setters, decide whether state updates fit the model:

```java
final class MutableSettings {
    private List<String> allowedRoles = List.of();

    void setAllowedRoles(List<String> newRoles) {
        allowedRoles = List.copyOf(newRoles);
    }

    List<String> allowedRoles() {
        return allowedRoles;
    }
}
```

This example is not an immutable object because it has a setter, yet **each update** still snapshots the input list. Because elements are immutable `String`s, the getter can return the unmodifiable list. This avoids callers modifying the passed-in list and inadvertently altering settings state.

When the goal is a fully immutable model, prefer `with...` methods returning a new object:

```java
import java.util.List;

record ImmutableSettings(List<String> allowedRoles) {
    ImmutableSettings {
        allowedRoles = List.copyOf(allowedRoles);
    }

    ImmutableSettings withAllowedRoles(List<String> next) {
        return new ImmutableSettings(next);
    }
}
```

Here the record holds a single copied, unmodifiable list of Strings. Every change returns a new `ImmutableSettings`, making it easy to use in a pipeline where the old value must remain intact.

## 10. Related API Options and Limits

| API / Syntax | Copies Container? | Blocks Mutation via Return Value? | Auto-Copies Mutable Elements? |
| --- | --- | --- | --- |
| `array.clone()` | Yes, one level | No | No |
| `Arrays.copyOf(array, len)` | Yes, one level | No | No |
| `new ArrayList<>(source)` | Yes | No | No |
| `List.copyOf(source)` | Container snapshot; may reuse immutable list | Yes | No |
| `Collections.unmodifiableList(source)` | **No**; creates a view only | Yes, through view | No |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Yes via new `ArrayList` | Yes, through view | No |
| `Map.copyOf(source)` | Mapping snapshot; may reuse immutable map | Yes | No |
| `record` | Generates `final` fields, constructor, and accessors | Does not block mutating component objects | No |
| `Collections.unmodifiableMap(new LinkedHashMap<>(source))` | Yes at map level | Yes, through view | No |

Do not confuse "unmodifiable via this reference" with "cannot be changed elsewhere." An unmodifiable view can reflect changes in the source. A record holding `List<MutableLine>` still has mutable elements. An array copied on input can still be mutated if the getter returns the internal array directly.

### 10.1. `Date`, `ByteBuffer`, and Other Library Types

Some Java types do not look like collections yet contain mutable state:

```java
import java.util.Date;

final class EventTime {
    private final Date at;

    EventTime(Date at) {
        this.at = new Date(at.getTime());
    }

    Date at() {
        return new Date(at.getTime());
    }
}
```

`Date` has setters and is mutable, so copy on both sides if still used. In new applications, `Instant` or immutable `java.time` types are easier to reason about and reduce copying needs.

Similarly, `ByteBuffer.asReadOnlyBuffer()` only provides a view unmodifiable **through that view**; if the backing data is mutated elsewhere, the view can reflect changes. When an independent byte snapshot is needed, copy the contents respecting buffer contracts and `position/limit` bounds.

### 10.2. Choosing Protection Levels by Boundary

Copying on every call is not always reasonable. For instance, a record containing only `String` and `long` needs no cloning, as neither leaks mutable state. For a very large list used strictly internally with clear ownership, repeated copying can be wasteful.

What matters is the **data ownership contract**: who may write, who may only read, whether the data remains used outside this class, and whether other layers can retain references. When the contract is uncontrolled or data crosses a public API, defensive copying is generally a clear and reliable safeguard.

## 11. Performance and Memory Trade-Offs

Protecting references carries costs:

- Copying an `n`-element array typically takes **O(n)** time and O(n) extra memory.
- Copying an `n`-element list also traverses/copies the container; copying each mutable element adds cost proportional to total element data.
- Multi-level copying can consume substantial memory for large collections or complex object graphs.
- Returning `byte[].clone()` on **every getter call** allocates a new array; this is defensively sound, yet not free.

However, skipping copies for premature optimization can lead to unintended data mutation, hard-to-trace bugs, and higher remediation costs. The strategy is **placing copies at the right boundaries**:

- Convert mutable DTOs into immutable models as soon as they enter the processing core.
- Copy only mutable levels; do not re-copy already immutable values.
- Avoid getters repeatedly returning large arrays; consider controlled read operations, checksums, lengths, or specialized APIs where suitable.
- For algorithms transforming large data, consider **persistent data structures** with structural sharing instead of full repeated copies.
- Measure real performance before removing necessary protective boundaries.

Defensive copying also intersects **concurrency**: a copy performed while data is being mutated can capture an inconsistent state. When a consistent multi-field snapshot is required, coordinate at the data source (locks, transactions, data versions, snapshot APIs, or equivalent strategies). Do not attribute atomicity guarantees to `List.copyOf` that the API does not provide.

## 12. Common Design Mistakes

**Using `final` alone.** `final List<String>` blocks variable reassignment, not mutating the `ArrayList`'s contents.

**Using `record` alone.** A record with a `byte[]` field and default accessor still leaks the array. Defensive constructor/accessor logic is needed when components are mutable.

**Believing `List.copyOf` is a deep copy.** It retains element references. If elements are `MutableLine`, the list still observes mutations in `MutableLine`.

**Using `Collections.unmodifiableList(source)` with an externally held source.** The view rejects direct edits, yet the source can still change and the view changes with it.

**Copying in the constructor but forgetting the getter.** A getter returning `byte[]` directly allows external mutation.

**Copying in the getter but forgetting the constructor.** The input remains held by the caller, letting the caller mutate class state right after construction.

**Copying only the outer array of a multidimensional array.** `int[][]` still shares inner `int[]` rows when cloned one level deep.

**Calling `clone()` on arbitrary objects without checking contracts.** `Object.clone()` and many default clone mechanisms perform shallow copies; some classes do not support cloning, hold non-duplicable resources, or have special reference structures.

**Using serialization as a default deep copy.** Not every object is serializable; overhead can be high, with versioning and safety issues. Modeling the data to retain is preferable to expecting an automatic "deepClone" to handle every case.

**Ignoring `null`.** `List.copyOf`, `Map.copyOf`, and our example constructors may reject `null`. If business logic must represent absence, use an explicit contract (such as `Optional` at appropriate boundaries) instead of silently relying on uncontrolled `null`s.

**Confusing immutability with security.** Copying arrays holding sensitive data increases the number of copies in memory. Consider data lifecycle, access rights, proper wiping mechanisms, and environment constraints; immutability does not automatically ensure information security.

## 13. Practice Exercises

### Exercise 1 — Finding Reference Leak Paths

Given:

```java
final class Draft {
    private final byte[] bytes;
    private final List<StringBuilder> titles;

    Draft(byte[] bytes, List<StringBuilder> titles) {
        this.bytes = bytes.clone();
        this.titles = List.copyOf(titles);
    }

    byte[] bytes() {
        return bytes;
    }

    List<StringBuilder> titles() {
        return titles;
    }
}
```

List **at least two** ways a caller can alter data observed through a `Draft` after construction. Fix the class so its fields retain independent snapshots.

**Suggested Answer:** The `bytes()` getter returns the internal array so it can be mutated directly; `titles` holds mutable `StringBuilder`s that can be mutated via element references from the input or through the getter. Return `bytes.clone()` and convert `StringBuilder`s to immutable `String`s before storing (which changes the list element type contract).

### Exercise 2 — View or Snapshot?

```java
List<String> origin = new ArrayList<>(List.of("A"));
List<String> a = Collections.unmodifiableList(origin);
List<String> b = List.copyOf(origin);

origin.add("B");
```

Predict the contents of `a` and `b`. **Answer:** `a` is `[A, B]` because it reflects the source; `b` is `[A]` because it holds a container snapshot from when `copyOf` was called.

### Exercise 3 — Multidimensional Arrays

Create a two-row `int[][] grid`. Compare `grid.clone()` with `Arrays.stream(grid).map(int[]::clone).toArray(int[][]::new)`. Mutate an element of `grid` and explain why the two copies observe different values.

### Exercise 4 — Records with Mutable Elements

Define `record Basket(List<MutableLine> lines)` and instantiate it from an input list. Explain why `lines = List.copyOf(lines)` in the compact constructor is still insufficient for deep immutability. Convert `MutableLine` to `LineSnapshot` and choose an appropriate accessor to preserve immutability.

### Exercise 5 — Maps with Nested Lists

Given `Map<String, List<String>> labels` whose value lists are `ArrayList`s, write a pure function `freezeLabels` returning an unmodifiable `Map<String, List<String>>` that copies each value list. Test both directions: mutating the input map/lists and attempting to mutate the output map/lists. If input key order must be preserved, which structure should be used?

**Hint:**

```java
static Map<String, List<String>> freezeLabels(
        Map<String, List<String>> input
) {
    Map<String, List<String>> copy = new LinkedHashMap<>();
    input.forEach((key, values) ->
            copy.put(key, List.copyOf(values))
    );
    return Collections.unmodifiableMap(copy);
}
```

This function assumes valid non-null keys and values, and works safely only because `String` elements are immutable. If the input can be concurrently modified during iteration, a consistent snapshotting mechanism is needed outside the function.

### Exercise 6 — Choosing Boundaries and Trade-Offs

A service receives an object holding a 10 MB byte array and runs 20 pure analysis steps. Should you `clone()` the array before **every step**? Propose a reliable defensive boundary considering data ownership, getter exposure, memory, and potential concurrent mutation by other threads.

**Self-Check Question:** Does `List.copyOf(list)` already guarantee completely immutable data? **No.** It blocks modifying the list via the returned API and snapshots element references, but does not make mutable objects inside the list immutable.

## 14. Conclusion

Defensive copying is a way to **control state ownership** wherever Java data can share references. For arrays, copying is typically needed on both input and output. For lists, `List.copyOf` snapshots the container without protecting mutable elements. For nested structures, decide which layers require copying and which can be shared safely because they are already immutable.

When the internal model uses immutable values, pure-function pipelines and higher-order functions become far easier to understand: results no longer change silently through an external alias. Still, copies alone do not solve multithreaded synchronization, transactions, performance, or security. Good design means **copying at the right levels, at the right boundaries, aligned with the business contract**, rather than mechanically cloning every object.
