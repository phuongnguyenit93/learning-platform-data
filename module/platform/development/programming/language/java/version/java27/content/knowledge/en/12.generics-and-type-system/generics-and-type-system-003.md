# Wildcards, PECS, and Variance in Generic APIs

In Java 27, **generics** help express type relationships at compile time: `List<String>` holds elements used as `String`, while `List<Integer>` holds elements used as `Integer`. However, when designing APIs that use collections, should a method that only needs to read numbers accept strictly `List<Number>`? Does a method that only needs to add `Integer` truly require strictly `List<Integer>`?

The answer leads to three important concepts:

- **Wildcard** (`?`): denotes an unknown type argument, optionally accompanied by an `extends` upper bound or a `super` lower bound.
- **Variance**: how subtype relationships of elements are reflected through the generic type of the container holding those elements. In Java, ordinary generic types are **invariant**, but wildcards create more flexible *views*.
- **PECS** (*Producer Extends, Consumer Super*): the guideline for choosing a wildcard depending on whether a parameter **supplies data to** or **receives data from** our code.

This lesson belongs to the **Generics and Type System** chapter of the **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge** module. All syntax and APIs presented continue to apply in Java SE 27; they do not rely on raw types or legacy techniques to resolve generic errors.

## 1. Why Is `List<Dog>` Not a `List<Animal>`?

Suppose `Dog` is a subtype of `Animal`:

```java
class Animal {
    final String name;

    Animal(String name) {
        this.name = name;
    }
}

final class Dog extends Animal {
    Dog(String name) {
        super(name);
    }
}

final class Cat extends Animal {
    Cat(String name) {
        super(name);
    }
}
```

A `Dog` is an `Animal`, yet the following assignment is **invalid**:

```java
List<Dog> dogs = new ArrayList<>();
// List<Animal> animals = dogs; // Compile error
```

If that assignment were allowed, code using `animals` would be able to add a `Cat` to a list actually declared to hold only `Dog`:

```java
// Suppose the invalid assignment above were accepted:
// animals.add(new Cat("Mimi"));
// Dog first = dogs.get(0); // Violates the Dog type guarantee
```

To prevent this situation, Java treats `List<Dog>` and `List<Animal>` as two distinct parameterized types; there is no direct subtype relationship between them simply because `Dog extends Animal`. This is **invariance**:

```text
Dog <: Animal
    |
    +-- Does not imply: List<Dog> <: List<Animal>
```

Conversely, implementations like `ArrayList<Dog>` can still be assigned to the `List<Dog>` interface because of the subtype relationship between the corresponding **generic classes/interfaces**:

```java
ArrayList<Dog> arrayList = new ArrayList<>();
List<Dog> dogs = arrayList; // Valid
```

When you only need to iterate over elements as `Animal`, you should use a **wildcard** instead of forcing `List<Dog>` into `List<Animal>`.

## 2. Three Wildcard Forms to Remember

| Parameter Type | Intuitive Meaning | Safe Read Type | Can Write a Non-Null Value? |
| --- | --- | --- | --- |
| `List<?>` | List of **an unknown type** | `Object` | Cannot add an arbitrary value |
| `List<? extends Number>` | List of **an unknown subtype of Number** | `Number` | Cannot add an arbitrary `Number` or `Integer` |
| `List<? super Integer>` | List of **an unknown supertype of Integer** | `Object` | Can add `Integer` |
| `List<Integer>` | List whose exact type argument is `Integer` | `Integer` | Can add `Integer` |

The remarks in this table refer to **compile-time type safety**, not whether a collection is mutable. For instance, `List.of(1, 2)` is an unmodifiable list even if referenced as `List<Integer>`; calling `add` can still throw `UnsupportedOperationException` at runtime.

In a generic type with a bound other than `Object`, the safe read type of `?` can be tighter. For example, with `class Box<T extends Number>`, a `Box<?>` reference still allows reading the value according to the `Number` bound. When speaking of "reading `Object`", the examples in this article use `List<E>`, whose default bound is `Object`.

## 3. Unbounded Wildcard: `<?>`

`List<?>` means "a list of some element type, **unknown which**". It is not synonymous with `List<Object>`.

```java
static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}

printAll(List.of("Java", "27"));
printAll(List.of(10, 20, 30));
```

`printAll` does not need to know the element type. Every element is a reference that can be used as `Object`, so `List<?>` fits the goal of general reading.

By contrast:

```java
static void printObjects(List<Object> values) {
    values.forEach(System.out::println);
}

List<String> names = List.of("Java", "27");
// printObjects(names); // Compile error: List<String> is not List<Object>
```

`List<Object>` promises that code inside the method can add **any `Object`**; therefore, a list of `String` cannot be accepted as a `List<Object>`.

### 3.1. Which Operations Are Permitted on `List<?>`?

```java
List<?> items = new ArrayList<String>(List.of("A", "B"));
Object first = items.get(0); // Valid
int size = items.size();     // Valid

// items.add("C");           // Compile error
// items.add(42);            // Compile error
items.add(null);             // Type-valid, if the List allows modification
items.clear();               // Type-valid, if the List allows modification
```

The "no writing" restriction of a wildcard does not mean the collection is **immutable**. Code can still remove elements, sort, or add `null` where type-permitted and supported by the list implementation. Treat `<?>` purely as **a view whose exact element type is unknown**, not a wrapper protecting against all mutations.

### 3.2. When to Use `<?>`?

Choose `<?>` when the algorithm **does not need to relate** the element type to another parameter or result—for example, printing contents, checking `size()`, counting elements, or clearing all elements if the API intends to do so.

If the goal is to read elements as a specific type, you need an **upper-bounded wildcard** such as `? extends Number`.

## 4. Upper-Bounded Wildcard: `? extends T`

`? extends T` represents a specific but unknown type with upper bound `T`. That type can be `T` or a subtype of `T`.

```java
static double total(List<? extends Number> numbers) {
    double result = 0;
    for (Number number : numbers) {
        result += number.doubleValue();
    }
    return result;
}

double a = total(List.of(1, 2, 3));
double b = total(List.of(1.25, 2.75));
```

This method accepts `List<Integer>`, `List<Double>`, `List<Long>`, and `List<Number>` (as long as they satisfy the upper bound). All the algorithm needs is to read each element as a `Number`.

### 4.1. Why Can't You Add an `Integer`?

```java
List<Integer> integers = new ArrayList<>(List.of(1, 2));
List<? extends Number> numbers = integers;

Number first = numbers.get(0); // Valid
// numbers.add(3);             // Compile error
// numbers.add(3.14);          // Compile error
```

`numbers` might refer to a `List<Integer>`, a `List<Double>`, or a list of another subtype. Although `Integer` and `Double` are both `Number`, the compiler cannot prove that adding either type is safe for **every** possible element type.

Even adding a `Number` variable is unsafe:

```java
Number value = Integer.valueOf(5);
// numbers.add(value); // Still a compile error
```

This rule protects the underlying elements from having incorrectly typed data inserted. As with `<?>`, `add(null)` is still permitted at the type level, and removal operations may be valid; hence "producer" does not mean the API is completely immutable.

### 4.2. Use-Site Covariance

A `List<Dog>` can be viewed through a `List<? extends Animal>` reference:

```java
List<Dog> dogs = new ArrayList<>();
List<? extends Animal> animals = dogs;
```

The `List<? extends Animal>` view is **covariant** with subtypes of `Animal`. However, this is **use-site variance of wildcards**, not a claim that `List<T>` is inherently covariant. Reading as `Animal` is safe because every `Dog` is an `Animal`; adding an arbitrary `Animal` is prohibited.

## 5. Lower-Bounded Wildcard: `? super T`

`? super T` describes an unknown element type that is a **supertype of `T`**. With `? super Integer`, the target list can actually be `List<Integer>`, `List<Number>`, or `List<Object>`.

```java
List<? super Integer> sink = new ArrayList<Number>();

sink.add(10);
sink.add(Integer.valueOf(20));

Object first = sink.get(0); // Only guaranteed to be Object
// Integer number = sink.get(0); // Compile error
```

Because every supertype of `Integer` can hold an `Integer` value, adding `Integer` is safe. However, when reading back, you cannot assume the element is definitely an `Integer`: a `List<Object>` may already contain objects of other types.

```java
static void putSample(List<? super Integer> destination) {
    destination.add(42);
}

putSample(new ArrayList<Integer>());
putSample(new ArrayList<Number>());
putSample(new ArrayList<Object>());
```

### 5.1. Use-Site Contravariance

Suppose `Dog extends Animal`. An operation that only **accepts `Dog`** can write to a list of type `Dog`, `Animal`, or `Object`:

```java
static void registerDog(List<? super Dog> registry, Dog dog) {
    registry.add(dog);
}

List<Animal> animals = new ArrayList<>();
registerDog(animals, new Dog("Milo"));
```

The `List<? super Dog>` view is a form of **contravariant use-site view**. The type system allows using "a destination accepting a broader range" when the method only needs to supply `Dog` for writing.

Do not confuse `super` with "being able to add any supertype". With `List<? super Dog>`, you can add `Dog` (and subtypes of `Dog`, if any), **not** an arbitrary `Animal`, because the actual list may be `List<Dog>`.

## 6. PECS: Producer Extends, Consumer Super

**PECS** is a mnemonic rule for designing generic parameters:

> **Producer Extends, Consumer Super.** If a source *supplies `T`* to the algorithm, consider `? extends T`. If a destination *receives `T`* from the algorithm, consider `? super T`.

Here "producer/consumer" refers to **the object's role in the algorithm**, not that a class is inherently read-only or write-only.

| Parameter Role | Task | Type to Consider |
| --- | --- | --- |
| Source (producer) | Read elements as `T` | `Iterable<? extends T>` |
| Destination (consumer) | Add values of type `T` | `Collection<? super T>` |
| Element type irrelevant | Only get size or iterate as `Object` | `Collection<?>` |
| Read **and** write exact same type | Must maintain the same element type relationship | `List<T>`, using type parameter `T` |

### 6.1. PECS-Style Copy Method Example

```java
import java.util.Collection;

static <T> void appendAll(
        Collection<? super T> destination,
        Iterable<? extends T> source) {
    for (T element : source) {
        destination.add(element);
    }
}
```

Usage:

```java
List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();

appendAll(numbers, integers);
System.out.println(numbers); // [1, 2, 3]
```

Interpretation:

1. `source` **produces** values usable as `T`, so use `Iterable<? extends T>`.
2. `destination` **receives** values of `T`, so use `Collection<? super T>`.
3. The method does not need to know or alter the concrete element types of either collection.
4. `Iterable` and `Collection` are parameter types just broad enough for the needed operation; callers are not forced to pass a `List` if we only iterate the source and add to the destination.

The destination must support `add` at runtime. Passing an unmodifiable collection can result in `UnsupportedOperationException`. Additionally, if `source` and `destination` refer to the same collection, iterating while adding can cause unexpected results or `ConcurrentModificationException`, depending on the collection type. A production API should clearly specify this aliasing case.

### 6.2. `Collections.copy` Example in the Standard Library

The Java Collections Framework has an API with a PECS shape:

```java
public static <T> void copy(
        List<? super T> destination,
        List<? extends T> source);
```

This is the signature of `Collections.copy` (rewritten with readable parameter names). It **overwrites existing elements in the destination**, rather than appending elements to the end like `appendAll` above.

```java
import java.util.Collections;

List<Integer> source = List.of(10, 20);
List<Number> destination =
        new ArrayList<>(List.of(0, 0, 0));

Collections.copy(destination, source);
System.out.println(destination); // [10, 20, 0]
```

With `Collections.copy`, the size of `destination` must be **at least as large as** the size of `source`, and the destination list must support element replacement via `set`. Creating an empty `new ArrayList<>()` and calling `Collections.copy` with a non-empty source will cause `IndexOutOfBoundsException`.

This is the difference between a full **API contract** and looking only at a generic signature: PECS describes type safety, but does not capture all preconditions on collection size or mutability.

## 7. When *Not* to Use Wildcards?

PECS is a guideline for choosing wildcards **when appropriate**, not a requirement that every generic signature must contain `extends` or `super`.

### 7.1. Reading and Writing the Exact Same Type

If an algorithm needs to take an element from a list and write it back into **that same list**, keeping the same type parameter `T` is usually clearer:

```java
static <T> void duplicateFirst(List<T> values) {
    if (!values.isEmpty()) {
        T first = values.get(0);
        values.add(first);
    }
}
```

`List<T>` ensures the same `T` is used for both `get` and `add`. Although it only works with a single list, the method can be called with `List<String>`, `List<Integer>`, or `List<Dog>` without casting.

Similarly, a method that **needs to link the input type to the result** should declare a type parameter:

```java
static <T> T first(List<T> values) {
    return values.get(0);
}

Integer n = first(List.of(10, 20));
String s = first(List.of("A", "B"));
```

If you only wrote `Object first(List<?> values)`, the information that "the input element type is also the return type" would be lost at the call site.

### 7.2. When Wildcards Make Type Relationships Harder to Read

A named type parameter (`T`, `E`, `K`, `V`, `R`) is a good choice when **one type appears in multiple related positions**: inputs, outputs, callbacks, or multiple parameters requiring the same type.

Conversely, if a parameter is an independent source that only needs to be read, `List<? extends Number>` is usually easier to understand than a method doing the exact same thing with `<T extends Number>` without using `T` anywhere else.

## 8. Wildcards in Modern Generic APIs

The PECS principle appears widely in Java SE 27, not only in `Collection`.

### 8.1. `List.sort(Comparator<? super E>)`

`List<E>` has the method:

```java
void sort(Comparator<? super E> comparator);
```

A `Comparator<Animal>` that knows how to compare `Animal` is also capable of comparing `Dog`:

```java
Comparator<Animal> byName =
        Comparator.comparing(a -> a.name);

List<Dog> dogs = new ArrayList<>(
        List.of(new Dog("Milo"), new Dog("Ace")));

dogs.sort(byName);
```

The comparator is a **consumer** of each `Dog` passed into the comparison method, so `? super Dog` is the sensible choice. If the signature fixed `Comparator<Dog>`, we could not use a general comparator capable of comparing any `Animal`.

### 8.2. `Consumer<? super T>` and `Predicate<? super T>`

Callbacks that receive values of type `T` from an API typically use lower-bounded wildcards:

```java
Consumer<Number> showNumber =
        number -> System.out.println(number.doubleValue());

List<Integer> integers = List.of(1, 2, 3);
integers.forEach(showNumber);
```

`Iterable<T>.forEach` accepts `Consumer<? super T>`. A consumer that handles `Number` can naturally accept `Integer`.

`Stream<T>.filter` accepts `Predicate<? super T>`. A predicate testing `Number` can also be used to filter a stream of `Integer`:

```java
Predicate<Number> positive = n -> n.doubleValue() > 0;
List<Integer> positives = List.of(-1, 0, 2, 4)
        .stream()
        .filter(positive)
        .toList();
```

`Stream.toList()` returns an unmodifiable list; do not rely on the result being able to add elements.

### 8.3. `Stream.map(Function<? super T, ? extends R>)`

The signature of `map` expresses **both variance directions** on the same callback:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper);
```

- `Function` **receives** each element `T` from the stream, so the input type is `? super T`.
- `Function` **produces** a result viewed as `R`, so the output type is `? extends R`.

Example:

```java
Function<Number, String> label =
        number -> "value=" + number;

Stream<CharSequence> texts =
        List.of(1, 2, 3).stream().map(label);

System.out.println(texts.toList());
// [value=1, value=2, value=3]
```

Here, the source stream contains `Integer`; the function accepts `Number` (a supertype of `Integer`) and returns `String` (a subtype of `CharSequence`). Both sides are valid thanks to wildcards.

### 8.4. `Map`, `Optional`, and Other Generic Types

Producer/consumer thinking does not apply solely to lists:

```java
Map<String, ? extends Number> metrics = Map.of(
        "requests", 42,
        "errors", 2);

Number requests = metrics.get("requests");
// metrics.put("new", 3); // Not allowed to add arbitrary Number
```

If you need to insert `Integer` into a map, a signature like `Map<String, ? super Integer>` may be appropriate depending on the API. Even so, with a map you must consider **key write capability** and **value read capability** independently. A wildcard only in the value position does not alter the constraint on the key.

An `Optional<? extends Number>` is suitable when you only need to retrieve a numeric value without knowing the concrete subtype. Do not mechanically apply PECS as "use `super` if you want to modify Optional", because `Optional` is a container without `List.add`-style element insertion/mutation operations.

## 9. Wildcard Capture: When the Compiler Needs Help "Naming" an Unknown Type

`List<?>` is not a list with element type `Object`. The compiler treats `?` as an unknown type that is **fixed for a single capture site**. Converting a wildcard into an internal type variable is called **capture conversion** (JLS §5.1.10).

Consider swapping the first two elements of an arbitrary list. Directly attempting to write two values with `List<?>` can cause an error involving `capture of ?`:

```java
// Example of an approach incompatible with wildcards:
// static void swapFirstTwo(List<?> values) {
//     values.set(0, values.get(1)); // Capture error in this context
// }
```

The solution is a **generic helper**: capture the unknown type under a name `T` and use it consistently inside the method body.

```java
static void swapFirstTwo(List<?> values) {
    if (values.size() >= 2) {
        swapFirstTwoCaptured(values);
    }
}

private static <T> void swapFirstTwoCaptured(List<T> values) {
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}
```

When calling `swapFirstTwoCaptured(values)`, the compiler can **capture** the actual element type of the argument and infer `T` for that call. As a result, all `get` and `set` calls inside the helper use the same `T`, without requiring an unchecked cast.

```java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
swapFirstTwo(names);
System.out.println(names); // [Binh, An]
```

The list must support `set` for the swap to succeed. Java also provides `Collections.swap(List<?> list, int i, int j)` for this task; the helper example here is meant to explain the type inference/capture mechanism, not to replace the standard API.

## 10. Variance in Java: Invariance, Covariance, and Contravariance

Three common terms:

| Term | Desired Relationship When `Dog <: Animal` | Form in Java |
| --- | --- | --- |
| **Invariance** | `List<Dog>` is not a subtype of `List<Animal>` | `List<T>` with a concrete type argument |
| **Covariance** | `Dog` can be read through a view knowing all elements are `Animal` | `List<? extends Animal>` |
| **Contravariance** | A destination handling `Animal` can accept `Dog` values | `List<? super Dog>` or `Consumer<? super Dog>` |

Specifically, wildcards in Java provide **use-site variance**: the user of a generic type chooses the constraint at the parameter site. Java does not express declaration-site variance with notations like `out T` or `in T` on a class's type parameter declaration.

### 10.1. Java Arrays Do Not Follow the Same Rules as Generics

Arrays have covariant subtyping:

```java
Integer[] integers = new Integer[1];
Number[] numbers = integers; // Valid at compile time

// numbers[0] = Double.valueOf(3.14);
// At runtime: ArrayStoreException because the actual array is Integer[]
```

Allowing such an array assignment must be guarded by a **runtime store check**. In contrast, Java generics generally prevent unsafe assignments at compile time—for instance, `List<Number> numbers = new ArrayList<Integer>()` is invalid.

Do not infer from array covariance that `List<T>` is also covariant. These are two different type-system mechanisms.

### 10.2. Wildcards Do Not Automatically Convert Object Types

`List<? extends Animal>` does not create a copy of a `List<Dog>` and does not convert all elements into `Animal` instances. It is solely a **reference type** that allows code to read elements with an `Animal` type guarantee.

Similarly, `List<? super Dog>` does not alter how a list holding `Dog` stores its data. The read/write restrictions come from the Java compiler and generic signatures.

## 11. Type Parameter Bounds and Wildcard Bounds Are Different

Both syntaxes use the word `extends`, yet serve different purposes:

```java
static <T extends Number> T identity(T value) {
    return value;
}
```

Here, `T` is a **named type parameter**. Calling code can receive back the exact inferred type:

```java
Integer result = identity(Integer.valueOf(7));
```

Meanwhile:

```java
static Number firstNumber(List<? extends Number> values) {
    return values.get(0);
}
```

The notation `? extends Number` is a **wildcard argument**, which does not name a type parameter that other positions in the method can reuse.

When you need to preserve the concrete subtype, you can declare:

```java
static <T extends Number> T firstTyped(List<T> values) {
    return values.get(0);
}

Integer firstInteger = firstTyped(List.of(1, 2));
Double firstDouble = firstTyped(List.of(1.5, 2.5));
```

Design rule: **wildcards** for one-way, independent type relationships; **named type parameters** for constraints that need to link multiple positions in the same API.

## 12. Limits of Erasure and Why Not to Use Raw Types

Type argument information such as `String`, `Dog`, or `Integer` is largely checked by the compiler and then undergoes **type erasure** in Java's runtime representation. Therefore:

```java
Object value = List.of("Java");

if (value instanceof List<?>) {
    System.out.println("This is a List");
}

// if (value instanceof List<String>) { }
// Error: cannot fully check the String type argument at runtime
```

`List<?>` is a reifiable type that permits `instanceof`, yet it does not prove that the elements are `String` or `Integer`. If data is untrusted, you must validate each element or use an abstraction with a clear contract.

### 12.1. Do Not Replace Wildcards with Raw Types

A `List` type without type arguments is a **raw type**, retained for compatibility with legacy code. Raw types can generate unchecked warnings and break type safety:

```java
// Illustrating ONLY what NOT to do:
List<String> names = new ArrayList<>();
// List raw = names;
// raw.add(123);         // Unchecked warning and causes heap pollution
// String text = names.get(0); // May throw ClassCastException
```

In modern Java 27 APIs, if you do not need to know the element type, use `List<?>` instead of raw `List`. If you need to read numbers, use `List<? extends Number>`. If you need to write `Integer` values, use `List<? super Integer>`. Do not hide unchecked warnings with `@SuppressWarnings("unchecked")` unless you have proven the cast is safe.

### 12.2. Wildcards Are Not Object-Creation Syntax

You can declare:

```java
List<? extends Number> values = new ArrayList<Integer>();
```

However, you cannot write `new ArrayList<? extends Number>()`. Wildcards are used in **type arguments at constraint sites**, not as a concrete type for instantiation. When creating an object, choose a concrete element type or use diamond inference:

```java
List<Number> values = new ArrayList<>();
```

### 12.3. Generic Type Arguments Are Reference Types

You cannot write `List<int>` because `int` is a primitive. Use `List<Integer>` or a primitive-specific abstraction if the task primarily processes numbers:

```java
List<Integer> ids = List.of(1, 2, 3);
int sum = ids.stream().mapToInt(Integer::intValue).sum();
```

`mapToInt` returns an `IntStream`, avoiding representing every operation as a generic stream of wrapper objects.

## 13. API Design: Practical Decisions

### 13.1. Choose the Narrowest Interface for the Task

If you only need to iterate over `Number` values, you can accept `Iterable<? extends Number>` instead of `List<? extends Number>`, since the method does not need indexed access.

```java
static double sum(Iterable<? extends Number> values) {
    double result = 0;
    for (Number n : values) {
        result += n.doubleValue();
    }
    return result;
}
```

If the method needs to sort or modify elements by index, a `List<T>` is the appropriate abstraction. Choosing the right interface can be just as important as choosing the right wildcard.

### 13.2. Do Not Turn Every Parameter into `<?>`

The signature `void process(List<?> values)` is flexible, yet says nothing about what properties elements must have. If the algorithm needs `doubleValue()`, use `? extends Number`. If it needs to call `compareTo`, consider `Comparable` and an appropriate type parameter bound.

The type-system contract should express the minimum yet sufficient requirements of the algorithm.

### 13.3. Do Not Return a Wildcard When Callers Need a Definite Type

An API returning `List<? extends Animal>` can make it difficult for callers to add elements or preserve subtype information. If a method **owns** the list and knows the exact result type, consider returning `List<Animal>`, `List<Dog>`, or `List<T>` (when `T` needs to be preserved), rather than using an unnecessary wildcard.

Wildcards are usually most useful in **input parameters**. Nevertheless, there are legitimate APIs that return wildcards; base the decision on the specific contract rather than applying an absolute ban.

### 13.4. What Type Relationship Must Two Parameters Share?

If a source produces `T` and a destination consumes `T`, use both PECS directions:

```java
static <T> void transfer(
        Collection<? super T> destination,
        Iterable<? extends T> source) {
    for (T value : source) {
        destination.add(value);
    }
}
```

If both places truly require the exact same `T`, rather than a "flexible source/destination", use `List<T>` for the parameters needing an identical constraint. The difference lies in the **API contract itself**, not in cramming as many wildcards into the signature as possible.

## 14. Complete Runnable Example for Java 27

Save the following code in `Demo.java`. The example includes a producer source, a consumer destination, a contravariant comparator, and a `Function` callback using both wildcard directions.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Stream;

public class Demo {
    static class Animal {
        final String name;

        Animal(String name) {
            this.name = name;
        }
    }

    static final class Dog extends Animal {
        Dog(String name) {
            super(name);
        }
    }

    static <T> void appendAll(
            Collection<? super T> destination,
            Iterable<? extends T> source) {
        for (T value : source) {
            destination.add(value);
        }
    }

    public static void main(String[] args) {
        List<Integer> source = List.of(10, 20, 30);
        List<Number> destination = new ArrayList<>();
        appendAll(destination, source);
        System.out.println(destination); // [10, 20, 30]

        List<Dog> dogs = new ArrayList<>(
                List.of(new Dog("Milo"), new Dog("Ace")));
        Comparator<Animal> byName =
                Comparator.comparing(a -> a.name);
        dogs.sort(byName);
        System.out.println(
                dogs.stream().map(d -> d.name).toList()); // [Ace, Milo]

        Function<Number, String> label = n -> "id=" + n;
        Stream<CharSequence> labels = source.stream().map(label);
        System.out.println(labels.toList());
        // [id=10, id=20, id=30]
    }
}
```

Compile and run:

```shell
javac Demo.java
java Demo
```

No `--enable-preview` is needed. Java wildcards, PECS, and the related APIs here are all stable features of Java SE 27.

## 15. Common Errors and How to Fix Them

| Situation | Problem | Approach |
| --- | --- | --- |
| Assigning `List<Dog>` to `List<Animal>` | Generics are invariant | Use `List<? extends Animal>` if only reading is needed |
| Using `List<Object>` to accept any kind of list | Cannot accept `List<String>` due to invariance | Use `List<?>` when no specific type is needed |
| Adding `Integer` to `List<? extends Number>` | Actual element subtype is unknown | Use `List<Number>` if owning the list, or `? super Integer` for a destination |
| Reading `Integer` from `List<? super Integer>` | Elements are only guaranteed to be `Object` | Read as `Object` or redesign the contract |
| Treating `? extends T` as immutable | Wildcards do not prevent removal/structural mutation via every API | Use an unmodifiable collection when immutability is needed |
| Passing an empty list as destination to `Collections.copy` | Destination does not yet have enough positions | Prepare a destination list with enough elements or use an append API |
| Using a wildcard when the return type needs to be linked | Subtype information is lost | Use a named type parameter `<T>` |
| Failing to resolve a `capture of ?` error | Compiler cannot relate unknown types | Use a generic helper with type parameter `T` |
| Forcing a raw type to call an API | Unchecked warning, heap pollution | Use a bounded wildcard or a proper generic method |
| Confusing `List<?>` with `List<Object>` | The two types have different write capabilities | Choose according to the calling code's role |
| Confusing array covariance with generics | Arrays have runtime store checks unlike generics | Do not extrapolate from `Number[]` to `List<Number>` |
| Writing `new ArrayList<?>()` | Wildcard is not a valid instantiation type argument | Use `new ArrayList<>()` |
| Writing `List<int>` | Generic type arguments require reference types | Use `List<Integer>` or `IntStream` |

## 16. Checklist Before Publishing a Generic API

1. **Is this parameter a data source or destination?** Determine its role at the exact use site.
2. **If only reading as `T`, does `? extends T` express it better than `T`?**
3. **If only receiving `T`, does `? super T` allow more valid destination types?**
4. **If the element type is not needed, is `<?>` used instead of a raw type?**
5. **If a type relationship across multiple parameters and the result must be preserved, should `<T>` be used?**
6. **Is the parameter interface overly specific?** Is `List` truly necessary, or are `Iterable`/`Collection` sufficient?
7. **Is the object's mutability specified?** Wildcards do not guarantee whether a collection is mutable or immutable.
8. **Is there a risk of aliasing or concurrent modification when both reading and writing?** Type safety alone does not solve data-structure and thread coordination issues.
9. **Are there any unnecessary unchecked casts or raw types?** Prefer type-safe APIs and generic helpers.
10. **Are failure conditions clear?** For example, the destination size requirement of `Collections.copy` or lists that do not support `set`.

## 17. Summary

Java generic types are **invariant** by default: `List<Dog>` is not a subtype of `List<Animal>`. Wildcards expand API usability while preserving compile-time type safety:

- `<?>`: unknown element type, suitable when no constraint to a specific type is needed.
- `? extends T`: safely read elements as `T`; **producer** source.
- `? super T`: safely write values of type `T`; **consumer** destination.
- `<T>`: name a type when multiple positions must be linked, especially when both reading and writing the same type.

**PECS — Producer Extends, Consumer Super** is not merely a mnemonic trick: it helps place minimal, properly oriented constraints into method signatures. APIs such as `Collections.copy`, `List.sort`, `Iterable.forEach`, and `Stream.map` demonstrate how this mindset is applied in the Java 27 library.

Distinguish between **type safety**, **collection mutability**, and **data immutability**: a correct generic signature does not guarantee a collection supports mutation, does not prevent aliasing/concurrency bugs, and does not replace domain data validation. A well-designed API combines sensible wildcards, named type parameters where needed, and a clear behavioral contract.

## References

- [Java Language Specification, Java SE 27 — §4.5 Parameterized Types and §4.5.1 Wildcards](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.5.1) — upper bounds, lower bounds, wildcard type arguments, and containment relationships.
- [Java Language Specification, Java SE 27 — §4.10 Subtyping](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.10) — subtyping in Java, including parameterized types and arrays.
- [Java Language Specification, Java SE 27 — §5.1.10 Capture Conversion](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html#jls-5.1.10) — wildcard capture rules and generic helpers.
- [Collections (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html) — `copy`, `swap`, `addAll`, and wildcard-based signatures.
- [List (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html) — `sort(Comparator<? super E>)`, `add`, `set`, and the list contract.
- [Iterable (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Iterable.html) — `forEach(Consumer<? super T>)`.
- [Stream (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `filter(Predicate<? super T>)` and `map(Function<? super T, ? extends R>)`.
