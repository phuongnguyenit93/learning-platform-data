# Component Reference Immutability and Deep Immutability Limits in Java Records

> **Scope:** This lesson covers **record values** under the Java 14 topic. `record` was a preview feature in Java 14, became a **standard feature in Java 16**, and continues to be supported in modern Java. This lesson uses only stable rules and **Java 17+** examples, without relying on old preview mode. The focus is on distinguishing a record's **`final` reference field** from the **mutable object** that field points to, as well as designing data with deep immutability when truly needed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why each record component has a **`private final` field**, yet a record can still expose changing data after instantiation.
2. Distinguish **shallow immutability**, **deep immutability**, an **unmodifiable view**, and a **defensive copy**.
3. Identify the two escape paths for mutable references: **constructor ingress** and **accessor egress**.
4. Design records containing arrays or collections with an appropriate copying strategy; understand the limits of `clone()`, `List.copyOf()`, and `Map.copyOf()`.
5. Explain the impact of mutable components on `equals()`, `hashCode()`, `HashMap` keys, multithreading, and value contracts.
6. Write and verify Java 17+ programs to observe the exact difference between a record storing direct references and a record protecting its data.

**Core principle:** The `record` syntax gives you a data carrier with **fixed references**; it does not automatically create a **deeply immutable object graph**.

## 2. What Does Java Guarantee for a Record?

Consider the declaration:

```java
record Shipment(int id, int[] quantities, String label) {}
```

Per **JLS §8.10.3**, the compiler implicitly declares one field for each component:

```java
// ILLUSTRATIVE MODEL; not verbatim generated record source code.
private final int id;
private final int[] quantities;
private final String label;
```

These fields reside **inside `Shipment` itself**, are `private`, and are `final`. The compiler also provides a canonical constructor and accessors such as `id()`, `quantities()`, and `label()`; by default, each accessor returns **the value of the corresponding field**. For a reference type such as `int[]`, the returned value is an **object reference**, not an automatic copy.

Three distinctions must be kept clear:

| Concept | What is guaranteed | What is **not** guaranteed |
| --- | --- | --- |
| `final` on the **record class** | The record cannot be subclassed. | Does not prove that components are deeply immutable. |
| `private final` on a **component field** | Once initialized by the constructor, the field cannot be reassigned normally. | The referenced array, list, map, or object is not necessarily immutable. |
| Default accessor such as `quantities()` | Returns the exact stored component value. | Does not automatically copy an array, collection, or mutable object. |

For a **primitive** component like `int id`, the field's value cannot change after the record is created. For `String label`, `String` is inherently immutable, so a fixed reference to a `String` is safe to share. For `int[] quantities`, the reference field still points to the same array, but **the array elements can be modified**.

Visualization:

```text
Shipment object
 +-------------------------------+
 | id = 7                        |  immutable primitive value
 | quantities (final reference) -+----> int[] {10, 20}
 | label (final reference) ------+----> String "ready"
 +-------------------------------+
                                         |
                                 int[] elements can change
```

**Shallow immutability:** Component fields cannot be reassigned, but the referenced objects can still be mutable. **Deep immutability:** There is no observable state mutation path anywhere in the entire value graph exposed by the record, including objects inside nested collections. Achieving deep immutability requires designing appropriate **component types** and **reference ownership**, rather than relying on `record` alone.

## 3. First Example: A Record with `final` References Whose Data Still Changes

Save as **`ShallowRecordDemo.java`**:

```java
import java.util.Arrays;

public class ShallowRecordDemo {
    record Packet(int id, int[] bytes, StringBuilder description) {}

    public static void main(String[] args) {
        int[] input = {1, 2};
        StringBuilder text = new StringBuilder("A");

        Packet packet = new Packet(7, input, text);

        // Mutate data via references outside the constructor.
        input[0] = 9;
        text.append("B");

        // Mutate data via references returned by default accessors.
        packet.bytes()[1] = 8;
        packet.description().append("C");

        System.out.println("id=" + packet.id());
        System.out.println("bytes=" + Arrays.toString(packet.bytes()));
        System.out.println("description=" + packet.description());
    }
}
```

Compile and run:

```bash
javac --release 17 ShallowRecordDemo.java
java ShallowRecordDemo
```

**Stdout:**

```text
id=7
bytes=[9, 8]
description=ABC
```

Analysis:

- `packet.id()` remains `7`: the primitive `int` component cannot be altered.
- `packet.bytes()` returns a reference to the **exact same `input` array**, so mutating via `input` or via the accessor modifies the same backing data.
- `packet.description()` returns a reference to the mutable `StringBuilder` object; both `text.append("B")` and `packet.description().append("C")` mutate the same object.
- No line reassigns the `bytes` or `description` fields. Java still enforces the `final` rule; it is the **referenced object** that changes.

`StringBuilder` is used in this example simply to represent a mutable object still used in modern Java. It does not share the immutability contract of `String`.

## 4. Two Doors to Close When Making Defensive Copies

For a mutable component, ask **who else holds a reference to the object inside the record**:

1. **Constructor ingress:** If the record stores the input reference as-is, the caller can still mutate the object after creating the record.
2. **Accessor egress:** If the accessor returns the internal reference as-is, the caller can mutate the object from outside, even if the constructor copied the input.

A record type with an array component should consider **copying on both ends** if data isolation is desired. However, arrays also introduce **equality and hash code** issues, which are analyzed in Section 6.

### 4.1. Why Copying Only in the Constructor Is Not Enough

```java
// Standalone declaration snippet, without main.
record IngressOnly(int[] numbers) {
    IngressOnly {
        numbers = numbers.clone();
    }
}
```

In the **compact canonical constructor**, the `numbers` parameter is replaced with a cloned array. At the end of the constructor body, the compiler assigns the processed parameter to the component field. Thus, modifying the input array after constructing the record **does not affect** the field.

However, the `numbers()` accessor is **generated by default**, so it still returns a reference to the array held by the record. A caller can write `obj.numbers()[0] = 999;` and mutate the data inside the record. To prevent this leak, an explicit accessor returning **a copy** is required.

### 4.2. A Record with Two-Way Defensive Copying and Content-Based Equality

Save as **`DefensiveArrayRecordDemo.java`**:

```java
import java.util.Arrays;

public class DefensiveArrayRecordDemo {
    record IngressOnly(int[] values) {
        IngressOnly {
            values = values.clone();
        }
    }

    record Snapshot(int[] values) {
        Snapshot {
            values = values.clone();
        }

        // Explicit accessor: do not expose the internal array.
        public int[] values() {
            return values.clone();
        }

        // Arrays default to identity-based equals();
        // content-based comparison must be implemented explicitly.
        @Override
        public boolean equals(Object other) {
            return other instanceof Snapshot that
                    && Arrays.equals(values, that.values);
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(values);
        }

        @Override
        public String toString() {
            return "Snapshot" + Arrays.toString(values);
        }
    }

    public static void main(String[] args) {
        int[] firstSource = {3, 4};
        IngressOnly halfSafe = new IngressOnly(firstSource);
        firstSource[0] = 8;       // does not mutate the stored array
        halfSafe.values()[1] = 9; // mutates the array obtained from the accessor
        System.out.println("ingress-only="
                + Arrays.toString(halfSafe.values()));

        int[] secondSource = {3, 4};
        Snapshot safe = new Snapshot(secondSource);
        secondSource[0] = 8;
        int[] exposed = safe.values();
        exposed[1] = 9;

        Snapshot sameContent = new Snapshot(new int[]{3, 4});
        Snapshot copied = new Snapshot(safe.values());

        System.out.println("snapshot=" + Arrays.toString(safe.values()));
        System.out.println("equals=" + safe.equals(sameContent));
        System.out.println("hash-equal="
                + (safe.hashCode() == sameContent.hashCode()));
        System.out.println("copy-invariant=" + safe.equals(copied));
        System.out.println("text=" + safe);
    }
}
```

```bash
javac --release 17 DefensiveArrayRecordDemo.java
java DefensiveArrayRecordDemo
```

**Stdout:**

```text
ingress-only=[3, 9]
snapshot=[3, 4]
equals=true
hash-equal=true
copy-invariant=true
text=Snapshot[3, 4]
```

Explanation:

- `IngressOnly` isolated its input, but leaked its output. The internal array changed from `[3, 4]` to `[3, 9]`.
- `Snapshot` clones the array in both the compact constructor and the accessor. Mutating `secondSource` or `exposed` does not alter the record's contents.
- `Arrays.equals` compares array contents, `Arrays.hashCode` computes a hash code compatible with content comparison, and `Arrays.toString` simply produces a readable string.
- `safe.equals(copied)` holds `true`: reconstructing another record from the accessor values must preserve equality under the **copy invariant** of the `java.lang.Record` contract.
- This example uses a **one-dimensional primitive array**. For `Object[]` containing mutable objects, `clone()` only copies the outer array; the element objects are still shared. For multidimensional arrays, each inner array must also be handled separately.

**Important detail:** If you use an array component and only add `clone()` in the constructor/accessor while keeping the synthesized `equals`, instances with identical array contents will typically still be **unequal**, because an array's `Object.equals` compares **reference identity**. Moreover, cloning in both the constructor and accessor can break the **copy invariant** unless `equals/hashCode` are adjusted accordingly. Therefore, when value semantics are needed, consider switching to an immutable collection or fully implementing content-based equality and hash code, as in `Snapshot`.

**Do not put `@Override` on the explicit `values()` accessor:** that accessor replaces the implementation the compiler would otherwise generate, rather than overriding a method with the same signature in a superclass. Only `equals`, `hashCode`, and `toString` use `@Override` in the example.

## 5. Collections: Distinguishing an Unmodifiable View from a Snapshot

A record with a `List<String>` component likewise stores a **reference to a `List`**, without copying automatically.

```java
// Short snippet for analysis:
record Tags(List<String> items) {}
```

If you pass in a mutable `ArrayList` and later call `add`/`remove` externally, `Tags.items()` reflects those changes. How you design it depends on the contract you want:

| Input handling strategy | Copies collection structure? | Can the list be mutated via accessor? | Are changes to original collection reflected? |
| --- | --- | --- | --- |
| Store `input` directly | No | Yes, if `input` is mutable | Yes |
| `Collections.unmodifiableList(input)` | **No**, creates a read-only view only | Not through the view | **Yes** when `input` is modified |
| `List.copyOf(input)` | Creates a **snapshot of elements** per contract (may reuse an already unmodifiable list) | No | Does not reflect subsequent structural changes to `input` |
| `Collections.unmodifiableList(new ArrayList<>(input))` | Yes, copies structure then wraps | Not through the view | Does not reflect subsequent structural changes to `input` |

Every copying option here is **shallow with respect to elements**: if an element is a mutable object, changes to **that object's contents** are still visible from both the original location and the copy.

`List.copyOf` is recommended when you want an **unmodifiable** list that rejects `null` and does not need to preserve the concrete implementation of the input collection. This method **rejects a `null` collection or `null` elements** with a `NullPointerException`. If your domain needs to allow `null`, you must choose and document an explicit handling policy instead of assuming `List.copyOf` will keep it.

### 5.1. Direct Example: A View Reflects Changes, a Snapshot Does Not

Save as **`CollectionSnapshotDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class CollectionSnapshotDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("java"));

        List<String> view = Collections.unmodifiableList(source);
        List<String> snapshot = List.copyOf(source);

        source.add("record");

        System.out.println("source=" + source);
        System.out.println("view=" + view);
        System.out.println("snapshot=" + snapshot);
    }
}
```

```bash
javac --release 17 CollectionSnapshotDemo.java
java CollectionSnapshotDemo
```

**Stdout:**

```text
source=[java, record]
view=[java, record]
snapshot=[java]
```

`Collections.unmodifiableList(source)` only blocks mutations **made through the view**; it does not lock the backing source. `List.copyOf(source)` produces a result whose element list stays stable across **subsequent structural modifications to `source`**, per its API contract. Both concepts are used in modern Java, but for different purposes.

### 5.2. A Record Protecting a Collection in the Constructor

Save as **`ListRecordDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class ListRecordDemo {
    record Names(List<String> values) {
        Names {
            values = List.copyOf(values);
        }
    }

    static final class MutableTask {
        private String status;

        MutableTask(String status) {
            this.status = status;
        }

        String status() {
            return status;
        }

        void setStatus(String newStatus) {
            status = newStatus;
        }
    }

    record Tasks(List<MutableTask> entries) {
        Tasks {
            entries = List.copyOf(entries);
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("Java"));
        Names names = new Names(source);

        source.add("Records");
        System.out.println("names=" + names.values());

        try {
            names.values().add("Other");
        } catch (UnsupportedOperationException ex) {
            System.out.println("unmodifiable=true");
        }

        System.out.println("equal-names="
                + names.equals(new Names(List.of("Java"))));

        MutableTask task = new MutableTask("open");
        Tasks tasks = new Tasks(List.of(task));
        task.setStatus("closed");
        System.out.println("nested-status="
                + tasks.entries().get(0).status());
    }
}
```

```bash
javac --release 17 ListRecordDemo.java
java ListRecordDemo
```

**Stdout:**

```text
names=[Java]
unmodifiable=true
equal-names=true
nested-status=closed
```

Here, `Names` can safely use the default `values()` accessor with respect to **list structural changes**, because the constructor placed an unmodifiable list into the component field. `String` is immutable, so this is a convenient pattern for data with value semantics.

By contrast, `Tasks` uses `List.copyOf`, yet its `MutableTask` elements have mutable `status` state. The list itself cannot be modified, but `task.setStatus("closed")` still changes the state observed through the record. That is a **deep immutability limit**, not a bug in `List.copyOf`.

### 5.3. `Map.copyOf` and `Set.copyOf` Do Not Deep-Copy Either

When storing other collections:

```java
import java.util.Map;
import java.util.Set;

record Configuration(Map<String, String> properties, Set<String> flags) {
    Configuration {
        properties = Map.copyOf(properties);
        flags = Set.copyOf(flags);
    }
}
```

This snippet is a **type declaration**, not a program with `main`. `Map.copyOf` and `Set.copyOf` return structurally unmodifiable collections; they do not automatically clone mutable objects in keys, values, or elements. These factories reject `null` per their contracts. With mutable keys, hash values or key comparisons can change and break map lookups. Use immutable keys, not just an unmodifiable map.

## 6. Record Equality and Hash Code: Why Mutable Components Are Dangerous

When not overridden, the compiler generates `equals(Object)` and `hashCode()` based on the **component fields**. For reference components, equality is based on `Objects.equals` for the corresponding component. This leads to different behaviors:

- `String`: has content-based `equals/hashCode` and is immutable → generally well suited for value-like records.
- `List<String>`: `List.equals` compares elements → two lists with the same strings are equal; however, if a list mutates, the record's equality and hash code can change too.
- `int[]`: arrays use `Object.equals` by **reference identity**, not element-by-element comparison → two records with equal-content arrays are not automatically equal.
- Application-defined mutable objects: behavior depends on the object's `equals/hashCode` contract and its current state.

### 6.1. Two Arrays with the Same Elements Do Not Make Records Automatically Equal

Save as **`RecordArrayEqualityDemo.java`**:

```java
public class RecordArrayEqualityDemo {
    record RawArray(int[] data) {}
    record Numbers(java.util.List<Integer> data) {
        Numbers {
            data = java.util.List.copyOf(data);
        }
    }

    public static void main(String[] args) {
        RawArray a = new RawArray(new int[]{1, 2});
        RawArray b = new RawArray(new int[]{1, 2});
        System.out.println("arrays-equal=" + a.equals(b));

        Numbers x = new Numbers(java.util.List.of(1, 2));
        Numbers y = new Numbers(java.util.List.of(1, 2));
        System.out.println("lists-equal=" + x.equals(y));
    }
}
```

```bash
javac --release 17 RecordArrayEqualityDemo.java
java RecordArrayEqualityDemo
```

**Stdout:**

```text
arrays-equal=false
lists-equal=true
```

**Explanation:** The two `new int[]{1, 2}` expressions create **two distinct array objects**; the record's implicit `equals` does not turn array comparison into element-wise comparison. Conversely, two unmodifiable lists with the same `Integer` values are compared by list contents, so the two `Numbers` records are equal.

If the data truly represents a value vector, consider:

1. Switching the array to an immutable structure with appropriate equality semantics and acceptable cost.
2. Or keeping the array while providing **two-way defensive copies** and defining **`equals/hashCode` with matching semantics**, like `Snapshot` in Section 4.
3. If the array stores mutable objects or is multidimensional, evaluate deep copying and deep equality as well; `Arrays.deepEquals`/`Arrays.deepHashCode` can help for nested object arrays, though they do not automatically make mutable elements immutable.

### 6.2. Warning About Keys in `HashMap` or Elements in `HashSet`

Suppose you have the following record:

```java
import java.util.List;

record MutableKey(List<String> tags) {}
```

If a mutable `ArrayList` is passed directly into `MutableKey` and that record is used as a key in a `HashMap`, mutating the list after inserting the key into the map can change the record's `hashCode()`. Subsequent lookups for the key may fail to find the entry in its original bucket. This is a **hazard**, not a 100% deterministic stdout outcome across every dataset, because it also depends on hash values and table layout.

For keys with value semantics, prefer records containing **immutable components** or constructors storing **defensive copies** that prevent mutation across the entire object graph. Do not assume that because a record itself is `final`, it is always safe as a key.

## 7. Designing Records with Deeply Immutable Data

A clear approach is to model using **inherently immutable component types** and **collections containing only those components**.

Example:

```java
record Item(String code, int quantity) {}

record Order(java.util.List<Item> items) {
    Order {
        items = java.util.List.copyOf(items);
    }
}
```

In this example:

- `Item` contains only `String` and `int` — both align with immutable value semantics.
- `Order` accepts a `List<Item>`, but its constructor stores a structurally unmodifiable copy.
- The default `items()` accessor returns an unmodifiable list; callers cannot `add`/`remove` on it.
- Each `Item` holds no references to mutable objects either, so the entire value graph described by `Order` can be considered deeply immutable **with respect to its published components**.

Save as **`DeepValueRecordDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class DeepValueRecordDemo {
    record Item(String code, int quantity) {}

    record Order(List<Item> items) {
        Order {
            items = List.copyOf(items);
        }
    }

    public static void main(String[] args) {
        List<Item> source = new ArrayList<>();
        source.add(new Item("A", 2));

        Order order = new Order(source);
        source.clear();

        System.out.println("count=" + order.items().size());
        System.out.println("code=" + order.items().get(0).code());
        System.out.println("quantity=" + order.items().get(0).quantity());

        Order equalOrder = new Order(List.of(new Item("A", 2)));
        System.out.println("equals=" + order.equals(equalOrder));
    }
}
```

```bash
javac --release 17 DeepValueRecordDemo.java
java DeepValueRecordDemo
```

**Stdout:**

```text
count=1
code=A
quantity=2
equals=true
```

Note: this design is deeply immutable **because the chosen components have no mutable state**, not because Java performs automatic deep copying. Changing `Item(String code, int quantity)` to `Item(StringBuilder code, int quantity)` invalidates that guarantee.

### 7.1. When Must You Copy Elements Manually?

Suppose a constructor receives a list of mutable objects. If the record requires an **immutable snapshot**, you can convert each element to an immutable value type:

```java
import java.util.List;

record UserSnapshot(String name, int score) {}

record TeamSnapshot(List<UserSnapshot> users) {
    TeamSnapshot {
        users = List.copyOf(users);
    }
}
```

This snippet declares the model and does not include `main`. When the source data consists of objects with setters, extract the required properties and **create a new `UserSnapshot` for each element** before passing them into `TeamSnapshot`. Copying the list while keeping the same mutable objects is **not enough** to protect each element's state.

If an object graph has cycles, shared objects, caches, native resources, or large structures, indiscriminate deep copying can break semantics or be expensive. Design ownership boundaries, immutability, and snapshots per data type, with clear tests and documentation.

## 8. Common Confusions: `final`, Unmodifiable, Immutable, Thread-Safe

| State / mechanism | Can the record field be reassigned? | Can the referenced content be mutated? | Notes |
| --- | --- | --- | --- |
| `record R(int x)` | No | No referenced object in `x` to mutate | Primitives are values. |
| `record R(String s)` | No | `String` is immutable | Does not rule out other behavior in user-written methods. |
| `record R(int[] a)` | No | **Yes** | Array can be mutated via aliases. |
| `record R(List<String> xs)` storing raw `ArrayList` | No | **Yes** | Elements can be added, removed, or replaced. |
| `record R(List<String> xs)` using `List.copyOf` | No | List structure cannot be mutated; `String` is also immutable | Effectively deeply immutable for the designed scope. |
| `record R(List<MutableTask> xs)` using `List.copyOf` | No | **Yes**: each `MutableTask`'s state | `List.copyOf` does not deep-copy elements. |
| Custom accessor returning `array.clone()` | No | Only the returned copy can be mutated | **Still needs** constructor copy and matching equality. |

**Thread safety does not come automatically from `record`.** Final fields have initialization and visibility guarantees in the Java Memory Model, but if a component points to a mutable object edited by multiple threads, operations on that object still require proper synchronization, ownership, or immutable design. Updating a referenced object does not become atomic merely because the reference field is `final`.

If a record is a **deeply immutable snapshot** and is safely published to other threads, sharing data is generally much simpler. If a record holds a `StringBuilder`, `ArrayList`, or shared object with setters, you must account for data races and independent lifecycles just like with any other Java class.

## 9. Design Pitfalls and Fixes

| Symptom | Why it is dangerous | How to fix |
| --- | --- | --- |
| Seeing `record` and assuming all components are immutable | `final` only fixes the field, not the referent | Check component types and all aliasing paths. |
| Copying an array only in the constructor | Accessor returns internal array, caller can mutate it | Copy in the accessor; evaluate `equals/hashCode` as well. |
| Copying an array only in the accessor | Caller still holds the array passed to constructor | Copy on both ingress and egress. |
| Using `Collections.unmodifiableList(input)` thinking it is a snapshot | View reflects mutations to `input` | Use `List.copyOf` or copy structure then wrap. |
| Using `List.copyOf` thinking it deep-copies | Elements are shared mutable objects | Convert elements to immutable values or perform deliberate deep copy. |
| Array-backed record keeping default `equals` | Arrays compare identity, not contents | Choose a suitable component type or implement content equality/hashCode. |
| Overriding accessor to copy array while forgetting equality | Can violate `Record`'s copy invariant | Ensure `equals`/`hashCode` align with copying. |
| Putting a record with a mutable list into `HashMap` as a key | Hash code can change after insertion | Use keys with immutable state and stable hash codes. |
| Returning a record's raw `byte[]` across an API | Callers can mutate internal contents | Copy in accessor or use an immutable representation. |
| Treating a `final` record as automatically thread-safe | Mutable referents still suffer data races | Use an immutable graph or proper synchronization/ownership. |

### Pre-Merge Design Review Checklist

1. **List every component** and mark primitives, immutable objects, mutable references, arrays, and collections.
2. **Check ingress**: can the source continue to be mutated after the constructor? Copy/normalize in the canonical or compact constructor when needed.
3. **Check egress**: does the default accessor expose a mutable object? Should it return a copy or an unmodifiable view/snapshot?
4. **Check nested elements**: copying a container is insufficient if child objects remain mutable.
5. **Check value contract**: `equals`, `hashCode`, copy invariant, comparison cost, and stability when used as a key.
6. **Check data boundaries**: `null` policy, cyclic references, large sizes, copy performance, and exception handling.
7. **Check concurrency**: are aliases shared across threads? Is there post-construction mutation? Are mutable structures thread-safe?
8. **Write mutation tests on both sides**: mutate the input after construction and mutate values obtained from accessors; verify the record remains unchanged if that is the contract.

## 10. Self-Check Exercises

### Exercise 1 — Predict stdout

```java
record Numbers(int[] data) {}
int[] a = {1};
Numbers n = new Numbers(a);
a[0] = 5;
System.out.println(n.data()[0]);
```

This snippet is **placed inside a method**; it is not a standalone program with `main`.

**Answer:** Prints `5`. The record holds the same input array reference; the `final` field only prevents reassigning the reference, not mutating `a[0]`.

### Exercise 2 — Constructor Already Clones; What Gap Remains?

```java
record Values(int[] data) {
    Values {
        data = data.clone();
    }
}
```

**Answer:** The default `data()` returns the internal array. Callers can still write `values.data()[0] = 10`. Add a defensive accessor and consider content-based `equals/hashCode` to preserve `Record`'s value contract.

### Exercise 3 — Does `List.copyOf` Protect Mutable Elements?

```java
record Tasks(java.util.List<StringBuilder> tasks) {
    Tasks {
        tasks = java.util.List.copyOf(tasks);
    }
}
```

**Answer:** No. The list structure cannot be modified, but each `StringBuilder` inside the list remains mutable and can be altered via an alias. For a deeply immutable snapshot, replace it with an immutable element type or copy/normalize each element as required.

### Exercise 4 — Is Using an Array-Backed Record as a Value Key Always Safe?

```java
record Key(int[] bytes) {}
Key k1 = new Key(new int[]{1, 2});
Key k2 = new Key(new int[]{1, 2});
System.out.println(k1.equals(k2));
```

**Answer:** Prints `false` because arrays default to identity comparison. You must choose components with value-based equality or implement appropriate equality, hash code, and copying yourself. Adding `final` alone does not solve this.

### Exercise 5 — Evaluate the Immutability Level of Two Records

```java
record A(java.util.List<String> tags) {
    A {
        tags = java.util.List.copyOf(tags);
    }
}

record B(java.util.List<StringBuilder> tags) {
    B {
        tags = java.util.List.copyOf(tags);
    }
}
```

**Answer:** `A` has an unmodifiable list and immutable `String` elements, so it maintains stable value semantics across its components. `B` has an unmodifiable list, but each `StringBuilder` can still mutate, so it is **not** deeply immutable.

### Exercise 6 — Can a Record Change State via Author-Written Methods?

**Answer:** Mutations can be observed on mutable objects referenced by components if a method on the record or external code modifies those objects. Conversely, component fields marked `final` by the compiler cannot be reassigned. Reasoning must rely on the object graph and aliases, not just class modifiers.

## 11. Official Documentation That Still Applies

1. [Java Language Specification — Record Classes, JLS §8.10 (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): record rules, `private final` component fields, constructors, and accessors.
2. [JLS §8.10.3 — Record Members](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.3): implicitly/explicitly declared `final` fields and accessor methods.
3. [JLS §8.10.4.2 — Compact Constructors](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4.2): parameter reassignment and field assignment after the constructor block completes.
4. [Java SE 25 API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): implicit accessor/`equals`/`hashCode` implementation, defensive copying, and the **copy invariant**.
5. [Java SE 25 API — `java.util.List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `List.copyOf`, unmodifiable properties, null prohibition, and limits when elements are mutable.
6. [Java SE 25 API — `java.util.Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): read-only view reflecting changes to the backing list.
7. [Java SE 25 — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): overview of compiler-generated members and the record's role as a data carrier.

**Takeaway:** `record` makes **component fields fixed**, but **does not copy or freeze the objects** those fields reference. Deep immutability exists only when **component types, ownership, defensive copies, accessors, and equality** are all designed consistently.