# Generic Signature and `Collection` Source of `Set.copyOf` in Java

## Lesson Objectives

`Set.copyOf` was added in **Java 10** and remains a standard API in modern Java. This method creates an **unmodifiable** `Set` from the elements of an existing `Collection`. What requires deep understanding is its generic signature `Collection<? extends E>`: it determines the kinds of sources that can be passed in, how type `E` is inferred, and the `Set<E>` type returned.

After this lesson, you will be able to:

- Read the signature `static <E> Set<E> copyOf(Collection<? extends E> coll)` accurately.
- Distinguish **`Collection`**, **`Iterable`**, **`Iterator`**, `Map`, arrays, and `Stream` when passing a source to `copyOf`.
- Explain the `? extends E` wildcard, generic invariance, and widening a type from `Integer` to `Number`.
- Use explicit declarations, `var`, or a type witness `Set.<Number>copyOf(...)` appropriately.
- Understand how duplicate elements, `null`, snapshots, iteration order, and mutable elements are handled.

The examples use Java 17+ syntax and do not use deprecated APIs.

## 1. Reading Each Part of the Signature

Signature in `java.util.Set`:

~~~java
static <E> Set<E> copyOf(Collection<? extends E> coll)
~~~

| Component | Meaning |
| --- | --- |
| `static` | Called directly on the `Set` interface: `Set.copyOf(source)` |
| `<E>` before `Set<E>` | **Method type parameter declaration**; `E` is inferred or explicitly specified at the call site |
| `Set<E>` | Return type: a set with element type `E` |
| `Collection<? extends E>` | The source is a `Collection` whose elements each have a type compatible with `E` or a subtype of `E` |
| `coll` | The argument supplying elements; must be non-`null` and must not contain `null` elements |

Example:

~~~java
List<String> names = List.of("An", "Binh", "An");
Set<String> uniqueNames = Set.copyOf(names);
~~~

- `List<String>` implements `Collection<String>`, so it is a valid source.
- The compiler infers `E = String`.
- The result has type `Set<String>` and contains each distinct value only once; here `uniqueNames.size()` is **2**.
- `Set.copyOf` does not keep a pointer to the `List` to reflect subsequent additions or removals.

`copyOf` is not a member method on a `List` object, nor does it require the source to already be a `Set`: you call `Set.copyOf(collection)` to obtain **a Set from any compatible Collection source**.

## 2. Why Is the Parameter `Collection<? extends E>`?

This is a parameter type with an **upper-bounded wildcard**. If `E = Number` is chosen, the parameter `Collection<? extends Number>` accepts a source containing `Number` or subclasses such as `Integer` and `Double`.

~~~java
List<Integer> integers = List.of(1, 2, 3);

Set<Integer> integersOnly = Set.copyOf(integers);
Set<Number> numbers = Set.copyOf(integers);
~~~

The second line uses the **target type `Set<Number>`** to infer `E = Number`. The call is valid because the source `List<Integer>` matches `Collection<? extends Number>`.

If the signature required exact `Collection<E>` without a wildcard, then with `E = Number`, `Collection<Integer>` would not match, because Java generics are **invariant**:

~~~java
List<Integer> integers = List.of(1, 2);

// List<Number> wrong = integers; // Compile-time error
~~~

`Integer` is a subtype of `Number`, but `List<Integer>` is not a subtype of `List<Number>`. The wildcard `? extends E` allows the method to **read elements from the perspective of type `E`** without requiring the source collection to have the exact same type argument.

This is an instance of the **Producer Extends** principle: the source `coll` supplies elements to `copyOf`, so `? extends E` is appropriate. This does not mean you are allowed to arbitrarily add `Number` instances into `List<Integer>`.

## 3. Which `Collection` Sources Are Accepted?

`Collection<E>` is the superinterface of many collection types in the Java Collections Framework. `Set.copyOf` accepts an argument whose type is compatible with `Collection<? extends E>`, including the following cases:

| Source Type | Example | Valid? | Notes |
| --- | --- | --- | --- |
| `List<String>` | `Set.copyOf(List.of("A", "B"))` | Yes | Removes duplicate elements |
| `ArrayList<Integer>` | `Set.copyOf(arrayList)` | Yes | Inherits the `Collection` interface via `List` |
| `HashSet<String>` | `Set.copyOf(hashSet)` | Yes | Source already has unique elements |
| `LinkedHashSet<String>` | `Set.copyOf(linkedSet)` | Yes | Result **does not guarantee preserving the source's iteration order** |
| `Queue<String>` | `Set.copyOf(queue)` | Yes | `Queue` extends `Collection` |
| `ArrayDeque<String>` | `Set.copyOf(deque)` | Yes | A Deque is a Collection |
| `Collection<String>` | `Set.copyOf(collection)` | Yes | No need to know the concrete implementation |
| `Iterable<String>` (known only as Iterable) | `Set.copyOf(iterable)` | Does not compile directly | `Iterable` is not necessarily a `Collection` |
| `Iterator<String>` | `Set.copyOf(iterator)` | Does not compile directly | `Iterator` is not a `Collection` |
| `String[]` | `Set.copyOf(array)` | Does not compile directly | Arrays do not implement `Collection` |
| `Stream<String>` | `Set.copyOf(stream)` | Does not compile directly | `Stream` is not a `Collection` |
| `Map<K,V>` | `Set.copyOf(map)` | Does not compile directly | `Map` does not extend `Collection` |

**Note on declared type:** if an object is an `ArrayList<String>` at runtime but the variable is declared as `Iterable<String>`, calling `Set.copyOf(variable)` still will not compile based solely on `Iterable`. The compiler checks the **static type** of the argument.

### Converting Other Sources into a Valid `Collection`

For an object array:

~~~java
String[] names = {"An", "Binh", "An"};
var uniqueNames = Set.copyOf(Arrays.asList(names)); // Set<String>
~~~

`Arrays.asList(names)` creates a `List<String>`, so it can be passed to `Set.copyOf`.

For a `Stream<String>` on Java 17+:

~~~java
Stream<String> stream = Stream.of("A", "B", "A");
var unique = Set.copyOf(stream.toList()); // Set<String>
~~~

`Stream.toList()` returns a `List<String>`. A `Stream` is typically used for a single pipeline; once consumed, it cannot be reused arbitrarily.

For a `Map<String, Integer>`:

~~~java
Map<String, Integer> scores = Map.of("An", 8, "Binh", 9);

var names = Set.copyOf(scores.keySet());   // Set<String>
var points = Set.copyOf(scores.values());  // Set<Integer>
var entries = Set.copyOf(scores.entrySet()); // Set<Map.Entry<String, Integer>>
~~~

`Map` itself is not a `Collection`, but its `keySet()`, `values()`, and `entrySet()` views are all collections with suitable element types. `Set.copyOf` creates an unmodifiable result from **the contents of the view at the time of the call**, rather than keeping a view that tracks changes to the source map.

For a primitive array `int[]`, do not use `Arrays.asList(intArray)` expecting a `List<Integer>`: it treats the entire `int[]` array as a single element. Convert to wrapper objects first:

~~~java
int[] numbers = {1, 2, 2, 3};
var uniqueNumbers = Set.copyOf(
        Arrays.stream(numbers).boxed().toList()
); // Set<Integer>
~~~

## 4. Inferring `E`: Target Type, `var`, and Type Witness

**Case 1 — Inferring from the source's generic type:**

~~~java
List<Integer> source = List.of(1, 2, 2);
var result = Set.copyOf(source); // Set<Integer>
~~~

Because `source` exposes `Integer` elements, the compiler has enough information to infer `E = Integer`. `var` takes the type of the initializer expression; it does not turn the Set into a raw type or a dynamic type.

**Case 2 — Wanting a wider result type:**

~~~java
List<Integer> source = List.of(1, 2, 2);
Set<Number> numbers = Set.copyOf(source);
~~~

The target type `Set<Number>` causes `E = Number` to be selected; the source `List<Integer>` satisfies `Collection<? extends Number>`. This does not mean that a `Set<Integer>` can be assigned directly to `Set<Number>`:

~~~java
Set<Integer> integers = Set.copyOf(List.of(1, 2));
// Set<Number> invalid = integers; // Compile-time error: generic invariance
~~~

**Case 3 — Keeping `var` while explicitly choosing `E`:**

~~~java
List<Integer> source = List.of(1, 2);
var widened = Set.<Number>copyOf(source); // Set<Number>
~~~

The syntax `Set.<Number>copyOf(...)` is a **type witness** specifying the type argument of the generic method. The `<Number>` sits **after `Set.` and before `copyOf`**, not after the method name.

**Case 4 — Source exposes a type that is too broad:**

~~~java
Collection<Object> source = List.of("A", "B");
var broad = Set.copyOf(source);           // Set<Object>
Set<Object> stillBroad = Set.copyOf(source);
~~~

Do not assume the compiler inspects concrete runtime values and automatically infers `String`: the static type of `source` is `Collection<Object>`. If you want `Set<String>`, represent the source as a collection with the appropriate element type or perform an explicitly designed conversion/type-checking step.

**Case 5 — Needing a wider type without a type witness:**

~~~java
Collection<? extends Number> numbers = List.of(1, 2, 3);
Set<Number> copy = Set.copyOf(numbers);
~~~

Wildcards are also allowed on the source variable. The last line is valid because every element supplied by the source is compatible with `Number`.

You **cannot** use a primitive type as a type argument such as `Set<int>`; Java generics require reference types, so use `Integer`, `Long`, etc.

## 5. Duplicates, `null`, and Iteration Order: Understanding the Result Correctly

### 5.1. Duplicate Elements Are Removed

~~~java
var input = List.of("A", "A", "B");
var unique = Set.copyOf(input);
System.out.println(unique.size()); // 2
~~~

If the source contains elements that are equal according to `equals`, `Set.copyOf` keeps only **an arbitrary representative** among them. With two distinct object references that are considered equal, do not rely on whether the first or last representative is chosen.

This is an important difference from `Set.of`:

~~~java
// Set.of("A", "A"); // Throws IllegalArgumentException
Set<String> unique = Set.copyOf(List.of("A", "A")); // Valid, size = 1
~~~

### 5.2. Neither a `null` Source Nor `null` Elements Are Accepted

~~~java
// Set.copyOf(null); // Throws NullPointerException
// Set.copyOf(Arrays.asList("A", null)); // Throws NullPointerException
~~~

An `ArrayList` source can contain `null`, yet `Set.copyOf` must still reject it. Validate or sanitize input according to business rules; **do not rely on `copyOf` to drop nulls automatically**.

### 5.3. No Guaranteed Iteration Order

Even when the source is a `LinkedHashSet` or `ArrayDeque` with a deterministic iteration order, `Set.copyOf` does not promise to preserve that order:

~~~java
var ordered = new LinkedHashSet<>(List.of("B", "A", "C"));
var result = Set.copyOf(ordered); // Does not promise iteration in "B", "A", "C" order
~~~

Avoid writing tests that compare `result.toString()` against a fixed order. Check `size()`, `contains()`, `equals()`, or sort the result when displaying in a business-defined order.

## 6. Complete Java 17+ Program

Save the following code in **SetCopyOfGenericDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Set;

public class SetCopyOfGenericDemo {
    private static void acceptNumbers(Set<Number> numbers) {
        System.out.println("number set size: " + numbers.size());
    }

    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<>(List.of(1, 2, 2, 3));

        var inferred = Set.copyOf(integers); // Set<Integer>
        System.out.println("distinct count: " + inferred.size());
        System.out.println("contains 2: " + inferred.contains(2));

        Set<Number> widened = Set.copyOf(integers);
        acceptNumbers(widened);

        var explicitWitness = Set.<Number>copyOf(integers);
        acceptNumbers(explicitWitness);

        Collection<String> queue =
                new ArrayDeque<>(List.of("a", "b", "a"));
        var fromQueue = Set.copyOf(queue); // Set<String>
        System.out.println("queue distinct: " + fromQueue.size());

        var source = new ArrayList<>(List.of("A", "B"));
        var snapshot = Set.copyOf(source);
        source.add("C");

        System.out.println("source size: " + source.size());
        System.out.println("snapshot contains C: " + snapshot.contains("C"));

        try {
            Set.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException error) {
            System.out.println("null rejected: NullPointerException");
        }

        try {
            inferred.add(4);
        } catch (UnsupportedOperationException error) {
            System.out.println("add rejected: UnsupportedOperationException");
        }

        System.out.println(
                "copyOf duplicates: " + Set.copyOf(List.of("A", "A")).size()
        );

        try {
            Set.of("A", "A");
        } catch (IllegalArgumentException error) {
            System.out.println("of duplicate: IllegalArgumentException");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac SetCopyOfGenericDemo.java
java SetCopyOfGenericDemo
~~~

Exact output:

~~~text
distinct count: 3
contains 2: true
number set size: 3
number set size: 3
queue distinct: 2
source size: 3
snapshot contains C: false
null rejected: NullPointerException
add rejected: UnsupportedOperationException
copyOf duplicates: 1
of duplicate: IllegalArgumentException
~~~

Output explanation:

1. `integers` contains four elements, but only three distinct values `1, 2, 3`. `inferred` has type `Set<Integer>` and size 3.
2. Both `Set<Number> widened` and `Set.<Number>copyOf(integers)` are valid thanks to `? extends Number`; both have three distinct values.
3. `queue` is declared as `Collection<String>`, even though the object is an `ArrayDeque<String>`. The `copyOf` signature accepts it; the three input values leave only two distinct values.
4. Adding `"C"` to `source` after creating `snapshot` does not change the contents of `snapshot`.
5. `null` is rejected with `NullPointerException`, and calling `add` on the result is rejected with `UnsupportedOperationException`.
6. `Set.copyOf` removes duplicates, whereas `Set.of` rejects duplicate arguments with `IllegalArgumentException`.

The program only prints sizes and `contains` queries rather than iteration order, so the output is stable and independent of the Set's internal implementation.

## 7. Set Snapshot and Element Immutability

`Set.copyOf` returns an **unmodifiable** result. After copying, structural changes to the source collection are not reflected in the resulting Set:

~~~java
var original = new ArrayList<>(List.of("A", "B"));
var unique = Set.copyOf(original);
original.add("C");

System.out.println(unique.contains("C")); // false
~~~

However, `copyOf` **does not deep-copy** element objects. If an element is a mutable object, external references can still mutate its state. For elements used in a Set, this is especially dangerous: modifying fields that determine `equals` or `hashCode` can leave the Set's behavior no longer guaranteed under the Java contract.

Therefore, for safety when passing data across API boundaries, prefer elements designed to be immutable such as `String`, numeric wrappers, or immutable value objects.

**One more point:** `copyOf` does not guarantee allocating a new instance every time. If the source is already a suitable unmodifiable Set, the implementation may reuse the instance. Do not use `==` to test whether a copy succeeded; rely on contents, unmodifiability, and the API contract.

## 8. Common Mistakes When Reading the Generic Signature

| Mistake or Misconception | Why It Is Wrong | Correct Way |
| --- | --- | --- |
| `Set.copyOf(array)` with `String[]` | Arrays are not a `Collection` | `Set.copyOf(Arrays.asList(array))` |
| `Set.copyOf(stream)` | `Stream` is not a `Collection` | `Set.copyOf(stream.toList())` on Java 17+ |
| `Set.copyOf(map)` | `Map` is not a `Collection` | `Set.copyOf(map.keySet())`, `values()`, or `entrySet()` |
| `Set.copyOf(iterable)` when the variable only has type `Iterable<T>` | `Iterable` does not necessarily implement `Collection` | Create an actual `Collection<T>` from the source elements |
| `Set<Number> values = setOfIntegers;` | Generics are invariant | Choose `E=Number` when calling `Set.copyOf` |
| `var values = Set.copyOf(source)` and assuming it is always `Set<Object>` | The type depends on the source's generic type | Inspect the element type of `source` |
| `Set.<int>copyOf(source)` | Primitives are invalid as type arguments | Use `Integer` |
| Assuming `Set.copyOf` preserves `List` order | Set does not guarantee iteration order | Sort separately if needed |
| Assuming a source with duplicates throws an error | `copyOf` keeps an arbitrary representative | Check for duplicates beforehand if duplicates are a business error |
| Assuming `null` elements can be passed | `copyOf` rejects `null` | Validate input data |
| Assuming the resulting Set supports `add` | The result is unmodifiable | Use `new HashSet<>(source)` if a mutable Set is needed |

In particular, **do not cast to a raw type or use an unchecked cast** to bypass a generic error just because `copyOf` does not accept the argument you currently have. First confirm that the source is truly a `Collection` with compatible element types; then use an explicit target type or a type witness if needed.

## 9. Choosing `Set.copyOf` or an Alternative?

- **`Set.copyOf(collection)`**: you already have a `Collection`, need to deduplicate, and want an unmodifiable result without needing to preserve iteration order.
- **`Set.of(values...)`**: you know the elements directly at the call site and want the factory to fail when arguments are duplicated.
- **`new HashSet<>(collection)`**: you need a Set that can still be modified later, not an unmodifiable one.
- **`new LinkedHashSet<>(collection)`**: you need a mutable Set that preserves the original encounter order of unique elements.
- **`Collections.unmodifiableSet(existingSet)`**: you need an unmodifiable view over an existing Set that intentionally tracks changes made through the original reference.

If you only need to deduplicate and continue processing, pick the Set type according to mutability and ordering requirements. If you need to hand out a result with an unchanging structure, `Set.copyOf` is the right choice, keeping in mind that mutable elements still need to be controlled.

## 10. Self-Check

Predict which lines are valid and the types of the resulting variables:

~~~java
List<Integer> ints = List.of(1, 1, 2);

var a = Set.copyOf(ints);
Set<Number> b = Set.copyOf(ints);
var c = Set.<Number>copyOf(ints);

Iterable<Integer> iterable = ints;
// var d = Set.copyOf(iterable); // Does this compile?

var e = Set.copyOf(Arrays.asList("A", "A", "B"));
// Set.of("A", "A"); // Does this throw an error?
~~~

**Answers:**

1. `a` has type `Set<Integer>`, size 2.
2. `b` has type `Set<Number>`, size 2; `Integer` is a subtype of `Number`.
3. `c` has type `Set<Number>`, size 2; this uses a type witness on the generic method.
4. `d` does not compile because the variable `iterable` only has static type `Iterable<Integer>`, which does not match the `Collection<? extends E>` parameter, even though the runtime object is a List.
5. `e` has type `Set<String>` and size 2 because `copyOf` removes duplicates. `Set.of("A", "A")` throws `IllegalArgumentException`.

Additional self-question: if you want type `Set<Number>` while using `var`, without a target type on the `copyOf` call, which approach is needed? **Answer:** `var result = Set.<Number>copyOf(ints);` or declare the variable as `Set<Number>` from the start.

## 11. Official Documentation and Takeaways

- Official signature: **`static <E> Set<E> copyOf(Collection<? extends E> coll)`**.
- The source must be a suitable `Collection` (List, Set, Queue/Deque, or another implementation); plain `Iterable`, Map, Stream, Iterator, and arrays cannot be passed directly.
- `? extends E` allows accepting a collection whose elements are subtypes of `E`, useful when inferring a return type of `Set<Number>` from `Collection<Integer>`.
- `copyOf` removes duplicates, rejects `null`, returns an unmodifiable Set, does not guarantee iteration order, and does not reflect subsequent structural changes to the source.
- The result does not deep-copy elements, and does not guarantee a new instance when the source is already an unmodifiable Set.

Official documentation:

- [Java SE 17 — `Set.copyOf` and Unmodifiable Set Contract](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection))
- [Java SE 17 — `Collection<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html)
- [Java Language Specification §4.5.1 — Type Arguments and Wildcards](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.5.1)
- [Java Language Specification §18 — Type Inference](https://docs.oracle.com/javase/specs/jls/se17/html/jls-18.html)

**Conclusion:** To use `Set.copyOf` properly, determine the **element type `E`** and the **source type `Collection<? extends E>`** first. From there, you control generic type safety, valid source types, and the properties of the resulting Set.
