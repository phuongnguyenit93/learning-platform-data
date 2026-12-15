# Behavior When Element Objects Remain Modifiable Inside a Read-Only Collection (Java 10+)

## 1. Key Point: Unmodifiable Collection ≠ Immutable Objects Inside

In Java, collections commonly called "read-only" or more accurately **unmodifiable collections** can block operations that alter the collection's structure or element references through its API: adding, removing, replacing a reference at an index, or updating a mapping. However, if an element inside is a **mutable object**, changing **the state of that object itself** can still occur.

```java
class Member {
    String name;
    Member(String name) { this.name = name; }
}

var member = new Member("An");
var members = java.util.List.of(member);

member.name = "Anh";                       // Valid: mutates the Member object
System.out.println(members.get(0).name);   // Anh
// members.add(new Member("Binh"));         // UnsupportedOperationException
// members.set(0, new Member("Chi"));       // UnsupportedOperationException
```

This is an illustrative snippet in a context where the `Member` class can be declared. The list still holds only one element reference, but **the referenced object has changed its name**.

**Takeaway to remember:** *cannot modify the list* does not mean *cannot modify the objects the list contains*. This rule applies to `List.of`, `List.copyOf`, `Set.of`, `Map.of`, unmodifiable collectors, and `Collections.unmodifiable...` views whenever elements/values are modifiable. This remains the behavior of modern Java, not outdated knowledge.

After this lesson, you will distinguish the layers of mutability, understand the role of aliases/references, compare snapshots and live views, evaluate the impact on `equals/hashCode`, know how to build safer APIs, and verify everything with a Java 17+ program.

## 2. Three Layers of "Unchangeability" to Distinguish

For a single list variable, separate three questions:

1. **Can the variable be reassigned?** For example, `final var names = ...` forbids `names = otherList`, but does not automatically freeze the pointed-to object.
2. **Can the collection be modified through this reference?** `List.of(...)`, `List.copyOf(...)`, and `Collections.unmodifiableList(...)` block `add`, `remove`, `set`, `clear`, and equivalent mutating operations through the returned interface.
3. **Can an element object be modified?** If an element is a `Member` with a `rename` method or writable field, calling `list.get(0).rename("...")` acts directly on the element, not as a structural collection modification call.

| Scenario | Reassign variable name | Add/remove/replace elements in list | Mutate element state |
| --- | --- | --- | --- |
| `var list = new ArrayList<Member>();` | Yes | Yes | Yes, if `Member` is mutable |
| `final var list = new ArrayList<Member>();` | No | Yes | Yes |
| `var list = List.of(member);` | Yes | Not through the list | Yes, if `member` is mutable |
| `final var list = List.copyOf(source);` | No | Not through the list | Yes, if elements are mutable |
| `var view = Collections.unmodifiableList(source);` | Yes | Not through the view | Yes; furthermore, editing `source` can appear in the view |

"Read-only collection" is sometimes used loosely to mean that clients are only allowed to call read APIs. In Java documentation, distinguish between an **unmodifiable collection** and an **unmodifiable view**, because they have different copying and referencing properties.

### Reference Model

```text
Member member  ──────────────┐
                             ▼
                       [Member{name="An"}]
                             ▲
List.of(member) ── element 0 ┘

member.rename("Anh")  ──> [Member{name="Anh"}]
List.of(member).get(0) still points to that exact same object.
```

Java does not automatically create a deep copy of the `Member` object simply because it is placed into an unmodifiable collection.

## 3. How Structural Modification Differs from Object Modification

With `List<Member> people = List.of(member);`:

**Operations blocked on the list:**

```java
// Examples intentionally causing runtime exceptions:
// people.add(new Member("Binh"));        // Cannot add element
// people.remove(0);                      // Cannot remove element
// people.set(0, new Member("Binh"));      // Cannot replace reference at index 0
// people.clear();                        // Cannot clear all elements
```

By the contract of `List.of` and `List.copyOf`, mutator calls throw `UnsupportedOperationException`, even when a specific operation might appear to leave the result unchanged. Do not rely on mutators on an empty list being allowed.

**Operations that can still be valid:**

```java
people.get(0).rename("Binh"); // If Member has a rename method
member.rename("Lan");         // Through another reference to the same object
```

There is no `List.add` or `List.set` here. The list element remains **the exact same object reference**; only the object's fields change.

For elements without state-mutating APIs, such as `String` or a well-designed immutable data type, things work differently:

```java
var names = List.of("An", "Binh"); // String is immutable
var newer = names.get(0).toUpperCase(); // Creates/returns a different String
// names.set(0, newer);                  // Still invalid
```

`String.toUpperCase()` does not mutate the original `String` object. Consequently, a list of strings is typically more stable than a list of mutable beans. However, do not generalize that every element typed as a `record`, `final`, or having only getters is automatically deeply immutable.

## 4. Comparing `List.of`, `List.copyOf`, and `Collections.unmodifiableList`

All three provide a list that cannot be modified **through the returned reference**, yet there are important differences:

| Creation method | Can the returned list be modified? | Do additions/removals in the source appear? | Do state changes of shared elements appear? |
| --- | --- | --- | --- |
| `List.of(a, b)` | No | No source backing list to track; element set is chosen at creation | **Yes**, if `a` or `b` is mutable |
| `List.copyOf(source)` | No | **No**: snapshot of the element set at call time | **Yes**, if object references are shared and mutable |
| `Collections.unmodifiableList(source)` | Not through the wrapper | **Yes**: this is a live view of `source` | **Yes**, because elements are also shared |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Not through the wrapper | Does not reflect subsequent structural changes in the original `source` | **Yes**, if elements were only reference-copied |

All of the approaches above can hold references to the same mutable object. Specifically, `List.copyOf` creates a copy of **the element set**, not a deep copy of each object. For an input that is already unmodifiable, `List.copyOf` may reuse the input instance itself; do not check `==` to infer copying mechanics.

### 4.1. `List.of(...)`: Fixed Elements, Objects Can Still Be Mutable

```java
var p = new Member("An");
var fixed = List.of(p);
p.rename("Anh");
System.out.println(fixed.get(0)); // Prints via Member.toString(), may show "Anh"
```

In this snippet, assume `Member.toString()` returns the name; `List.of` does not prevent `p.rename`.

`List.of` does not allow `null` elements. It does not create a deep copy of `p`.

### 4.2. `List.copyOf(source)`: Structural Snapshot, Not Object State Snapshot

```java
var p = new Member("An");
var source = new ArrayList<Member>();
source.add(p);

var copy = List.copyOf(source); // snapshot containing a reference to p
source.add(new Member("Binh")); // source has 2 elements, copy still has 1
p.rename("Anh");                // Both source and copy see p.name == "Anh"
```

Changing element order, adding, or removing in `source` after the `copyOf` call does not change the elements held in `copy`. However, when mutating **the `p` object itself**, both observe the new state.

`List.copyOf` does not allow `null`; if the input has a `null` element, the method throws `NullPointerException`.

### 4.3. `Collections.unmodifiableList(source)`: Live View

```java
var source = new ArrayList<String>(List.of("An"));
var view = Collections.unmodifiableList(source);

source.add("Binh");
System.out.println(view); // [An, Binh]
// view.add("Chi");        // UnsupportedOperationException
```

`view` does not stop other code holding the `source` reference from modifying the backing list. It only prevents mutating operations through `view`.

**Pitfall:** calling `Collections.unmodifiableList(source)` and returning `view` to a client is **insufficient** to protect against changes from code still holding `source`. If a structural snapshot is needed, use `List.copyOf(source)` (while also handling mutable elements).

### 4.4. Streams and Collectors Do Not Automatically Make Elements Immutable

```java
var snapshot = source.stream().toList();            // Java 16+: unmodifiable list
var snapshot2 = source.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableList()); // Java 10+
```

Both create an unmodifiable list, yet typically still store **references** to the objects emitted by the stream. If those objects are mutable, mutating an object after collection can still alter the displayed result. `Stream.toList()` can accept `null` elements; `Collectors.toUnmodifiableList()` does not accept `null`. Choose the method matching your data contract and project Java version.

## 5. Distinguishing Two Sources of Mutation: Element Aliasing and Collection Aliasing

There are two types of aliasing (multiple references pointing to the same object) to distinguish.

### 5.1. Element Aliasing

```java
var p = new Member("An");
var first = List.of(p);
var second = List.copyOf(first);

p.rename("Anh");
```

`p`, `first.get(0)`, and `second.get(0)` all point to **the same `Member`**. Neither list needs to be modified through the list API; the observable state of both still changes.

### 5.2. Backing Collection Aliasing

```java
var original = new ArrayList<String>();
var view = Collections.unmodifiableList(original);

original.add("An"); // view sees "An" added
```

Here, what changes is **the shared backing list**. If `original` holds `Member` instances, both types of mutation can occur: modifying the list through `original` and modifying each `Member` through any alias.

**Conclusion:** a "read-only" wrapper does not sever existing aliases. Ask: *who still holds a reference to the original list? Who still holds references to the elements?*

## 6. Consequences for Read Results: `get`, `toString`, `contains`, and Comparisons

With mutable objects, there is no guarantee that the content you see through a list today will match the content through **the same list** at another time.

### 6.1. `get` Results and Output Can Change

```java
var person = new Member("An");
var people = List.of(person);
var firstReference = people.get(0);

person.rename("Anh");
System.out.println(firstReference.name()); // "Anh" if name() returns the current field
```

`firstReference` is not a snapshot copy. It is a reference to the shared object.

### 6.2. `contains`, `indexOf`, and `equals`

If an element class defines `equals` based on a mutable field, a search can return a different result after the field changes:

```java
// Suppose Member.equals compares the name property.
var person = new Member("An");
var people = List.of(person);

// people.contains(new Member("An")) can be true if equals is based on name.
person.rename("Anh");
// people.contains(new Member("An")) can be false.
```

This is a **conditional illustration**: actual behavior depends on `Member`'s `equals` implementation, not `Object.equals`'s default behavior. In the standalone program in Section 12, `Member` **does not override `equals`/`hashCode`**, so do not use this example to deduce `contains` results with a different instance.

### 6.3. The Collection's `hashCode` Can Also Change

`List.hashCode()` and `List.equals()` depend on the elements per the list contract. If an element's `hashCode`/`equals` depends on mutable state, mutating state can cause `hashCode()` or `equals(...)` of **the unmodifiable collection itself** to change. Therefore, avoid treating an unmodifiable list containing mutable objects as a completely fixed value to use as a map key.

Do not rely on specific hash values in output: different implementations can have different hashes under their own contracts.

## 7. Dangerous Case: Mutable Elements or Keys in `Set`/`Map`

For `Set` and `Map`, consistency of equality and hashing is even more critical.

Suppose a `Key` class implements `equals` and `hashCode` based on a mutable `id` field:

```java
// Hypothetical snippet where Key has a constructor, id-based equals/hashCode, and a setter.
var key = new Key("A");
var map = Map.of(key, "value");
key.setId("B");

// map.get(key) and map.containsKey(key) are no longer guaranteed
// to work as originally expected if key's hashCode/equals changed.
```

`Map.of` produces a map where mappings cannot be directly added, removed, or replaced, yet it **does not freeze the `key` object**. Changing `equals/hashCode` of a key after placing it into a map/set can break lookup assumptions. Avoid keys that are mutable on fields used as logical keys.

For a map with **mutable values**:

```java
var member = new Member("An");
var owners = Map.of("leader", member);

member.rename("Anh");
// owners.get("leader").name() can now be "Anh", even though owners is an unmodifiable map.
```

There is no `owners.put(...)` here. The mapping from string key `"leader"` to the `member` reference did not change, yet **the value object's state** changed.

With `Set.of`, elements cannot be added or removed, yet mutating a field affecting an element's `equals/hashCode` can still cause unexpected behavior during lookups. Do not conclude specific `contains` results without checking the element class and implementation contract. `Set.of` also does not accept `null` elements, does not accept duplicate elements at factory creation time, and does not guarantee iteration order like `List`.

## 8. "Copying" Has Multiple Levels: Shallow Copy vs. Deep Copy

The statement "the list was copied so its contents can no longer change" is often inaccurate.

### 8.1. Copying Element References (Shallow Copy)

```java
var copyA = new ArrayList<>(source); // new list, still holds old references
var copyB = List.copyOf(source);     // unmodifiable list, still old references
```

If `source` contains mutable `Member` objects, mutating a `Member` through any alias can show up in both `copyA` and `copyB`. The difference: `copyA` is structurally editable, while `copyB` is not.

### 8.2. Converting to Immutable Data at Boundaries

If only names need to be exposed, you can create a snapshot using `String`:

```java
List<String> nameSnapshot = source.stream()
        .map(Member::name)
        .toList(); // Java 16+, unmodifiable list of immutable Strings
```

Here each call to `Member::name` returns a `String` representing the name **at the time the stream was processed**. Later changing the name field in `Member` to a different `String` **does not alter** the string values stored in `nameSnapshot`.

Depending on business needs, convert mutable objects into an **immutable DTO**:

```java
record MemberSnapshot(String id, String name) {
    MemberSnapshot {
        java.util.Objects.requireNonNull(id);
        java.util.Objects.requireNonNull(name);
    }
}
```

If inputs consist only of immutable `String`s, the record above has no setters and maintains a stable snapshot for those two fields. **A record is not automatically deeply immutable** if it contains fields of type `List<MutableItem>` or arrays: each component must be guarded.

### 8.3. When Elements Contain Nested Collections/Arrays

```java
class Group {
    final List<String> tags;
    Group(List<String> tags) { this.tags = tags; }
}
```

`final` prevents reassigning the `tags` field, but does not stop other code from modifying the `tags` list. Using `List.of(new Group(mutableTags))` does not make `tags` immutable. To guard at initialization time:

```java
class GroupSnapshot {
    private final List<String> tags;
    GroupSnapshot(List<String> tags) {
        this.tags = List.copyOf(tags);
    }
    List<String> tags() { return tags; }
}
```

Because `String` is immutable, the list inside `GroupSnapshot` is a safer snapshot. If `tags` contains mutable objects, **each object also needs to be copied/converted** according to system requirements.

## 9. API Design: Truly Read-Only Requires Protecting Both Data and References

Suppose an object manages a list of members and exposes that list externally.

### Insufficient Approach: Wrapping Only a Live View

```java
class Team {
    private final List<Member> members = new ArrayList<>();

    List<Member> members() {
        return Collections.unmodifiableList(members);
    }
}
```

Recipients cannot call `add` on the view, yet:

- `Team` can still modify `members` elsewhere; the view reflects changes.
- `members().get(0).rename(...)` can mutate `Member` if the API allows it.
- A `Member` reference held earlier can mutate the element without going through `Team`.

### Better When Wanting a Structural Snapshot

```java
List<Member> members() {
    return List.copyOf(members);
}
```

This prevents **structural** changes from the original list from appearing in the returned snapshot, yet still **does not protect the state of the `Member` instances**.

### When an Unchanging Public Data Snapshot Is Needed

```java
record MemberInfo(String name) {}

List<MemberInfo> membersSnapshot() {
    return members.stream()
            .map(m -> new MemberInfo(m.name()))
            .toList();
}
```

This illustrative snippet assumes `Member` has a `name()` method and `members` is an internal list. With `name` as a `String`, the caller receives an unmodifiable list of records containing no mutable fields. Subsequent renaming of internal `Member` instances does not alter the returned snapshot.

**There is no one-size-fits-all solution.** If clients need updates to a shared object over time, a live view containing mutable elements can be used intentionally, provided the contract is clearly documented: data may change, thread safety, object lifecycle, and who has write authority. If clients need stable values (e.g., history storage, auditing, snapshot caching), deeper defensive protection is needed.

## 10. Do Not Equate Unmodifiable with Thread-Safe

An unmodifiable list can be used across multiple threads, yet **that does not automatically make mutable elements thread-safe**.

```java
var person = new Member("An");
var people = List.of(person);

// Thread A: person.rename("Anh")
// Thread B: people.get(0).name()
```

If threads concurrently read/write mutable state without proper synchronization, data races, inconsistent observations, or invariant violations can occur. Disallowing `List.add` does not solve issues inside `Member`.

With `Collections.unmodifiableList(backing)`, you must also note that **the backing list can still be modified elsewhere**; concurrent iteration and modification can lead to errors or unpredictable results without coordination.

When sharing across multiple threads is needed:

1. Prefer designing **truly immutable** elements and publishing them safely.
2. If state must change, use appropriate synchronization or concurrent designs for both the collection and elements.
3. Do not use `List.of` or `Collections.unmodifiableList` as a "thread-safety lock" in place of concurrency design.

Do not assume that having `final`, `record`, or an unmodifiable wrapper makes all nested fields automatically safe across all threads.

## 11. Related Limitations to Know for Reading APIs Correctly

### 11.1. `final var` Only Prevents Reassigning the Variable

```java
final var member = new Member("An");
final var people = List.of(member);

// people = List.of(new Member("Binh")); // Error: final, variable cannot be reassigned
member.rename("Anh");                  // Valid if Member permits it
```

`final` controls **the variable name**. `List.of` controls **the list modification API**. And `Member` determines **whether internal state can be modified**.

### 11.2. Do Not Use `List.copyOf` to "Deep-Clone"

```java
var list2 = List.copyOf(list1);
```

Both lists can point to **the exact same element objects**. In cases where the input is already unmodifiable, `copyOf` may reuse the old list object itself. The API's key guarantee is a structural snapshot, not a fresh identity for every element.

### 11.3. `null` and Mutable Objects Are Separate Concerns

`List.of` and `List.copyOf` disallow `null` elements; `Collectors.toUnmodifiableList` also rejects `null`. `Collections.unmodifiableList(source)` can still expose `null` if the backing list contains it. Rejecting `null` **does not prove that elements cannot change state**.

### 11.4. Element Type Strongly Affects Results

```java
var strings = List.of("A", "B");               // String is immutable
var builders = List.of(new StringBuilder("A")); // StringBuilder is mutable
builders.get(0).append("B");                   // Valid, builder becomes "AB"
```

The `builders` list does not change its element count, yet `builders.get(0).toString()` is now `"AB"`. This is a minimal example requiring no custom class declaration.

### 11.5. Order Is Not Guaranteed for Certain Collections

`List.of` preserves argument order; `Set.of` and `Map.of` do not guarantee a specific iteration order to rely upon when printing `toString` or testing. When writing tests for sets/maps, verify by content and keys, not by comparing an output string that depends on arbitrary order.

## 12. Standalone Java 17+ Program: Demonstrating Both Types of Mutation

Create the file **`MutableElementsDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class MutableElementsDemo {
    static final class Member {
        private String name;

        Member(String name) {
            this.name = Objects.requireNonNull(name);
        }

        String name() {
            return name;
        }

        void rename(String newName) {
            name = Objects.requireNonNull(newName);
        }

        @Override
        public String toString() {
            return name;
        }
    }

    record MemberView(String name) {
        MemberView {
            Objects.requireNonNull(name);
        }
    }

    public static void main(String[] args) {
        var an = new Member("An");
        var binh = new Member("Binh");

        var source = new ArrayList<Member>(List.of(an, binh));
        var view = Collections.unmodifiableList(source);
        var copy = List.copyOf(source);
        var literal = List.of(an, binh);

        System.out.println("initialSource=" + source);
        System.out.println("initialCopy=" + copy);

        an.rename("Anh");
        System.out.println("afterRenameView=" + view);
        System.out.println("afterRenameCopy=" + copy);
        System.out.println("afterRenameLiteral=" + literal);

        source.add(new Member("Chi"));
        System.out.println("sourceSize=" + source.size());
        System.out.println("viewSize=" + view.size());
        System.out.println("copySize=" + copy.size());
        System.out.println("literalSize=" + literal.size());

        copy.get(1).rename("Binh2");
        System.out.println("afterElementEditSource=" + source);
        System.out.println("afterElementEditCopy=" + copy);

        var nameSnapshot = copy.stream()
                .map(Member::name)
                .toList();
        System.out.println("nameSnapshot=" + nameSnapshot);

        an.rename("An2");
        System.out.println("afterSecondRenameCopy=" + copy);
        System.out.println("nameSnapshotAgain=" + nameSnapshot);

        var memberSnapshot = source.stream()
                .map(person -> new MemberView(person.name()))
                .toList();
        System.out.println("memberSnapshot=" + memberSnapshot);

        an.rename("An3");
        System.out.println("afterThirdRenameSource=" + source);
        System.out.println("memberSnapshotAgain=" + memberSnapshot);

        var owners = Map.of("leader", an);
        System.out.println("mapValue=" + owners.get("leader").name());

        try {
            copy.add(new Member("X"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("addBlocked=true");
        }

        try {
            view.set(0, new Member("Y"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("setBlocked=true");
        }
    }
}
```

Run using JDK 17 or higher:

```bash
javac --release 17 -encoding UTF-8 MutableElementsDemo.java
java MutableElementsDemo
```

**Exact stdout output:**

```text
initialSource=[An, Binh]
initialCopy=[An, Binh]
afterRenameView=[Anh, Binh]
afterRenameCopy=[Anh, Binh]
afterRenameLiteral=[Anh, Binh]
sourceSize=3
viewSize=3
copySize=2
literalSize=2
afterElementEditSource=[Anh, Binh2, Chi]
afterElementEditCopy=[Anh, Binh2]
nameSnapshot=[Anh, Binh2]
afterSecondRenameCopy=[An2, Binh2]
nameSnapshotAgain=[Anh, Binh2]
memberSnapshot=[MemberView[name=An2], MemberView[name=Binh2], MemberView[name=Chi]]
afterThirdRenameSource=[An3, Binh2, Chi]
memberSnapshotAgain=[MemberView[name=An2], MemberView[name=Binh2], MemberView[name=Chi]]
mapValue=An3
addBlocked=true
setBlocked=true
```

### Explanation of Each Output Group

- `view`, `copy`, and `literal` initially all hold references to the `an` and `binh` objects. When `an.rename("Anh")` runs, all three display the new name.
- When `source.add(new Member("Chi"))` runs, `view.size()` becomes 3 because it is a live view. `copy` and `literal` keep the two elements selected at creation.
- `copy.get(1).rename("Binh2")` mutates `Member` through a reference obtained from the unmodifiable list, so `source` also sees the new name; **no `copy.set(...)` call occurred**.
- `nameSnapshot` stores immutable strings at the time the stream executed; subsequent renames of `an` do not alter these strings.
- `memberSnapshot` holds `MemberView` records with a `String` field, so later renames of `an` do not update the record snapshot.
- `owners` is a `Map.of` that disallows mapping changes, yet `owners.get("leader")` still points to `an` with its latest name.
- The two `catch` blocks merely confirm that mutators are blocked. They do not depend on exception messages or unguaranteed `Set`/`Map` order.

## 13. Common Mistakes and How to Fix Them

### Mistake A: "The list is unmodifiable, so its elements cannot change either"

```java
var item = new StringBuilder("A");
var data = List.of(item);
item.append("B"); // Valid; data.get(0).toString() returns "AB"
```

**Fix the mental model:** distinguish modifying **an element reference** from modifying **state inside an element**. To keep data stable, use immutable element types or create data snapshots.

### Mistake B: "Wrapping with `unmodifiableList` creates an independent copy"

```java
var source = new ArrayList<String>();
var view = Collections.unmodifiableList(source);
source.add("An");
System.out.println(view); // [An]
```

**Fix:** use `List.copyOf(source)` if an element snapshot is needed (and `source` contains no `null`), then examine the mutability of each element.

### Mistake C: "`List.copyOf` is a deep copy"

```java
var person = new Member("An");
var snapshot = List.copyOf(List.of(person));
person.rename("Anh");
// snapshot.get(0).name() is "Anh"
```

**Fix:** convert each element into an immutable form, e.g., `new MemberView(person.name())`, instead of only copying the collection.

### Mistake D: "With `final`, the whole object graph is immutable"

```java
final var list = List.of(new StringBuilder("A"));
list.get(0).append("B"); // Valid
```

**Fix:** inspect fields and nested objects; do not infer deep immutability from the `final` keyword.

### Mistake E: Using mutable objects as map/set keys

If `equals/hashCode` depends on mutable fields, changing a field after adding the element can cause lookups to stop working as expected. **Fix:** use immutable keys (e.g., `String` or a record containing only immutable components) or design a separate stable ID that never changes after insertion into the map/set.

### Mistake F: Assuming unmodifiable collections are automatically thread-safe

One thread mutating `Member` while another reads `List.of(member)` can still produce a data race. **Fix:** use immutable snapshots and safe publication, or an appropriate synchronization mechanism.

### Mistake G: Ignoring `null` differences

`List.copyOf(source)` throws `NullPointerException` if the source has a `null` element. `Collections.unmodifiableList(source)` does not filter or forbid a `null` element that the backing list already contains. **Fix:** define the null data contract before choosing an API; do not drop data unintentionally.

## 14. Design and Code Review Checklist

Before returning or sharing a "read-only" collection, answer:

1. **May the caller add, remove, or replace elements?** If not, choose an unmodifiable API.
2. **Should the caller see subsequent structural changes in the source?** If not, avoid a live view over a mutable backing list; use a snapshot like `List.copyOf`.
3. **What kind of data do elements hold?** `String` is immutable, `StringBuilder` is mutable; entities/beans/arrays/nested collections can continue changing.
4. **Who else holds aliases to the elements?** Ordinary list copying only copies references. If another service still holds the object, it can change state.
5. **Are elements used as keys or hash elements?** If so, `equals/hashCode` must rely on state that remains stable for the duration the element resides in the map/set.
6. **Does the data need live updates or a snapshot?** Name and document APIs clearly, such as `membersView()` or `membersSnapshot()`.
7. **Is a deeply immutable snapshot required?** Convert to DTOs/records containing immutable fields and copy nested collections when needed.
8. **Are concurrent threads accessing it?** Do not confuse unmodifiable with synchronization mechanisms.
9. **Are there `null` elements?** Check the contract of `List.of`, `List.copyOf`, or other methods before switching APIs.
10. **Do tests verify both kinds of mutation?** Test mutating the backing collection, mutating element objects, calling forbidden mutators, re-reading the snapshot, and concurrent cases if applicable.

## 15. Exercises and Answers

**Question 1.** `var s = new StringBuilder("A"); var list = List.of(s); s.append("B");`. What does `list.get(0).toString()` return? Can `list.add(...)` be called?

**Question 2.** `var source = new ArrayList<String>(List.of("A")); var view = Collections.unmodifiableList(source); var copy = List.copyOf(source); source.add("B");`. How many elements do `view` and `copy` have, respectively?

**Question 3.** When a `Member` with a `rename` setter is used simultaneously in `List.of(member)` and `List.copyOf(List.of(member))`, is that setter forbidden?

**Question 4.** If you need to return user data stable at a point in time, why might `List.copyOf(userEntities)` be insufficient?

**Question 5.** Does `final var names = List.of(new StringBuilder("A"));` prevent `names.get(0).append("B")`?

**Question 6.** Why is using keys whose `equals/hashCode` depends on mutable fields in `Map.of` or `Set.of` discouraged?

**Question 7.** Do `Stream.toList()` and `Collectors.toUnmodifiableList()` automatically deep-copy mutable elements? What is the notable difference regarding `null`?

**Question 8.** If an object has a `List<String> tags` field declared `final`, is that enough to guarantee `tags` never changes?

**Question 9.** When is choosing a **live unmodifiable view** the right choice instead of a snapshot?

**Answers:**

1. `"AB"`; `add` cannot be called because `List.of` returns an unmodifiable list.
2. `view.size() == 2`, while `copy.size() == 1`. `view` reflects the backing list; `copy` fixes the initial element set.
3. No. Both lists block structural modification, yet still hold references to the mutable `Member`.
4. `List.copyOf` does not deep-clone entities; remaining aliases can still mutate entity fields. Projecting/copying the values to preserve is needed.
5. No. `final` only forbids reassigning the variable; `StringBuilder` remains mutable.
6. Because mutating keys can break lookup assumptions and `equals/hashCode` consistency.
7. Neither deep-copies elements. `Stream.toList()` allows `null` in the stream; `Collectors.toUnmodifiableList()` rejects `null`.
8. No. `final` prevents changing the `tags` field reference, not operations that modify the list object. `List.copyOf(tags)` in the constructor may be needed.
9. When the API's deliberate intent is to let clients **see an updated list from the source**, while withholding permission to modify the list through the returned reference; live data and concurrency rules must be documented clearly.

## 16. Summary and Current Documentation

- **Unmodifiable** only blocks collection modification through its API; **it does not freeze the state of mutable elements**.
- **`List.of`** retains the references supplied at creation; **`List.copyOf`** captures the element set at copy time, yet is a shallow copy.
- **`Collections.unmodifiableList`** creates a live view: editing the backing collection through another reference will be reflected.
- `final`, `record`, and unmodifiable wrappers do not automatically create **deep immutability**.
- When stable data is required, copy/project into immutable values and manage aliasing, mutability, nulls, hash keys, and concurrency.
- Name APIs to reflect the distinction between **live view** and **snapshot**.

Official Java resources that remain applicable:

1. [Java SE 26 API — List: Unmodifiable Lists, `List.of`, `List.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): rules forbidding mutators, `null`, snapshots, and mutable elements.
2. [Java SE 26 Developer Guide — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html): specific explanation of aliasing, shallow immutability, snapshots, unmodifiable views, and mutable elements.
3. [Java SE 26 API — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): view wrapper reflecting changes in the backing list.
4. [Java SE 26 API — Stream.toList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList()): unmodifiable list returned from a stream, available since Java 16.
5. [Java SE 26 API — Collectors.toUnmodifiableList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList()): unmodifiable collector, available since Java 10.