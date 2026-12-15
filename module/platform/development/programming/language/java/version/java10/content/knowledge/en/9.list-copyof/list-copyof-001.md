# Generic Signature and `Collection` Sources of `List.copyOf`

*Topic: `List.copyOf` in Java 10 and later. This lesson focuses on the generic signature `Collection<? extends E>`, choosing data sources, type inference, and API guarantees that still apply in modern Java. The complete programs below use JDK 17+.*

## 1. Objectives and the Nature of `List.copyOf`

After this lesson, you will be able to:

1. Correctly read the signature `public static <E> List<E> copyOf(Collection<? extends E> coll)`.
2. Explain `E` and the wildcard `? extends E`; understand why sources with subtype elements are allowed to be passed in.
3. Analyze the return type when using `var`, when there is an explicit target type, and when the source has a wildcard type.
4. Distinguish `Collection`, `List`, `Set`, and `Queue` from `Iterable`, arrays, `Map`, and `Stream` when calling `List.copyOf`.
5. Explain element order, duplicate elements, `null` handling, unmodifiable lists, shallow copies, and the effect of modifying the source.
6. Choose properly among `List.copyOf`, `List.of`, `new ArrayList<>(source)`, and `Collections.unmodifiableList` based on the desired contract.
7. Use `List.copyOf` to create a defensive copy at API boundaries without mistaking it for a deep copy or an automatic thread-safety solution.

`List.copyOf` is a static method on `java.util.List`, added in **Java 10** and still used in modern Java. It takes a `Collection` and returns a `List` **that does not allow structural or element modifications via list mutator methods**. The element order in the returned list follows **the source's iteration order** at the time the result is created; a source containing `null` or a `null` source itself will result in a `NullPointerException`.

Quick example:

```java
var mutableNames = new java.util.ArrayList<>(
        java.util.List.of("Lan", "An"));
var names = java.util.List.copyOf(mutableNames); // List<String>
mutableNames.add("Binh");

// names still represents [Lan, An], and does not receive the new element.
// names.add("Chi"); // Runtime: UnsupportedOperationException
```

The snippet above is an illustration inside a method. `List.copyOf` creates a resulting list that can be used independently of subsequent changes to **the element positions in the source collection**. However, the element objects themselves may still be shared: this will be examined in a later section.

## 2. Reading the Generic Signature Accurately

API signature:

```java
public static <E> List<E> copyOf(Collection<? extends E> coll)
```

This is an **illustrative method signature from the API**, not a declaration allowed outside your own interface/class.

Breaking down each part:

| Component | Role |
| --- | --- |
| `public static` | Called via `List.copyOf(...)`, without needing a List object |
| `<E>` before the return type | Declares the generic type parameter **of the method** |
| `List<E>` | Return type: a list with element type `E` |
| `Collection<? extends E>` | Parameter accepting a collection whose element type can be `E` **or a subtype of `E`** |
| `coll` | Source from which elements are read via its iterator |
| `? extends E` | Upper-bounded wildcard: the source **supplies** elements that can be viewed as `E` |

For example, `Integer` extends `Number`. A `Collection<Integer>` can be used as a source to create a `List<Number>`:

```java
java.util.Collection<Integer> integerSource = java.util.List.of(1, 2);
java.util.List<Number> numbers = java.util.List.copyOf(integerSource);
```

This is valid because the source parameter is `Collection<? extends E>`. If it were only declared as `Collection<E>`, in the case of `E = Number` Java would require `Collection<Number>`; `Collection<Integer>` cannot automatically convert to it.

### 2.1. Why Doesn't Java Treat `List<Integer>` as `List<Number>`?

Java generics are **invariant**. Even though `Integer` is a `Number`, `List<Integer>` is not a subtype of `List<Number>`:

```java
java.util.List<Integer> integers = java.util.List.of(1, 2);
// java.util.List<Number> numbers = integers; // Compile error
```

If that assignment were allowed, code holding `List<Number>` could add a `Double` into a list intended for `Integer`. The `copyOf` API solves the need to **read** from many kinds of collections using a wildcard, while **producing a result** of type `List<E>` appropriate for the calling context.

This is an application of the **PECS — Producer Extends, Consumer Super** rule: the source `coll` acts as a producer supplying values for the resulting list. `copyOf` does not intend to modify the source collection; using `? extends E` allows accepting data from subtypes while remaining type-safe.

### 2.2. Wildcards Affect Read/Write Permissions at Compile Time

Suppose:

```java
java.util.Collection<? extends Number> source =
        java.util.List.of(1, 2, 3);

for (Number value : source) {
    System.out.println(value.intValue());
}

// source.add(4); // Compile error: concrete Number subtype is unknown
```

With `Collection<? extends Number>`, you can read elements as `Number`. However, you cannot arbitrarily add an `Integer`, because the actual collection might be a collection of a different subtype.

Note: **do not confuse "cannot add" due to the wildcard in the source's type with "unmodifiable" of the `List.copyOf` list at runtime.** Those are two different guarantees.

## 3. Inferring `E`: `var`, Target Types, and Wildcard Sources

### 3.1. `var` with a Source Having a Concrete Element Type

```java
java.util.Collection<Integer> source = java.util.List.of(1, 2, 3);

var inferred = java.util.List.copyOf(source);
// inferred: List<Integer>

java.util.List<Number> widened = java.util.List.copyOf(source);
// widened: List<Number>
```

When declaring `var inferred`, there is no explicitly written target type for the entire call; the compiler relies on the expression and infers `E` as `Integer`, so the result is `List<Integer>`.

With `List<Number> widened`, the target type provides context to infer `E = Number`. `Collection<Integer>` is compatible with `Collection<? extends Number>`, therefore the result is `List<Number>`. **There is no conversion or transformation of `Integer` elements into another `Number` object**; they remain the original numeric values viewed through the `Number` type.

You can specify the type argument explicitly:

```java
var explicit = java.util.List.<Number>copyOf(source);
// explicit: List<Number>
```

The generic signature is applied at compile time. `var` does not turn generics into a "dynamic type," and the resulting type is still determined before the program runs.

### 3.2. With `Collection<? extends Number>`, `var` Preserves the Wildcard

This is a different case from a source whose exact type is known to be `Integer`:

```java
java.util.Collection<? extends Number> source =
        java.util.List.of(1, 2, 3);

var inferred = java.util.List.copyOf(source);
// Inferred type: List<? extends Number>

Number first = inferred.get(0);
// java.util.List<Number> wrong = inferred; // Compile error

java.util.List<Number> asNumbers = java.util.List.copyOf(source);
// Valid: target type Number provides context for copyOf
```

`inferred` has type `List<? extends Number>` in this context; assigning directly from that variable to `List<Number>` is invalid due to generic invariance. However, **calling** the method again with a target type of `List<Number>` allows `E` to be inferred widened to `Number`.

You can write it explicitly when desired:

```java
var asNumbers = java.util.List.<Number>copyOf(source);
// asNumbers: List<Number>
```

This is an important point when combining `var` with wildcards. If your IDE displays `List<? extends Number>`, read the variable's type accurately; do not mentally simplify it to `List<Number>`.

### 3.3. You Cannot Narrow an Arbitrary Collection Down to an Arbitrary Subtype

```java
java.util.Collection<Number> numbers =
        java.util.List.of(1, 2.5);

// java.util.List<Integer> ints = java.util.List.copyOf(numbers);
// Compile error: Number does not guarantee every element is an Integer
```

`copyOf` preserves element values; it does not cast them. A `Collection<Number>` can contain a `Double`; generic inference cannot be used to automatically turn them into `Integer`. Do not add raw types or unchecked casts just to bypass a type error.

## 4. What Does "a `Collection` Source" Mean?

The parameter is declared as `Collection<? extends E>`. Therefore **any compatible implementation of `Collection`** can serve as the source. It does not have to be a `List`.

| Source | Call `List.copyOf` directly? | Things to remember |
| --- | --- | --- |
| `List<E>`, `ArrayList<E>` | Yes | Preserves iterator order; duplicate elements are kept |
| `Set<E>`, `LinkedHashSet<E>` | Yes | No duplicate elements due to Set; order depends on the implementation |
| `Queue<E>` / `ArrayDeque<E>` | Yes | Based on iterator order, does not mutate the source queue |
| `Collection<E>`, `Collection<? extends E>` | Yes | Directly matches the parameter constraint |
| `Map<K,V>` | No | Map does not extend Collection; use `keySet()`, `values()`, or `entrySet()` if appropriate |
| `Stream<E>` | No | Stream is not a Collection; use a terminal operation to produce a collection if needed |
| Plain `Iterable<E>` | Not by default | Only call directly if the object/static type also implements `Collection` |
| Array `E[]` | No | An array is not a Collection; `Arrays.asList(array)` can be used for object arrays |
| A single object `E` | No | `copyOf` accepts a collection, not a single element |

### 4.1. Why Is `Set` Valid Even Though the Result Is a `List`?

`Set` is a subinterface of `Collection`. `List.copyOf(set)` iterates over the elements from the `Set`'s iterator and creates a `List` in that order.

- With a typical `LinkedHashSet`, the iterator order follows insertion order; thus you can predict the result from a sequential insertion example.
- With a `HashSet`, you should not assume a fixed or sorted iterator order. `List.copyOf` **does not sort automatically**.
- If the source `Set` deduplicated elements, the result cannot recover elements already dropped by the `Set`. `List.copyOf` itself is not a `distinct()` operation.

### 4.2. `Map.values()` Is a Collection, Whereas `Map` Is Not

Example:

```java
var scoresByName = java.util.Map.of(
        "Lan", 9,
        "An", 8
);

var scores = java.util.List.copyOf(scoresByName.values());
// scores: List<Integer>
```

`values()` returns a `Collection<Integer>`, so it matches the signature. However, **iteration order from `Map.of` is not guaranteed**; do not write tests that depend on the order of the two scores without a sorting step or an order-preserving structure.

Similarly, `keySet()` provides a collection of keys, and `entrySet()` provides a collection of `Map.Entry<K,V>`. Choose the source based on **the values you want to copy** rather than arbitrarily converting a Map into a List.

### 4.3. `Stream` and Arrays Need Intentional Conversion to a Collection

```java
var stream = java.util.stream.Stream.of("A", "B");
// java.util.List.copyOf(stream); // Compile error: Stream is not a Collection

var fromStream = stream.toList();       // List<String>, Java 16+
var copied = java.util.List.copyOf(fromStream); // List<String>

String[] namesArray = {"A", "B"};
var fromArray = java.util.List.copyOf(
        java.util.Arrays.asList(namesArray)); // List<String>
```

`Stream.toList()` already creates an unmodifiable list in modern Java; calling `List.copyOf` again may be **unnecessary** if your contract only requires that list. If the pipeline can produce `null`, keep in mind that `Stream.toList()` can contain `null`, whereas `List.copyOf` rejects `null`.

For primitive arrays such as `int[]`, `Arrays.asList(intArray)` does **not** create a `List<Integer>` of individual numbers; it creates a list with one element, which is the entire `int[]` array. To get a `List<Integer>` from an `int[]` array, you must convert each element via `IntStream.of(array).boxed().toList()` or an equivalent transformation.

## 5. Order and Duplicate Elements: Looking at the Source Iterator

Create the file **`CollectionSourcesDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

public class CollectionSourcesDemo {
    public static void main(String[] args) {
        var names = new ArrayList<>(
                List.of("Lan", "An", "Lan"));

        var orderedSet = new LinkedHashSet<>(names);

        var queue = new ArrayDeque<String>();
        queue.addLast("first");
        queue.addLast("second");

        System.out.println("list=" + List.copyOf(names));
        System.out.println("set=" + List.copyOf(orderedSet));
        System.out.println("queue=" + List.copyOf(queue));
    }
}
```

Compile and run (JDK 17+):

```bash
javac --release 17 CollectionSourcesDemo.java
java CollectionSourcesDemo
```

Exact stdout:

```text
list=[Lan, An, Lan]
set=[Lan, An]
queue=[first, second]
```

Explanation:

1. `ArrayList` stores elements in insertion order, including both occurrences of `"Lan"`. `List.copyOf` keeps both.
2. `LinkedHashSet` removes duplicates and preserves insertion order from the source data; the list created from it has `[Lan, An]`.
3. `ArrayDeque` in the example iterates in the order of the `addLast` operations; the resulting List contains the two elements in the same order.
4. None of the statements dequeue elements from the queue or modify the source collections.

**Rule:** `List.copyOf` preserves *the iteration order of the Collection*, rather than "fixing" an order that is not guaranteed. If order is part of the application contract, choose a source collection with a defined order or sort before copying.

## 6. Generic Program: How Do `var` and Target Types Differ?

Create **`CopyOfGenericDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

public class CopyOfGenericDemo {
    public static void main(String[] args) {
        Collection<Integer> source =
                new ArrayList<>(List.of(1, 2, 3));

        var inferred = List.copyOf(source);
        List<Number> widened = List.copyOf(source);

        source.add(4);

        System.out.println("source=" + source);
        System.out.println("inferred=" + inferred);
        System.out.println("widened=" + widened);

        Collection<? extends Number> sourceWildcard = source;
        List<Number> asNumbers = List.copyOf(sourceWildcard);
        var fromWildcard = List.copyOf(sourceWildcard);

        System.out.println("numbers=" + asNumbers);
        System.out.println("wildcard=" + fromWildcard);
    }
}
```

Run:

```bash
javac --release 17 CopyOfGenericDemo.java
java CopyOfGenericDemo
```

Stdout:

```text
source=[1, 2, 3, 4]
inferred=[1, 2, 3]
widened=[1, 2, 3]
numbers=[1, 2, 3, 4]
wildcard=[1, 2, 3, 4]
```

You need to distinguish **two copy creation stages**. `inferred` and `widened` are created *before* `source.add(4)`, so they do not have element `4`; `asNumbers` and `fromWildcard` are created *after*, so they have `4`.

More important than stdout is the **compile-time type**:

| Variable | Static type |
| --- | --- |
| `source` | `Collection<Integer>` |
| `inferred` | `List<Integer>` |
| `widened` | `List<Number>` |
| `sourceWildcard` | `Collection<? extends Number>` |
| `asNumbers` | `List<Number>` |
| `fromWildcard` | `List<? extends Number>` |

You can use hover in your IDE or JShell `/vars` to inspect the types. Two lists printing the same numbers **does not mean** the two variables have the same generic type; generics are checked at compile time, and type argument information does not change the printed element values.

## 7. Guarantees and Limitations of the `List.copyOf` Result

### 7.1. The Resulting List Cannot Be Modified

`List.copyOf` returns a `List<E>` that does not support list-modifying operations such as `add`, `remove`, `clear`, and `set`. They throw `UnsupportedOperationException` at runtime.

```java
var snapshot = java.util.List.copyOf(
        java.util.List.of("A", "B"));
// snapshot.add("C"); // Compiles if called on List<String>, but throws
// UnsupportedOperationException at runtime.
```

Do not confuse this with a variable being `final`. `final` only restricts reassigning the variable; the unmodifiability of the list's contents comes from **the contract of the returned list**, regardless of whether it is declared with `var` or `List<String>`.

### 7.2. Both `null` Elements and a `null` Source Are Rejected

`List.copyOf` does not accept a `null` input collection and does not allow `null` elements inside the collection. Example:

```java
var listWithNull = java.util.Arrays.asList("A", null);
// var copied = java.util.List.copyOf(listWithNull);
// At runtime, this will throw NullPointerException.
```

Do not try to fix nullable data by casting or forcing generic types before calling `copyOf`; you must decide the contract: filter out `null`, substitute an appropriate value, or use a structure/API that allows `null` if the business logic genuinely requires it.

### 7.3. Structural Changes to the Source After Copying Are Not Reflected in the Result

For `ArrayList` or other mutable collections, after `List.copyOf`, adding, removing, or replacing element positions in the source does not automatically update the resulting list. This enables building a **defensive snapshot** of the element references present at the time of copying.

However, if a collection is modified **concurrently at the exact time** it is being copied, do not assume `copyOf` creates an "atomic snapshot" with synchronization guarantees. Ensuring thread safety or a consistent snapshot is the responsibility of how access to the source is coordinated.

### 7.4. `List.copyOf` Is a Shallow Copy, Not a Deep Copy

The resulting list holds **the element objects** read from the source; it does not automatically create deep copies of each object. If an element is mutable, modifications to the object itself can be observed through the resulting list.

```java
// Illustrative snippet inside a method:
var element = new StringBuilder("draft");
var snapshot = java.util.List.copyOf(
        java.util.List.of(element));

element.append("-edited");
System.out.println(snapshot.get(0)); // draft-edited
```

`snapshot` does not support `set(0, ...)`, yet the `StringBuilder` object inside the element is still modified externally. Therefore "unmodifiable list" **does not mean** "the entire object graph is immutable." For mutable elements, if deep immutability or thread safety is needed, design the element type, copying, or synchronization appropriately.

### 7.5. Do Not Rely on Implementation Identity or `==`

Some implementations may reuse the source List object if it already satisfies the unmodifiable contract. The API does not guarantee that every call to `copyOf` creates a new object, or always returns the exact same instance. Avoid writing:

```java
// Do not rely on identity comparison results:
var source = java.util.List.of("A");
var copied = java.util.List.copyOf(source);
// boolean sameObject = source == copied; // Do not use as a contract
```

When you need to compare contents, use `equals`. When you need to guarantee independence of mutable element objects, handle that separately rather than relying on whether the returned list has a different identity.

## 8. Comparison with Collection APIs Still Used Today

| Creation approach | Input | Modify resulting list? | Notes |
| --- | --- | --- | --- |
| `List.copyOf(collection)` | A `Collection<? extends E>` | No | Preserves iterator order; rejects `null`; shallow copy |
| `List.of(e1, e2, ...)` | Elements or varargs | No | Rejects `null`; does not mean copying from a Collection |
| `new ArrayList<>(collection)` | A `Collection<? extends E>` | Yes | New mutable list, can contain `null` if source allows |
| `Collections.unmodifiableList(list)` | A suitable `List<? extends E>` | Not via the view | Returns an **unmodifiable view**, which can reflect changes from the backing List |
| `stream.toList()` | A `Stream<E>` (Java 16+) | No | Terminal operation, can contain `null` |
| `Collectors.toUnmodifiableList()` | Collector for Stream (Java 10+) | No | Rejects `null` elements, used in `collect` |

### 8.1. `List.of(sourceCollection)` Does Not Mean `List.copyOf(sourceCollection)`

Example:

```java
var source = java.util.List.of("A", "B");

var nested = java.util.List.of(source);
// nested: List<List<String>> — a single element which is the entire source

var copied = java.util.List.copyOf(source);
// copied: List<String> — two elements "A" and "B"
```

`List.of` takes **elements**; when you pass a `List` object as a single argument, it creates a list containing that `List` object itself (one element). `List.copyOf` takes a **source Collection** and puts *each element of the collection* into the result. The two approaches have different meanings.

### 8.2. `Collections.unmodifiableList` Is a View; `copyOf` Is Used When a Snapshot Is Needed

Suppose:

```java
var mutable = new java.util.ArrayList<>(
        java.util.List.of("A", "B"));
var view = java.util.Collections.unmodifiableList(mutable);
var snapshot = java.util.List.copyOf(mutable);
mutable.add("C");

// view contains [A, B, C]
// snapshot contains [A, B]
```

This is an important design distinction when receiving input data from other code. `Collections.unmodifiableList` is still a valid API today, but it is a **view** dependent on the underlying source; if you want to hand over a list independent of later additions/removals, `copyOf` usually expresses the contract more clearly.

`new ArrayList<>(source)` also creates a structural copy at creation time, but allows modifying the contents of the resulting list. Choose based on usage needs; do not use `copyOf` when you genuinely need to add/remove elements later.

## 9. Hands-On Program on Snapshots, `null`, and Shallow Copies

Create the file **`CopySemanticsDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class CopySemanticsDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B"));
        var snapshot = List.copyOf(source);
        var view = Collections.unmodifiableList(source);

        source.add("C");

        System.out.println("source=" + source);
        System.out.println("snapshot=" + snapshot);
        System.out.println("view=" + view);

        try {
            snapshot.add("X");
        } catch (UnsupportedOperationException e) {
            System.out.println("snapshot-add=blocked");
        }

        try {
            List.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException e) {
            System.out.println("null-element=blocked");
        }

        var item = new StringBuilder("draft");
        var objects = List.copyOf(List.of(item));
        item.append("-edited");

        System.out.println("shared-object=" + objects.get(0));
    }
}
```

Run:

```bash
javac --release 17 CopySemanticsDemo.java
java CopySemanticsDemo
```

Stdout:

```text
source=[A, B, C]
snapshot=[A, B]
view=[A, B, C]
snapshot-add=blocked
null-element=blocked
shared-object=draft-edited
```

Three takeaways to remember from the example:

1. **Structural snapshot:** adding `"C"` to the source does not affect the `snapshot` list.
2. **API contract:** directly modifying the resulting list and copying a source containing `null` are both rejected with clear exceptions.
3. **Shallow copy:** the modified `StringBuilder` object still displays its new state through the list holding a reference to it.

## 10. Using `List.copyOf` at API/Constructor Boundaries

A practical use is **defensive copying** of inputs when creating objects that should not expose a mutable collection externally. With Java 17+, you can use a `record` and a compact constructor.

Create **`PolicyCopyDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class PolicyCopyDemo {
    record Policy(List<String> roles) {
        public Policy {
            roles = List.copyOf(roles);
        }
    }

    public static void main(String[] args) {
        var sourceRoles = new ArrayList<>(
                List.of("READ", "WRITE"));

        var policy = new Policy(sourceRoles);
        sourceRoles.add("ADMIN");

        System.out.println("source=" + sourceRoles);
        System.out.println("policy=" + policy.roles());
    }
}
```

Compile and run:

```bash
javac --release 17 PolicyCopyDemo.java
java PolicyCopyDemo
```

Stdout:

```text
source=[READ, WRITE, ADMIN]
policy=[READ, WRITE]
```

In the record's compact constructor, the `roles` parameter is assigned the list returned by `List.copyOf`; the record's field is initialized from that parameter after the constructor body. Therefore adding a role to `sourceRoles` does not change `policy.roles()`.

Benefits:

- Protects the structure of the list stored in the object from callers adding/removing elements via the source reference.
- Prevents callers invoking `policy.roles().add(...)` from modifying the returned list.
- Rejects `null` in the roles list or the `roles` argument itself immediately when creating the copy.
- Uses the `List<String>` interface type as the contract, without depending on the concrete class of the source list.

**Limitation:** The example uses `String` elements, which are immutable. If the object holds a `List<MutableRole>`, `List.copyOf` will still keep references to each `MutableRole`. When deep protection of element contents is needed, you must design and copy them separately.

## 11. Common Mistakes When Reading the Signature and Choosing a Source

| Mistake / misconception | Cause and fix |
| --- | --- |
| "`copyOf` only accepts `List<E>`." | False: the parameter is `Collection<? extends E>`; `Set` and `Queue` are also valid |
| "`List<Integer>` is a `List<Number>` because `Integer extends Number`." | False due to generic invariance; use `List<Number> result = List.copyOf(integerSource)` when you want a resulting list of type `Number` |
| "Using `var` with a wildcard always produces `List<Number>`." | False: from `Collection<? extends Number>`, `var copy = List.copyOf(source)` infers `List<? extends Number>` |
| "`copyOf` converts every element to `E`." | No: type inference does not cast/convert runtime values |
| "`copyOf` sorts a Set automatically." | No: it preserves the source's iterator order; choose an ordered collection if order is needed |
| "`copyOf` removes duplicates in a List." | No: duplicate elements of a List are kept; a Set removes duplicates according to the Set's rules beforehand |
| "If the list is unmodifiable, its elements are also immutable." | False: it is a shallow copy, so mutable objects can still be changed |
| "`copyOf` allows `null` because Collection allows it." | No: a `null` source or element throws `NullPointerException` |
| "`List.of(existingList)` copies the elements." | No: that creates a List containing one List element, unlike `List.copyOf(existingList)` |
| "`Collections.unmodifiableList` creates a snapshot." | No: it is a view and can reflect changes to the backing List |
| "`copyOf` always allocates a new instance." | There is no such identity guarantee; do not use `==` to rely on it |
| "An input typed as `Iterable<E>` can be passed directly to `copyOf`." | The signature requires `Collection`; you need a compatible type/object or a conversion |

### 11.1. Sample Compile Errors

The following commented lines **are not a standalone runnable program**:

```java
java.util.Map<String, Integer> map =
        java.util.Map.of("a", 1);

// java.util.List.copyOf(map); // Map is not a Collection
var values = java.util.List.copyOf(map.values()); // List<Integer>

var numbers = java.util.List.of(1, 2);
// java.util.List<Number> invalid = numbers; // Generic invariant
java.util.List<Number> valid = java.util.List.copyOf(numbers);

// var streamCopy = java.util.List.copyOf(numbers.stream());
// Stream does not implement Collection
var streamResult = numbers.stream().toList(); // List<Integer>
```

For examples with `var`, the resulting type is inferred from the initializer; use IDE hover or `javac` to read errors rather than guessing.

## 12. Performance and Safety with Large Collections

`List.copyOf` must produce a result representing the collection's current elements, unless the implementation can reuse a suitable unmodifiable List. **Do not assume it always creates a new instance or always reuses one**.

- Copying a large collection has iteration and data-preparation overhead; consider this when calling it repeatedly on hot paths.
- Do not rely on the concrete implementation class of the result (such as casting to `ArrayList`); rely only on the `List<E>` contract.
- In multithreaded environments, do not assume `copyOf` automatically locks a mutable source and takes an atomic snapshot. Coordinate access or build stable data before copying when consistency is needed.
- An unmodifiable list does not make a mutable element thread-safe.
- A source with no guaranteed order will produce a result whose order depends on the source; when the application needs deterministic order, apply a sort rule or choose an order-preserving collection from the start.

These are design and measurement considerations in modern applications; there is no need to rely on JVM implementation details of a specific version.

## 13. Exercises with Answers

**Exercise 1 — Reading generics.** Given:

```java
java.util.Collection<Integer> source = java.util.List.of(1, 2);
java.util.List<Number> copied = java.util.List.copyOf(source);
```

Why is this valid? **Answer:** setting `E = Number`, `Collection<Integer>` is compatible with `Collection<? extends Number>`. The resulting list has type `List<Number>` and contains the two original numeric values.

**Exercise 2 — Inference with `var`.**

```java
java.util.Collection<? extends Number> source =
        java.util.List.of(1, 2);
var copied = java.util.List.copyOf(source);
```

What is the type of `copied`? **Answer:** `List<? extends Number>`. The variable can read elements as `Number`; you cannot assign it directly to `List<Number>`. If `List<Number>` is needed, provide an explicit target type when calling `copyOf`.

**Exercise 3 — Set source and order.**

```java
var names = new java.util.LinkedHashSet<>(
        java.util.List.of("A", "B", "A"));
var output = java.util.List.copyOf(names);
```

What is `output`? **Answer:** `List<String>` containing `[A, B]`. The Set already removed duplicates and `LinkedHashSet` preserved insertion order; `copyOf` does not deduplicate or sort by itself.

**Exercise 4 — Map source.** Why is `List.copyOf(map)` invalid while `List.copyOf(map.values())` can be valid? **Answer:** `Map` is not a `Collection`; `values()` returns a `Collection` of values. Iteration order depends on the contract of the Map implementation.

**Exercise 5 — Mutable source.**

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("a", "b"));
var copy = java.util.List.copyOf(source);
source.add("c");
```

What are `copy` and `source` respectively? **Answer:** `copy` has `[a, b]`; `source` has `[a, b, c]`. You cannot modify `copy` using `add`.

**Exercise 6 — Mutable element.**

```java
var buffer = new StringBuilder("a");
var copy = java.util.List.copyOf(
        java.util.List.of(buffer));
buffer.append("b");
```

What is `copy.get(0).toString()`? **Answer:** `"ab"`. `copyOf` is a shallow copy and still shares the `StringBuilder` object.

**Exercise 7 — Comparing factories.**

```java
var source = java.util.List.of("A", "B");
var a = java.util.List.of(source);
var b = java.util.List.copyOf(source);
```

What are their types and contents? **Answer:** `a` has type `List<List<String>>` with one element being `source` itself; `b` has type `List<String>` containing the two strings `A` and `B`.

## 14. Project Adoption Checklist

Before using `List.copyOf`, check:

1. **Is the source a `Collection`?** If it is a Map/Stream/array/Iterable, choose an appropriate way to convert the data.
2. **What is the element type?** Determine `E`, the `? extends E` source, and the return variable's type; note the difference between `var` and an explicit target type.
3. **Can `null` be present?** If so, consider the data contract rather than expecting `copyOf` to accept it.
4. **Does order matter?** Do not rely on the order of Sets/Maps that provide no ordering guarantee.
5. **Does the list need to be modified later?** If so, use an appropriate mutable collection, such as `new ArrayList<>(source)`.
6. **Do you need a snapshot or just a read-only view?** `copyOf` is suitable when you want to avoid subsequent structural changes from the source.
7. **Are the elements mutable?** If so, `copyOf` does not provide deep immutability.
8. **Is the source accessed/modified concurrently?** Do not treat `copyOf` as a synchronization mechanism.
9. **Are you relying on object identity or the implementation class?** Avoid `==` and casting to an implementation.
10. **Do the examples compile under the project's JDK?** Java 17+ runs all the complete programs above; `Stream.toList()` requires Java 16 or later.

**Remember:** `List.copyOf` has the signature `<E> List<E> copyOf(Collection<? extends E>)` to accept many kinds of `Collection` sources in a type-safe manner. It returns an unmodifiable `List` without `null`s, in the source's iterator order, with element references shallow-copied. Reading the generic type correctly, choosing a source with appropriate ordering, and understanding the boundary between a structural snapshot and element mutability are the foundation for using this API accurately.