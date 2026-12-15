# Defensive Copying at Object Input — Read-Only Data Design (Java 10+)

## 1. The Problem to Solve

**Defensive copying** when receiving input data means creating a representation independent of subsequent changes from the caller before storing it in an object's internal state. It is especially important when a constructor, static factory, builder, or method stores a reference to a collection, array, or object with mutable state.

Example of an unsafe design:

```java
final class Team {
    private final java.util.List<String> names;

    Team(java.util.List<String> input) {
        this.names = input;
    }

    java.util.List<String> names() {
        return names;
    }
}
```

When the caller executes:

```java
var input = new java.util.ArrayList<String>(
        java.util.List.of("An", "Binh"));
var team = new Team(input);

input.add("Chi");
System.out.println(team.names()); // [An, Binh, Chi]
```

`Team` never received an update command, yet its internal data changed. Because the constructor stored the **reference** of the list instead of storing a **snapshot**, the caller and the object both point to the same mutable list. `private` and `final` cannot stop the caller from modifying an object for which they still hold an alias.

In Java 10+, for a list containing no `null` and immutable elements such as `String`, you can design it as:

```java
final class SafeTeam {
    private final java.util.List<String> names;

    SafeTeam(java.util.Collection<String> input) {
        this.names = java.util.List.copyOf(input);
    }

    java.util.List<String> names() {
        return names;
    }
}
```

`List.copyOf` returns an unmodifiable list preserving elements in the iteration order of the input at the time of the call. Subsequent structural modifications to the input do not change the internal list. With immutable `String` elements, having the getter return that list also creates no path to mutate the data.

**Core rule:** copy **right at the input boundary** when an object needs to own a stable state, but do not confuse copying a collection with deep-copying every element object.

This lesson belongs to the **Read-Only Data Design** topic and uses only Java knowledge that still applies today. `List.copyOf`, `Set.copyOf`, and `Map.copyOf` have been available since Java 10; the standalone program is verified with Java 17+.

## 2. Learning Outcomes

After studying this lesson, you can:

- Recognize risks from aliases to mutable input.
- Distinguish `private final`, unmodifiable collections, immutable elements, and deep immutability.
- Properly use `List.copyOf`, `Set.copyOf`, and `Map.copyOf` in constructors.
- Distinguish an unmodifiable **view** from an independent **snapshot**.
- Explain why `List.copyOf(List<MutableItem>)` can still observe changes inside elements.
- Create defensive copies of arrays and nested data.
- Write record compact constructors and accessors so that mutable arrays are not exposed.
- Validate input against the exact snapshot that will be stored.
- Evaluate `null`, duplicates, iteration order, mutability, concurrency, and copying cost.
- Write tests proving the caller cannot affect the object after creation.

## 3. Aliasing Mechanism: Copying a Reference Is Different from Copying Data

Assigning a reference variable does not create a copy:

```java
var original = new java.util.ArrayList<String>();
original.add("A");

var alias = original;
alias.add("B");

System.out.println(original); // [A, B]
System.out.println(alias == original); // true
```

If a constructor writes `this.items = input`, both references point to the same list. Even though the field is `private final List<String>`, the caller can still call `input.add(...)` or `input.set(...)`.

Model:

```text
Caller                                 Internal object

input ──────────┐
                ▼
           [Mutable List] ◄─────────── this.items
                ▲
input.add("X") ─┘

No copy: the state read through this.items changes.
```

With defensive copying:

```text
Caller                                 Internal object

input ──► [Mutable List]               this.items ──► [Unmodifiable List]
                  │                                      ▲
                  └──── copy at initialization ──────────┘

Modifying input after copying does not change the element set of this.items.
```

The second diagram illustrates **two structurally independent sets of elements**; it does not promise that `copyOf` always creates a new list instance in every case. If the input is already a suitable unmodifiable list, the JDK may reuse that same instance while still satisfying the contract.

## 4. `List.copyOf`: Common Constructor Pattern

```java
final class Options {
    private final java.util.List<String> values;

    Options(java.util.Collection<String> input) {
        this.values = java.util.List.copyOf(input);
    }

    java.util.List<String> values() {
        return values;
    }
}
```

### Contracts to Remember

- The copy is an **unmodifiable list**: `add`, `remove`, `set`, and equivalent mutators are unsupported.
- Element order follows the **iteration order** of the passed-in collection.
- The list still **preserves duplicate elements**.
- Both the input and every element **must not be `null`**; if violated, `List.copyOf` throws `NullPointerException`.
- Modifying elements in the input list after the call does not change the result in terms of **membership/element reference at each position**.
- If an element is a mutable object, modifying **the state of the object itself** through another alias can still show up in the resulting list.
- Do not check `result instanceof ArrayList` or instance identity equality as an API contract.

Example:

```java
var source = new java.util.ArrayList<String>(
        java.util.List.of("C", "A", "C"));
var snapshot = java.util.List.copyOf(source);

source.add("B");

System.out.println(source);   // [C, A, C, B]
System.out.println(snapshot); // [C, A, C]
```

If the source is a `HashSet`, `List.copyOf(source)` only preserves **whatever iteration order the source provides**; it does not sort automatically. If you want A–Z output, sort intentionally before storing.

## 5. Why `Collections.unmodifiableList(input)` Is Not Equivalent to a Snapshot

`Collections.unmodifiableList(input)` returns a **view that disallows modification through the view**, not a list independent of the backing list.

```java
var source = new java.util.ArrayList<String>(
        java.util.List.of("A"));
var view = java.util.Collections.unmodifiableList(source);

source.add("B");
System.out.println(view); // [A, B]
```

`view.add("C")` is blocked, while `source.add("B")` still succeeds. If a constructor only wraps a source held by the caller, changes to the input still affect the state read through the object.

To take a snapshot while intentionally keeping `null`:

```java
var copy = new java.util.ArrayList<String>(input);
java.util.List<String> snapshot =
        java.util.Collections.unmodifiableList(copy);
```

**Condition:** do not expose the `copy` reference after wrapping. If the backing copy is exposed through another getter or field, anyone holding that alias can still modify it.

Comparison table:

| Requirement | Approach | Limitation |
| --- | --- | --- |
| Non-null List snapshot | `List.copyOf(input)` | Does not deep-copy mutable elements |
| List snapshot that may contain null | `Collections.unmodifiableList(new ArrayList<>(input))` | Does not deep-copy elements |
| Only need a new mutable list | `new ArrayList<>(input)` | Callers of the getter must be controlled |
| Live view reflecting backing changes | `Collections.unmodifiableList(input)` | **Does not sever the source alias** |
| Deep snapshot data | Copy/convert each element and nested collection | Copy semantics must be defined per data type |

Do not use a live view just because its name contains `unmodifiable`. Only choose a view when the API **intentionally** lets clients see updates from the source without granting write permission through the view.

## 6. `Set.copyOf` and `Map.copyOf` at the Boundary

### 6.1. `Set.copyOf` Can Drop Duplicates

```java
var input = java.util.List.of("A", "B", "A");
var unique = java.util.Set.copyOf(input);

System.out.println(unique.size());        // 2
System.out.println(unique.contains("A")); // true
```

`Set.copyOf` snapshots the set of members, returns an unmodifiable set, and rejects `null` elements. If the input is a `List`, elements equal according to `equals` are deduplicated; when multiple equal objects have different payloads, **an arbitrary representative** is retained, with no guarantee of keeping the first element. Set iteration order is not guaranteed.

Only use `Set.copyOf` if the business logic genuinely requires a **set of unique values**. If you need to preserve item order and multiplicity, choose `List.copyOf`.

### 6.2. `Map.copyOf` Preserves Mappings but Not Iteration Order

```java
var source = new java.util.HashMap<String, Integer>();
source.put("A", 1);
source.put("B", 2);

var fixed = java.util.Map.copyOf(source);
source.put("C", 3);

System.out.println(fixed.size());           // 2
System.out.println(fixed.containsKey("C")); // false
```

`Map.copyOf`:

- Returns a map that disallows adding/removing/replacing mappings through the result's API.
- Preserves mappings at the time of copying; later changes to source mappings do not affect the resulting map's mappings.
- **Disallows `null` as a key or value.**
- **Does not guarantee iteration order**, even when the source is a `LinkedHashMap` or `TreeMap`.
- Does not deep-clone key/value objects.

If you need a snapshot that preserves insertion order, you can create `new LinkedHashMap<>(source)` and wrap it with `Collections.unmodifiableMap(...)` over an unexposed backing copy. If you need a sorted map, copy into a `TreeMap` with an appropriate comparator and wrap with `Collections.unmodifiableSortedMap(...)`.

### 6.3. Do Not Change the Collection Type Just to Be “More Immutable”

`List.copyOf` preserves order and duplicate elements; `Set.copyOf` removes duplicates; `Map.copyOf` preserves key-value entries. **They are not three interchangeable APIs.** The data type should reflect the object's contract.

## 7. Biggest Limitation: `copyOf` Is a Shallow Copy

Suppose there is a mutable bean:

```java
final class Member {
    private String name;

    Member(String name) {
        this.name = name;
    }

    String name() { return name; }
    void rename(String value) { name = value; }
}
```

When copying the list:

```java
var member = new Member("An");
var source = java.util.List.of(member);
var snapshot = java.util.List.copyOf(source);

member.rename("Anh");
System.out.println(snapshot.get(0).name()); // Anh
```

The list's membership did not change (still the single `member` reference), but **the state of the `member` object** changed. Disallowing `set` on the list does nothing to forbid `member.rename`.

Distinguish three layers:

1. **`final` variable:** the variable/field reference cannot be reassigned.
2. **Unmodifiable collection:** the collection structure cannot be modified through the returned reference.
3. **Deep immutable object graph:** no reference path can alter the observable data of the entire structure.

`List.copyOf` achieves layer 2; if the elements are immutable, it can satisfy layer 3 for that data region, but this is **not automatically true** for every `T`.

### Very Short Example with `StringBuilder`

```java
var builder = new StringBuilder("A");
var list = java.util.List.of(builder);

builder.append("B");
System.out.println(list.get(0).toString()); // AB
```

Even `List.of` does not freeze `StringBuilder`. Similarly, `Map.copyOf` still shares mutable keys/values, and `Set.copyOf` still shares mutable element objects.

## 8. Copying Each Element into an Immutable Value Object

A more reliable approach when the caller passes mutable entities is **projection** into the data the object needs to hold.

```java
record MemberInfo(String name) {}

final class Directory {
    private final java.util.List<MemberInfo> members;

    Directory(java.util.List<Member> input) {
        var copy = new java.util.ArrayList<MemberInfo>();
        for (var member : input) {
            copy.add(new MemberInfo(member.name()));
        }
        members = java.util.List.copyOf(copy);
    }

    java.util.List<MemberInfo> members() {
        return members;
    }
}
```

These are two illustrative declarations using the `Member` class from section 7. When `member.rename("Anh")` is called after the constructor:

- The input still holds the mutable `Member` with the new name.
- `Directory` only holds newly created `MemberInfo` instances with immutable `String` values, so the old snapshot names remain stable.
- `List.copyOf` blocks modifying the collection through the getter.

**Do not just write `List.copyOf(input)` if the goal is a value snapshot of each entity.** Identify which fields form the data to be copied and convert them into an immutable DTO/record or use an appropriate copy constructor.

**A `record` is not necessarily deeply immutable:** if a component is an array, a mutable bean, or a `List<MutableItem>`, the default record still holds a reference to that component. Appropriate copying is needed in the constructor/accessor.

## 9. Maps Whose Values Are Lists: Copy Layer by Layer

Suppose an object receives `Map<String,List<String>>`:

```java
var tags = new java.util.ArrayList<String>(
        java.util.List.of("read"));
var source = new java.util.HashMap<String, java.util.List<String>>();
source.put("admin", tags);

var onlyOuter = java.util.Map.copyOf(source);
tags.add("write");

System.out.println(onlyOuter.get("admin")); // [read, write]
```

`Map.copyOf` severed the alias of the **outer map**, but the inner value is still a reference to the `tags` list. The caller can mutate the observable state of the value.

Two-layer copy pattern:

```java
static java.util.Map<String, java.util.List<String>> copyRules(
        java.util.Map<String, ? extends java.util.Collection<String>> input) {

    java.util.Objects.requireNonNull(input, "input");
    var result = new java.util.HashMap<String, java.util.List<String>>();

    for (var entry : input.entrySet()) {
        var key = java.util.Objects.requireNonNull(entry.getKey());
        var values = java.util.List.copyOf(
                java.util.Objects.requireNonNull(entry.getValue()));
        result.put(key, values);
    }

    return java.util.Map.copyOf(result);
}
```

This is an illustrative method placed in a Java class. With immutable `String` keys and elements:

- The outer layer is an unmodifiable map.
- Each value is a separate unmodifiable list, not reflecting structural changes to the source list.
- There are no references to any mutable list in the returned structure.

If the value is a mutable `List<Member>`, each `Member` still needs to be copied/converted. If insertion order of the map is needed, do not use `Map.copyOf` to preserve order; instead use a `LinkedHashMap` copy after copying each value, wrap with `Collections.unmodifiableMap`, and do not expose the backing map.

### Distinguishing Shallow, Two-Layer, and Deep Copy

- `Map.copyOf(input)`: snapshots outer mappings.
- `Map.copyOf(mapWithListCopies)`: snapshots outer mappings **and** value list structures.
- Copying each immutable element of the value lists: a snapshot deep enough for the data region you want to protect.

“Deep copy” must be evaluated against the **object graph and business goal**, not merely by counting `copyOf` layers.

## 10. Arrays: Must Be Copied Both Inbound **and** Outbound

Java arrays allow element modification if the caller has a reference. For `byte[]`, `int[]`, `String[]`, and other arrays, `final` does not make the array contents immutable.

Buggy example:

```java
final class UnsafePacket {
    private final byte[] bytes;

    UnsafePacket(byte[] input) {
        bytes = input; // Inbound alias
    }

    byte[] bytes() {
        return bytes; // Outbound alias
    }
}
```

Proper fix for a one-dimensional primitive array:

```java
final class Packet {
    private final byte[] bytes;

    Packet(byte[] input) {
        bytes = java.util.Objects.requireNonNull(input).clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }
}
```

The two classes above are illustrative only. In the constructor, `clone` severs the alias to the caller's array; in the getter, `clone` prevents the caller from modifying the internal array.

`java.util.Arrays.copyOf(input, input.length)` also creates a new array. For `int[][]`, each row must also be copied if a two-dimensional deep snapshot is needed:

```java
static int[][] copyMatrix(int[][] input) {
    var copy = new int[input.length][];
    for (var i = 0; i < input.length; i++) {
        copy[i] = java.util.Objects.requireNonNull(input[i]).clone();
    }
    return copy;
}
```

This pattern assumes the outer array is non-null and rows are non-null; add `Objects.requireNonNull(input)` if you want an explicit fail-fast check. For `Member[][]`, cloning each row does **not** automatically clone mutable `Member` objects.

## 11. Records: Defensive Compact Constructors and Accessors

Records have been available since Java 16 and are valid in Java 17+ examples, yet a record with a mutable component is **not automatically deeply immutable**.

### Unsafe Approach

```java
record UnsafePacket(byte[] bytes) {}
```

The default constructor keeps a reference to the array; the default `bytes()` accessor also returns that reference. Both the caller passing the input and the caller receiving the array from the getter can modify its contents.

### Safer Approach for `byte[]`

```java
record SafePacket(byte[] bytes) {
    public SafePacket {
        bytes = java.util.Objects.requireNonNull(bytes).clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Technique:

- In the **compact constructor**, reassign the `bytes` parameter to a copy. After the constructor body runs, Java assigns that parameter's value to the record field.
- The custom accessor returns a copy so the array field is not exposed.
- For a one-dimensional primitive array, cloning is sufficient for element data.
- Because a copy is created and returned each time, tests should compare **contents**; do not use `==` as the criterion for data correctness.

Record with `List<String>`:

```java
record Tags(java.util.List<String> values) {
    public Tags {
        values = java.util.List.copyOf(values);
    }
}
```

When `String` is immutable and the list is already unmodifiable, the default accessor returns the list without exposing a mutable collection. Conversely, `record Members(List<Member> values)` still needs to address mutable elements.

## 12. Validate the Exact Snapshot Before Storing

Read-only objects often have invariants, for example “the list of names is non-empty and contains no blank names.”

Fragile pattern:

```java
for (var name : input) {
    if (name.isBlank()) throw new IllegalArgumentException();
}
this.names = java.util.List.copyOf(input);
```

If `input` is mutable and can change between validation and copying, the validated data is not necessarily the data that ends up stored.

Better pattern:

```java
var snapshot = java.util.List.copyOf(input);
for (var name : snapshot) {
    if (name.isBlank()) {
        throw new IllegalArgumentException("blank name");
    }
}
this.names = snapshot;
```

Benefit: validation runs on **the exact snapshot** that will be assigned to the field. If the snapshot contains a null element, `List.copyOf` fails fast before the loop.

**Very important limitation:** If another thread is modifying the source collection **while `copyOf` is executing**, the copy operation is not automatically atomic or transactional. The design must ensure the source stays stable during copying or have an appropriate synchronization mechanism.

In addition, avoid publishing `this` from the constructor before invariants are established (such as registering a callback that calls back into the object or starting a thread that might read the object too early).

## 13. Builders, Static Factories, and Methods: Where to Copy?

### 13.1. Static Factory

```java
static SafeTeam fromNames(java.util.Collection<String> names) {
    return new SafeTeam(names);
}
```

If `SafeTeam` already copies in its constructor, the factory does not need to add an unconditional extra copy. Each data-ingestion boundary only needs one clear ownership design.

### 13.2. A Builder That Can Still Be Modified After `build()`

Suppose:

```java
var builder = new ExampleBuilder();
builder.add("A");
var first = builder.build();
builder.add("B");
var second = builder.build();
```

This is an **illustration of an undefined builder API**, not a standalone runnable program. If `first` is an immutable snapshot, it must not change automatically when the builder adds `B`. Either `build()` or the constructor of the resulting object must capture the builder's state at the appropriate time.

### 13.3. Methods That Only Process Without Storing a Reference

If a method only iterates over the input, computes a sum, and returns a number, it may not need a defensive copy. Copying every collection unnecessarily causes memory and CPU overhead.

Copy when an object **retains data long-term** or needs a point-in-time consistent snapshot, not merely because an API accepts a `List`.

### 13.4. Should a Field Be Returned Directly?

- A `List<String>` field from `List.copyOf`: can usually be returned directly.
- A `List<Member>` field with mutable elements: returning an unmodifiable list **still lets the caller reach `Member`**; consider a snapshot projection on output.
- A `byte[]` field: return a clone or a genuinely immutable representation.
- A mutable map field: the getter can return an immutable snapshot or provide a controlled API instead of exposing the backing map.

Defensive copying is **both an inbound and outbound design**, not a single statement in the constructor.

## 14. Concurrency and Copying Cost

**Defensive copying does not mean auto-thread-safe.** `List.copyOf` can help prevent later membership changes, but it does not synchronize mutable element objects. `Collections.unmodifiableList(input)` is a live view, so if the backing list is modified concurrently, reading/iterating requires proper coordination.

Factors when choosing how to copy:

- **Size:** copying large collections takes time and memory; evaluate the real isolation requirement.
- **Timing:** when a snapshot is needed, creating it once at the boundary is usually easier to reason about than scattered copies.
- **Depth:** copying an entire object graph can be expensive; prefer immutable value objects with the needed fields.
- **Concurrent sources:** guarantee a stable source contract or synchronize during snapshotting.
- **Keys used in Map/Set:** if a key/element has `equals/hashCode` based on mutable fields, changing those fields can break lookup assumptions after copying.
- **Code readability:** `List.copyOf(input)` is clearer than a convoluted conversion chain when its contract fits.

`final`, `record`, and unmodifiable wrappers are no substitute for a plan covering ownership, defensive copying, invariants, and concurrency.

## 15. Standalone Java 17+ Program Verifying Aliasing and Defense

Create the file **`DefensiveCopyInputDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class DefensiveCopyInputDemo {
    static final class LeakyTeam {
        private final List<String> names;

        LeakyTeam(List<String> input) {
            names = input;
        }

        List<String> names() {
            return names;
        }
    }

    static final class ViewTeam {
        private final List<String> names;

        ViewTeam(List<String> input) {
            names = Collections.unmodifiableList(input);
        }

        List<String> names() {
            return names;
        }
    }

    static final class SafeTeam {
        private final List<String> names;

        SafeTeam(Collection<String> input) {
            var snapshot = List.copyOf(input);
            for (var name : snapshot) {
                if (name.isBlank()) {
                    throw new IllegalArgumentException("blank name");
                }
            }
            names = snapshot;
        }

        List<String> names() {
            return names;
        }
    }

    static final class MutableMember {
        private String name;

        MutableMember(String name) {
            this.name = Objects.requireNonNull(name);
        }

        String name() {
            return name;
        }

        void rename(String newName) {
            name = Objects.requireNonNull(newName);
        }
    }

    record MemberInfo(String name) {
        MemberInfo {
            Objects.requireNonNull(name);
        }
    }

    static final class Directory {
        private final List<MemberInfo> members;

        Directory(List<MutableMember> input) {
            var snapshot = new ArrayList<MemberInfo>();
            for (var member : input) {
                snapshot.add(new MemberInfo(member.name()));
            }
            members = List.copyOf(snapshot);
        }

        List<MemberInfo> members() {
            return members;
        }
    }

    record Packet(byte[] bytes) {
        public Packet {
            bytes = Objects.requireNonNull(bytes).clone();
        }

        @Override
        public byte[] bytes() {
            return bytes.clone();
        }
    }

    static final class NestedRules {
        private final Map<String, List<String>> permissions;

        NestedRules(Map<String, List<String>> source) {
            var copy = new LinkedHashMap<String, List<String>>();
            for (var entry : source.entrySet()) {
                copy.put(Objects.requireNonNull(entry.getKey()),
                        List.copyOf(entry.getValue()));
            }
            permissions = Collections.unmodifiableMap(copy);
        }

        Map<String, List<String>> permissions() {
            return permissions;
        }
    }

    public static void main(String[] args) {
        var input = new ArrayList<String>(List.of("An", "Binh"));
        var leaky = new LeakyTeam(input);
        var live = new ViewTeam(input);
        var safe = new SafeTeam(input);

        input.add("Chi");
        System.out.println("leaky=" + leaky.names());
        System.out.println("live=" + live.names());
        System.out.println("safe=" + safe.names());

        try {
            safe.names().add("Du");
        } catch (UnsupportedOperationException expected) {
            System.out.println("safeAddBlocked=true");
        }

        var mutable = new MutableMember("An");
        var members = new ArrayList<MutableMember>();
        members.add(mutable);
        var shallow = List.copyOf(members);
        var directory = new Directory(members);
        mutable.rename("Anh");
        System.out.println("shallowMember=" + shallow.get(0).name());
        System.out.println("snapshotMember=" + directory.members().get(0).name());

        var originalBytes = new byte[] {1, 2, 3};
        var packet = new Packet(originalBytes);
        originalBytes[0] = 9;
        var leakedGetterCopy = packet.bytes();
        leakedGetterCopy[1] = 8;
        System.out.println("packet=" + Arrays.toString(packet.bytes()));

        var tags = new ArrayList<String>(List.of("read"));
        var sourceRules = new LinkedHashMap<String, List<String>>();
        sourceRules.put("admin", tags);
        var shallowRules = Map.copyOf(sourceRules);
        var nestedRules = new NestedRules(sourceRules);

        tags.add("write");
        sourceRules.put("guest", new ArrayList<>(List.of("view")));
        System.out.println("outerOnly=" + shallowRules.get("admin"));
        System.out.println("nested=" + nestedRules.permissions().get("admin"));
        System.out.println("nestedHasGuest="
                + nestedRules.permissions().containsKey("guest"));

        var repeated = List.of("A", "B", "A");
        System.out.println("listSize=" + List.copyOf(repeated).size());
        System.out.println("setSize=" + Set.copyOf(repeated).size());

        var nullable = new ArrayList<String>(
                Arrays.asList("A", null));
        try {
            new SafeTeam(nullable);
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }

        var mapWithNull = new HashMap<String, String>();
        mapWithNull.put("A", null);
        try {
            Map.copyOf(mapWithNull);
        } catch (NullPointerException expected) {
            System.out.println("mapNullRejected=true");
        }

        var nullableSnapshot = Collections.unmodifiableList(
                new ArrayList<>(nullable));
        nullable.add("B");
        System.out.println("nullableSnapshot=" + nullableSnapshot);
        System.out.println("nullableInputSize=" + nullable.size());
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 DefensiveCopyInputDemo.java
java DefensiveCopyInputDemo
```

**Exact expected stdout:**

```text
leaky=[An, Binh, Chi]
live=[An, Binh, Chi]
safe=[An, Binh]
safeAddBlocked=true
shallowMember=Anh
snapshotMember=An
packet=[1, 2, 3]
outerOnly=[read, write]
nested=[read]
nestedHasGuest=false
listSize=3
setSize=2
nullRejected=true
mapNullRejected=true
nullableSnapshot=[A, null]
nullableInputSize=3
```

The results show:

1. `LeakyTeam` holds a direct alias; `ViewTeam` only creates a live unmodifiable view. When the caller adds `Chi`, both reflect the new element.
2. `SafeTeam` copies the input right in the constructor, so it keeps the two initial names; the returned list blocks `add`.
3. `Directory` converts each mutable `Member` into an immutable `MemberInfo`, so it does not see the subsequent `rename`; `shallow` still does.
4. `Packet` clones on input and in the accessor; both changes to the caller's arrays do not affect the internal array.
5. `Map.copyOf` only copies outer mappings; `NestedRules` also copies the value lists, so it does not see `write` or the `guest` key added to the source.
6. `List.copyOf` preserves duplicates, while `Set.copyOf` removes duplicates; both reject null according to contract.
7. When `null` is required, wrapping `new ArrayList<>(nullable)` creates a suitable snapshot without relying on `List.copyOf`.

No output depends on the unguaranteed iteration order of `Map.copyOf` or `Set.copyOf`.

## 16. Common Design Mistakes and Fixes

### Mistake A: `private final` Is Interpreted as “Immutable Data”

```java
private final List<String> values;
values = input; // Still a mutable list held by the caller
```

**Fix:** copy the input; `final` only fixes the field reference—it does not copy automatically and does not make the referenced object immutable.

### Mistake B: An Unmodifiable Wrapper Is Interpreted as a Snapshot

```java
var view = Collections.unmodifiableList(input);
input.add("A"); // view still sees "A"
```

**Fix:** use `List.copyOf(input)` if the contract disallows null; if null is needed, copy into an `ArrayList` and wrap that copy.

### Mistake C: Copying in the Getter, Not at Input

If the constructor stores the original input and the getter later calls `List.copyOf(field)`, caller mutations before the getter call have already affected the field. Copying on **input** prevents future interference right when the object is created.

### Mistake D: Forgetting Mutable Elements

`List.copyOf(List.of(new StringBuilder("A")))` still allows calling `append` on that `StringBuilder`. **Fix:** use an immutable projection or copy each element.

### Mistake E: Forgetting Nested Collections

`Map.copyOf(mapOfMutableLists)` does not make the value lists immutable. **Fix:** copy each value and then create an unmodifiable outer map.

### Mistake F: Record Containing `byte[]` Without Defense

By default, a record keeps and returns the reference through its accessor. **Fix:** copy the array in the compact constructor and copy the array on output in the accessor.

### Mistake G: Switching from List to Set Drops Duplicates

`Set.copyOf(List.of("A","A"))` has size 1. Choose the collection type that matches the business logic rather than going solely by the `copyOf` method name.

### Mistake H: Forgetting `null` and Ordering

`List/Set/Map.copyOf` reject null at their specified positions. `Set.copyOf` and `Map.copyOf` do not guarantee iteration order. Do not silently filter out null or rely on order without a business rule.

### Mistake I: Validating Input and Copying at Different Times

Validating input data and then reading changing input when storing. **Fix:** snapshot first, validate the snapshot, assign the snapshot; also control whether the source can be modified during copying.

### Mistake J: Concluding “Already Copied, So Thread-Safe”

No. If mutable element objects remain shared or the source is modified concurrently while copying, thread safety is not guaranteed. **Fix:** design immutable data, safe publication, and proper coordination mechanisms.

## 17. Review Checklist

Before accepting input into a read-only object:

1. Does the object retain the data long-term, or does the method just read it and return immediately?
2. Does the caller still hold a reference and can it modify the input?
3. If copying, do you need a membership snapshot or a full value snapshot?
4. Is the primary data type a List, Set, Map, array, or nested object graph?
5. Is it necessary to preserve encounter order, sorted order, or duplicates?
6. Is `null` present and does it carry business meaning?
7. Are the elements immutable values or mutable beans/arrays?
8. With a map, are the values nested collections?
9. Does the constructor validate **the exact snapshot** that will be stored?
10. Does any getter expose mutable state after the input has been protected?
11. Can the builder continue to be modified after `build()`?
12. Can concurrent threads modify the source while copying?
13. Does a test modify the input **after** creating the object and check the state?
14. Does a test modify a mutable element via another alias and modify an array received from the getter?
15. If copying is expensive, can an immutable value object be designed to reduce cost?

You do not need to copy unconditionally if the input is already genuinely immutable with a clear ownership contract. The goal is to **prevent unauthorized changes across the object boundary**, not to create as many copies as possible.

## 18. Self-Check Exercises

**Question 1.** What risk remains in a constructor with `this.values = input;` when the caller can call `input.add(...)`?

**Question 2.** How does `Collections.unmodifiableList(input)` differ from `List.copyOf(input)` if the caller still holds `input`?

**Question 3.** When a list contains `String` values and no `null`, which copy approach is appropriate for creating an immutable snapshot?

**Question 4.** What are the respective sizes of `List.copyOf(List.of("A","A","B"))` and `Set.copyOf(List.of("A","A","B"))`?

**Question 5.** Why might `Map.copyOf(Map<String,List<String>>)` be insufficient to protect a permission configuration?

**Question 6.** With `record Packet(byte[] data) {}`, through which paths can a caller change the record's data?

**Question 7.** To snapshot a list with valid `null` elements while disallowing modification through a getter, which structure should you choose?

**Question 8.** Does `List.copyOf` always create a new list instance?

**Question 9.** Why should you validate the snapshot rather than validating the input and then copying?

**Question 10.** Does `List.copyOf(List<Member>)` make `Member` immutable?

**Question 11.** When a method only computes a list's length and returns `int` without storing the input, is copying strictly necessary?

**Question 12.** A constructor cloned `byte[]`, but the getter returns the `byte[]` field directly. What risk remains?

**Answers:**

1. The caller and the object still hold aliases to the same mutable list, so modifying `input` changes the observable state of the object.
2. The wrapper is a live view; `List.copyOf` is a membership snapshot that disallows modification by contract.
3. `List.copyOf(input)`; if further validation is needed, validate the exact result to be stored.
4. List size is 3, Set size is 2 because elements equal according to `equals` are merged.
5. The outer map cannot be modified, but the value lists can still be modified through another reference; each value list must be copied.
6. Modifying the array passed in after creation and modifying the array returned by the default accessor. Copying is needed in both directions.
7. `Collections.unmodifiableList(new ArrayList<>(input))`, without exposing the backing copy.
8. No. If the input is already a suitable unmodifiable list, the JDK may reuse the instance.
9. So that the validated data and the stored data are the exact same snapshot; concurrency must still be controlled while copying the source.
10. No. A list snapshot only holds element references; mutable members can still change.
11. Not mandatory; it depends on whether a snapshot and ownership boundary are needed.
12. The caller can mutate the internal field through the getter reference; return a clone or an immutable representation.

## 19. Key Takeaways and Current Java Documentation

- Defensive copying at the **input boundary** prevents an object from being altered through an alias to mutable input.
- `List.copyOf`, `Set.copyOf`, and `Map.copyOf` have been available since Java 10 and remain in use in modern Java.
- `Collections.unmodifiableList(input)` is a **view**, not an independent snapshot.
- The `copyOf` factories protect **collection structures/mappings**, and **do not deep-copy mutable elements**.
- If elements or nested values are mutable, convert them into immutable values and copy each necessary layer.
- Arrays and records containing arrays need **copying in both the constructor and getter**.
- Taking a snapshot first and then validating the snapshot generally protects invariants better than validating input and copying afterward.
- Defensive copying does **not** automatically produce an atomic snapshot while the input is concurrently modified; an appropriate concurrency contract is required.

Official sources:

1. [Java SE 27 — List.copyOf and Unmodifiable Lists](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): element order, null, snapshots, and unmodifiability.
2. [Java SE 27 — Set.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): duplicate elements, representative element, null, and unordered sets.
3. [Java SE 27 — Map.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): mapping snapshots, null, and unguaranteed iteration order.
4. [Java SE 27 — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): live view over a backing list.
5. [Java SE 27 — Record](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html): records do not automatically clone mutable components.
6. [Java SE 27 — Arrays.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html): array copying.
