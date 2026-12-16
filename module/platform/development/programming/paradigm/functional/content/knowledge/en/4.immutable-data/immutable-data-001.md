# What Is Immutability and How Does It Differ from a Variable Assigned Once?

A Java snippet can lead readers to believe data is "frozen" simply because it uses the `final` keyword:

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();

names.add("An");
names.add("Bình");

System.out.println(names); // [An, Bình]
```

The variable `names` **cannot be reassigned** to another List object, but **the ArrayList object it references can still change**. This is the fundamental difference between the **immutability of a binding** (*not reassigning a variable/reference*) and the **immutability of a value or object** (*its observable state cannot change after creation*).

This distinction is especially important in functional programming: **pure functions**, **function composition**, **lazy evaluation**, **recursion**, `map`/`flatMap` operations, and Functor/Monad structures are all easier to reason about when inputs are understood as **stable values** that cannot be silently mutated elsewhere. However, Java is a multi-paradigm language: it has `final`, mutable objects, records, unmodifiable collections, and persistent data structure libraries. Therefore, you must know **which part you are making immutable** and **who still holds the right to keep/modify a reference**.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will examine immutability at the language-model and design levels, applied with Java 17+ in the main examples, distinguishing it from promises of thread safety, deep-copy capability, and effect boundaries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **immutability** in terms of observable state and distinguish it from assigning a variable only once.
2. Distinguish **immutable value**, **immutable object**, **immutable binding**, **read-only view**, and **snapshot copy**.
3. Explain the meaning of `final` for local variables, parameters, fields, and references.
4. Recognize `effectively final` in lambdas and why it **does not freeze the captured object**.
5. Analyze why a `record` has final components yet does not automatically guarantee **deep immutability**.
6. Compare `List.of`, `List.copyOf`, `Collections.unmodifiableList`, `Stream.toList`, and mutable collections.
7. Use **defensive copies** when receiving or returning arrays, `Date`, `List`, `Map`, and mutable objects.
8. Distinguish **shallow copy**, **deep copy**, and **structural sharing**.
9. Design functional-style updates: **returning a new value instead of mutating the old value**.
10. Understand the benefits for **referential transparency**, pure functions, caching, equality, hash keys, and concurrency.
11. Know the limits: immutable objects can still be stale; immutability does not automatically prove safe publication, atomicity, or consistent source data.
12. Evaluate the cost of copying, allocation, persistent collections, and ownership before optimizing.
13. Write complete Java 17 examples along with JUnit 5 tests demonstrating key design invariants.

## 2. Five Concepts Commonly Lumped Together as "Immutable"

Using the same word "immutable", an author may be referring to very different properties:

| Concept | Short definition | Example |
| --- | --- | --- |
| **Non-reassignable binding** | The variable name always points to the same reference in that scope | `final List<String> xs = ...` |
| **Immutable object** | The observable state of the object cannot change after creation | `String`, `Instant` |
| **Deeply immutable graph** | Observable child objects also cannot be changed through aliases | A `record` containing only primitives/Strings/immutable records |
| **Read-only / unmodifiable view** | An API that disallows modification through the held reference | `Collections.unmodifiableList(backing)` |
| **Snapshot copy** | A value captured at a point in time, detached from subsequent source changes (to the extent of the copy) | `List.copyOf(source)` with immutable elements |

**Warning:** an unmodifiable view can still **reflect changes from the original collection**; a snapshot copy usually no longer depends on the **original list structure**, yet still shares elements if they are references.

The first question when reading code is: **"Is immutability promised at the outer wrapper, at each element, or across the entire object graph?"**

## 3. Immutability Is About State, Not Syntax Alone

An immutable value can be reused in many places without worrying that one caller mutating it will alter results elsewhere.

```java
String first = "Java";
String second = first;

String upper = first.toUpperCase();

System.out.println(first);  // Java
System.out.println(second); // Java
System.out.println(upper);  // JAVA
```

`String.toUpperCase` returns a String value by contract; it does not mutate the original String's contents. The runtime may optimize and sometimes return the same instance when appropriate, but the caller does not need to rely on identity.

Conversely:

```java
StringBuilder builder = new StringBuilder("Java");
StringBuilder alias = builder;

builder.append(" FP");

System.out.println(alias); // Java FP
```

Both variables point to the same mutable `StringBuilder`, so the alias observes the change.

### Immutability Does Not Mean New Values Cannot Be Created

```java
java.time.Instant start =
    java.time.Instant.parse("2026-12-07T00:00:00Z");

java.time.Instant later = start.plusSeconds(60);

System.out.println(start); // 2026-12-07T00:00:00Z
System.out.println(later); // 2026-12-07T00:01:00Z
```

`plusSeconds` does not "update" `start`; it represents a different point in time. **Functional-style updating** means producing a new result while keeping the old value usable.

## 4. `final` on Local Variables: No Reassigning the Reference

`final` on a local variable prevents reassigning the variable **after it has been validly assigned once**.

```java
final int limit = 10;

// Does not compile:
// limit = 20;
```

With references:

```java
final java.util.ArrayList<String> messages =
    new java.util.ArrayList<>();

messages.add("A"); // Allowed.

// Does not compile:
// messages = new java.util.ArrayList<>();
```

**Key point:** `final` controls **assignment to the variable name**, not all methods that can be called on the object.

### A `final` Variable Can Be Assigned After Declaration

```java
final int result;

if (System.currentTimeMillis() > 0) {
    result = 1;
} else {
    result = 2;
}

System.out.println(result);
```

This example **reads the clock** to decide the value, so the control flow is not pure in the sense of depending solely on inputs. Still, `result` is assigned exactly once on every execution path; that is the **definite assignment** property checked by the compiler.

A `final` variable can be determined from I/O or random results. Thus **"assigned once" does not mean "determined purely from inputs"**.

## 5. `final` on Fields: Fixed Reference, Child Object Not Necessarily Fixed

```java
import java.util.ArrayList;
import java.util.List;

final class Group {
    private final List<String> members =
        new ArrayList<>();

    void add(String name) {
        members.add(name);
    }

    List<String> members() {
        return members;
    }
}
```

The `members` field cannot be reassigned after object initialization, but the list still changes via `add`. Moreover, `members()` returns an alias to the mutable list, so a caller can modify it without going through the `add` method.

```java
Group group = new Group();

group.add("An");
group.members().clear(); // Mutates state from outside.
```

To design an immutable object, merely adding `final` is not enough. You must control:

- Are any components mutable?
- Does any method modify the object's contents?
- Do getters/accessors expose mutable references?
- Does the constructor retain aliases from outside?
- Can a child object be changed through another reference?
- Does observable state depend on a clock, DB, cache, or shared variable?

## 6. `effectively final` in Lambdas

In Java, a local variable captured by a lambda must be **final or effectively final**: not reassigned after its initial assignment.

```java
import java.util.function.IntUnaryOperator;

int multiplier = 3;

IntUnaryOperator multiply =
    n -> n * multiplier;

System.out.println(multiply.applyAsInt(4)); // 12
```

The variable `multiplier` does not declare `final` yet is never reassigned, so it is effectively final.

```java
// Does not compile if you try to reassign multiplier after capture:
// multiplier = 5;
```

### Effectively Final Does Not Freeze the Captured Object

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> data = new ArrayList<>();
Supplier<Integer> currentSize = () -> data.size();

data.add("A");
System.out.println(currentSize.get()); // 1

data.add("B");
System.out.println(currentSize.get()); // 2
```

Here `data` is not reassigned, but the list is mutated. The lambda still **reads mutable state** and can return different results when invoked with the same empty argument list.

**Conclusion:** effectively final is a **local variable capture rule** of the Java language. It does not automatically guarantee deep immutability, callback purity, or multithreaded safety.

## 7. `final` Method Parameters Only Forbid Reassigning the Name

```java
import java.util.List;

static void renameLocal(final List<String> names) {
    names.set(0, "Updated"); // Valid if List is mutable.
}
```

Declaring `final List<String> names` prevents:

```java
// Invalid inside the method when names is final:
// names = List.of("Other");
```

But it does not block `set`/`add`/`clear`. An API taking a `final` parameter **does not automatically commit not to mutate the caller's data**.

To protect caller data:

- Specify a non-mutation contract and **follow it in the implementation**.
- For data that may be shared, use snapshots/value objects at the boundary.
- Return a new result instead of mutating the input.
- Test that the input remains intact.
- If an in-place modification is needed, declare it clearly through the name/contract, e.g., `sortInPlace`.

## 8. `final class` Does Not Mean an Immutable Object

```java
final class Counter {
    private int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
```

`final class` means the class cannot be subclassed; it can still contain mutable state and mutators.

Conversely, a **non-final class** may sometimes have private state that does not change, yet allowing subclasses to override behavior can make immutability guarantees harder to enforce at the API level.

A common recipe for designing a value class includes:

1. The class cannot be overridden in a way that breaks immutability (e.g., `final class` or `record`).
2. Private and final fields for core data.
3. Constructors validate invariants and do not leak `this`.
4. Mutable reference components are snapshotted/defensively copied.
5. No setters or methods that change observable state.
6. Accessors do not expose mutable data modifiable from outside.
7. `equals`/`hashCode` express stable value semantics if the type is used as a key.

This is a **design guideline**, not a Java annotation that automatically proves every condition.

## 9. Records Help Model Values, But Only with Shallow Immutability

Records are often very convenient:

```java
record Point(int x, int y) {}

Point original = new Point(3, 4);
Point next = new Point(original.x() + 1, original.y());

System.out.println(original); // Point[x=3, y=4]
System.out.println(next);     // Point[x=4, y=4]
```

`Point`'s components are primitives, so there are no mutable references inside. The result is modeled as a value, with `equals` and `hashCode` provided by the record based on its components.

But a record containing a `List`:

```java
import java.util.ArrayList;
import java.util.List;

record Team(List<String> members) {}

List<String> source = new ArrayList<>(List.of("An"));
Team team = new Team(source);

source.add("Bình");

System.out.println(team.members()); // [An, Bình]
```

Even though the record component field is `final`, the `List` object that the field points to **is still mutable**. Records **do not automatically defensive-copy components**.

### A Record with a Defensive Constructor

```java
import java.util.List;
import java.util.Objects;

record Team(List<String> members) {
    Team {
        members = List.copyOf(
            Objects.requireNonNull(members, "members")
        );
    }
}
```

Because the elements are immutable `String`s, creating a structural snapshot of the List is usually enough to preserve value immutability for `members`. If the elements are mutable JavaBeans, deeper handling is required.

## 10. Aliasing: Same Object, Multiple Paths to Mutate

An **alias** is two or more references to the same object.

```mermaid
flowchart TD
  A["Variable source"] --> L["Mutable ArrayList"]
  B["Field Team.members"] --> L
  C["Variable otherAlias"] --> L
  L --> E["Element String A"]
```

As long as one place still has the ability to call `add`/`remove` on the `ArrayList`, all remaining aliases will observe the same structural change.

### Counterexample

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An"));
List<String> alias = source;

alias.add("Bình");

System.out.println(source); // [An, Bình]
```

There are no "two independent List values" here; these are **two paths to one region of state**.

### Replacing an Alias with a Snapshot

```java
List<String> stable = List.copyOf(source);

source.add("Chi");

System.out.println(stable); // [An, Bình]
System.out.println(source); // [An, Bình, Chi]
```

The snapshot `stable` does not reflect subsequent structural changes to `source`. Still, the requirement that elements be immutable remains important, as shown in the next section.

## 11. Shallow Immutability vs. Deep Immutability

**Shallow immutability** means the outer shell cannot be modified via the exposed API, while child objects may still be mutable.

**Deep immutability** means all observable state reachable from the object cannot be modified through aliases.

```java
import java.util.ArrayList;
import java.util.List;

final class Task {
    String title;

    Task(String title) {
        this.title = title;
    }
}

Task item = new Task("Draft");
List<Task> source = new ArrayList<>(List.of(item));
List<Task> readonly = List.copyOf(source);

item.title = "Published";

System.out.println(readonly.get(0).title); // Published
```

`List.copyOf` protects the List structure; **it does not deep-copy Task**. The same `Task` object is still referenced by both `source` and `readonly`.

### Converting a Bean into an Immutable Value

```java
record TaskValue(String title) {
    TaskValue {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
    }
}

List<TaskValue> snapshot = source.stream()
    .map(task -> new TaskValue(task.title))
    .toList();
```

If `task.title` is an immutable String, `snapshot` captures the title value at mapping time. If another thread modifies `task.title` during capture, appropriate consistency/synchronization conditions must hold; **converting to a record does not automatically make reads from a mutable source atomic**.

## 12. `List.of`: A Collection Unmodifiable from Creation

`List.of` creates a List that forbids adding, removing, or replacing elements through the List API:

```java
import java.util.List;

List<String> languages = List.of(
    "Java", "Kotlin", "Scala"
);

// Throws UnsupportedOperationException:
// languages.add("Haskell");
// languages.set(0, "Go");
```

`List.of` does not allow `null` as an element.

```java
// Throws NullPointerException:
// List<String> invalid = List.of("Java", null);
```

Notes:

- There is no guarantee of a specific concrete class or List identity.
- Do not use `==` to check whether two lists have equal values.
- Do not assume this List is thread-safe if its elements contain mutable objects.
- With immutable elements, it is a very convenient structure for functional composition.

### Is `List.of` Still Shallow with Respect to Reference Elements?

```java
StringBuilder builder = new StringBuilder("A");
List<StringBuilder> list = List.of(builder);

builder.append("B");

System.out.println(list.get(0)); // AB
```

The collection forbids replacing the reference slot, but the `StringBuilder` held in the slot is still mutable. An "unmodifiable list" and an "immutable data graph" are two different requirements.

## 13. `List.copyOf`: Snapshotting Structure and Removing Mutation Through the List

```java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>(
    List.of("A", "B")
);

List<String> snapshot = List.copyOf(mutable);

mutable.add("C");

System.out.println(mutable);  // [A, B, C]
System.out.println(snapshot); // [A, B]
```

`List.copyOf` does not allow null elements. It may reuse the input instance in certain appropriate unmodifiable cases; **there is no guarantee that a new List object is always allocated**. What matters is the structural snapshot contract and that the resulting List cannot be modified through its API.

### A Shallow Copy Still Shares Elements

```java
import java.util.ArrayList;

ArrayList<StringBuilder> original = new ArrayList<>();
StringBuilder mutableElement = new StringBuilder("One");
original.add(mutableElement);

List<StringBuilder> copied = List.copyOf(original);

mutableElement.append(" Two");
System.out.println(copied.get(0)); // One Two
```

If the design needs more than one level of depth, convert each element into a value object before calling `copyOf`.

### Do Not Overuse `copyOf`

If an input is already an immutable collection, calling `List.copyOf` can simplify the contract without copying actual data again. However, you should not rely on object identity, allocation counts, or GC timing to prove immutability.

## 14. `Collections.unmodifiableList`: An Unmodifiable View That Can Still Be "Live"

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(
    List.of("An")
);

List<String> view =
    Collections.unmodifiableList(backing);

backing.add("Bình");

System.out.println(view); // [An, Bình]
```

The caller cannot successfully invoke `view.add(...)`, yet `view` **is backed by the backing list**, so it reflects changes made through the `backing` alias.

### Direct Comparison

```java
List<String> snapshot = List.copyOf(backing);

backing.add("Chi");

System.out.println(view);     // [An, Bình, Chi]
System.out.println(snapshot); // [An, Bình]
```

This is a major distinction:

| Mechanism | Allows mutation through resulting reference? | Reflects structural edits from source? |
| --- | --- | --- |
| `new ArrayList<>(source)` | Yes | No, for source structural edits after copying |
| `Collections.unmodifiableList(source)` | No | **Yes**, if the backing source is mutated |
| `List.copyOf(source)` | No | No, for source structural edits after copying |
| `List.of(values...)` | No | No mutable backing Collection is passed |
| `source.stream().toList()` | No | Result is a materialized collection |

**Every choice above still requires checking the mutability of each element.** `Collections.unmodifiableList` is appropriate when you want to provide a **read-only view** that reflects a changing source by contract. It is unsuitable when the requirement is an **unchanging immutable snapshot**.

## 15. `Stream.toList` and Collectors Do Not Share the Same Guarantee

Since Java 16, `Stream.toList()` returns a List that disallows structural modification operations:

```java
import java.util.List;

List<Integer> squares = List.of(1, 2, 3)
    .stream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9]

// Throws UnsupportedOperationException:
// squares.add(16);
```

Meanwhile:

```java
import java.util.stream.Collectors;

List<Integer> result = List.of(1, 2, 3)
    .stream()
    .collect(Collectors.toList());
```

The `Collectors.toList()` contract makes no guarantees on the implementation type, mutability, or thread safety of the returned List. If you need explicit guarantees, use an appropriate collector such as `Collectors.toUnmodifiableList()` (Java 10+) or convert with `List.copyOf` if null/element conditions fit.

### Null Still Needs Its Own Contract

`Stream.toList()` allows storing null elements in API-compliant Java implementations, whereas `List.of`, `List.copyOf`, and `Collectors.toUnmodifiableList()` disallow null. Do not switch `toList()` to `List.copyOf` assuming data containing nulls will still be handled the same way.

### Stream Results Are Not Automatically "Deeply Immutable"

If a Stream returns mutable beans, the list may forbid structural modification while the beans can still be mutated via another reference. Thus, to obtain immutable domain data, **`map` each bean to an immutable value object** before materializing.

## 16. `Set.of` and `Map.of`: Structural Immutability Is Not Iteration Order or Deep Immutability

```java
import java.util.Map;
import java.util.Set;

Set<String> skills = Set.of("java", "sql");
Map<String, Integer> counts =
    Map.of("A", 1, "B", 2);
```

These collections disallow structural changes through standard APIs and disallow null. `Set.of` disallows duplicate elements by equality; `Map.of` disallows duplicate keys.

### Do Not Rely on Iteration Order

Do not treat the iteration order of `Set.of` or `Map.of` as a business order. If display/sorting in a specific order is required, **sort explicitly** or choose an appropriate representation.

### `Map.copyOf` Does Not Freeze Mutable Values

```java
import java.util.HashMap;
import java.util.Map;

StringBuilder value = new StringBuilder("x");
Map<String, StringBuilder> original =
    new HashMap<>();

original.put("key", value);

Map<String, StringBuilder> copied =
    Map.copyOf(original);

value.append("y");

System.out.println(copied.get("key")); // xy
```

`Map.copyOf` protects the set of key-value associations at the map level; it **does not create deep copies of mutable values**.

### Mutable Keys in a HashMap Are a Major Trap

If a mutable key changes fields used for `equals`/`hashCode` **after being inserted into a map**, lookups may no longer behave as expected. That is why immutable value types with stable hashes are well-suited as keys.

## 17. Arrays: A `final` Field Can Still Have Its Elements Mutated

Java arrays can always have their elements modified:

```java
final int[] values = {1, 2, 3};

values[0] = 99; // Valid.
System.out.println(values[0]); // 99

// Does not compile:
// values = new int[] {4, 5, 6};
```

A type like:

```java
final class Scores {
    private final int[] values;

    Scores(int[] values) {
        this.values = values; // Keeps mutable alias: dangerous.
    }

    int[] getValues() {
        return values; // Exposes mutable alias: dangerous.
    }
}
```

is not immutable, even though the field is `final`.

### Defensive Copy Both Input and Output

```java
import java.util.Arrays;
import java.util.Objects;

final class ImmutableScores {
    private final int[] values;

    ImmutableScores(int[] source) {
        Objects.requireNonNull(source, "source");
        values = source.clone();
    }

    int[] values() {
        return values.clone();
    }

    int size() {
        return values.length;
    }

    int at(int index) {
        return values[index];
    }
}
```

`clone` on a primitive array creates a structural and value copy; because each element is an `int`, there are no mutable child objects to deep-copy.

```java
int[] original = {1, 2, 3};
ImmutableScores scores = new ImmutableScores(original);

original[0] = 99;
int[] exposed = scores.values();
exposed[1] = 77;

System.out.println(scores.at(0)); // 1
System.out.println(scores.at(1)); // 2
```

Both external mutations leave `scores`'s internal state unchanged. If this were a `MutableBean[]`, `clone` would only copy **element references**, which is not enough for deep immutability.

## 18. Mutable `Date` vs. Immutable `Instant`

`java.util.Date` is a mutable type:

```java
import java.util.Date;

Date createdAt = new Date(1000L);
Date alias = createdAt;

createdAt.setTime(2000L);

System.out.println(alias.getTime()); // 2000
```

If a class accepts and stores a `Date` directly, it can be modified indirectly by the caller.

### Defending When Forced to Use Date

```java
import java.util.Date;
import java.util.Objects;

final class LegacyEvent {
    private final Date occurredAt;

    LegacyEvent(Date when) {
        Objects.requireNonNull(when);
        occurredAt = new Date(when.getTime());
    }

    Date occurredAt() {
        return new Date(occurredAt.getTime());
    }
}
```

This approach creates a copy on input and on output, at the cost of allocation. When choosing a newer API, `Instant` in `java.time` is usually a clearer immutable choice for a point in time:

```java
record Event(java.time.Instant occurredAt) {
    Event {
        java.util.Objects.requireNonNull(occurredAt);
    }
}
```

Even though `Instant` is immutable, **a function that calls `Instant.now()` itself is still impure** because it reads an external clock. Value immutability does not automatically eliminate effects when obtaining that value.

## 19. Deep Immutability Is a Contract of the Entire Graph

A class may hold a List of records, each of which contains a Map or a Date:

```text
Portfolio
  └── List<Account>
        ├── Account.id : String
        └── Account.positions : Map<String, MutablePosition>
                                 └── quantity has a setter
```

`final Portfolio.accounts` or `List.copyOf(accounts)` has not locked down `MutablePosition.quantity`. To call `Portfolio` **deeply immutable by contract**, you must trace all the way down to every observable component.

### Ownership Diagram

```mermaid
flowchart LR
  A["Caller: mutable accounts"] --> B["[Boundary] copy + map"]
  B --> C["List<AccountValue>"]
  C --> D["AccountValue"]
  D --> E["Map<Symbol,PositionValue>"]
  E --> F["Primitive/String/value only"]
```

A commonly applied process:

1. Identify the **domain state** that actually needs to be retained.
2. Map mutable beans into records/final value classes.
3. Create a copy of the outer collection.
4. For nested Maps/Sets/Lists, continue snapshotting each required layer.
5. Do not let setters, arrays, or mutable `Date`s pass through into the core.
6. Do not let accessors return references capable of mutating internal state.
7. Test that mutating either the source data or the returned data does not affect the value snapshot.

### The Problem of Cycles and Shared References

Deep-copying a large object graph with cycles or shared references can be complex: you must preserve or break aliases according to the contract, handle cycles, and avoid redundant copying. **Immutability does not require blind deep-copying**; good design usually **transforms into a smaller value model**, keeping only fields needed by the business logic.

## 20. Functional-Style Updates: Producing a New Value

In the mutable model, an operation often mutates an existing object:

```java
final class MutableBalance {
    long cents;

    void deposit(long amountCents) {
        cents += amountCents;
    }
}
```

Two variables referencing `MutableBalance` will see the balance change. In the immutable model, the operation returns **a different value**:

```java
record Balance(long cents) {
    Balance {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative balance");
        }
    }

    Balance deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Balance(Math.addExact(cents, amount));
    }
}
```

Usage:

```java
Balance before = new Balance(1_000L);
Balance after = before.deposit(500L);

System.out.println(before.cents()); // 1000
System.out.println(after.cents());  // 1500
```

`deposit` here is a **balance value transformation**, not an operation that deposits money into a real bank. If an account must be updated in a database, reading/writing and concurrency checks still belong to an effectful boundary.

### Distinguishing Value Updates from Changing a Variable Name

```java
Balance current = new Balance(1_000L);
current = current.deposit(500L);
```

`current` is **reassigned** to point to a different value object, but **the old Balance value is not mutated**. Therefore:

- **Immutability** does not require every variable in a program to be `final`.
- A program can use a reassigned local variable to coordinate multiple immutable values.
- What matters is not mutating state secretly shared across callers.

If you want to pass versions explicitly:

```java
final Balance initial = new Balance(1_000L);
final Balance updated = initial.deposit(500L);
```

The second style can be easier to trace in business logic, though not always necessary.

## 21. "Wither" and Copy-on-Write on Value Objects

One way to update a record is to create a new record with one field replaced:

```java
record Profile(String name, String city, int rank) {
    Profile {
        if (name == null || name.isBlank()
                || city == null || city.isBlank()
                || rank < 0) {
            throw new IllegalArgumentException("Invalid profile");
        }
    }

    Profile withCity(String newCity) {
        return new Profile(name, newCity, rank);
    }

    Profile promote() {
        return new Profile(name, city, Math.addExact(rank, 1));
    }
}
```

Example:

```java
Profile oldProfile = new Profile("An", "Hà Nội", 2);
Profile moved = oldProfile.withCity("Đà Nẵng");

System.out.println(oldProfile.city()); // Hà Nội
System.out.println(moved.city());      // Đà Nẵng
```

This is sometimes called a **wither**: instead of a setter `setCity`, the method `withCity` returns a new value.

### When Is It Appropriate?

- Values used as snapshots, cache keys, or event data.
- Models that need before/after comparisons.
- Multiple domain functions sharing data without wanting hidden changes.
- State that needs to be passed explicitly through a chain of transformations.

### When Should You Reconsider?

If an object has hundreds of fields, writing too many manual `withX` methods can be verbose and error-prone. You can group data into smaller value objects, use a builder to create a snapshot, or use an appropriate code-generation library. **Do not switch to a mutable bean just because a record is long**, yet also do not construct an overly cumbersome immutable object graph when the domain does not need it.

## 22. Copy-on-Write and Collection Copying Costs

One way to update an immutable List is to create a new List:

```java
import java.util.ArrayList;
import java.util.List;

static List<String> appendName(
        List<String> original, String newName) {
    if (newName == null || newName.isBlank()) {
        throw new IllegalArgumentException("Blank name");
    }

    ArrayList<String> copy = new ArrayList<>(original);
    copy.add(newName);

    return List.copyOf(copy);
}
```

`appendName` leaves `original` unchanged and returns a new List. For a List of size \(n\), this approach must copy roughly \(O(n)\) element references structurally.

```java
List<String> before = List.of("An", "Bình");
List<String> after = appendName(before, "Chi");

System.out.println(before); // [An, Bình]
System.out.println(after);  // [An, Bình, Chi]
```

### Trading Cost for Reasoning Clarity

A long-lived List that is updated only occasionally can fit copy-on-write well.

Conversely, if each step appends one element to a long List and copies the whole thing again, repeated appends can become very expensive in CPU and memory:

```java
List<Integer> values = List.of();

for (int n = 0; n < 10_000; n++) {
    ArrayList<Integer> next = new ArrayList<>(values);
    next.add(n);
    values = List.copyOf(next);
}
```

This example illustrates **repeated copying cost**, not a recommended approach for large datasets. If a function needs to construct a result List, use a **local mutable builder** and take a snapshot **once** at the end.

## 23. Un-leaked Local Mutation Can Serve an Immutable API

A function does not have to write every computation using recursion or multiple `map` steps to have pure semantics at the API level.

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> source) {
    ArrayList<Integer> local = new ArrayList<>();

    for (int value : source) {
        local.add(Math.multiplyExact(value, value));
    }

    return List.copyOf(local);
}
```

`local` may be mutated during calculation, yet:

- It is created within the function's scope.
- It does not refer to a mutable collection belonging to the caller.
- It is not exposed before becoming an unmodifiable result.
- The function does not mutate `source`.
- Given a stable source and numbers in a valid domain, the result is deterministic from the input.

This aligns with the spirit of a **functional core**: the interface and semantics of the computation expose no external side effects. **Internal mutation with clear ownership** can be an effective technique.

### Allowed vs. Disallowed Mutation

```java
// Allowed if used strictly within local scope:
ArrayList<String> builder = new ArrayList<>();

// Disallowed in a pure core:
sharedGlobalList.add("processed");

// Disallowed when this is caller's data:
inputList.sort(...);

// Disallowed inside a Stream callback with shared state:
stream.map(x -> {
    externalCounter.incrementAndGet();
    return x * 2;
});
```

You must distinguish **local object mutation** from **externally observable side effects**.

## 24. Persistent Data Structures and Structural Sharing

A **persistent data structure** preserves old versions after creating a new version, typically by **sharing unchanged structural parts** instead of copying every element.

```text
Version A: Root A ── Node 1 ── Node 2 ── Node 3
                        │
                        └── Branch X

Version B: Root B ── Node 1' ── Node 2' ── Node 3
                                           (shared)
                        │
                        └── Branch X
                            (shared)
```

In a persistent balanced tree or vector trie, updating one element typically creates a few new nodes along the path to that element, while most other nodes can be shared under an immutable contract.

### Pros and Cons

| Criterion | Copy entire List | Persistent collection |
| --- | --- | --- |
| Preserves old version | Yes | Yes |
| References copied per change | Typically \(O(n)\) in a List copy approach | Typically fewer if the structure is suitably designed |
| Sequential access | Often efficient, more contiguous memory | Depends on library structure |
| Random access | ArrayList typically \(O(1)\) | Depends on structure type and depth |
| Allocation | Typically one large new collection/buffer | Many small nodes along the update path |
| Dependency | Java SE | May require an external library |
| API simplicity | Very familiar | Requires learning the contract/operations |

**There is no guarantee that persistent collections are always faster.** You must consider access patterns (append, random access, lookup, iteration), read/write ratios, memory footprint, and library maturity.

### When Is Structural Sharing Safe?

Sharing a node is safe for immutability only if **that node cannot be mutated through another alias**. If a persistent list holds a mutable JavaBean as an element, versions A and B can still observe the bean changing. Persistence of the collection structure itself does not make child objects immutable.

## 25. Immutability and Pure Functions: Related, Not Identical

A pure function has two conditions: the output depends only on the input values; calling the function has no observable side effects.

An immutable value helps ensure inputs **do not change after creation**, making reasoning easier. Yet immutability **does not automatically make every method pure**.

```java
import java.time.Instant;

record AuditStamp(String id, Instant createdAt) {}

static AuditStamp makeStamp(String id) {
    // Impure even though AuditStamp is immutable.
    return new AuditStamp(id, Instant.now());
}
```

`makeStamp` reads the system clock, so the same `id` can return different `createdAt` values.

Making it a pure computation:

```java
static AuditStamp makeStamp(String id, Instant now) {
    return new AuditStamp(id, now);
}
```

`now` is obtained at the effectful layer and passed into the core as a value.

### Pure Functions Do Not Force Returning the Exact Same Instance

```java
record Vector2(int x, int y) {}

static Vector2 shift(Vector2 v, int dx, int dy) {
    return new Vector2(
        Math.addExact(v.x(), dx),
        Math.addExact(v.y(), dy)
    );
}
```

Each call may create a new object, yet the results are equivalent under `equals` for the same inputs. **Do not use `==` between two value objects as a domain rule** when the goal is value-based referential transparency.

## 26. Immutability and Function Composition

When steps take and return immutable values, it is easy to compose them without fearing that a later step will alter an earlier step's input data:

```java
import java.util.function.Function;

record TextValue(String content) {
    TextValue {
        if (content == null) {
            throw new IllegalArgumentException("Null text");
        }
    }
}

Function<TextValue, TextValue> trim =
    text -> new TextValue(text.content().strip());

Function<TextValue, TextValue> upper =
    text -> new TextValue(text.content().toUpperCase(
        java.util.Locale.ROOT
    ));

Function<TextValue, TextValue> pipeline =
    trim.andThen(upper);

TextValue source = new TextValue("  java  ");
TextValue result = pipeline.apply(source);

System.out.println(source.content()); // "  java  "
System.out.println(result.content()); // JAVA
```

Here:

- `trim` creates a new `TextValue`.
- `upper` receives the previous step's result and produces a new value.
- Neither step mutates `source`.
- The caller can test each function individually and the combined pipeline.

### Functors, Monads, and Immutable Values

In a container type like `Optional<T>`:

```java
java.util.Optional<TextValue> maybe =
    java.util.Optional.of(source);

java.util.Optional<TextValue> transformed =
    maybe.map(trim).map(upper);
```

`map` and `flatMap` describe **how to transform values in a context**. They do not automatically turn a side-effecting callback into a pure one; and `Optional<TextValue>` does not automatically guarantee deep immutability if `TextValue` holds mutable elements.

The Functor/Monad laws help reason about composition **when callbacks and data types obey the appropriate contracts**. Immutability makes those assumptions easier to satisfy and verify.

## 27. Immutability and Recursion / Lazy Evaluation

A recursive function can pass state as values instead of mutating a shared variable:

```java
static long factorial(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("Invalid n");
    }
    return n <= 1 ? 1L : Math.multiplyExact(n, factorial(n - 1));
}
```

There is no global counter; each step relies on the inputs to that call. However, Java **does not guarantee tail-call optimization**, and deep recursion can overflow the stack. Using a loop with a local accumulator can also preserve a pure contract.

### Lazy Evaluation Does Not Remove Mutable Source Risks

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> mutable = new ArrayList<>(
    List.of(1, 2, 3)
);

var pipeline = mutable.stream()
    .map(n -> n * 2);

mutable.add(4);

List<Integer> result = pipeline.toList();
```

The result can observe the List mutated **before the terminal operation starts**, depending on how the source was created and the Stream's characteristics; creating a pipeline should not be treated as taking a snapshot of the values. If a pipeline executes while the source is modified improperly against the contract, undefined Stream API behavior may occur, including exceptions or unpredictable results.

To get a stable input for the pipeline:

```java
List<Integer> snapshot = List.copyOf(mutable);

List<Integer> stableResult = snapshot.stream()
    .map(n -> n * 2)
    .toList();
```

In this example, `Integer` is immutable, so a structural List snapshot suffices to represent stable values. **Do not hide I/O or mutation inside `map`/`peek` callbacks** because laziness/short-circuiting can prevent them from running the expected number of times.

## 28. Immutability Supports Concurrency, But Does Not Replace Transactions

A truly immutable value object can be **read concurrently** without locking to protect against mutations to that object itself.

```java
record Point(int x, int y) {}

Point shared = new Point(2, 3);

// Once the object is safely published, multiple threads
// can read x, y without causing races on those fields.
```

However, **object immutability** and **safe publication** are two related but distinct concerns.

### Java Memory Model and `final` Fields

In Java, `final` fields have special initialization guarantees when an object is constructed properly, especially if `this` is not allowed to escape the constructor. Yet that does not replace all **happens-before** rules required for sharing references, nor does it make an object pointed to by a final field immutable.

To publish new data to other threads, use an appropriate mechanism such as a `volatile` reference, synchronization, or utilities in `java.util.concurrent`.

```java
final class ConfigHolder {
    private volatile Config current =
        new Config(10, "standard");

    record Config(int retries, String mode) {}

    Config current() {
        return current;
    }

    void replace(Config next) {
        current = java.util.Objects.requireNonNull(next);
    }
}
```

Meaning:

- Each `Config` is an immutable value record.
- Readers obtain **a snapshot reference** and use it.
- The writer swaps the `volatile` reference; readers may observe an old or new Config according to permitted memory ordering.
- There is no per-field mutation of an old Config.

`volatile` is suitable for publishing and reading a single snapshot reference. It does not automatically create a multi-entity transaction, guarantee conditional updates against competing writers, or replace a database's consistent snapshot mechanism.

## 29. Immutability Does Not Mean Data Is Always Up to Date

A snapshot from a DB can be an immutable value yet **already stale immediately after reading**.

```text
T0: Reader fetches Snapshot(version=7, price=100)
T1: Writer updates DB to version=8, price=120
T2: Reader still computes on Snapshot(version=7, price=100)
```

The computation on the snapshot may be **pure and deterministic**, yet the write decision based on that snapshot may no longer be valid.

The design diagram should show:

```mermaid
flowchart LR
  A["[R] DB load"] --> B["[V] Snapshot version 7"]
  B --> C["[P] Decide"]
  C --> D["[W] Save if version still 7"]
  D --> E{"[C] Compare version"}
  E -->|Matched| F["Committed"]
  E -->|Mismatch| G["Conflict / reload"]
```

A conditional write must be executed **atomically at the storage layer**. If checking the version and performing an unconditional update happen in two separate steps, another writer can interleave in between.

**Immutability clarifies computation; consistency requires its own read/write contract.**

## 30. Immutability and Values Used as Map Keys

An immutable value with stable `equals`/`hashCode` is well-suited as a key:

```java
import java.util.HashMap;
import java.util.Map;

record Coordinate(int row, int column) {}

Map<Coordinate, String> labels = new HashMap<>();

Coordinate position = new Coordinate(2, 3);
labels.put(position, "Desk-A");

System.out.println(
    labels.get(new Coordinate(2, 3))
); // Desk-A
```

Two `Coordinate` records are distinct instances yet equal by value, so they serve as the same logical key.

### Mutable Keys Cause Hard-to-Find Bugs

```java
final class MutableKey {
    int id;

    MutableKey(int id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof MutableKey other
            && id == other.id;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(id);
    }
}
```

`MutableKey` compiles in Java 17+. If you insert the key into a `HashMap` and then mutate `id`, the hash code changes and the map may fail to locate the key at its previously stored slot. **Do not mutate fields used for equality/hashing after inserting an object into a hashed collection.**

### Comparators and Ordering

A `TreeSet`/`TreeMap` uses a comparator instead of hashing. If the comparator reads a mutable field, internal ordering may become inconsistent after the field changes. Using immutable value objects keeps ordering stable, though the comparator must still obey antisymmetry, transitivity, and other contract laws.

## 31. Immutability and Caching / Memoization

For a pure function:

\[
f(x)=y,
\]

the result can be reused for the same value `x` without re-reading external state.

```java
import java.util.HashMap;
import java.util.Map;

final class SquareCache {
    private final Map<Integer, Long> memo =
        new HashMap<>();

    long square(int n) {
        return memo.computeIfAbsent(
            n,
            value -> (long) value * value
        );
    }
}
```

The internal cache is mutable, so `square` **is not an operation completely free of state mutation when considering the whole implementation**; however, if the cache is a safely encapsulated detail that affects only cost, the value semantics can remain identical to the pure function `(long) n * n`.

### Do Not Memoize Environment-Reading Functions with Incomplete Keys

```java
// Not a pure function if price comes from current DB state:
// priceCache.computeIfAbsent(productId, repository::loadPrice);
```

When the DB price changes, the same `productId` no longer maps to a fixed value. A cache needs versioning, TTL, invalidation, or an appropriate consistency policy.

Additionally, caches can increase **retained heap**, require thread safety, and must handle mutable keys/values. Do not use memoization as proof that a function has been made pure.

## 32. Boundary Between Domain Model and Infrastructure

An ORM entity, framework request object, or SDK bean may be mutable to support its lifecycle.

```text
HTTP / Database / SDK (may be mutable, I/O)
                |
                v
       [Boundary] read + validate
                |
                v
      [Value] Domain snapshot
                |
                v
      [Pure] calculate / decide
                |
                v
      [Value] New snapshot / command
                |
                v
       [Boundary] save / publish
```

This model is commonly called **Functional Core / Imperative Shell**:

- **Core**: immutable values, pure functions, composition, domain invariants.
- **Shell**: reading clock, random, DB, files, HTTP, logging, transactions, retries.
- **Boundary**: converting mutable/live state into snapshots with clear ownership.

### No Conflict with OOP

OOP remains useful for encapsulation, polymorphism, and separation of responsibilities. An immutable class with `withX` methods is an OOP object that also fits functional style.

Not every business class must be a record; sometimes you need a class with a private constructor, factory, validation, and methods enforcing invariants. **Immutability is a design property, not the monopoly of a single syntax.**

## 33. Complete Java 17 Program: An Immutable Shopping Basket

The lab below builds a shopping basket that is **immutable by value**. You can place the entire code into `ImmutableBasketDemo.java` and compile it with Java 17+.

### Contract

- SKU is non-blank, `quantity` is positive, `unitPriceCents` is non-negative.
- `Basket.lines` holds an unmodifiable List and immutable `Line` elements.
- Updating quantity returns a **new Basket**.
- The old basket **does not change**.
- Totals use `Math.multiplyExact`/`Math.addExact` so `long` never silently overflows.
- Filtering/aggregation does not read the clock or database and does not mutate shared state.
- When building a basket from a mutable source, mutating the source afterward does not affect the snapshot.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class ImmutableBasketDemo {

    record Line(
            String sku,
            int quantity,
            long unitPriceCents) {

        Line {
            sku = Objects.requireNonNull(sku, "sku").strip();

            if (sku.isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        Line withQuantity(int nextQuantity) {
            return new Line(sku, nextQuantity, unitPriceCents);
        }

        long amountCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    record Basket(String id, List<Line> lines) {
        Basket {
            id = Objects.requireNonNull(id, "id").strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("Blank id");
            }

            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );

            Set<String> seen = new java.util.HashSet<>();
            for (Line line : lines) {
                Objects.requireNonNull(line, "line");
                if (!seen.add(line.sku())) {
                    throw new IllegalArgumentException(
                        "Duplicate SKU: " + line.sku()
                    );
                }
            }
        }

        Basket withQuantity(String sku, int nextQuantity) {
            Objects.requireNonNull(sku, "sku");
            if (nextQuantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }

            ArrayList<Line> updated =
                new ArrayList<>(lines.size());
            boolean found = false;

            for (Line line : lines) {
                if (line.sku().equals(sku)) {
                    updated.add(
                        line.withQuantity(nextQuantity)
                    );
                    found = true;
                } else {
                    updated.add(line);
                }
            }

            if (!found) {
                throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
                );
            }

            return new Basket(id, updated);
        }

        Basket add(Line newLine) {
            Objects.requireNonNull(newLine, "newLine");

            ArrayList<Line> updated =
                new ArrayList<>(lines);
            updated.add(newLine);

            // Constructor will validate duplicate SKU.
            return new Basket(id, updated);
        }

        long totalCents() {
            long total = 0L;

            for (Line line : lines) {
                total = Math.addExact(
                    total,
                    line.amountCents()
                );
            }

            return total;
        }
    }

    public static void main(String[] args) {
        ArrayList<Line> mutableSource =
            new ArrayList<>();

        mutableSource.add(new Line("BOOK", 2, 15_000L));
        mutableSource.add(new Line("PEN", 1, 10_000L));

        Basket original = new Basket(
            "B-1", mutableSource
        );

        // Caller mutates source after Basket was created.
        mutableSource.clear();

        System.out.println(original.lines().size()); // 2
        System.out.println(original.totalCents());    // 40000

        Basket changed =
            original.withQuantity("BOOK", 3);

        System.out.println(original.totalCents()); // 40000
        System.out.println(changed.totalCents());  // 55000

        Basket extended =
            changed.add(new Line("RULER", 1, 5_000L));

        System.out.println(extended.totalCents()); // 60000
        System.out.println(original.lines().size()); // 2
        System.out.println(changed.lines().size());  // 2
        System.out.println(extended.lines().size()); // 3

        // Calling original.lines().clear() would throw
        // UnsupportedOperationException.
    }
}
```

### Why Is the Demo Immutable Under the Domain Model?

- `Line` contains only `String` and primitives; it has no mutable fields.
- `Basket` contains only `String` and a snapshot List of immutable `Line`s.
- `Basket` has no setters; every update operation returns a new Basket.
- `List.copyOf` prevents the caller from modifying structure via the `lines()` accessor.
- `mutableSource.clear()` does not change the List inside Basket.
- `withQuantity` and `add` mutate only a newly created local `ArrayList`, never touching `original.lines`.
- `Math.*Exact` turns `long` overflow into an exception rather than silently changing the total.

### What the Demo Does Not Promise

- It does not perform transactions; a new Basket is not automatically saved to a DB.
- It does not guarantee the freshest snapshot if source data from a cache/ORM changes.
- It does not resolve conflicts when two writers update the same basket.
- It does not automatically provide idempotency for payment commands or event emission.
- It does not eliminate all allocations; each update may require a new List.
- If a mutable component is added to `Line`, deep immutability must be re-evaluated.

## 34. JUnit 5: Testing Immutability and Aliasing

JUnit 5 is a testing library **external to Java SE** and requires the corresponding dependency in the project. The illustrative tests assume the same package as `ImmutableBasketDemo`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableBasketDemoTest {

    @Test
    void sourceMutationDoesNotChangeBasket() {
        ArrayList<ImmutableBasketDemo.Line> input =
            new ArrayList<>();

        input.add(
            new ImmutableBasketDemo.Line("BOOK", 2, 100L)
        );

        var basket = new ImmutableBasketDemo.Basket(
            "B-1", input
        );

        input.clear();

        assertEquals(1, basket.lines().size());
        assertEquals(200L, basket.totalCents());
    }

    @Test
    void updateDoesNotModifyOriginal() {
        var basket = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line(
                    "BOOK", 2, 100L
                )
            )
        );

        var updated = basket.withQuantity("BOOK", 3);

        assertEquals(200L, basket.totalCents());
        assertEquals(300L, updated.totalCents());
        assertNotSame(basket, updated);
        assertEquals(1, basket.lines().size());
    }

    @Test
    void accessorDoesNotExposeMutableList() {
        var basket = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line("A", 1, 5L)
            )
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> basket.lines().clear()
        );

        assertEquals(5L, basket.totalCents());
    }

    @Test
    void duplicateSkuIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ImmutableBasketDemo.Basket(
                "B-1",
                List.of(
                    new ImmutableBasketDemo.Line("A", 1, 5L),
                    new ImmutableBasketDemo.Line("A", 2, 7L)
                )
            )
        );
    }

    @Test
    void arithmeticOverflowIsDetected() {
        var basket = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line(
                    "A", 2, Long.MAX_VALUE
                )
            )
        );

        assertThrows(
            ArithmeticException.class,
            basket::totalCents
        );
    }
}
```

### Four Layers of Testing to Distinguish

1. **Value:** computation results are correct and consistent for the same input.
2. **Non-mutation of source:** the old Basket and input List retain their prior contents.
3. **No mutable state leakage:** mutating the collection returned from an accessor is rejected, or does not affect the object.
4. **Domain invariants:** duplicate SKUs, negative/zero quantities, negative prices, and overflows are handled according to contract.

A test that invokes a function twice and gets the same output **is not enough to prove purity** if the function can still write logs or increment a counter. You must inspect both side effects and implementation dependencies.

## 35. Property-Based Testing and Update Laws

For an update operation that does not mutate the old version, one can check:

\[
update(original,change) = updated
\]

and simultaneously:

\[
observe(original)_{\text{after}}=
observe(original)_{\text{before}}.
\]

Example:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class BasketLawTest {
    @Test
    void updatingOneLineDoesNotChangeOtherLine() {
        var original = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line(
                    "A", 1, 10L
                ),
                new ImmutableBasketDemo.Line(
                    "B", 2, 20L
                )
            )
        );

        var snapshot = List.copyOf(original.lines());
        var next = original.withQuantity("A", 3);

        assertEquals(snapshot, original.lines());
        assertEquals(2, next.lines().get(1).quantity());
        assertEquals(1, original.lines().get(0).quantity());
        assertEquals(3, next.lines().get(0).quantity());
    }
}
```

### Using Generators with Valid Bounds

A property-based framework like jqwik can generate Baskets with unique SKUs, positive quantities, and prices within a range that does not overflow. When overflow occurs, verify the **correct error branch** rather than treating an exception as an implementation bug.

Useful properties:

- Updating one SKU does not change other SKUs.
- The total after update equals the old total minus the old line amount plus the new line amount, within exact arithmetic bounds.
- Removing or adding an element in one version does not alter the old version.
- The same snapshot and same operation yield `equals` results.
- Constructors do not retain aliases that allow structural mutation.
- Copies have stable equality/hashCode based on components.

**Note:** generators producing invalid data only test validation, not update laws. You need generators for both kinds of tests, each with its own goal.

## 36. Trade-offs to Evaluate Before Choosing Immutability

| Aspect | Immutable value | Controlled mutable object |
| --- | --- | --- |
| Reasoning & debugging | Easy to trace before/after versions | Must track who mutated and when |
| Function composition | Often safer by default | Risk of callbacks mutating inputs |
| Caching & Map keys | Stable hash/equality if designed properly | Key can change after insertion |
| Concurrency | Reduces locking on value state | Requires ownership/synchronization |
| Updates | Creates new values/structures | In-place edits may copy less |
| Allocation | Can be high with full copies | Can be lower for repeated updates |
| Passing data across layers | Clear snapshots | Risk of aliases/lazy state |
| Very large data | Persistent structures/chunking may fit | Local mutable buffers can be efficient |
| ORM/SDK | Often requires adapter mapping | Entity lifecycle may be supported directly |
| Maintenance | Fewer hidden states | Requires clear mutation rules and lifecycle management |

**There is no single right choice for every use case.** An algorithm building large data on a single thread can use a local mutable builder and freeze at the boundary. A performance-critical cache can keep explicitly synchronized mutable state. The goal is **keeping effects intentional and avoiding uncontrolled shared mutation rights**.

### Do You Need to Optimize Immediately?

Before replacing List copies with a persistent collection:

1. Identify the actual bottleneck: throughput, latency, GC, or retained heap.
2. Measure update frequency and collection sizes.
3. Compare options under the same workload.
4. Verify correctness and immutability contracts still hold.
5. Weigh dependencies and code clarity.

Optimize software with measurements, not slogans like "functional is always fast" or "immutable is always expensive".

## 37. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`final List` is an unmodifiable List" | Only the variable reference cannot be reassigned; the list may still be mutable |
| "`final class` is an immutable class" | The class can still contain mutable fields and mutators |
| "`record` is deeply immutable by default" | Record component references can point to mutable objects |
| "`effectively final` makes a callback pure" | A lambda can still mutate captured objects or perform I/O |
| "No setters means it cannot be mutated" | Accessors may return mutable aliases |
| "`Collections.unmodifiableList` is a snapshot" | It is a view that can reflect changes in the backing list |
| "`List.copyOf` deep-copies every element" | It only snapshots the List structure, not beans |
| "`List.copyOf` always creates a new object" | It may reuse a suitable immutable input |
| "`Stream.toList` equals `Collectors.toList` in every way" | The two APIs differ in mutability and null contracts |
| "`List.of` implies arbitrary business iteration order for Sets/Maps too" | List preserves element order; do not infer order for Set/Map |
| "`Map.copyOf` makes mutable values immutable" | Mutable values can still change through aliases |
| "`StringBuilder` is immutable because `String` is immutable" | `StringBuilder` is mutable; only `toString` creates a String value |
| "Any internal mutation destroys domain purity" | Encapsulated local mutation can conform to a value contract |
| "Immutable updates mean variables cannot be reassigned" | A variable can be reassigned to a new object without mutating the old object |
| "Immutable structures cannot share structure" | Persistent structures safely share immutable nodes |
| "Immutable is always thread-safe in every system" | Safe publication and consistency with external state are still needed |
| "An immutable object is always fresh data" | Snapshots can become stale |
| "Using immutables removes the need for transactions" | DB writes still need isolation/versioning/idempotency |
| "Immutability automatically makes every function pure" | Functions can still read clocks, randoms, DBs, or write logs |
| "Immutable is always faster / slower" | Depends on workload and data structures |
| "Value records can use `==` instead of `equals`" | `==` compares references; `equals` typically expresses value equality |
| "Not using `final` means the object is mutable" | The binding can change while the pointed-to values remain immutable |

## 38. Checklist When Designing an Immutable Value Object

- [ ] Are fields `private` and `final`, or inside a record?
- [ ] Can the class be subclassed to break the contract?
- [ ] Does the constructor validate nulls, numeric bounds, duplicates, and invariants?
- [ ] Does it retain aliases to mutable input Lists/Maps/Sets/arrays/Dates/beans?
- [ ] Are elements inside collections already immutable values?
- [ ] Do getters/accessors expose mutable arrays/Dates/Lists?
- [ ] Is `List.copyOf` used in the right places without confusing it with an unmodifiable view?
- [ ] Was it checked whether `Collections.unmodifiableList` still reflects the backing list?
- [ ] Do update operations return a new object instead of mutating the original?
- [ ] Is internal mutation, if any, strictly scoped in ownership and unleaked?
- [ ] Are `equals`/`hashCode` stable for use as keys/caches?
- [ ] If shared across threads, are safe publication and consistent input sources ensured?
- [ ] If using DB snapshots, are versioning/isolation checked upon writing back?
- [ ] If computation needs clock/random/I/O, are those pushed out to the boundary?
- [ ] Are Stream callbacks pure and free from interfering with shared state?
- [ ] Were tests written to mutate the source after creation and mutate data returned by accessors?
- [ ] Were copy/GC costs measured when handling large datasets?

## 39. Practice Exercises

### Exercise 1 — `final` and ArrayList

```java
final java.util.List<Integer> xs =
    new java.util.ArrayList<>();

xs.add(3);
```

Is the `add` statement valid? Why?

**Answer:** Yes. `final` prevents reassigning `xs`, but the List is a mutable `ArrayList`.

### Exercise 2 — `final` and Arrays

```java
final int[] xs = {1, 2};
xs[0] = 9;
```

Does the array's value change?

**Answer:** Yes. `final` does not lock array elements.

### Exercise 3 — Effectively Final

A lambda captures `List<String> names` and calls `names.add("A")`. The variable `names` is not reassigned; is the callback pure?

**Answer:** No. It mutates the captured object, producing an observable side effect.

### Exercise 4 — Record and Mutable List

`record Team(List<String> members) {}` stores the caller's ArrayList directly. After creating Team, the caller adds an element. Can `team.members()` change?

**Answer:** Yes, it can change because both the record and caller point to the same mutable List. Records do not automatically defensive-copy.

### Exercise 5 — Unmodifiable View

With `view = Collections.unmodifiableList(source)`, if `source.add(x)` is called, what happens to `view`?

**Answer:** The view reflects changes to the backing list. It is not a snapshot.

### Exercise 6 — Snapshot and Deep Copy

Is `List.copyOf(List<MutableBean>)` enough to guarantee beans cannot change?

**Answer:** No. It only protects the List structure. Each bean must be converted into an immutable value or have bean ownership guaranteed.

### Exercise 7 — Defensive Arrays

A class stores `final int[] scores` and returns `scores` directly in its getter. Rewrite it so callers cannot mutate internal state.

**Answer:** Clone the array in the constructor and clone it in the getter; or only expose accessors returning individual elements/summaries.

### Exercise 8 — Date and Instant

Why is `Instant` generally better suited than `Date` for an immutable domain model?

**Answer:** `Instant` is immutable; `Date` is mutable and requires defensive copies on both input and output in value classes.

### Exercise 9 — Updating Value Objects

Given `record Point(int x,int y)`, write `moveRight` returning a new Point without mutating the original.

**Answer:** `Point moveRight(Point p) { return new Point(p.x()+1, p.y()); }`, using `Math.addExact` to catch overflow if needed.

### Exercise 10 — Reassigning a Variable Without Mutating an Object

```java
Balance current = new Balance(100);
current = current.deposit(10);
```

Does this violate `Balance`'s immutability?

**Answer:** No. The variable name is reassigned to a new value; the old object remains unmutated.

### Exercise 11 — Local Mutation

May a business-pure function use a local `ArrayList` to accumulate items and return `List.copyOf`?

**Answer:** Yes, provided mutation/shared state does not leak and the output is deterministic from inputs. It can be an efficient implementation of a value transformation.

### Exercise 12 — Persistent Collections

What is the strength of structural sharing? Does it automatically make mutable beans inside immutable?

**Answer:** It preserves old versions and reuses unchanged structural parts instead of copying everything. It does not change the mutability of the elements.

### Exercise 13 — Safe Publication

An object has `final` fields, yet another thread reads an improperly published reference. Can we claim the entire system is race-free?

**Answer:** No. You must understand the Java Memory Model, construction rules, and safe publication; moreover, external sources and writes can still race.

### Exercise 14 — Stale Snapshot

An immutable DTO is fetched from DB version 7, after which the DB becomes version 8. Can computation on the DTO be pure? Is writing back automatically safe?

**Answer:** Computation can be pure with respect to the snapshot. Writing back requires a version check or appropriate transaction to prevent stale updates.

### Exercise 15 — HashMap Key

Why should you avoid using a mutable key whose `hashCode` depends on fields that can change?

**Answer:** After the key changes, its hash differs from the stored slot and lookups can fail. Immutable keys keep hashes and equality stable.

### Exercise 16 — Memoization

Is a function computing the current exchange rate for a currency pair pure? Is caching solely by currency pair always right?

**Answer:** Not pure if reading live rates from a DB/API; caching by currency pair lacks timestamp/version info and can become stale. A clear freshness policy is needed.

### Exercise 17 — Stream Filtering

A Stream on a mutable List was created yesterday, and its terminal operation runs today. Can the source be considered snapshotted as of yesterday?

**Answer:** No. Streams are generally lazy and do not automatically snapshot at pipeline declaration time. For stability, capture the value first and build the Stream from the snapshot.

### Exercise 18 — Testing the Basket

With `ImmutableBasketDemo`, add a test proving `withQuantity("BOOK", 3)` does not mutate the previous Basket.

**Answer:** Create the old Basket, call `withQuantity`, assert the old total is still 40_000 and the new total is 55_000; also compare the old List/Lines against a pre-update snapshot.

### Exercise 19 — Adding an Element

Use `Basket.add` to add an SKU that duplicates an existing SKU. What is the expected outcome?

**Answer:** The new Basket's constructor rejects duplicate SKUs with `IllegalArgumentException`. The old Basket remains unchanged.

### Exercise 20 — Performance Trade-off

A program updates one element in a one-million-element List every 5 ms, doing `new ArrayList<>(original)` each time. Should full copy-on-write be kept by default?

**Answer:** No. Measure allocation/latency and consider persistent structures, suitable data structures, batch updates, or local mutable ownership. Data contracts and concurrency guarantees must still be preserved.

## 40. Summary

**Immutability** concerns the **stability of observable state**, whereas a variable "assigned only once" concerns the **binding rule of a variable/reference name**. In Java, `final` on a variable, parameter, or field prevents reassigning that reference, but does not automatically prevent modifying an `ArrayList`, array, `Date`, or bean behind the reference. `final class` and `record` likewise do not automatically guarantee deep immutability when they contain mutable components.

To design immutable value objects, you must **control the entire reference graph and ownership**: validate in constructors, snapshot mutable data on input, do not leak mutable references on output, and update by creating new values. Distinguish `List.copyOf` from `Collections.unmodifiableList`; understand that ordinary collection copies are **shallow with respect to reference elements**. A persistent structure can share immutable nodes, but cannot lock down a mutable JavaBean through structural sharing alone.

Immutability aids reasoning about **pure functions**, composition, recursion, Streams, Functor/Monad laws, equality, caching, and many concurrency problems. Yet it **does not make every function pure**, does not guarantee input snapshots were read consistently, and does not automatically solve safe publication, transactions, or stale data. At boundaries involving I/O, clocks, randomness, and databases, explicit effect policies are still required.

**Final principle:** do not merely ask "is the variable `final`?" Ask **"which values truly cannot change; does anyone still hold an alias to mutate them; how far does a copy protect; and do update operations produce new values or mutate shared state?"** Answering those four questions clearly is the foundation for applying immutable data correctly and pragmatically in Java.
