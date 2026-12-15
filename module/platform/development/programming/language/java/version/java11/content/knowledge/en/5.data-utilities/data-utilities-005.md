# `Collection.toArray(IntFunction)` with Constructor References — Java 11+

## 1. Goal: Converting a Collection into a Typed Array

When using a `List`, `Set`, or another `Collection`, we sometimes need to convert its elements into an array to pass to an API expecting `String[]`, `Integer[]`, `Person[]`, and so on.

Since **Java 11**, the `java.util.Collection` interface includes the overload:

```java
<T> T[] toArray(java.util.function.IntFunction<T[]> generator)
```

Typical usage:

```java
import java.util.List;

List<String> names = List.of("An", "Binh", "Chi");
String[] namesArray = names.toArray(String[]::new);
```

Here, `String[]::new` is an **array constructor reference**, used to provide a function that creates a `String[]` array of the length requested by the API. The result is an actual `String[]` array at runtime containing the elements of `names`.

This method **remains supported in modern Java** and is not a deprecated API. It is a concise, expressive way to convert a `Collection` into an array of a specific type.

## 2. Understanding `IntFunction<T[]>` and `String[]::new`

### 2.1. What Is `IntFunction<R>`?

`IntFunction<R>` is a functional interface in `java.util.function`. Its abstract method accepts an `int` value and returns a value of type `R`:

```java
R apply(int value);
```

In `Collection.toArray`, the type `R` is **an array `T[]`**. Thus the generator's role is to provide an array with the proper component type.

The following three expressions all represent the idea "accept a length and create a `String[]` array":

```java
import java.util.function.IntFunction;

IntFunction<String[]> byLambda = size -> new String[size];
IntFunction<String[]> byReference = String[]::new;
IntFunction<String[]> byMethod = StringArrayFactory::create;

// This snippet illustrates syntax and works with the class below.
class StringArrayFactory {
    static String[] create(int size) {
        return new String[size];
    }
}
```

The first two forms are usually sufficient. `String[]::new` is shorter and clearly states the array type to create; it is **not** `String::new` (which is a constructor reference creating individual `String` objects).

### 2.2. Using Directly with `Collection`

The following two lines are equivalent in intent and result type:

```java
String[] a = names.toArray(String[]::new);
String[] b = names.toArray(length -> new String[length]);
```

The compiler uses the `toArray(IntFunction<T[]>)` overload to recognize that `String[]::new` needs to supply an `IntFunction<String[]>`.

- **`T[]` in the result:** the type of array created, such as `String[]`.
- **`generator`:** a function that takes an `int` and creates an array of that type.
- **`T`:** the type parameter of the `toArray` *method*; it does not have to match `E` in `Collection<E>` identically. That is why you need to understand the `ArrayStoreException` risk in section 7.

### 2.3. Do Not Assume the Length Passed to the Generator

An important point in the **API contract**: the default implementation of `Collection.toArray(IntFunction)` calls the generator with **`0`**, and then passes the resulting array to the `toArray(T[])` overload. For a collection with multiple elements, the generator is **not necessarily** invoked with `collection.size()`.

Mental model example:

```java
Collection<String> words = List.of("A", "B", "C");
String[] array = words.toArray(String[]::new);
```

The resulting array contains **3 elements**, even though the default implementation may use `String[]::new` to create an initial array of length **0** and let `toArray(T[])` allocate the appropriately sized final array. A concrete implementation may override this method. Therefore, **do not attach side effects or counting logic to the generator**, and do not assert that the generator is always called once with the collection size.

This is an important distinction from `Stream.toArray(IntFunction)`: Streams have their own element collection and partitioning mechanisms; the generator may be invoked with different lengths, especially during parallel processing. Both accept array constructor references, but you should not infer Collection behavior from Stream internals.

## 3. Complete, Runnable Java 11 Example

Create the file **`CollectionToArrayDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class CollectionToArrayDemo {
    public static void main(String[] args) {
        Collection<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
        String[] nameArray = names.toArray(String[]::new);
        String[] byLambda = names.toArray(length -> new String[length]);
        String[] classic = names.toArray(new String[0]);

        System.out.println("names = " + Arrays.toString(nameArray));
        System.out.println("component = "
                + nameArray.getClass().getComponentType().getSimpleName());
        System.out.println("same as lambda = " + Arrays.equals(nameArray, byLambda));
        System.out.println("same as classic = " + Arrays.equals(nameArray, classic));
        System.out.println("raw type = "
                + names.toArray().getClass().getComponentType().getSimpleName());

        String[] empty = List.<String>of().toArray(String[]::new);
        System.out.println("empty length = " + empty.length);

        Set<Integer> ids = new LinkedHashSet<>(List.of(30, 10, 20, 10));
        System.out.println("ids = " + Arrays.toString(ids.toArray(Integer[]::new)));

        nameArray[0] = "Changed";
        System.out.println("collection first = " + names.iterator().next());

        Collection<Number> mixed = List.of(1, 2.5);
        try {
            Integer[] wrong = mixed.toArray(Integer[]::new);
            System.out.println("wrong length = " + wrong.length);
        } catch (ArrayStoreException exception) {
            System.out.println("wrong array type = ArrayStoreException");
        }

        List<String> allowsNull = new ArrayList<>();
        allowsNull.add(null);
        allowsNull.add("ok");
        System.out.println("nullable = "
                + Arrays.toString(allowsNull.toArray(String[]::new)));
    }
}
```

Compile with JDK 11 or later (on newer JDKs, `--release 11` ensures only Java 11 language/API features are used):

```bash
javac --release 11 -encoding UTF-8 CollectionToArrayDemo.java
java CollectionToArrayDemo
```

**Exact output:**

```text
names = [An, Binh, Chi]
component = String
same as lambda = true
same as classic = true
raw type = Object
empty length = 0
ids = [30, 10, 20]
collection first = An
wrong array type = ArrayStoreException
nullable = [null, ok]
```

Explanation by group:

1. `names.toArray(String[]::new)` returns `String[]`, so `getComponentType().getSimpleName()` is `String`.
2. The array-creating lambda and the constructor reference return **the same contents**, even though they are independent conversions. `toArray(new String[0])` is a different overload that also yields a `String[]` with the same elements.
3. `names.toArray()` with no arguments creates an `Object[]`. Merely having `Collection<String>` parameterized with `String` **does not** turn the zero-argument overload's result into `String[]`.
4. An empty Collection produces an array of the proper type with length `0`.
5. `LinkedHashSet` removes the duplicate `10` and preserves **insertion order**, so the array is `[30, 10, 20]`. Do not apply this ordering claim to all `Set` implementations.
6. Modifying `nameArray[0]` does not alter the element in `names`; this conversion creates an array holding **references to the elements**, not a deep copy of the underlying objects.
7. `Collection<Number>` containing `Double 2.5` cannot all be stored in `Integer[]`, causing `ArrayStoreException` at runtime.
8. If the Collection implementation allows `null` elements (such as `ArrayList`), the resulting array can still contain `null`. Note that `List.of(...)` does not allow creating a list containing `null`.

## 4. Distinguishing the Three `toArray` Overloads

| Call | Result Type / Meaning | Key Point |
| --- | --- | --- |
| `collection.toArray()` | `Object[]` | Cannot be cast directly to `String[]` just because the collection holds `String` |
| `collection.toArray(new String[0])` | `String[]` | Uses `toArray(T[])`; **still valid and supported today** |
| `collection.toArray(String[]::new)` | `String[]` | Uses `toArray(IntFunction<T[]>)`, available since Java 11; concise when specifying the array type |
| `collection.toArray(String[]::new)` on empty Collection | `String[]` of length 0 | Still has the exact runtime array type |

Short example:

```java
List<String> items = List.of("a", "b");
Object[] objects = items.toArray();
String[] oldStyle = items.toArray(new String[0]);
String[] java11Style = items.toArray(String[]::new);
```

Both the array-accepting and generator-accepting overloads are current. **Do not claim `String[]::new` is always faster than `new String[0]`**: timing and allocation counts depend on the JDK, collection type, JVM optimizations, and usage context; if performance is a goal, measure on the specific workload.

### When to Choose Which?

- When you need an **array with an explicit element type** in Java 11+, `toArray(String[]::new)` is short and readable.
- When you already have a destination array to reuse (`T[] a`), the `toArray(T[])` overload makes sense: it can populate the passed-in array if it fits; if the array is too small, the method creates a new array with the same element type.
- When an API expects `Object[]` and does not care about a more specific runtime type, `toArray()` can suffice.
- When elements must be converted to a different type before creating the array (for example, from `Person` to `String` names), **map the values** using a Stream or loop first. `toArray(generator)` **does not transform individual element types**.

## 5. Collections and Ordering Rules

`Collection.toArray(IntFunction)` works on `Collection` implementations such as `ArrayList`, `LinkedList`, `HashSet`, `LinkedHashSet`, and many others. The **array type** is determined by the generator; the **element order** is supplied by the Collection.

```java
List<String> list = List.of("B", "A", "B");
String[] listArray = list.toArray(String[]::new);
// listArray: ["B", "A", "B"]

Set<String> ordered = new LinkedHashSet<>(list);
String[] setArray = ordered.toArray(String[]::new);
// setArray: ["B", "A"]
```

- `List` preserves list order and may contain duplicates.
- `LinkedHashSet` preserves insertion order and removes duplicates.
- `HashSet` makes no guarantee about fixed iteration order; do not write tests relying on an incidentally observed order.

Additionally, the array holds the same **objects** contained in the Collection. If an element is a mutable object, mutating its state via the array reference is also visible via the Collection reference; merely reassigning an array slot (for example, `array[0] = otherObject`) does not replace the corresponding element in the Collection.

## 6. Using Constructor References with Other Array Types

### 6.1. Arrays of Integer and Custom Objects

```java
Collection<Integer> counts = List.of(2, 4, 6);
Integer[] countArray = counts.toArray(Integer[]::new);

// Given a project-defined Person class:
Collection<Person> people = /* populated Collection<Person> */;
Person[] peopleArray = people.toArray(Person[]::new);
```

The `Person` lines are **non-standalone illustrative code**: an actual `Person` class and `people` variable in the project are required to compile.

### 6.2. Supertype or Interface Arrays

```java
Collection<Integer> numbers = List.of(10, 20);
Number[] boxedNumbers = numbers.toArray(Number[]::new);
Object[] objects = numbers.toArray(Object[]::new);
```

With `Integer` elements, storing into `Number[]` or `Object[]` is valid due to inheritance. Conversely, never infer that every `Collection<Number>` can safely be stored into `Integer[]`.

### 6.3. Primitive Arrays Are Not `T[]`

You cannot use `int[]::new` in place of `Integer[]::new` in a `Collection<Integer>.toArray(IntFunction<T[]>)` call. `T` is a generic reference type and the signature requires a `T[]` array, whereas `int[]` is a primitive array.

If the actual target is `int[]` (unboxed), use a primitive stream:

```java
List<Integer> values = List.of(1, 2, 3);
int[] primitive = values.stream()
        .mapToInt(Integer::intValue)
        .toArray();
```

This snippet assumes elements are non-`null`; calling `intValue()` on `null` causes `NullPointerException`.

## 7. Common Errors and Exceptions

### 7.1. Casting from `Object[]` to `String[]`

```java
Collection<String> names = List.of("A", "B");

// WRONG at runtime: an actual Object[] cannot be cast to String[].
// String[] wrong = (String[]) names.toArray();

// RIGHT:
String[] result = names.toArray(String[]::new);
```

Even though the elements inside are `String`, the array object returned by the zero-argument `toArray()` has runtime type `Object[]`. A direct cast throws `ClassCastException`.

### 7.2. Created Array Cannot Hold Actual Elements

```java
Collection<Number> values = List.of(1, 2.5);

// Compiles, but throws ArrayStoreException at runtime:
// Integer[] wrong = values.toArray(Integer[]::new);

// RIGHT for the current data:
Number[] correct = values.toArray(Number[]::new);
```

The method's generic type `<T>` is not a license to convert individual values. Java arrays check the actual component type when storing elements. `toArray` **copies elements**; it does not coerce `Double` into `Integer`.

### 7.3. Using the Wrong Constructor Reference

```java
List<String> values = List.of("a", "b");

// WRONG: String::new constructs a String, not a String[].
// String[] invalid = values.toArray(String::new);

// RIGHT:
String[] valid = values.toArray(String[]::new);
```

`String[]::new` includes square brackets `[]` to specify an **array** constructor.

### 7.4. `null` Generator and Overload Ambiguity

If you pass a typed `null` generator, the API throws `NullPointerException`. A notable subtlety since Java 11: because `toArray` has **two overloads taking a reference-type parameter** (`T[]` and `IntFunction<T[]>`), the following direct call is a **compile-time ambiguity error**:

```java
Collection<String> words = List.of("a");

// WRONG: compiler cannot tell whether to call toArray(T[])
// or toArray(IntFunction<T[]>).
// words.toArray(null);

// RIGHT: select a specific overload with a valid argument.
String[] result = words.toArray(String[]::new);
```

Do not use `toArray(null)` to test null handling. When you want to build an array, provide a valid generator or an appropriate destination array.

### 7.5. Misunderstanding the Generator's Input Size

**False assumption:** "If a Collection has 100 elements, `String[]::new` is definitely called with `100`." The default implementation per the `Collection` specification calls the generator with `0`. The final length is still created accurately according to the element count. Do not design side effects around the generator's call count or size argument.

### 7.6. Confusing with `Stream.toArray(IntFunction)`

```java
List<String> names = List.of("An", "Binh");
String[] fromCollection = names.toArray(String[]::new);
String[] fromStream = names.stream().toArray(String[]::new);
```

Both results can equal `["An", "Binh"]`, but their execution paths differ. When you already have a Collection and just want an array, call `names.toArray(String[]::new)` directly; there is no need to create a Stream just to do the same thing. Use a Stream only when you actually need `map`, `filter`, or other pipeline operations.

## 8. Project Usage Scenarios

### 8.1. Calling an API That Requires an Array

An API with signature `void sendBatch(String[] keys)` can receive data from a list:

```java
List<String> keys = List.of("java", "spring", "sql");
String[] batch = keys.toArray(String[]::new);
// sendBatch(batch); // Illustrative: requires a sendBatch method in the application.
```

The `batch` array has runtime type `String[]`; no cast is needed and it is not merely an `Object[]`.

### 8.2. Data Where the Collection Structure Must Not Be Modified

Converting from `List.of(...)` (which disallows add/remove/replace) to an array creates a new container whose array slots can be modified:

```java
List<String> original = List.of("A", "B");
String[] copy = original.toArray(String[]::new);
copy[0] = "C";
// original is still ["A", "B"]; copy is ["C", "B"].
```

This is a **shallow copy**: elements are references to the same objects if those objects are mutable; do not view converting to an array as deep cloning or increasing immutability.

### 8.3. Working with a Sorted Collection

```java
Set<String> sorted = new java.util.TreeSet<>(List.of("B", "A", "C"));
String[] orderedArray = sorted.toArray(String[]::new);
// ["A", "B", "C"] in String's natural order.
```

This is a property of `TreeSet`, not because `toArray` sorts the data itself.

## 9. Quick Check

1. **What does `String[]::new` do?** Takes an `int` and creates a `String[]` array of that length.
2. **Why doesn't `Collection<String>.toArray()` return `String[]`?** The no-arg overload returns `Object[]`; the element's generic type does not change the array's runtime type.
3. **Are `toArray(String[]::new)` and `toArray(new String[0])` both still used today?** Yes. They are two different valid overloads.
4. **What does an empty Collection produce?** An array of the proper runtime component type and length 0.
5. **Is using `Collection<Number>` with `Integer[]::new` guaranteed safe?** No. Any element that is not an `Integer` can trigger `ArrayStoreException`.
6. **Why is `Collection.toArray(IntFunction)` not an automatic way to convert `Integer` to `int[]`?** The signature requires a generic reference array `T[]`; for primitive arrays use a primitive stream or explicit conversion.
7. **If stable order is needed, what should you check?** The iteration order contract of the source Collection; for instance, `List` or `LinkedHashSet` is more suitable than `HashSet` when deterministic order is required.

## 10. Key Takeaways

- `Collection.toArray(IntFunction<T[]>)` was added in **Java 11** and remains a useful API in modern Java.
- `collection.toArray(String[]::new)` converts elements into a **`String[]` array with the proper runtime type** via an **array constructor reference**.
- `String[]::new` is equivalent to a generator like `length -> new String[length]`. With Collection's **default implementation**, the generator receives `0` and the result is passed to `toArray(T[])`.
- Do not confuse it with the no-arg `toArray()` (`Object[]`), `toArray(new String[0])`, or `Stream.toArray(IntFunction)`.
- Keep in mind **array runtime types**, **iteration order**, **shallow copying**, and `ArrayStoreException` / `ClassCastException` risks when applying this in projects.

**Official documentation:** [Oracle Java 11 — Collection.toArray(IntFunction)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Collection.html#toArray(java.util.function.IntFunction)), [Oracle Java 26 — Collection API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html), [Oracle Java 11 — IntFunction](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/function/IntFunction.html), [JDK 11 Release Notes — New Collection.toArray(IntFunction)](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html).
