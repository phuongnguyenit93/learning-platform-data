# Creating a List with List.of

Since Java 9, the `java.util.List` interface has provided the static factory methods `List.of(...)` to create a list from known elements. The syntax is concise, clearly expresses the initialization data, and returns a list that does not allow structural modification or element replacement.

`List.of(...)` is suitable when a list is used as input data, configuration, a fixed set of values, or a result that the caller only needs to read. Properly understanding its characteristics helps prevent errors when downstream code attempts to add, remove, or replace elements.

## 1. How to Create a List with List.of

`List.of(...)` is a generic static method declared in the `List` interface. Call the method through the interface name:

```java
import java.util.List;

List<String> languages = List.of("Java", "Kotlin", "Scala");
List<Integer> scores = List.of(8, 9, 10);
List<String> empty = List.of();
```

The compiler infers the element type from the arguments or from the target type of the variable. In the example above, the types are `List<String>`, `List<Integer>`, and `List<String>`, respectively.

Common call forms:

| Call | Result |
|---|---|
| `List.of()` | Empty list |
| `List.of("Java")` | List with one element |
| `List.of("Java", "Kotlin")` | List with two elements |
| `List.of(a, b, c, ...)` | List containing the arguments in order |

The API provides overloads for 0 to 10 elements and a varargs overload for larger counts. Callers do not need to manually create an array or call the constructor of a concrete implementation class.

`List.of` returns the `List<E>` interface type. Declare variables using this abstraction; do not cast the result to `ArrayList` or rely on internal implementation class names.

## 2. Characteristics of the Created List

### Does not allow modifying the list

The list returned by `List.of` is *unmodifiable*. Operations that modify the list are not supported, even if an operation appears not to change the data:

- `add` and `addAll`: add elements.
- `remove` and `removeAll`: remove elements.
- `set`: replace an element at a given position.
- `clear`, `replaceAll`, `sort`: content-updating operations.

When a mutating operation is called, the list throws `UnsupportedOperationException`. Do not wait until runtime to discover this: if the business logic requires adding, removing, or sorting in place, create a separate mutable list.

### Preserves order and allows duplicate elements

The list preserves element order according to the order in which arguments are passed. Duplicate elements are allowed:

```java
List<Integer> values = List.of(5, 8, 8, 13);
// [5, 8, 8, 13]
```

`List.of` does not automatically deduplicate elements like a set. If the business requirement calls for unique values, choose an appropriate abstraction such as `Set`.

### Does not accept null

All passed elements must be non-`null`. If any element is `null`, list creation throws `NullPointerException` right at the `List.of` call:

```java
List<String> values = List.of("Java", null); // Throws NullPointerException
```

If the source data may contain `null`, define a handling rule before creating the list: reject the data, filter out null elements, or convert them to an appropriate placeholder value. Do not use `List.of` when the data contract requires retaining `null`.

### Not deeply immutable

`List.of` prevents the caller from modifying the list structure and replacing element references. It does not make the inner objects themselves immutable.

For example, if the list contains mutable objects, the caller can still call setters on those objects and observe their state changing. Therefore, "unmodifiable list" is not synonymous with "the entire object graph is immutable".

These lists are also value-based. Do not rely on two factory calls returning the same object under `==` reference comparison; avoid using identity hash codes or synchronizing on the list instance itself.

## 3. Runnable Java Example

The following example creates a list of language names, reads the element count, attempts to add and replace elements, creates a list with duplicate values, creates an empty list, and checks the case with `null`.

```java
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi");
        System.out.println(names);
        System.out.println(names.size());

        try {
            names.add("Dũng");
        } catch (UnsupportedOperationException exception) {
            System.out.println("Cannot add element");
        }

        try {
            names.set(0, "Hà");
        } catch (UnsupportedOperationException exception) {
            System.out.println("Cannot replace element");
        }

        List<Integer> scores = List.of(8, 9, 9);
        System.out.println(scores);

        List<String> empty = List.of();
        System.out.println(empty.isEmpty());

        try {
            List.of("Java", null);
        } catch (NullPointerException exception) {
            System.out.println("List.of does not accept null");
        }
    }
}
```

Save the code to a file named `Main.java`. Use JDK 17 or later to compile and run:

```bash
javac Main.java
java Main
```

Stdout output:

```text
[An, Bình, Chi]
3
Cannot add element
Cannot replace element
[8, 9, 9]
true
List.of does not accept null
```

Analysis:

1. `List.of("An", "Bình", "Chi")` creates a list in the exact order of the arguments.
2. `size()` and `isEmpty()` are read operations, so they work on an unmodifiable list.
3. `add` and `set` both modify the list, and therefore throw `UnsupportedOperationException`.
4. The `scores` list retains both `9` values because lists allow duplicate elements.
5. `List.of()` creates an empty list; the receiving variable has target type `List<String>`, so the element type is inferred as `String`.
6. `List.of("Java", null)` throws `NullPointerException` when creating the list, not when reading elements.

## 4. Choosing List.of or Another Way to Create a List?

Not every list should be created with `List.of`. Choose based on the data source and the required mutability.

| Need | Suitable approach | Characteristics |
|---|---|---|
| Declare a read-only list from known values | `List.of(a, b, c)` | Unmodifiable, does not accept null |
| Need a mutable list to add, remove, replace | `new ArrayList<>(List.of(a, b))` | Creates a modifiable copy |
| Already have a Collection and want an unmodifiable list | `List.copyOf(collection)` | Available since Java 10, does not accept null |
| Need an unmodifiable view over an existing List | `Collections.unmodifiableList(list)` | View reflects changes through the original list |
| Need a fixed-size list backed by an array | `Arrays.asList(array)` | Supports `set`; cannot add or remove |

### List.of and Arrays.asList

`Arrays.asList(array)` creates a fixed-size list backed by the passed array. Callers can replace elements using `set`; changes to elements in the array are also reflected through the list. Elements cannot be added or removed.

`List.of(...)` creates an unmodifiable list. `set`, adding, and removing are all unsupported. The list does not allow `null` elements.

Choose `List.of` when you need a list of fixed values with no link to a source array. Choose `Arrays.asList` when you need a fixed-size view backed by an array and want to replace elements.

### List.of and List.copyOf

`List.of(a, b, c)` takes individual elements. If you already have a collection and want to create an unmodifiable list from its elements, use `List.copyOf(collection)` (Java 10 or later).

`List.of(collection)` has a different meaning: it creates a single-element list whose only element is the passed collection object itself. It does not automatically flatten the elements inside the collection into a new list.

Both `List.of` and `List.copyOf` reject `null` elements and return an unmodifiable list.

### When a mutable list is needed

If you need to modify the list after creation, create a mutable copy:

```java
List<String> fixed = List.of("Java", "Kotlin");
List<String> editable = new ArrayList<>(fixed);

editable.add("Scala");
editable.set(0, "Java 21");

System.out.println(editable);
```

This snippet requires adding `import java.util.ArrayList;`. The `editable` copy can be modified independently; operations on it do not alter the `fixed` list.

## 5. Common Pitfalls

### Passing a collection to List.of

When passing a collection as a single argument, that collection becomes an element of the list:

```java
List<String> source = List.of("A", "B");
List<List<String>> wrapped = List.of(source);

System.out.println(wrapped.size()); // 1
System.out.println(wrapped.get(0));  // [A, B]
```

If the goal is to create a new list containing the elements of `source`, use `List.copyOf(source)` or an appropriate constructor.

### Passing arrays and varargs

`List.of` has a varargs overload. With a reference array such as `String[]`, calling `List.of(array)` typically passes the array elements as varargs arguments. Read the generic type and how the overload is selected to avoid confusing a single array element with a list containing the array's elements.

With primitive arrays such as `int[]`, the array is not automatically converted into individual `Integer` elements. If you want a `List<Integer>`, you can convert via a stream:

```java
int[] numbers = {1, 2, 3};
List<Integer> values = java.util.Arrays.stream(numbers)
        .boxed()
        .toList(); // Java 16+
```

`Stream.toList()` is available since Java 16 and returns an unmodifiable list. If a mutable list is needed, collect into an `ArrayList` or create a mutable copy.

### Do not cast to an implementation class

Do not write code assuming the result is an `ArrayList`:

```java
List<String> names = List.of("An", "Bình");
// ArrayList<String> copy = (ArrayList<String>) names; // Wrong design
```

`List.of` only guarantees the `List` return type and the unmodifiable contract. Program to the interface and do not depend on internal implementation classes.

## 6. Common Mistakes

- **Calling add, remove, or set:** the list is unmodifiable and will throw `UnsupportedOperationException`. Create an `ArrayList` if updates are needed.
- **Passing null:** `List.of` throws `NullPointerException`. Validate or handle null before creating.
- **Assuming duplicate elements will be removed:** `List` preserves duplicate elements; use `Set` if uniqueness is required.
- **Confusing List.of(collection) with List.copyOf(collection):** the former creates a single-element list containing the collection; the latter copies the collection's elements.
- **Confusing unmodifiable with deep immutable:** mutable objects inside can still change state.
- **Using Arrays.asList when an add/remove-capable list is needed:** that list only has a fixed size; use `new ArrayList<>(...)` when mutability is required.
- **Relying on the identity of the factory result:** lists are value-based; do not use reference comparison or instance-based synchronization locks.

## 7. Usage Checklist

- Does the list only need to be read after creation, or does it require adding, removing, and replacing elements?
- Can the elements contain `null`?
- Are ordering and duplicate elements allowed?
- Is the source discrete values or an existing collection?
- Is the caller confusing an unmodifiable list with immutable inner objects?
- Does the declared type use the `List<E>` abstraction instead of depending on an implementation class?

`List.of` is a clear choice for lists initialized from known values that do not need modification. Mastering its rules regarding null, mutability, ordering, and generics makes APIs easier to read, prevents runtime errors, and preserves data semantics in modern Java applications.
