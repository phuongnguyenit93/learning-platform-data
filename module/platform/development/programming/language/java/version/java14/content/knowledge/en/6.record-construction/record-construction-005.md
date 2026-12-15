# Defensive Copying for Mutable Arrays and Collections in Records

## 1. The problem: `final` fields do not make internal objects immutable

A `record` is a **shallowly immutable data carrier**. A record declares its state using components in its header, and Java automatically generates the corresponding `private final` fields. However, if a component is a **reference to a mutable object**, such as `int[]`, `ArrayList<String>`, or `List<MutableMember>`, the `final` keyword only prevents reassigning the *field reference*, not mutating the referenced object itself.

~~~java
record UnsafeScores(int[] values) {}

int[] source = {2, 4};
UnsafeScores scores = new UnsafeScores(source);
source[0] = 99;           // Mutated via external reference.
scores.values()[1] = 88;  // Mutated via the record's default accessor.
~~~

This is an **illustrative code snippet** that must be placed inside a method scope with appropriate declarations. After both operations, the array held by the record has contents `[99, 88]`. Both `source` and `scores.values()` point to **the same array**, because the default constructor and accessor do not automatically copy components.

**Defensive copying** is creating an independent copy to the necessary extent when **receiving data on input** and, if needed, when **returning data on output**. The goal is to prevent callers from altering the logical state of the record through a reference outside its control.

In Java 14, records were still a preview feature. Records became a **standard feature in Java 16** and remain in current Java. The examples here are written for **Java 17+**, without preview syntax or obsolete compiler flags.

After this lesson you should understand:
- Why records with mutable arrays/collections still risk external mutation.
- How to use `clone()`, `Arrays.copyOf(...)`, and custom accessors to protect arrays.
- When `List.copyOf`, `Set.copyOf`, and `Map.copyOf` actually solve the problem.
- The difference between an **independent copy**, an **unmodifiable view**, and **shallow vs. deep copying**.
- The specific issue of `equals` and `hashCode` with **array components** in records.
- How to choose a simple design that fits the value contract and avoids unnecessary copies.

## 2. Two directions of reference leakage

For a mutable component, check **two paths**:

~~~text
INPUT                              OUTPUT

Caller -> array/collection -> record -> accessor() -> caller
          ^                 |           |
          |                 v           v
   Can mutate           final field    Can mutate elements
   after construction   only holds ref if original ref returned
~~~

### Inbound aliasing

~~~java
record BadInventory(List<String> names) {}

List<String> input = new ArrayList<>(List.of("A", "B"));
BadInventory inventory = new BadInventory(input);
input.add("C");
System.out.println(inventory.names()); // [A, B, C]
~~~

This is an illustrative snippet requiring imports for `java.util.List` and `java.util.ArrayList`. The default constructor retains the `input` reference directly, so caller operations after record construction change the data observed from the record.

### Outbound aliasing

~~~java
BadInventory inventory = new BadInventory(new ArrayList<>(List.of("A", "B")));
inventory.names().clear();
System.out.println(inventory.names()); // []
~~~

The default accessor returns the direct reference to the stored collection. Therefore, callers can mutate the list through the result of `names()`.

**Rule:** Do not just ask "is the field `final`?". Ask **whether the object referenced by the field is mutable**, and whether outsiders still hold a reference to it or receive it from the accessor.

## 3. Arrays: copy on input AND on output

Java arrays always have mutable elements, even when the variable referencing the array is `final`. For an `int[]` component, a common approach is:

~~~java
import java.util.Objects;

record SafeScores(int[] values) {
    SafeScores {
        values = Objects.requireNonNull(values, "values").clone();
    }

    @Override
    public int[] values() {
        return values.clone();
    }
}
~~~

This is a **standalone record type** when placed in a file with appropriate imports. There are two distinct steps:

1. **In the compact canonical constructor:** `values = ...clone();` creates a new array before the record stores the data. Because this is a compact constructor, Java automatically assigns the normalized parameter to the component field after the constructor body completes normally. You must not write `this.values = ...` in a compact constructor.
2. **In the explicit accessor:** `return values.clone();` creates a new array every time an outsider reads it. Callers can mutate the returned array without modifying the array stored inside the record.

If you only copy on **input** while the accessor returns the original array, users can still mutate the array via the accessor. If you only copy on **output** while the constructor keeps the input reference, callers can still mutate the record via the original array. To prevent unintended modification, **both directions matter**.

You can use `Arrays.copyOf(values, values.length)` instead of `values.clone()` for one-dimensional arrays. Both create a new array with the elements copied. For `int[]`, elements are primitive values, so a one-dimensional copy suffices to isolate the values.

### 3.1. Null parameters and accessors

`Objects.requireNonNull(values, "values")` proactively rejects `null` with an informative `NullPointerException`. If the contract permits missing data, define a dedicated policy (such as representing it with an empty array) rather than letting `clone()` fail accidentally.

When an accessor is explicitly declared for a component, it must conform to record accessor rules: exact component name, no parameters, exact component return type, and `public`. `@Override` in the example is valid and expresses the intent to replace the implicit accessor.

### 3.2. Multidimensional arrays and arrays of mutable elements

`clone()` **copies only the outer array layer**. For example, with `int[][] matrix`, `matrix.clone()` creates a new outer array, but the `int[]` rows remain shared references. With `MutablePerson[]`, cloning the array also **does not clone each `MutablePerson` object**.

For an `int[][]` with no `null` rows, a deeper copy helper can be written:

~~~java
static int[][] copyGrid(int[][] original) {
    Objects.requireNonNull(original, "original");
    int[][] copy = new int[original.length][];
    for (int i = 0; i < original.length; i++) {
        copy[i] = Objects.requireNonNull(original[i], "row").clone();
    }
    return copy;
}
~~~

This is an **illustrative method** that must be placed in a class with `import java.util.Objects`. Call it in both the **constructor** and **accessor** when the component is a two-dimensional array. If elements are **mutable objects**, decide whether to copy those objects or switch to an immutable model; cloning only the container is insufficient.

## 4. Collections: unmodifiable snapshots with `copyOf`

For collections holding immutable elements like `String` or `Integer`, modern Java usually prefers the built-in factory methods:

| Component | Pattern in compact constructor | Properties |
| --- | --- | --- |
| `List<T>` | `items = List.copyOf(items);` | Unmodifiable list, preserves source iteration order at copy time |
| `Set<T>` | `roles = Set.copyOf(roles);` | Unmodifiable set, no guaranteed specific iteration order |
| `Map<K, V>` | `values = Map.copyOf(values);` | Unmodifiable map, no guaranteed specific iteration order |

Example:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

record Settings(List<String> endpoints,
                Set<String> flags,
                Map<String, Integer> limits) {
    Settings {
        endpoints = List.copyOf(endpoints);
        flags = Set.copyOf(flags);
        limits = Map.copyOf(limits);
    }
}
~~~

When the input is a mutable collection, the `copyOf` methods store an **unmodifiable snapshot** of the elements at the moment of record creation. Adding or removing elements in the source later does not alter the list/set/map stored in the record. The default accessor returns the unmodifiable collection directly, so **no extra copy is usually needed on output**.

Important points:

- `List.copyOf`, `Set.copyOf`, and `Map.copyOf` do not allow `null` as the input or as elements (for maps, neither keys nor values). If the data model allows `null`, adopt a suitable alternative strategy.
- `List.copyOf` preserves element order per the source collection's iteration order; `Set.copyOf` and `Map.copyOf` **make no guarantees about iteration order**. Do not rely on their order when deterministic output order is needed.
- `Set.copyOf` creates a set; if the source collection contains equal duplicate elements, the result keeps only one representative element. That is **Set semantics**, not List copy behavior.
- If the collection is already a suitable unmodifiable implementation, `copyOf` **may reuse** the instance; do not rely on always getting an object with a new identity. The contract to care about is **structural unmodifiability and independence from additions/removals on a mutable source**.
- These factory methods have existed since Java 10, so they work well on Java 17+ and newer versions.

### 4.1. `List.copyOf` vs. `Collections.unmodifiableList`

This is a very common mistake:

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
source.add("B");
System.out.println(view); // [A, B]
~~~

This is an illustrative snippet needing imports for `List`, `ArrayList`, and `Collections`. `view` blocks `view.add(...)` calls, yet remains a **view wrapping the same source list**; when `source` changes, `view` reflects the change too.

In contrast:

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> snapshot = List.copyOf(source);
source.add("B");
System.out.println(snapshot); // [A]
~~~

`snapshot` is independent of additions/removals on the source list.

If storing `null` elements is mandatory, one option is `Collections.unmodifiableList(new ArrayList<>(source))`: **copy the list first**, then wrap it in an unmodifiable view. This protects the internal list structure, but **still does not deep-copy mutable elements**. Use `List.copyOf` when the contract rejects `null`, as it is simpler and communicates intent more clearly.

### 4.2. Why is `new ArrayList<>(input)` not enough?

~~~java
record NotEnough(List<String> items) {
    NotEnough {
        items = new ArrayList<>(items);
    }
}
~~~

The constructor creates an independent list, so mutating `input` does not affect the record. However, the default `items()` accessor still returns the internal `ArrayList`; callers can run `record.items().clear()` and wipe out the data. To keep a mutable list, you would also need to return a copy or protective view from the accessor. For read-only data, `List.copyOf` is usually the more concise choice.

## 5. "Unmodifiable" does not mean "deeply immutable"

`List.copyOf` makes the **list structure** disallow adding, removing, or replacing elements through the list API; it **does not turn individual elements into immutable objects**.

Suppose there is a mutable class:

~~~java
final class Member {
    private String name;

    Member(String name) { this.name = name; }
    String name() { return name; }
    void rename(String newName) { name = newName; }
}

record Group(List<Member> members) {
    Group {
        members = List.copyOf(members);
    }
}
~~~

With `Member m = new Member("An")` and `Group group = new Group(List.of(m))`, calling `m.rename("Binh")` **still causes** `group.members().get(0).name()` to return `"Binh"`. `List.copyOf` only retains the **same `Member` objects**, without freezing or cloning them.

The right solution depends on the contract:

1. **Use inherently immutable elements**, such as `String`, `Integer`, or a record composed solely of immutable components.
2. **Create an immutable snapshot for each mutable element** at the input boundary, e.g., `new MemberSnapshot(m.name())` followed by `List.copyOf(...)`. When the source `Member` changes, the snapshot does not.
3. If mutable elements must still be stored, **copy each element on both input and output** using a well-defined copy mechanism for that type. There is no automatic, general, safe deep copy for arbitrary object graphs.
4. For nested structures like `Map<String, List<String>>`, `Map.copyOf(map)` protects only the outer map; inner lists still need their own `List.copyOf` (and deeper elements must be evaluated as well).

If there is no need to store deeply mutable objects, **prefer designing components with immutable value types** from the start. This makes `equals`, `hashCode`, logging, caching, and multithreading more predictable.

## 6. Complete program: array copy, collection snapshot, and mutable elements

Save the following program to **`RecordDefensiveCopyDemo.java`**. The code uses standard Java 17 APIs and syntax, and can be compiled/run on newer JDKs without enabling preview.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class RecordDefensiveCopyDemo {
    public record Scores(int[] points) {
        public Scores {
            points = Objects.requireNonNull(points, "points").clone();
        }

        @Override
        public int[] points() {
            return points.clone();
        }

        @Override
        public boolean equals(Object obj) {
            return obj instanceof Scores other
                    && Arrays.equals(points, other.points);
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(points);
        }

        @Override
        public String toString() {
            return "Scores" + Arrays.toString(points);
        }
    }

    public record Labels(List<String> values) {
        public Labels {
            values = List.copyOf(values);
        }
    }

    static final class MutableMember {
        private String name;

        MutableMember(String name) {
            this.name = name;
        }

        String name() {
            return name;
        }

        void rename(String name) {
            this.name = name;
        }
    }

    public record ShallowGroup(List<MutableMember> members) {
        public ShallowGroup {
            members = List.copyOf(members);
        }
    }

    public record MemberSnapshot(String name) {
    }

    public record SafeGroup(List<MemberSnapshot> members) {
        public SafeGroup {
            members = List.copyOf(members);
        }
    }

    public static void main(String[] args) {
        int[] input = {2, 4};
        Scores scores = new Scores(input);
        input[0] = 99;
        int[] exposed = scores.points();
        exposed[1] = 88;
        System.out.println("Array contents: " + Arrays.toString(scores.points()));
        System.out.println("Array equals by contents: "
                + scores.equals(new Scores(new int[]{2, 4})));

        List<String> names = new ArrayList<>(List.of("api", "java"));
        Labels labels = new Labels(names);
        names.add("later");
        System.out.println("List snapshot: " + labels.values());
        try {
            labels.values().add("illegal");
        } catch (UnsupportedOperationException expected) {
            System.out.println("List mutation blocked: true");
        }

        MutableMember member = new MutableMember("An");
        ShallowGroup shallow = new ShallowGroup(List.of(member));
        SafeGroup safe = new SafeGroup(List.of(new MemberSnapshot(member.name())));
        member.rename("Binh");
        System.out.println("Mutable element: " + shallow.members().get(0).name());
        System.out.println("Snapshot element: " + safe.members().get(0).name());

        List<String> original = new ArrayList<>(List.of("x"));
        List<String> view = Collections.unmodifiableList(original);
        original.add("y");
        System.out.println("Unmodifiable view: " + view);
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac -encoding UTF-8 --release 17 RecordDefensiveCopyDemo.java
java RecordDefensiveCopyDemo
~~~

**Exact stdout (verified):**

~~~text
Array contents: [2, 4]
Array equals by contents: true
List snapshot: [api, java]
List mutation blocked: true
Mutable element: Binh
Snapshot element: An
Unmodifiable view: [x, y]
~~~

### 6.1. Analysis of each output

**`Array contents: [2, 4]`**: both mutating `input[0]` and mutating the array returned by `scores.points()` do not affect the array held inside `Scores`. The constructor and accessor create separate copies.

**`Array equals by contents: true`**: `Scores` overrides `equals` to compare array contents using `Arrays.equals`. Two records holding arrays with different references but the same integers `2, 4` are treated as equal.

**`List snapshot: [api, java]`**: after constructing `Labels`, the caller appends `"later"` to the original `names` list, yet `labels.values()` does not change.

**`List mutation blocked: true`**: `List.copyOf` returns an unmodifiable list, so `labels.values().add(...)` throws `UnsupportedOperationException`. The exception is caught in the example to continue the other checks.

**`Mutable element: Binh`**: the list inside `ShallowGroup` cannot have elements added/removed, but it references the old `MutableMember`. When `rename` is called externally, the observed value changes.

**`Snapshot element: An`**: `SafeGroup` stores an independent `MemberSnapshot` created while the name was still `"An"`. The `MemberSnapshot(String name)` record carries only an immutable `String`, so renaming the source object afterward does not affect the snapshot.

**`Unmodifiable view: [x, y]`**: `Collections.unmodifiableList(original)` is a view; appending `"y"` via `original` still shows up in the view. Blocking mutation methods on a view **is not the same as** copying the source's data.

## 7. Special note: array components and record `equals` / `hashCode`

Records are commonly chosen to represent **values**. However, with:

~~~java
record RawBytes(byte[] data) {}
~~~

Java automatically generates `equals`/`hashCode` based on the `byte[]` component. Java arrays **do not define element-wise equality** through `Object.equals`; therefore, by default, two distinct `byte[]` objects even containing identical bytes are **not considered equal**.

Even if you copy the array in the constructor and accessor but **do not** override `equals`, two records constructed from different array copies can still return `false` from `equals`. This easily causes surprises when using a record as a map key, set element, or in value assertions.

In the `Scores` program above:
- `Arrays.equals(points, other.points)` compares the **contents** of the two `int[]` arrays.
- `Arrays.hashCode(points)` generates a hash code based on the same contents, preserving the `equals/hashCode` contract.
- `Arrays.toString(points)` provides a string displaying the elements instead of the array's default identity representation.

For nested arrays with value semantics, consider `Arrays.deepEquals` and `Arrays.deepHashCode`, while also protecting inner arrays in the constructor/accessor. If elements are mutable objects, snapshot and equality semantics must be defined for the **elements** as well.

### 7.1. Preserving the record's "copy invariant"

The record specification expects that reconstructing a record from its accessors produces an equivalent value:

~~~java
Scores original = new Scores(new int[]{2, 4});
Scores copy = new Scores(original.points());
System.out.println(original.equals(copy)); // true with Scores overriding equals.
~~~

Because the `points()` accessor returns a **cloned** array, `copy` will have a different array reference than `original`. If the record used only the implicit `equals` for an `int[]` component, that comparison could return `false`. Writing content-based `equals/hashCode` as in `Scores` keeps the design aligned with the value contract.

For a `List<String>` with immutable elements, `List.copyOf` combined with the record's default `equals/hashCode` is usually simpler: `List.equals` itself already compares elements by position.

## 8. Choosing the right copy level by data structure

| Component data type | On input | On output | Remaining caveats |
| --- | --- | --- | --- |
| `int[]`, `byte[]` | `clone()` or `Arrays.copyOf` | Clone again | If value equality is needed, override `equals/hashCode` by content |
| `String[]` | Clone outer array | Clone outer array | `String` is immutable, so no need to clone elements |
| `MutableItem[]` | Clone array and snapshot/copy each item | Do not expose original mutable items | Cloning only the container is insufficient |
| `List<String>` | `List.copyOf` | Use default accessor | Source edits do not affect it; duplicates/nulls need policy |
| `Set<String>` | `Set.copyOf` | Use default accessor | Do not depend on iteration order |
| `Map<String, Integer>` | `Map.copyOf` | Use default accessor | Keys and values are already immutable |
| `List<MutableItem>` | Copy the list **and** snapshot/copy each item | Return only immutable items or re-copy | `List.copyOf` alone still retains item aliases |
| `Map<String, List<String>>` | Copy each list value, then `Map.copyOf` | Usually default accessor when all list values are unmodifiable | Copying the outer map does not copy inner lists |

**Performance consideration:** Each call to a cloning array accessor allocates a new array and copies its elements, costing roughly `O(n)` in array length. For large data or very hot call paths, consider an immutable collection built once, a read-only view API, or another design; still uphold the data safety contract. Do not optimize by returning the raw internal mutable array directly when reference leakage is a real risk.

## 9. Common mistakes and how to fix them

### Mistake A — Believing records automatically copy components

~~~java
record R(int[] numbers) {} // Does not auto-clone.
~~~

**Fix:** Declare a compact canonical constructor to clone **on input**, and a custom accessor to clone **on output**. If value-based comparison is needed, implement `equals/hashCode` consistently.

### Mistake B — Copying on only one side

~~~java
record HalfSafe(byte[] payload) {
    HalfSafe {
        payload = payload.clone(); // Protects input only.
    }
}
~~~

`new HalfSafe(data).payload()[0] = 42;` still mutates the internal array through the default accessor. **Fix:** add `public byte[] payload() { return payload.clone(); }`. Also evaluate equality if the record is used as a value.

### Mistake C — Using `Collections.unmodifiableList(source)` directly

This is a **view**, not an independent snapshot. The source can still be modified via the reference held outside.

**Fix:** prefer `List.copyOf(source)`, or `Collections.unmodifiableList(new ArrayList<>(source))` if `null` elements must be preserved per contract.

### Mistake D — Copying the list while elements remain mutable

`List.copyOf(mutableItems)` keeps the same element references. Callers can still mutate individual items even though they cannot add/remove items.

**Fix:** turn items into an immutable type or create a copy/snapshot of each item, and ensure accessors do not expose original mutable items.

### Mistake E — Calling `clone()` on multidimensional arrays and assuming a deep copy

`matrix.clone()` copies only the outer array. The `matrix[i]` entries remain shared subarrays.

**Fix:** copy the rows (and deeper if necessary) on both input and output; check for nulls and validate the data model.

### Mistake F — Leaving the null policy unspecified

`List.copyOf` / `Map.copyOf` / `Set.copyOf` reject nulls per API; `array.clone()` on null throws `NullPointerException`.

**Fix:** Explicitly define whether null is accepted, fail early, or normalize to an empty value when appropriate. Do not silently alter business rules just to avoid an exception.

### Mistake G — Overusing defensive copies everywhere

If a component is `String`, `Integer`, an immutable record, or an unmodifiable snapshot with immutable elements, copying unnecessarily can add overhead without increasing safety.

**Fix:** Identify **ownership** boundaries, container mutability, and element mutability, then copy only where needed.

## 10. Practice exercise

Write `record TaskTags(String taskId, List<String> tags)` with the requirements:

1. Reject `taskId == null`, empty `taskId` after `strip()`, or `tags == null`.
2. Normalize `taskId` with `strip()`.
3. Prevent list leakage through both constructor and accessor; reject `null` elements.
4. Declare no additional instance fields; use a compact canonical constructor.
5. Verify: adding a tag to the input list **after** creating the record does not alter `record.tags()`; modifying the returned list must fail.

**Reference solution** (file `TaskTags.java`):

~~~java
import java.util.List;
import java.util.Objects;

public record TaskTags(String taskId, List<String> tags) {
    public TaskTags {
        taskId = Objects.requireNonNull(taskId, "taskId").strip();
        if (taskId.isEmpty()) {
            throw new IllegalArgumentException("taskId is blank");
        }
        tags = List.copyOf(tags);
    }
}
~~~

Explanation:
- `Objects.requireNonNull(...)` + `strip()` + emptiness check ensures a valid task ID.
- `List.copyOf(tags)` both creates an unmodifiable snapshot and rejects a `null` list or `null` elements. The default `tags()` accessor suffices because the list structure cannot be mutated.
- `String` is immutable so `taskId` needs no separate copy; tags are also `String`, so there is no deep element leakage.

Try inside a method after importing `ArrayList` and `List`:

~~~java
List<String> source = new ArrayList<>(List.of("backend"));
TaskTags record = new TaskTags("  T-1  ", source);
source.add("urgent");
System.out.println(record.taskId()); // T-1
System.out.println(record.tags());   // [backend]
~~~

For an extension exercise, replace `List<String>` with `List<MutableTask>` and determine how to create an **immutable snapshot** for each task; merely using `List.copyOf` is no longer enough.

## 11. Takeaways for safe record design

- **Records are only shallowly immutable:** `final` component fields do not make mutable arrays or collections automatically immutable.
- **Arrays:** copy on input and on output; for array components with value semantics, consider `Arrays.equals` and `Arrays.hashCode` to preserve equality/invariants.
- **Collections:** use `List.copyOf`, `Set.copyOf`, `Map.copyOf` for unmodifiable snapshots, while understanding `null` rules, ordering, and potential instance reuse.
- **Do not confuse a view with a copy:** `Collections.unmodifiableList(source)` still reflects edits to `source`.
- **Do not confuse unmodifiable with deeply immutable:** mutable elements and nested containers can still change.
- **Choose the right copy level:** snapshot data in the constructor, avoid returning internal mutable references, and prefer immutable component types when a stable value contract is needed.

**Official documentation:**
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395) — record semantics and standard feature status.
- [Java SE 17 — `java.lang.Record`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html) — shallowly immutable records, canonical constructor/accessor, defensive copying, and invariants.
- [Java SE 21 — `List.copyOf`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)) — snapshot, unmodifiable list, mutable elements, and null handling.
- [Java SE 21 — `Set.copyOf`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)) and [`Map.copyOf`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)) — set/map copy semantics.
- [Java SE 21 — `Arrays`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html) — `equals`, `hashCode`, `deepEquals`, and `copyOf`.
- [Java SE 21 — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)) — unmodifiable view characteristics.