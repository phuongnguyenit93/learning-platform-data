# Reference Aliasing and Mutation Through Another Access Path

You write a function that only **reads** a list of orders and believe its result cannot change. Yet elsewhere in the program, another piece of code calls `add` on that very same list. The reading function suddenly receives different data even though it contains no mutating statements itself. That is a core bug pattern that **immutable data** and **functional programming** thinking aim to help us control: **reference aliasing**.

Aliasing occurs when **two or more access paths lead to the same mutable object or region of state**. One path performs a mutation; the other path observes that change. The issue does not depend on whether variables share the same name, are declared `final`, or reside in different functions. If they point to the same mutable state, behavior can depend on **who writes first, who reads later, and where**.

In the **FUNCTIONAL_PROGRAMMING** module, we study pure functions, immutable data, higher-order functions, and composition. All rely on reasoning about **values** rather than chasing hidden mutation histories across many places. This lesson explains aliasing at the language-model level, how it appears in Java and TypeScript, data-protection techniques, and trade-offs when actually applying them in software design.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **variable**, **reference**, **object**, **value**, and **access path**.
2. Recognize direct and indirect aliasing through parameters, fields, collections, closures, and API return values.
3. Explain why mutating through one alias can alter the result of code that performs no mutation itself.
4. Distinguish **changing a reference** from **changing the state of the referenced object**.
5. Distinguish **structural immutability**, **deep immutability**, **read-only view**, and **snapshot**.
6. Understand that `final` in Java, `readonly` in TypeScript, and `Object.freeze` in JavaScript solve different problems.
7. Apply **defensive copying** at the right input/output boundaries; recognize the limits of shallow copying.
8. Design value objects that do not expose mutable arrays, lists, or child objects.
9. Analyze the relationship between aliasing, pure functions, and **referential transparency**.
10. Understand why **ownership**, snapshots, persistent data structures, and structural sharing reduce unintended mutations.
11. Identify race risks, safe publication issues, and inconsistent snapshots when multiple threads access data concurrently.
12. Write tests proving data is not mutated **through another path** after an API returns a result.

## 1. Mental Model: A Reference Variable Is Not the Object Itself

Suppose we have:

```java
import java.util.ArrayList;
import java.util.List;

List<String> first = new ArrayList<>();
first.add("An");

List<String> second = first;
```

In Java, `first` and `second` are **two reference variables**. The assignment `second = first` copies the **reference value** — it does not create a new `ArrayList`.

```text
   first  ─────────┐
                   │
                   ▼
             ArrayList object
                ["An"]
                   ▲
                   │
   second ─────────┘
```

When executing:

```java
second.add("Bình");

System.out.println(first);  // [An, Bình]
System.out.println(second); // [An, Bình]
```

`first` was neither reassigned nor used to call `first.add(...)`, yet it still sees the new element. Because **the same object** was modified through another access path.

### 1.1. Five Concepts to Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Variable** | A name used to hold a value, which may be a reference | `first`, `second` |
| **Reference** | A value allowing access to an object | The result of `new ArrayList<>()` assigned to a variable |
| **Object** | An instance with state and behavior | An actual `ArrayList` |
| **Access path** | A chain of expressions leading to state | `first.get(0)`, `order.customer().address()` |
| **Alias** | Multiple access paths to the same state | `first` and `second` pointing to the same list |

Aliasing **is not inherently a bug**. For genuinely immutable data, multiple aliases reading the same object is often very useful. The problem arises when **state can change and that change is not controlled by contract**.

### 1.2. Do Not Confuse Value Equality with Reference Identity

```java
import java.util.ArrayList;
import java.util.List;

List<String> left = new ArrayList<>(List.of("A"));
List<String> right = new ArrayList<>(List.of("A"));

System.out.println(left == right);      // false
System.out.println(left.equals(right)); // true
```

These two lists are **different objects** yet have **the same contents** under `List.equals`. Modifying `left` does not modify `right` because there is no shared alias to the outer list.

Conversely:

```java
List<String> alias = left;
System.out.println(alias == left); // true
```

`==` compares references for objects, while `equals` can define value comparison. Do not use `==` to prove two value objects have identical contents, and do not use `equals` to prove they share no child objects.

### 1.3. A More Accurate Way to Speak

Instead of "`second` is a copy of `first`", say:

> "`second` is assigned **the same reference** that `first` holds."

That phrasing makes clear why mutation through one variable can be observed from another.

## 2. Changing a Reference Differs from Mutating an Object

A common confusion is thinking variable reassignment and object mutation are the same action.

```java
import java.util.ArrayList;
import java.util.List;

List<String> a = new ArrayList<>(List.of("A"));
List<String> b = a;

a = new ArrayList<>(List.of("X"));

System.out.println(a); // [X]
System.out.println(b); // [A]
```

This time `a = new ArrayList<>(...)` makes `a` point to a **new object**; `b` still points to the old object.

```text
Before reassignment:
  a ──┐
      ├──> list-1 ["A"]
  b ──┘

After reassigning a:
  a ──────> list-2 ["X"]
  b ──────> list-1 ["A"]
```

If we replace the assignment with `a.add("X")`, then **the same list-1** is mutated and both aliases observe the change.

### 2.1. `final` Only Forbids Reassigning the Reference

```java
import java.util.ArrayList;
import java.util.List;

final List<String> items = new ArrayList<>();
items.add("A"); // Valid.
items.add("B"); // Valid.

// items = new ArrayList<>(); // Compile error: final variable.
```

`final` guarantees the variable `items` cannot be reassigned after initialization; **it does not prevent mutating the `ArrayList` object**. A `private final List<...>` field can also hold a reference to a mutable list.

### 2.2. Java Passes Arguments by Value, Including References

```java
import java.util.ArrayList;
import java.util.List;

class ArgumentExample {
    static void mutate(List<String> input) {
        input.add("B");
    }

    static void reassign(List<String> input) {
        input = new ArrayList<>(List.of("X"));
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("A"));

        mutate(source);
        System.out.println(source); // [A, B]

        reassign(source);
        System.out.println(source); // [A, B]
    }
}
```

Java is **pass-by-value**: the parameter `input` receives a copy of the **reference value**. The method can mutate the shared object through that reference. However, reassigning `input` only changes the local variable inside the method, not `source` in the caller.

This is especially important when evaluating whether a function is pure: the signature `void mutate(List<T>)` does not tell the whole story; **the effect of mutating the passed-in object** is part of its behavior.

## 3. Aliasing Can Come from Many Paths, Not Just Two Adjacent Variables

In real applications, two references often live in **two different functions, classes, or layers**. Common sources of aliasing:

1. **Reference assignment:** `b = a`.
2. **Parameter passing:** a method receives a reference to an object owned by the caller.
3. **Storing in a field:** a constructor receives a list and stores the raw reference.
4. **Returning a field:** a getter returns a reference to an internal mutable collection.
5. **Containers holding mutable objects:** two different lists contain the same element.
6. **Container views:** `subList` or `Collections.unmodifiableList` reflecting a backing collection.
7. **Closure/lambda capture:** a function created earlier retains a reference to state modified later.
8. **Caches or singletons:** multiple places hold the same shared object.
9. **Multithreaded systems:** workers read/write the same instance concurrently.

### 3.1. Aliasing via Constructor: Leaking Input Ownership

```java
import java.util.ArrayList;
import java.util.List;

final class UnsafeTeam {
    private final List<String> members;

    UnsafeTeam(List<String> members) {
        this.members = members; // Keeps raw alias.
    }

    List<String> members() {
        return members; // Exposes alias outward again.
    }
}

class ConstructorAliasDemo {
    public static void main(String[] args) {
        List<String> source =
            new ArrayList<>(List.of("An"));

        UnsafeTeam team = new UnsafeTeam(source);
        source.add("Bình");
        System.out.println(team.members()); // [An, Bình]

        team.members().add("Chi");
        System.out.println(source); // [An, Bình, Chi]
    }
}
```

There are two mutation paths **at completely separate locations in code**:

- The caller mutates `source` after creating `team`.
- Another caller fetches `team.members()` and mutates the team's list.

`private final` provides no protection because the reference is stored and published without an ownership contract.

### 3.2. Indirect Aliasing via Getters

An API `getItems()` does not by itself declare whether callers may mutate the output or whether the output is a snapshot. If it returns an internal mutable list, callers can accidentally break invariants:

```java
// API anti-pattern:
// public List<OrderLine> items() {
//     return internalMutableItems;
// }
```

In a clearer design, the method should return a **contract-safe value**: an immutable snapshot when the caller needs a point-in-time capture, or a restricted view if the API intentionally publishes a *live view* and users understand it will change.

### 3.3. Aliasing via Higher-Order Functions and Closures

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

class ClosureAlias {
    public static void main(String[] args) {
        List<String> state =
            new ArrayList<>(List.of("A"));

        Supplier<Integer> size = state::size;

        System.out.println(size.get()); // 1
        state.add("B");
        System.out.println(size.get()); // 2
    }
}
```

`Supplier<Integer>` takes no parameters, yet **is not a pure function**: its output depends on external state modified through the `state` alias. Using higher-order functions or lambdas does not automatically eliminate side effects or state dependencies.

### 3.4. Hidden Aliasing via Static Caches

```java
// Anti-pattern if callers are permitted to mutate the returned map:
// static final Map<String, Integer> CACHE = new HashMap<>();
//
// static Map<String, Integer> cacheView() {
//     return CACHE;
// }
```

Multiple callers can observe and mutate the same `CACHE`. Even though the method name contains `View`, it returns a mutable reference. This is a form of **shared mutable state** that makes code hard to reason about, especially when combined with concurrency.

## 4. Relationship to Pure Functions and Referential Transparency

Consider the function:

```java
import java.util.List;

static long total(List<Integer> values) {
    return values.stream()
        .mapToLong(Integer::longValue)
        .sum();
}
```

The function does not mutate the list and performs no I/O. If `values` is a **stable value throughout the call and across comparisons**, identical contents yield identical results.

However:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> input = new ArrayList<>(List.of(2, 3));

System.out.println(total(input)); // 5
input.add(10);
System.out.println(total(input)); // 15
```

Both calls have **the same object reference** yet **different input state at two points in time**. One should not say "the pure function failed because the same reference returned two results." The proper premise is **the same input value**; here the collection's value changed.

Aliasing makes **keeping input values unchanged** difficult to guarantee, because another location can mutate it without the current function knowing. Thus designing immutable data helps:

- Avoid tracing mutation histories to understand results.
- Produce reusable and testable snapshots.
- Reduce discrepancies between reads inside a pipeline.
- Enable easier reasoning about function composition.
- Reduce race risks when multiple places only read.

### 4.1. Expression Equivalence Requires State Premises

In FP, **referential transparency** means an expression can be replaced by its value without changing program behavior in the corresponding context.

For `f(x)`, the reasoning "replace every call with a precomputed value" holds only when **all facts determining the result** remain unchanged:

```java
// Not equivalent if sharedList can be mutated between the two calls:
// int a = f(sharedList);
// externalMutation(sharedList);
// int b = f(sharedList);
```

Without mutation—or when inputs are immutable snapshots—substituting expressions by value becomes far simpler.

### 4.2. Local Mutation Differs from External Alias Mutation

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> input) {
    List<Integer> local = new ArrayList<>(input.size());
    for (int x : input) {
        local.add(Math.multiplyExact(x, x));
    }
    return List.copyOf(local);
}
```

The code uses `add` but only mutates a **buffer created exclusively for that call**. There is no external access path to the buffer prior to freezing. With stable and valid inputs, it can preserve value-pure behavior: same input → same result list or same overflow error, without mutating the source.

Conversely:

```java
// Anti-pattern:
// static List<Integer> squaresInPlace(List<Integer> input) {
//     for (int i = 0; i < input.size(); i++) {
//         input.set(i, input.get(i) * input.get(i));
//     }
//     return input;
// }
```

This function mutates a list to which the caller may hold an alias. The outside world can observe the side effect, and repeated calls are no longer simply equivalent.

**Not every mutation violates functional thinking:** the main issue is **mutation observable through another alias** or affecting uncontrolled input values.

## 5. An Object Graph Can Have Aliases at Multiple Levels

Two variables do not need to point to the same **outermost list** to have an alias. They can hold references to **the same mutable element**.

```java
import java.util.ArrayList;
import java.util.List;

final class MutableAddress {
    String city;
    MutableAddress(String city) {
        this.city = city;
    }
}

MutableAddress address = new MutableAddress("Hà Nội");
List<MutableAddress> first = new ArrayList<>(List.of(address));
List<MutableAddress> second = new ArrayList<>(first);

System.out.println(first == second);        // false
System.out.println(first.get(0) == second.get(0)); // true

second.get(0).city = "Đà Nẵng";
System.out.println(first.get(0).city);       // Đà Nẵng
```

The two outer lists are **two distinct objects**, yet the inner element is shared.

```text
    first ────> List A ──────┐
                            │
                            ▼
                     MutableAddress
                       city: "Hà Nội"
                            ▲
                            │
    second ───> List B ──────┘
```

A mutation at `second.get(0).city` changes the result of `first.get(0).city`. This is **aliasing through nested structures**.

### 5.1. Shallow Copy Only Duplicates the Outer Shell

```java
List<MutableAddress> copied = new ArrayList<>(first);
```

`new ArrayList<>(first)` creates a new list and copies **element references**; it does not create a new `MutableAddress`. We call this a **shallow copy**.

| Operation | Creates new list? | Creates new elements? | Does mutating child via alias affect copy? |
| --- | --- | --- | --- |
| `other = original` | No | No | Yes |
| `new ArrayList<>(original)` | Yes | No | Yes |
| `List.copyOf(original)` | Structural snapshot by contract | No | Yes if element is mutable |
| Copy each element into a value object | Yes | Yes for converted elements | No if the entire new value is immutable |

### 5.2. Do Not Infer That an Immutable Collection Implies an Immutable Object Graph

```java
import java.util.List;

MutableAddress a = new MutableAddress("Hà Nội");
List<MutableAddress> snapshot = List.copyOf(List.of(a));

a.city = "Huế";
System.out.println(snapshot.get(0).city); // Huế
```

`List.copyOf` prevents callers from calling `add`/`remove` through the output list and protects structure against mutations of a mutable source list; **it does not deep-copy elements**.

### 5.3. "Immutability" Must Specify Which Layer

At least three levels are frequently conflated:

- **Immutable reference:** a variable/field cannot be reassigned.
- **Immutable structure:** element count, keys, or order cannot be changed through the collection API.
- **Deeply immutable observable value:** all meaningful data reachable from the object cannot change through valid access paths.

An API can achieve level one without achieving level two, or achieve level two without achieving level three.

## 6. Unmodifiable View and Snapshot: Same When Reading, Different Over Time

Two commonly misunderstood Java APIs:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));

List<String> view =
    Collections.unmodifiableList(source);
List<String> snapshot =
    List.copyOf(source);

source.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

At initial creation time, both `view` and `snapshot` contain `["A"]`, and both reject `add` via the resulting reference. Yet they have **different contracts over time**:

- `Collections.unmodifiableList(source)` creates a **view disallowing modification through the view itself**, while `source` can still change and the view reflects the new state.
- `List.copyOf(source)` creates an **unmodifiable structural snapshot** independent of subsequent mutations to `source`; the JDK may reuse certain suitable unmodifiable lists per API, not necessarily physically copying every time.
- Neither **makes mutable elements referenced inside immutable**.

### 6.1. Counterexample: A "Read-Only" View Still Changes

```java
import java.util.List;
import java.util.ArrayList;
import java.util.Collections;

List<String> backing = new ArrayList<>(List.of("A"));
List<String> readonly = Collections.unmodifiableList(backing);

try {
    readonly.add("B");
} catch (UnsupportedOperationException expected) {
    System.out.println("Cannot mutate through readonly");
}

backing.add("C");
System.out.println(readonly); // [A, C]
```

Rejecting mutation **through one access path** is insufficient to prove a value cannot be changed **through another path**. That is the crux of aliasing.

### 6.2. Snapshots Also Have Preconditions

`List.copyOf` contractually rejects `null` elements. It is a **structural** snapshot and does not guarantee element values are immutable. If the source is mutated concurrently by another thread during copying, you must not assume the snapshot is an **atomic capture**; synchronization or a stable source is required.

### 6.3. Choosing the Right Tool for the Requirement

| Purpose | Suitable strategy | Conditions |
| --- | --- | --- |
| Only prevent caller from mutating directly via view, accepting live data | `Collections.unmodifiableList(backing)` | Backing list may change; document clearly |
| Want result structure unchanged when source changes after call | `List.copyOf(source)` | Mutable elements still need handling |
| Want value snapshot at every level | Copy/convert elements into immutable value objects | Must understand object graph and costs |
| Want to freeze after a single build pass | Mutable local builder then freeze once | Do not let builder escape before freeze |
| Want multiple versions with sharing | Persistent immutable structure | Shared components must not be mutated |

### 6.4. Map and Set Have Similar Traps

`Collections.unmodifiableMap(mutableMap)` is merely a view over the original map. `Map.copyOf(mutableMap)` creates an independent unmodifiable structure semantically, yet **has no guarantee of preserving insertion order**. If the contract needs both a snapshot and ordering, design an appropriate representation rather than mechanically swapping APIs.

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> source = new LinkedHashMap<>();
source.put("B", 2);
source.put("A", 1);

Map<String, Integer> orderedSnapshot =
    Collections.unmodifiableMap(
        new LinkedHashMap<>(source)
    );
```

For immutable `String` and `Integer`, the snapshot can be iterated in `LinkedHashMap` insertion order. If values are mutable objects, value-level alias risks still remain.

## 7. Java `record`: Conciseness Does Not Mean Deep Immutability

Records let you define **data structures with fixed components** and automatically generate accessors, constructors, `equals`/`hashCode`/`toString`. However, a record can hold references to mutable objects:

```java
import java.util.List;

record UnsafeBasket(List<String> items) {}
```

`items` is a component stored in a final field of the record, yet that does not automatically copy the List.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
UnsafeBasket basket = new UnsafeBasket(source);

source.add("B");
System.out.println(basket.items()); // [A, B]

basket.items().add("C");
System.out.println(source); // [A, B, C]
```

We inadvertently gave both the caller and the record itself **the same mutation rights over one collection**.

### 7.1. Copy in the Constructor to Block Incoming Aliases

```java
import java.util.List;
import java.util.Objects;

record Basket(List<String> items) {
    Basket {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
    }
}
```

In a record's **compact constructor**, reassign the `items` parameter to normalize it before Java assigns it to the field. External code can keep `source` and mutate it, yet `basket.items()` remains a structural snapshot as of initialization time.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
Basket basket = new Basket(source);

source.add("B");
System.out.println(basket.items()); // [A]

// basket.items().add("C"); // UnsupportedOperationException.
```

This works because `String` is immutable. With `List<MutableAddress>`, `List.copyOf` is not enough — elements must be converted to an unmodifiable value type, such as `record Address(String city)`.

### 7.2. Arrays Need Copying in Both Constructor and Accessor

Java arrays are mutable, and a record's default accessor returns the same reference:

```java
record UnsafeBytes(byte[] data) {}
```

Both the caller holding the input array and callers receiving `data()` can mutate the buffer. How to block this:

```java
import java.util.Objects;

record ByteSnapshot(byte[] data) {
    ByteSnapshot {
        data = Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }
}
```

Reasons for **two-way copying**:

1. If you only clone in the constructor, a caller can still mutate the field via the array returned by the accessor.
2. If you only clone in the accessor, a caller can still mutate the original array passed in after the constructor runs.

```java
byte[] original = {1, 2};
ByteSnapshot snapshot = new ByteSnapshot(original);

original[0] = 99;
System.out.println(snapshot.data()[0]); // 1

byte[] exposed = snapshot.data();
exposed[1] = 77;
System.out.println(snapshot.data()[1]); // 2
```

### 7.3. Special Note on Equality of Records Containing Arrays

By default, a record's `equals` for a `byte[]` component compares arrays by **reference**, not by content like `Arrays.equals`. Because the `data()` accessor also clones, two `ByteSnapshot`s with identical byte data **are not necessarily `equals` as expected for a value object**.

If the API requires content-based **value equality**, you can override `equals` and `hashCode` consistently:

```java
import java.util.Arrays;
import java.util.Objects;

record ValueBytes(byte[] data) {
    ValueBytes {
        data = Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ValueBytes v
            && Arrays.equals(this.data, v.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
```

Weigh copying costs and equality according to requirements. If data is large, consider a wrapper type with a controlled read API or another immutable representation; do not call a record containing an array **immutable by value** without properly handling aliasing and equality.

## 8. Views and Special Aliases: `subList`, Array Views, Buffers

Some APIs look like they create a new collection, yet actually create a **window into original memory**.

### 8.1. `subList` Is a View

```java
import java.util.ArrayList;
import java.util.List;

List<String> source =
    new ArrayList<>(List.of("A", "B", "C"));

List<String> slice = source.subList(0, 2);
slice.set(0, "X");

System.out.println(source); // [X, B, C]
```

`subList` shares the backing list by contract. If the backing list is **structurally modified outside the view**, `subList` semantics have restrictions; do not rely on it as a stable snapshot.

To take a structural snapshot of a slice:

```java
List<String> independent = List.copyOf(source.subList(0, 2));
```

This protects against subsequent structural changes to the source list; if elements are mutable, nested aliases still need handling.

### 8.2. `Arrays.asList` Is Typically Backed by an Array

```java
import java.util.Arrays;
import java.util.List;

String[] data = {"A", "B"};
List<String> view = Arrays.asList(data);

data[0] = "X";
System.out.println(view.get(0)); // X

view.set(1, "Y");
System.out.println(data[1]); // Y
```

An `Arrays.asList` list has a fixed size, yet **allows `set` mutations** and reflects the source array. Do not confuse fixed-size with an immutable snapshot.

### 8.3. `ByteBuffer.asReadOnlyBuffer` Does Not Mean Underlying Data Is Immutable

```java
import java.nio.ByteBuffer;

ByteBuffer mutable = ByteBuffer.allocate(2);
mutable.put(0, (byte) 10);

ByteBuffer readonly = mutable.asReadOnlyBuffer();
mutable.put(0, (byte) 50);

System.out.println(readonly.get(0)); // 50
```

`asReadOnlyBuffer` prevents writing **through the read-only buffer**, yet may share backing contents with the original mutable buffer. It does not create a deep snapshot by default. This is a clear example that "read-only API" and "value cannot change anywhere" are **two different contracts**.

### 8.4. An Immutable List Can Still Hold References to Mutable Resources

An unmodifiable `List<ByteBuffer>` does not turn those buffers into immutable data. If a buffer is reused in networking or freed according to a separate lifetime, the list snapshot also suffers from **resource ownership** issues, not merely mutation.

In high-throughput systems, zero-copy/views can reduce allocations, yet require very explicit APIs regarding lifetimes, write permissions, and validity windows.

## 9. TypeScript/JavaScript: `const`, `readonly`, and `Object.freeze` Are Not the Same

The lesson of aliasing is a **language-model concept**, not just a Java quirk. TypeScript and JavaScript exhibit the same issues:

```ts
const first = { city: "Hà Nội" };
const second = first;

second.city = "Huế";
console.log(first.city); // Huế
```

`const` prevents **reassigning the name `first`**, not mutating the object.

### 9.1. TypeScript `readonly` Is a Type Constraint, Not a Runtime Lock

```ts
type Profile = {
  readonly name: string;
};

const mutable: { name: string } = { name: "An" };
const readonlyView: Profile = mutable;

mutable.name = "Bình";
console.log(readonlyView.name); // Bình
```

`readonly` lets TypeScript reject `readonlyView.name = ...` in type-checked code. Yet the runtime object can still be modified through **another mutable alias**. Furthermore, JavaScript at runtime has no automatic freezing mechanism just because a TypeScript type has `readonly`.

### 9.2. `ReadonlyArray<T>` Does Not Make Child Objects Immutable

```ts
type Item = { quantity: number };

const item: Item = { quantity: 1 };
const values: ReadonlyArray<Item> = [item];

// values.push(item); // TypeScript error.
item.quantity = 9;

console.log(values[0].quantity); // 9
```

Here the **array structure** is typed as read-only, yet the element inside can change via the `item` alias.

### 9.3. `Object.freeze` Only Freezes Shallowly

```js
"use strict";

const original = {
  address: { city: "Hà Nội" }
};

Object.freeze(original);
original.address.city = "Huế";

console.log(original.address.city); // Huế
```

`Object.freeze` on the root prevents adding/deleting/writing properties on **the root** (with error/behavior depending on strict mode), yet **does not automatically freeze nested objects**. To achieve deep immutability by freezing, you must recurse while handling reference cycles and special object types; TypeScript's `readonly` does not replace this runtime step.

### 9.4. Spread Operator Is a Shallow Copy

```js
const a = {
  city: "Hà Nội",
  tags: ["new"]
};

const b = { ...a };
b.city = "Huế";
b.tags.push("vip");

console.log(a.city); // Hà Nội
console.log(a.tags); // ["new", "vip"]
```

`b.city` is its own property on the new object, yet `b.tags` still points to the **same array** as `a.tags`. This is a shallow copy at the object level.

### 9.5. `structuredClone` Is Not a Solution for Everything

In JavaScript runtimes supporting `structuredClone`, it can copy many nested data structures and suitable reference cycles:

```js
const a = { nested: { count: 1 } };
const b = structuredClone(a);

b.nested.count = 9;
console.log(a.nested.count); // 1
```

Yet you cannot assume **every object** is cloneable (e.g., functions, resource handles, or certain classes/objects), nor that cloning preserves all prototypes/behavior. Deep cloning also carries time and memory costs and can discard important identity semantics.

**General rule:** know **which access paths can still write to the same state**, rather than merely looking at keywords like `readonly`, `freeze`, `const`, or `copy`.

## 10. Typical Business Bug: Data Mutated After Computation

A report calculates the total amount from a list of line items:

```java
import java.util.List;

record Line(String sku, long cents) {}

static long total(List<Line> lines) {
    return lines.stream()
        .mapToLong(Line::cents)
        .sum();
}
```

With `Line` being a record containing `String` and `long`, the **elements** can be treated as suitable immutable value objects. However, if the **outer list** is mutated after the report computes, the report's data and the caller's list are no longer from the same point in time:

```java
import java.util.ArrayList;
import java.util.List;

List<Line> source = new ArrayList<>(List.of(
    new Line("BOOK", 1_000L)
));

long reported = total(source); // 1_000
source.add(new Line("PEN", 200L));
long current = total(source);  // 1_200
```

There is no bug in `sum`; **the input data changed**. The problem arises when the system requires a report tied to a **specific data version**, without modeling snapshots/versions.

### 10.1. Do Not Mix Data from Two Points in Time and Call It One Report

Suppose a service reads an order's line list, computes the total, and minutes later reads customer metadata for the same report. If both sources can change, the report is not necessarily a time-consistent snapshot.

Depending on requirements:

- You can **capture an immutable snapshot** of the data needed for the calculation.
- You can attach a **version/timestamp** to key facts.
- You can use database **transactions/snapshot isolation** when consistency at the source is required.
- You can accept approximate data, provided freshness/consistency is clearly stated.

### 10.2. Defensive Copying Does Not Create a Database Transaction

If you execute multiple database queries at different times and call `List.copyOf` on each result, each list is isolated from Java caller mutations, **yet the lists do not necessarily come from the same database snapshot**. Immutability of data **after reading** does not solve consistency of the **reading process**.

## 11. Ownership: Who Is Actually Permitted to Mutate?

Aliasing does not necessarily have to be eliminated everywhere. Another model is establishing clear **data ownership**: only one place has write rights, while others read snapshots or hold separate values.

```text
        Input / caller
             |
        copy on input
             |
             v
     State-owning module
     (may be mutable internally)
             |
      freeze / snapshot
             |
             v
        Reader / caller
        holds values only
```

### 11.1. APIs That "Receive and Retain the Same Reference" May Require Strong Ownership Contracts

If a constructor accepts an `ArrayList` and declares "the caller must never mutate it after handover", that is a form of **ownership transfer**. Languages or type systems with strong ownership/borrowing mechanisms can enforce part of this rule; standard Java/TypeScript **do not enforce** this automatically via `final` or `readonly`.

If a caller still holds an alias and mutates it, a verbal contract is broken. For public APIs needing safety against uncontrolled callers, **defensive copying** is usually easier to guarantee.

### 11.2. Borrowing Is Safe Only Within Clear Time and Permission Bounds

A method can borrow a mutable list for **read-only use within a scope**, provided these premises hold:

- No asynchronous writers during the read, or proper synchronization is in place.
- The method does not retain the alias past the designated window.
- No mutable nested references are returned that the caller might mutate later.
- Both caller and callee honor the contract.

If these cannot be guaranteed, take a snapshot or design a value-object interface.

### 11.3. Local Mutation Is Not Shared Mutation

A builder can mutate a `HashMap`/`ArrayList` inside a function:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

static Map<String, Long> aggregate(List<String> names) {
    Map<String, Long> counts = new LinkedHashMap<>();
    for (String name : names) {
        counts.merge(name, 1L, Math::addExact);
    }
    return Map.copyOf(counts);
}
```

Here the mutable map **does not escape** the function before freezing; no other alias exists to the buffer. However, the `Map.copyOf` output **does not guarantee iteration order**: if key order is part of the contract, another representation is needed. Semantic contracts matter more than merely seeing `Map.copyOf`.

### 11.4. "Never Leak References" Is a Design Invariant

For an object expected to act as a value object, inspect every doorway:

| Doorway | Question | How to protect if needed |
| --- | --- | --- |
| Constructor | Does it retain mutable inputs directly? | Defensive copy/convert |
| Setter | Does it accept a mutable object and store an alias? | Copy or explicit ownership |
| Accessor/getter | Does it return an internal mutable reference? | Snapshot/immutable value |
| Collection element | Are inner elements mutable? | Deep value conversion |
| Callback | Does it hand a reference to untrusted code that could mutate it? | Expose safe values |
| Async task | Does another writer share the reference? | Snapshot, synchronization, ownership |
| Cache | Does it return the same mutable value to multiple callers? | Cache immutable values, copy intentionally |

## 12. Immutable Data and Concurrency: Safer Sharing, Yet Not Free

Aliasing becomes far more dangerous when two threads **read and write the same mutable object**. On one thread, the problem might be call-order-dependent results. Across multiple threads, you also face **data races, visibility, and atomicity**.

```java
import java.util.ArrayList;
import java.util.List;

List<String> shared = new ArrayList<>();

// Wrong idea if run on two threads without synchronization:
// Thread 1: shared.add("A");
// Thread 2: int count = shared.size();
```

There is no guarantee that two operations on `ArrayList` are properly synchronized. If multiple writers add concurrently, the internal state of `ArrayList` can be corrupted outside thread-safety contracts. You cannot fix this simply by declaring `final List<String> shared`.

### 12.1. Immutable Snapshots Reduce the Number of Mutation Paths to Consider

```text
                         immutable S1
                      /       |        \
                reader A  reader B   reader C
                    (nobody mutates S1)

writer owns its own buffer
          |
          v
      immutable S2
          |
      publish S2
          |
       new readers
```

If a snapshot is **genuinely deeply immutable for the shared data**, readers do not need locks **to prevent writers from mutating that snapshot itself**, because no writer has permission to mutate it.

However:

1. The object must be completely constructed and **safely published** across threads.
2. Shared elements must be immutable or have corresponding ownership rules.
3. If writers produce new versions, **selecting the right version** and **updating atomically** are separate problems from content immutability.
4. Old snapshots may remain alive while readers hold references, affecting memory retention.

### 12.2. Publishing Snapshots via `AtomicReference`

```java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class RuleBook {
    private final AtomicReference<List<String>> current =
        new AtomicReference<>(List.of());

    List<String> snapshot() {
        return current.get();
    }

    void replace(List<String> newRules) {
        Objects.requireNonNull(newRules, "newRules");
        current.set(List.copyOf(newRules));
    }
}
```

`current.set(...)` publishes the new reference under `AtomicReference` synchronization semantics. With a list of immutable `String`s and a source kept stable during copying, each reader gets a **structural snapshot**.

If using `List<MutableRule>` and only `List.copyOf`, another writer can still mutate a shared rule object; structural immutability **does not make rule contents immutable**.

### 12.3. Reading Two Independent Fields Does Not Form a Joint Snapshot

```java
// Logic anti-pattern if both must correspond to the same version:
// volatile List<String> rules;
// volatile long version;
//
// Writer: rules = newRules; version++;
// Reader: List<String> r = rules; long v = version;
```

A reader can observe `rules` and `version` from **two different publications**. Making each field `volatile` individually does not turn the pair into an atomic transaction.

Replace with a single value object:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

record RuleSnapshot(long version, List<String> rules) {
    RuleSnapshot {
        rules = List.copyOf(rules);
    }
}

final class VersionedRules {
    private final AtomicReference<RuleSnapshot> state =
        new AtomicReference<>(
            new RuleSnapshot(0L, List.of())
        );

    RuleSnapshot snapshot() {
        return state.get();
    }

    void replace(List<String> rules) {
        List<String> safe = List.copyOf(rules);
        state.updateAndGet(old ->
            new RuleSnapshot(
                Math.addExact(old.version(), 1L),
                safe
            )
        );
    }
}
```

Now a single `snapshot()` returns a **matching version/rules pair** via an atomic reference. It does not automatically provide database transactions or distributed coordination, yet simplifies state consistency **within the JVM**.

### 12.4. `updateAndGet` Callbacks Must Avoid Side Effects

`AtomicReference.updateAndGet` can **re-evaluate the updater function** when multiple writers contend. Therefore:

```java
// Wrong if notification must be sent exactly once:
// state.updateAndGet(old -> {
//     sendEmail("Version changed"); // May run multiple times!
//     return nextSnapshot(old);
// });
```

The updater function should be a state transition **without external side effects**. Writing audits/notifications must be coordinated with idempotency/transactions/outbox if the business requires exact-once delivery.

### 12.5. Read-Only ≠ Thread-Safe If State Is Still Mutable

`Collections.unmodifiableList(backing)` prevents mutation through the wrapper reference, yet another thread still holds `backing` and may mutate it. When multiple threads read the wrapper and mutate the backing unsynchronized, **there is no safety guarantee** just from the word "unmodifiable".

## 13. A Snapshot Alone Does Not Solve TOCTOU

*Time-of-check to time-of-use* (TOCTOU) happens when a condition is checked at one time, yet the data to be acted upon changes **before the action executes**.

```java
// Diagram:
// if (inventory.getAvailable() >= requested) {
//     // Another thread can change inventory here.
//     inventory.reserve(requested);
// }
```

Suppose mutable `inventory` is shared across multiple aliases. Two requests can both observe sufficient stock and both deduct quantities. Even if each request **reads an immutable snapshot**, committing based on an old snapshot without a version check can still cause lost updates.

### 13.1. Distinguish Three Layers

1. **Snapshot:** data used for one decision does not change during computation.
2. **Decision:** a pure function from snapshot + request to an executable plan.
3. **Atomic commit:** apply the plan only if current state still satisfies conditions, typically via locks/transactions/compare-and-swap/version checks.

```text
Request ──> Snapshot(v=7) ──> pure decide ──> Plan
                |                              |
                |  state may change to v=8     |
                +------------------------------+
                                               |
                                         atomic commit
                                         check version
                                               |
                                    success or conflict
```

**Conclusion:** immutable data makes decisions **reproducible and easy to test**, yet does not replace synchronization/transactions when multiple writers modify the same external state.

### 13.2. Do Not Rely on Reference Identity as a Business Version

Two snapshots can be different objects with the same value; or a mutable object can keep the same reference while its contents change. Therefore, if the domain needs optimistic concurrency, use an **explicit version and a rule incrementing the version whenever any decision-affecting fact changes**, or the storage's equivalent mechanism.

## 14. Persistent Data Structures and Structural Sharing

A natural reaction to seeing aliasing is to **deep-copy all data** before every modification. That can protect value independence, yet wastes CPU/memory when graphs are large.

An important technique in FP is the **persistent data structure**: an "update" operation creates a **new logical version** while the old version remains usable. Nodes that did not actually change can be **shared** across versions — known as *structural sharing*.

```text
      Version V1              Version V2
          root                    root'
         /    \                  /     \
        A      B                A       B'
       / \    / \              / \     / \
      C   D  E   F            C   D   E   F'

  A, C, D, E can be shared if immutable.
  Only the modified branch creates new nodes.
```

Crucial rule: **shared nodes must not be mutated**. If `A` is a mutable object and other code modifies it, both V1 and V2 can be affected, breaking the promise that "the old version remains intact."

### 14.1. Do Not Confuse Persistent with Disk Persistence

In the context of FP data structures, *persistent* means **preserving previous versions after updates**. It does not by default mean "durably written to a filesystem/database".

### 14.2. Thought Example: Updating One Path

Suppose we have an immutable tree:

```text
root
  ├─ left
  │   ├─ A
  │   └─ B
  └─ right
      ├─ C
      └─ D
```

When logically changing `D` to `D'`:

- Do not edit the old `D` object.
- Create `right'` pointing to the old `C` and the new `D'`.
- Create `root'` pointing to the old `left` and the new `right'`.
- Keep `root` so readers using V1 continue to see `D`.

There is no need to copy `A`/`B`/`C` if they are immutable and shareable.

### 14.3. Costs Depend on the Concrete Structure

- An immutable linked list typically creates a **new head** for prepending while sharing the tail; appending at the end can cost much more.
- A persistent balanced tree typically updates along the **path from root to leaf**.
- A vector trie has different access and update characteristics from a linked list.
- Java's `CopyOnWriteArrayList` usually copies the entire array on write; **it is not a persistent tree with path-based structural sharing**.

There is no universal rule that "every persistent data structure update is \(O(\log n)\)". Choose based on workload and benchmarks.

### 14.4. Safe Sharing Can Increase Retention

If hundreds of versions are kept, many shared nodes must remain alive until no version references them anymore. Structural sharing can reduce the number of allocated nodes compared to deep copying, yet **it does not make memory free**. Consider how many snapshots are retained, how history/caches are evicted, and peak live heap.

## 15. Copy-on-Write and Snapshots by Read/Write Ratio

A copy-on-write (COW) structure lets readers hold an old version while a writer prepares a new version. `CopyOnWriteArrayList` is a Java example suited to **read-heavy, write-rare** scenarios.

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();
listeners.add("A");
listeners.add("B");

Iterator<String> snapshotIterator = listeners.iterator();
listeners.add("C");

while (snapshotIterator.hasNext()) {
    System.out.println(snapshotIterator.next());
}
// The snapshot iterator sees only A, B.
```

`CopyOnWriteArrayList`'s iterator sees a snapshot of the array at the moment the iterator was created; adding `C` afterward does not make the iterator track the new array. This is a built-in **snapshot semantics**.

### 15.1. Do Not Confuse a COW Collection with an Immutable Value

`CopyOnWriteArrayList` is still a **mutable** collection: callers can call `add`/`remove`, and the collection's logical state changes between snapshot reads. Mutable elements are also not automatically deep-copied.

### 15.2. When Should You Avoid COW?

If every request appends an item to a list of millions of elements, every write typically copies a huge array, causing CPU, memory-bandwidth, and GC overhead. For write-heavy workloads, consider an owned mutable builder, concurrent collections, batching, or other persistent structures.

### 15.3. Live Views and Snapshots Serve Different Goals

A dashboard needing **continuously current values** can use a live view with an accepted changing contract. A business decision needing **consistent facts throughout a calculation** needs snapshots/versions. Do not choose based solely on API name while ignoring consistency needs.

## 16. Practical Limitations of Deep Copying

"Just clone the entire object graph" is not a good default strategy for every application.

### 16.1. Graphs Can Have Cycles

```text
    Person A ──friend──> Person B
        ▲                  |
        └────friend────────┘
```

A naive recursive deep-copy function can **loop infinitely** if it does not mark visited objects. It can also accidentally duplicate nodes that were meant to be shared.

### 16.2. Identity Can Be Part of the Semantics

Suppose two fields point to a single `Address` object, and the business intentionally uses identity to indicate they are **the same entity address**. Deep-copying each field independently can create two different objects and lose the identity-level alias. Breaking aliases like that may be **right** when creating a value snapshot, yet **wrong** if the system relies on identity. Specify the contract before deep-copying.

### 16.3. Resource Handles Are Not Easily Cloneable Value Data

Database connections, sockets, file descriptors, threads, locks, or GPU buffers have **lifecycles and ownership**. They cannot be treated as objects that merely need recursive cloning to yield a meaningful "immutable snapshot." Usually you should extract the needed data into **DTOs/value objects** and keep resources in a separate management layer.

### 16.4. Avoid Copying What Needs No Copying

`String`, boxed integers, enums, and genuinely immutable value objects can be safely shared by contract. There is no need to allocate a new `String` for every field just to "deep-copy the entire graph."

A better design approach is:

1. Identify **which data must remain unchanged over time**.
2. Use an **immutable-by-design** representation for that part.
3. Copy only the mutable boundaries needed to separate ownership.
4. Use structural sharing when multiple versions are required.
5. Measure copy cost, heap retention, and cache locality when performance matters.

## 17. Java 17 Case Study: A Cart Mutated via Alias After Quoting

A retail system has a cart being edited and needs to produce a fixed **price quote**. Requirements:

1. Each line item has an SKU, unit price in cents, and valid quantity.
2. The cart can continue receiving added lines after the quote is created.
3. The old quote **must not change** when the current cart changes.
4. Recipients of the quote cannot mutate its contents through accessors.
5. Total cents must match the lines inside **that exact quote**.
6. If price multiplication/addition overflows `long`, **it must report an error**, never return a wrong number.
7. Quote-building logic performs no I/O and depends on neither clocks nor global state.

### 17.1. Anti-Pattern: API Exposing Internal Mutable List

```java
import java.util.ArrayList;
import java.util.List;

final class UnsafeCart {
    private final List<String> skus = new ArrayList<>();

    void add(String sku) {
        skus.add(sku);
    }

    List<String> items() {
        return skus; // Exposes mutable alias!
    }
}

class UnsafeCartDemo {
    public static void main(String[] args) {
        UnsafeCart cart = new UnsafeCart();
        cart.add("BOOK");

        List<String> quoteItems = cart.items();
        cart.add("PEN");

        System.out.println(quoteItems); // [BOOK, PEN]
        quoteItems.clear();

        System.out.println(cart.items()); // []
    }
}
```

`quoteItems` is not a snapshot. It is merely **another name** to access `cart.skus`. Adding a line after creating the "quote" changes the quote, and the quote recipient can wipe out the cart's contents in reverse.

### 17.2. Choosing an Immutable Value Object for Each Line

```java
import java.util.Objects;

record LineItem(String sku, long unitCents, int quantity) {
    LineItem {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid line");
        }
    }

    long amountCents() {
        return Math.multiplyExact(unitCents, (long) quantity);
    }
}
```

Here `String` and primitives are unmodifiable values under the API. There are no `byte[]`, `List<MutableItem>`, or nested mutable objects in `LineItem`, so a record is an appropriate representation for line item values.

### 17.3. Complete Program: Publishing Only an Immutable `Quote`

Put the following into `QuoteSnapshotDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class QuoteSnapshotDemo {
    private QuoteSnapshotDemo() {}

    record LineItem(String sku, long unitCents, int quantity) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }

        long amountCents() {
            return Math.multiplyExact(
                unitCents, (long) quantity
            );
        }
    }

    record Quote(
        String quoteId,
        List<LineItem> lines,
        long totalCents
    ) {
        Quote {
            Objects.requireNonNull(quoteId, "quoteId");
            if (quoteId.isBlank()) {
                throw new IllegalArgumentException("Blank quoteId");
            }

            // Prevent mutable alias from constructor caller.
            lines = List.copyOf(lines);

            // Protect invariant: total must match snapshot.
            long actual = 0L;
            for (LineItem line : lines) {
                actual = Math.addExact(
                    actual, line.amountCents()
                );
            }
            if (actual != totalCents) {
                throw new IllegalArgumentException(
                    "Total does not match line items"
                );
            }
        }
    }

    static final class Cart {
        private final List<LineItem> mutableLines =
            new ArrayList<>();

        void add(LineItem line) {
            mutableLines.add(
                Objects.requireNonNull(line, "line")
            );
        }

        Quote createQuote(String quoteId) {
            // Capture the structure of the cart.
            List<LineItem> snapshot =
                List.copyOf(mutableLines);

            // Compute on the exact captured snapshot.
            long total = 0L;
            for (LineItem line : snapshot) {
                total = Math.addExact(
                    total, line.amountCents()
                );
            }

            return new Quote(quoteId, snapshot, total);
        }
    }

    public static void main(String[] args) {
        Cart cart = new Cart();
        cart.add(new LineItem("BOOK", 1_000L, 2));

        Quote first = cart.createQuote("Q-1");

        // Cart is still allowed to change after creating Q-1.
        cart.add(new LineItem("PEN", 200L, 3));
        Quote second = cart.createQuote("Q-2");

        System.out.println(first.totalCents());  // 2000
        System.out.println(first.lines().size()); // 1

        System.out.println(second.totalCents()); // 2600
        System.out.println(second.lines().size()); // 2

        // Cannot modify Quote structure through accessor.
        try {
            first.lines().add(
                new LineItem("HACK", 1L, 1)
            );
            throw new AssertionError("Quote must be immutable");
        } catch (UnsupportedOperationException expected) {
            // Matches contract.
        }

        // Quote constructor also self-checks consistency.
        try {
            new Quote(
                "BAD",
                List.of(new LineItem("A", 100L, 1)),
                999L
            );
            throw new AssertionError("Expected rejection");
        } catch (IllegalArgumentException expected) {
            // Mismatched total rejected.
        }

        System.out.println("PASS");
    }
}
```

### 17.4. Why Does This Solution Prevent Aliasing?

- `Cart.mutableLines` is purely internal cart state; no getter returns it directly.
- `createQuote` creates `snapshot = List.copyOf(mutableLines)`, so adding lines to the cart afterward does not alter `snapshot`.
- Each `LineItem` is a record containing only immutable values, so there is no mutation through nested aliases inside a line.
- `Quote` copies the list in its constructor to **protect itself even when constructed directly from another mutable List**.
- `Quote.lines()` returns an unmodifiable list; callers cannot `add`, `remove`, or `set`.
- `totalCents` is calculated from the **same snapshot** attached to the quote, and the constructor verifies the invariant.

The copy in `Cart` and the `List.copyOf` step in the record may be optimized by the JDK if the source is already suitably unmodifiable, yet you must not depend on reference identity or assume an allocation definitely does/does not happen. Here **contract correctness** matters more than optimizing away a small copy.

### 17.5. Limitations of the Example

1. `Cart` is not designed for **multiple concurrent writer threads**. One thread mutating while another copies `mutableLines` requires proper synchronization/ownership.
2. `createQuote` produces an **in-memory snapshot**; it has no database-guaranteed unique quote ID and does not lock inventory prices.
3. If product prices change externally, the quote snapshot already holds **unit prices at creation time** and does not update automatically. This may be desirable, though quoting policies might require an expiration/version.
4. `LineItem.amountCents` and totals use `Math.addExact`/`multiplyExact`; excessively large values report errors instead of returning overflowed numbers.
5. The code models already-validated values; constructing from JSON/network requires decoding and validating untrusted data at the boundary.

**In short:** the design avoids introducing mutable aliases into business results, without pretending to solve transactions, concurrency, or external pricing logic.

## 18. Testing Aliasing: Do Not Test Results Only at Creation Time

Aliasing bugs usually **do not show up on the first read**. They surface when **someone mutates an object after the result was created**. Therefore, a good test suite should check **two points in time**.

### 18.1. Testing After Mutating the Constructor Input

```java
import java.util.ArrayList;
import java.util.List;

class BasketTest {
    public static void main(String[] args) {
        List<String> source =
            new ArrayList<>(List.of("A"));

        Basket basket = new Basket(source);
        source.add("B");

        if (!basket.items().equals(List.of("A"))) {
            throw new AssertionError("Input alias escaped");
        }
    }
}
```

`Basket` is the record defined in Section 7, and must be placed in the same package or an appropriate file.

### 18.2. Testing After Mutating the Collection from an Accessor

```java
import java.util.List;

Basket basket = new Basket(List.of("A"));
try {
    basket.items().add("B");
    throw new AssertionError("Accessor exposed mutation");
} catch (UnsupportedOperationException expected) {
    // Guarantees the collection cannot be mutated via accessor.
}
```

This tests **mutation through another access path**: if the API returns a mutable `ArrayList` directly, the test catches it.

### 18.3. Testing Nested Aliases

```java
import java.util.List;

MutableAddress address = new MutableAddress("A");
List<MutableAddress> snapshot =
    List.copyOf(List.of(address));

address.city = "B";

if (!snapshot.get(0).city.equals("B")) {
    throw new AssertionError("Unexpected deep copy");
}
```

This is a **risk-demonstration test**, not a test of a good API: it shows `List.copyOf` does not create a deep value snapshot. A test for an API promising deep immutability must **assert the opposite** after converting to immutable value objects.

### 18.4. Testing Records Containing Arrays at Both Boundaries

```java
byte[] input = {1, 2};
ByteSnapshot value = new ByteSnapshot(input);

input[0] = 50;
if (value.data()[0] != 1) {
    throw new AssertionError("Constructor alias leak");
}

byte[] exposed = value.data();
exposed[1] = 99;
if (value.data()[1] != 2) {
    throw new AssertionError("Accessor alias leak");
}
```

Test both **mutations by the caller holding the pre-constructor array** and **mutations via the accessor**. Checking only one direction can miss half the bug.

### 18.5. Testing Total Value Consistency

With `QuoteSnapshotDemo.Quote`:

```java
QuoteSnapshotDemo.Cart cart = new QuoteSnapshotDemo.Cart();
cart.add(new QuoteSnapshotDemo.LineItem("A", 100L, 2));

QuoteSnapshotDemo.Quote old = cart.createQuote("Q");
cart.add(new QuoteSnapshotDemo.LineItem("B", 200L, 1));

if (old.totalCents() != 200L ||
    old.lines().size() != 1) {
    throw new AssertionError("Quote changed via cart alias");
}
```

The context here is code in the same package as `QuoteSnapshotDemo`, as noted in Section 17.

### 18.6. Differential / Property-Based Tests

Beyond fixed examples, generate valid line lists with a fixed seed and verify:

- The sum from `Quote.lines()` equals `Quote.totalCents()`.
- For the same snapshot, the result does not change when lines are later added to the cart.
- Duplicate SKUs/lines preserve exact multiplicities and snapshot encounter order.
- Invalid data is rejected; overflow errors do not turn into bogus negative totals.
- Callers cannot mutate the structure of `Quote.lines()`.

Randomized tests **do not prove all states**, yet help uncover boundary cases that example-based tests rarely hit.

### 18.7. Race Tests and Ownership

For concurrency, do not run two threads once and conclude "no races." Code with shared mutable state requires proper synchronization under the Java Memory Model; concurrency tests provide supporting evidence, not a substitute for design proof. Use synchronization/atomic snapshots and test version consistency, lost updates, and immutable child objects.

## 19. Common Design Mistakes When Trying to "Make Data Immutable"

| Anti-pattern | Why is it wrong or insufficient? | How to fix |
| --- | --- | --- |
| `final List<T> items` | Only fixes the reference | Use an immutable representation / defensive copy |
| Record holding input `ArrayList` | Caller still holds an alias to the list | Copy inside constructor |
| Getter returns mutable field | Caller can mutate internal state | Snapshot/immutable value |
| `Collections.unmodifiableList(backing)` when a snapshot is needed | Backing mutations remain visible | `List.copyOf` / suitable copy |
| `List.copyOf(List<MutableItem>)` then calling it deeply immutable | Elements still share references | Convert elements to immutable value objects |
| `new ArrayList<>(list)` then trusting nested graph independence | Shallow copy | Copy/convert nested mutable data |
| `Arrays.asList(array)` treated as immutable | View backed by array, `set` works | New snapshot |
| `subList` used as a historical snapshot | Shares backing list | Copy the slice to retain |
| `asReadOnlyBuffer` while ignoring writer aliases | Backing bytes can change | Ownership or data copy |
| `final`, `const`, `readonly` treated as deep freeze | Different levels of guarantee | Check compiler and runtime semantics |
| `Object.freeze(root)` with nested objects still mutable | Shallow freeze | Controlled deep conversion/freeze |
| Spread `{...obj}` then mutating nested array | Shallow copy | Copy nested layers properly |
| Deep-copying graphs without tracking visited nodes | Can loop infinitely on cycles | Identity map / graph-aware copy |
| Deep-copying all resources | Resource handles have lifecycles/identities | Separate DTOs and resource ownership |
| Shared mutable `HashMap` inside parallel callbacks | Data races/lost updates | Appropriate collector, owned state, or concurrent design |
| Not using versions when multiple writers commit | Snapshot may already be stale | Atomic commit/version checking |
| Copying two fields at two different times | Not a consistent snapshot | Single value object / suitable transaction |
| Caching shared mutable objects | Callers can corrupt cache state | Cache immutable values or restrict permissions |
| Returning a mutable builder to avoid copying | Buffer escapes scope, new alias appears | Freeze at the boundary |
| Deep-copying everything on every step | Wastes CPU/heap, adds unnecessary GC | Persistent sharing/local builder depending on workload |
| Testing data only right after construction | Misses later mutations | Test input/output aliases after creation |
| Confusing `==` with `equals` | Identity differs from value equality | Specify desired semantics |
| Confusing immutable snapshots with database transactions | Does not solve upstream consistency | Storage isolation/atomic updates |
| Believing a multithreaded read API is automatically safe | May share mutable backing | Safe publication and immutable graphs |

## 20. Performance Trade-offs: Immutability Is a Tool to Control State

Aliasing can create elusive bugs, yet eliminating it by **copying every object after every operation** is not always a good solution either. A practical design balances **correctness, memory usage, CPU, GC, latency, and ease of reasoning**.

### 20.1. Comparing Strategies

| Strategy | Pros | Risks / costs | Suitable when |
| --- | --- | --- | --- |
| **Immutable value objects** | Fewer mutation paths, easy to cache/test/share | Must allocate new value on update | Domain data, commands/results, DTOs |
| **Mutable local accumulator then freeze** | Avoids repeated copying, stable output | Must keep buffer from escaping scope | Batch transforms, single-pass aggregation |
| **Defensive copy at boundary** | Blocks aliases kept by callers | Copy CPU/heap cost | Public APIs, long-lived objects |
| **Unmodifiable live view** | Does not copy whole backing | Backing changes, may be harder to reason about | Live data intentionally needed |
| **Persistent structural sharing** | Keeps multiple versions with sharing | New nodes, pointer chasing, retained heap | Undo/history, state versioning |
| **Copy-on-write** | Cheap snapshot for readers, avoids locks around reads | Write copies, GC/memory | Read-heavy, write-rare |
| **Owned mutable state + synchronization** | Reduces copying in write-heavy cases | Concurrency/ownership complexity | Internal counters/caches/workers |
| **Full-graph deep copy** | Separates many aliases when implemented right | Expensive; cycle/identity/resource issues | Only when deep snapshots are truly required |

### 20.2. An Easily Recognized Cost Example

If you build a list of \(n\) elements by creating a full copy after every append, the number of copied references is roughly:

\[
0+1+\cdots +(n-1)=\frac{n(n-1)}{2}=O(n^2).
\]

Meanwhile, a private mutable `ArrayList` buffer followed by a single `List.copyOf` typically performs work **linear in the number of elements** under the standard ArrayList model. If the application needs every version after every append, that is a different problem where persistent structures can be considered.

### 20.3. Number of Aliases Is a Variable of Reasoning Complexity

Cost is not measured only in CPU. A mutable object with 20 aliases scattered across modules has many places that can modify it, causing:

- Hard-to-trace writers when reading a wrong value.
- Unit tests sensitive to execution order and shared fixtures.
- Additional execution interleavings under concurrency.
- Caches/memoization losing key stability guarantees.
- API implementation changes exposing bugs elsewhere.

A defensive copy at the right boundary can be worth its cost because it **reduces coupling and reasoning scope**, even if it allocates extra objects.

### 20.4. Benchmarks Must Preserve the Same Contract

It is unfair to compare:

- Version A returning the original mutable list where callers still have write rights.
- Version B creating an independent immutable snapshot.

and then call A "faster" while ignoring that it **does not fulfill the same safety contract**. To compare performance, ensure both approaches satisfy the same requirements for values, order, mutability, errors, and versions.

### 20.5. Do Not Optimize Before Knowing the Workload

With a list of 20 listeners updated a few times a day, copy-on-write can be simple enough. With millions of events appended continuously, copying an array after every event can be very expensive. With a document tree having 100 undo versions, structural sharing can cut total cost. With a single report, a local mutable builder frozen once can make more sense.

**Experiments, measurements, and contract tests** are how to evaluate options, rather than slogans like "immutable is always faster" or "mutable is always cheaper."

## 21. Practice Exercises with Solutions

### Exercise 1 — Two Variables or Two Objects?

```java
List<String> a = new ArrayList<>(List.of("X"));
List<String> b = a;
b.add("Y");
```

**Question:** How many elements does `a` have?

**Answer:** Two: `["X","Y"]`. `b` is an alias of `a` to the same `ArrayList`, not a new list.

### Exercise 2 — Reassignment and Mutation

```java
List<String> a = new ArrayList<>(List.of("A"));
List<String> b = a;
a = new ArrayList<>(List.of("B"));
b.add("C");
```

**Question:** What do `a` and `b` contain at the end?

**Answer:** `a` contains `["B"]`, `b` contains `["A","C"]`. Reassigning `a` changes only its own reference; mutation via `b` affects only the old object.

### Exercise 3 — Does `final` Protect a List?

```java
final List<Integer> items = new ArrayList<>();
items.add(5);
```

**Question:** Is the code valid?

**Answer:** Yes. `final` prevents reassigning `items`, not calling methods that mutate the referenced object. If an unmodifiable list is desired, an unmodifiable API and protection of remaining mutable aliases are required.

### Exercise 4 — Java Pass-by-Value

```java
static void replace(List<String> values) {
    values = new ArrayList<>(List.of("NEW"));
}
```

**Question:** Does calling `replace(original)` make the caller's `original` variable point to the new list?

**Answer:** No. The method receives a **copy of the reference value**; reassigning `values` changes only the local variable. If the method calls `values.add(...)`, it can mutate the object the caller points to.

### Exercise 5 — Identity and Equality

```java
List<String> a = new ArrayList<>(List.of("A"));
List<String> b = new ArrayList<>(List.of("A"));
```

**Question:** What are `a == b` and `a.equals(b)`?

**Answer:** `a == b` is false because the two lists have different references; `a.equals(b)` is true because `List.equals` compares contents in order. Do not take `equals` as proof there are no nested aliases.

### Exercise 6 — Shallow Copy

```java
MutableAddress address = new MutableAddress("A");
List<MutableAddress> first = List.of(address);
List<MutableAddress> second = new ArrayList<>(first);
address.city = "B";
```

**Question:** What is `second.get(0).city`?

**Answer:** `"B"`. `second` is a new list, yet still holds the old `address` reference. This is a shallow copy.

### Exercise 7 — Unmodifiable View or Snapshot?

```java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);
source.add("B");
```

**Question:** What are the two results?

**Answer:** `view` is `["A","B"]`, `snapshot` is `["A"]`. The view reflects the backing list; the structural snapshot does not reflect later mutations to the mutable source.

### Exercise 8 — Does `List.copyOf` Deep-Copy?

```java
MutableAddress a = new MutableAddress("A");
List<MutableAddress> values = List.copyOf(List.of(a));
a.city = "B";
```

**Answer:** `values.get(0).city` is `"B"`. `List.copyOf` keeps the reference to the mutable element; value conversion is needed for deep immutability.

### Exercise 9 — Designing an Immutable Record with a List

Given the record:

```java
record Team(List<String> names) {}
```

**Question:** Fix it so callers cannot modify the list after constructing `Team`.

**Answer:**

```java
record Team(List<String> names) {
    Team {
        names = List.copyOf(names);
    }
}
```

Because `String` is immutable, this record has suitable snapshot semantics. `List.copyOf` rejects null lists and null elements, making the policy clear though it must be documented in the contract.

### Exercise 10 — Arrays in Records

```java
record Packet(byte[] data) {}
```

**Question:** Why is this not yet an immutable value? Name two paths to fix.

**Answer:** (1) Caller retains input array and mutates after constructor; (2) caller invokes `packet.data()` and mutates the returned array. Must copy in **both constructor and accessor**. If content-based value equality is wanted, appropriate `equals`/`hashCode` are also needed.

### Exercise 11 — Does `subList` Copy?

```java
List<String> source =
    new ArrayList<>(List.of("A", "B", "C"));
List<String> slice = source.subList(0, 2);
slice.set(0, "X");
```

**Answer:** `source` becomes `["X","B","C"]` because `subList` is a view over the backing list. To snapshot the slice, use `List.copyOf(source.subList(0,2))` with suitably immutable elements.

### Exercise 12 — `Arrays.asList`

```java
String[] array = {"A", "B"};
List<String> values = Arrays.asList(array);
array[0] = "C";
```

**Answer:** `values.get(0)` is `"C"`. This list is backed by the array; fixed-length does not mean immutable. `values.set(1, "D")` also mutates the original array.

### Exercise 13 — `const` in JavaScript

```js
const a = { count: 1 };
const b = a;
b.count = 2;
```

**Answer:** `a.count` is `2`. `const` forbids reassigning variable `a` but does not forbid mutating the object via alias `b`.

### Exercise 14 — TypeScript `readonly`

```ts
type Item = { readonly name: string };
const mutable = { name: "A" };
const view: Item = mutable;
mutable.name = "B";
```

**Answer:** `view.name` is `"B"`. `readonly` is checked by TypeScript along that typed access path; the runtime object remains mutable via the `mutable` alias.

### Exercise 15 — Spread and Nested Aliases

```js
const a = { tags: ["A"] };
const b = { ...a };
b.tags.push("B");
```

**Answer:** `a.tags` is `["A","B"]`. Spread creates a new outer object yet keeps the reference to the nested array.

### Exercise 16 — Shallow `Object.freeze`

```js
const profile = Object.freeze({
  preferences: { theme: "light" }
});
profile.preferences.theme = "dark";
```

**Answer:** Nested `preferences.theme` can become `"dark"` because root-only freeze does not automatically freeze child objects. Deeply immutable design is needed if required by contract.

### Exercise 17 — Closures and Purity

```java
List<Integer> state = new ArrayList<>(List.of(1));
Supplier<Integer> f = state::size;
int first = f.get();
state.add(2);
int second = f.get();
```

**Answer:** `first == 1`, `second == 2`. `Supplier` reads external state via an alias, so even with no parameters, it **is not pure in the sense of fixed values**.

### Exercise 18 — Does Local Mutation Break FP?

```java
static List<Integer> doubles(List<Integer> input) {
    List<Integer> local = new ArrayList<>();
    for (int x : input) local.add(x * 2);
    return List.copyOf(local);
}
```

**Answer:** Not necessarily. The local buffer does not escape scope in mutable form; if the input is stable and there is no I/O/global state, the function behaves purely with respect to its input. Only if the output could be mutated via another alias would the design have an issue; with immutable `Integer`s, `List.copyOf` protects the structure.

### Exercise 19 — Aliases in a Cache

A cache returns `Map<String, MutableUser>` directly to a caller. The caller then edits `user.status`. What might other requests reading the cache observe?

**Answer:** They can observe the new state even though they issued no write commands themselves. The cache has distributed aliases to mutable objects. Use immutable values, copy on return, or design controlled ownership/update APIs.

### Exercise 20 — Thread Safety

```java
final List<String> shared = new ArrayList<>();
```

Two threads both call `shared.add(...)`. Does `final` make it thread-safe?

**Answer:** No. `final` only fixes the field/reference; `ArrayList` does not support multiple unsynchronized writers. Appropriate synchronization, concurrent collections, or ownership/immutable snapshots are needed.

### Exercise 21 — Snapshots and Transactions

A request reads inventory snapshot v=7 and computes sufficient stock, yet another writer commits v=8 before the request performs its reservation. Is having an immutable snapshot enough?

**Answer:** No. The snapshot gives a consistent decision **on v=7**, yet the commit must check the current version/state and apply atomically or return a conflict. Immutability does not automatically prevent TOCTOU.

### Exercise 22 — Multiple Fields Needing Consistency

An object has `volatile List<Rule> rules` and `volatile long version` updated separately by a writer. Are readers guaranteed a matching-version pair?

**Answer:** No. Two separate fields do not form a single atomic update. Wrap them in an immutable `RuleSnapshot(version,rules)` and publish a single reference, or use proper synchronization/transactions.

### Exercise 23 — CAS Callbacks

`AtomicReference.updateAndGet` is used to increment a version. Should `sendEmail` be called inside the updater?

**Answer:** No, if the email must be sent exactly once; the updater can be re-evaluated when CAS contends. Keep pure state transitions in the updater and perform effects via a dedicated idempotency/transaction mechanism.

### Exercise 24 — Structural Sharing

An immutable tree V2 changes one leaf compared to V1. Which branches can be shared?

**Answer:** **Immutable nodes not on the update path** can be shared, while nodes from the modified leaf up to the root require new versions under the chosen structure. If shared nodes were mutable, an update via an alias could corrupt both V1 and V2.

### Exercise 25 — Choosing a Strategy

Three workloads:

1. 40 listeners, read constantly yet updated a few times per day.
2. Millions of events aggregated into one final report.
3. An editor needing to retain hundreds of tree versions for undo.

**Answer:** (1) COW/snapshot is a strong candidate; (2) mutable local accumulator then freeze output or appropriate streaming/batching; (3) persistent structure with structural sharing. Still measure real sizes, read/write ratios, memory retention, and order/error contracts.

## 22. Design and Testing Checklist to Avoid Mutation Through Another Alias

### 22.1. Checking the Data Model

1. **Are reference variables distinguished from objects?** `b = a` does not mean copying the object.
2. **Is reassignment distinguished from mutation?** Reassigning a local variable differs from mutating an object held in multiple places.
3. **Is identity distinguished from value equality?** `==` and `equals` answer different questions.
4. **Are access paths pointing to the same object identified?** Trace fields, getters, parameters, and collection elements.
5. **Are there nested mutable objects?** A structural snapshot is not necessarily a value snapshot.
6. **Do closures/callbacks capture external state?** Function types are not forced to be pure.
7. **Is there shared static/cache state?** Check who can write and who can observe.
8. **Are `final`, `const`, `readonly` mistaken for deep immutability?** Verify the exact level of guarantee.

### 22.2. Checking Constructor and Accessor Boundaries

9. **Does the constructor retain mutable references provided by callers?** Consider defensive copying or ownership.
10. **Do getters return mutable internal fields?** Avoid leaking aliases.
11. **Do records contain `List`, `Map`, `byte[]`, or mutable child objects?** Records do not automatically deep-copy.
12. **Are arrays copied in both directions?** Both constructor inputs and accessor outputs can leak aliases.
13. **Is value equality required for arrays?** Mind `Arrays.equals`/`hashCode`.
14. **Is `List.copyOf` used on lists containing mutable elements?** Deeper evaluation is required.
15. **Is there a policy for `null`?** `List.copyOf` rejects null lists and null elements.
16. **Is there an ordering requirement?** `Map.copyOf` does not guarantee insertion order.

### 22.3. Checking Views and Snapshots

17. **Does the API return a live view or a snapshot?** Do not name something "readonly" and assume data never changes over time.
18. **Is `Collections.unmodifiableList` wrapping a mutable backing list?** Mutations to the backing list remain visible.
19. **Is `subList` being used like a historical copy?** `subList` is a view.
20. **Is `Arrays.asList` being treated as an immutable collection?** It is backed by an array and allows `set`.
21. **Is a read-only `ByteBuffer` sharing mutable backing storage?** Read-only does not mean underlying bytes are fixed.
22. **Are there aliases between elements across different collections?** Shallow copying preserves them.
23. **Are snapshots taken from stable sources?** Copying does not automatically act as a transaction when sources are mutated concurrently.
24. **Is only necessary data retained?** Avoid holding resource handles/long lifetimes needlessly.

### 22.4. Checking FP, Concurrency, and Consistency

25. **Do pure functions depend on external mutable objects?** If so, outputs can vary over time.
26. **Can mutation be confined to local scope and frozen at the boundary?** Avoid leaking builders.
27. **Do readers and writers share mutable objects?** Design ownership/synchronization.
28. **Are immutable snapshots safely published across threads?** Use synchronization primitives matching the Java Memory Model contract.
29. **Must multiple fields belong to one consistent version?** Consider a single immutable snapshot object.
30. **Do CAS updaters have side effects?** Avoid exactly-once effects inside callbacks that may retry.
31. **Are decisions based on old snapshots verified at commit time?** Prevent TOCTOU and lost updates.
32. **Are many versions retained?** Control history/caches and retained memory.
33. **Does structural sharing use truly immutable nodes?** Do not allow mutations to alter old versions.

### 22.5. Checking Cost and Evidence

34. **Is deep copying excessive?** Copy only mutable boundaries that genuinely need it.
35. **Is an entire collection copied on every append?** Watch out for \(O(n^2)\).
36. **Is the workload read-heavy or write-heavy?** COW and mutable ownership suit different workloads.
37. **Are mutations tested after the constructor returns?** Mutate the original input.
38. **Are mutations tested via getters?** Mutate the output and verify original state stays intact.
39. **Are nested aliases tested?** Mutate an element through another collection.
40. **Are aggregated values tested to remain valid after source changes?** Snapshot results must stay fixed by version.
41. **Are concurrency/atomicity tested against the contract?** Do not rely on one lucky run.
42. **Do benchmarks compare identical semantics?** Mutable outputs and immutable outputs are not equivalent implementations if the API promises a snapshot.

## 23. Summary Through One Thought Test

Before trusting a data structure to be "unchanging", ask yourself:

> "If I do not mutate it here, **is there any other access path that can still mutate the very state I will read?**"

If the answer is **yes**, the data is not yet truly immutable under the contract you need — even if the variable is `final`, the type is `readonly`, the collection is wrapped `unmodifiable`, or a record holds final fields.

The key distinction:

```text
       Same reference
       /           \
    Reader       Writer
       \           /
         mutable data
       => result depends on mutation

       Immutable snapshot
       /           \
    Reader A      Reader B
          same value
       => easy to reason by data
```

An **immutable value object** behaves as a value, not as a state box that any alias can alter. **Defensive copying** guards ingress/egress boundaries; **ownership** clarifies who has write authority; **structural sharing** enables reusing immutable data across versions; **snapshots/versioning/atomic commits** handle consistency when multiple writers can contend.

This does not mean avoiding every mutable variable. A **local buffer** with no external aliases used to construct a result and then frozen can be both efficient and **pure in behavior**. What is worth eliminating is **unintended mutation through another access path**, because it undermines predictability, testing, and function composition.

**Conclusion:** Aliasing is the phenomenon of multiple access paths leading to a single state. When that state is mutable, a piece of code that performs no mutation itself can still observe data changing. To design with functional programming thinking, clarify **values, references, snapshot timing, ownership, and effect boundaries**. Once all mutation paths are controlled, data becomes trustworthy to reason about, reuse, and share — both in sequential programs and multi-component systems.
