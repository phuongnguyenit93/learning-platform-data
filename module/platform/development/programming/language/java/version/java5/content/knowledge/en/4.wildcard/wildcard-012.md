# Choosing Wildcards vs. Named Type Parameters in API Signatures

## 1. The Design Question: Both Are Generics, Why Are There Two Ways to Write Them?

In Java, **wildcards** (`?`) and **named type parameters** (`T`, `E`, `R`...) both allow generic APIs to work with multiple data types. They have existed since Java 5 and remain widely used in the Collections Framework, `Optional`, `Comparator`, `Function`, `Future`, and modern Java libraries.

Consider two declarations:

```java
static void printAll(List<?> items) { /* ... */ }

static <T> T first(List<T> items) { /* ... */ }
```

In `printAll`, the method only needs to know that the input is a list; the concrete element type does not affect the outcome. The `?` wildcard expresses that exact fact. In `first`, the element type must be linked to the **return type**, so `T` needs a name to express the relationship `List<T> -> T`.

**Main principle:** use a wildcard when a type only needs to be accepted within certain bounds and does not have to be linked with another type position; use a named type parameter when an API needs to **name and guarantee a type relationship** across arguments, results, or constraints.

Both approaches are often **combined in the same signature**, for example:

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) { /* ... */ }
```

Here `T` connects the element type between source and destination; the two wildcards allow accepting lists with suitable element types for each read/write direction.

### Lesson Objectives

- Distinguish `?`, `? extends T`, `? super T`, and `<T>` in method signatures.
- Choose wildcards when the element type does not need to be named.
- Name type parameters when input types, output types, or type constraints need to be linked.
- Apply the **PECS** rule to make APIs flexible while remaining type-safe.
- Understand how to use wildcards and named parameters together, as well as cases needing *wildcard capture*.
- Avoid awkward signatures, especially return types containing unnecessary wildcards.

## 2. Identifying the Kind of Type Relationship to Express

Before choosing syntax, ask whether the API truly needs to know **where a specific type is reused**.

| API Need | Suggested Signature Form | Reason |
| --- | --- | --- |
| Iterate a collection and only view elements as `Object` | `void show(Iterable<?> items)` | No need to name the element type. |
| Read elements as `Number` | `void sum(List<? extends Number> items)` | Accepts `List<Integer>`, `List<Double>`... |
| Write `Integer` into a collection | `void fill(Collection<? super Integer> target)` | Accepts collections of `Integer` or supertypes. |
| Return an element matching the list's type | `<T> T first(List<T> items)` | `T` links the element type to the return type. |
| Copy elements between two compatible collections | `<T> void copy(Collection<? extends T> a, Collection<? super T> b)` | `T` connects source and destination; wildcards broaden accepted types. |
| Map from an input type to a result type | `<T, R> List<R> map(...)` | Two distinct type relationships must be maintained. |
| Require elements to have a natural ordering | `<T extends Comparable<? super T>>` | `T` carries a bound in order to call `compareTo`. |

These are **design guidelines**, not a signature-selection algorithm to apply mechanically to every problem. In particular, a type parameter declared at the **class or interface** level still carries meaning even if it appears only once in a single method.

## 3. Unbounded Wildcards: When the Element Type's Name Is Not Needed

Suppose a method only prints each element:

```java
import java.util.List;

public static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

Callers can pass different list types:

```java
printAll(List.of("An", "Bình")); // List<String>
printAll(List.of(10, 20));      // List<Integer>
```

Inside the method, the element type is unknown, yet every reference-typed element can be read as `Object`. Because `printAll` does not add new values and does not return a `T`, a concrete type name provides no extra useful information.

One could write a named generic version:

```java
public static <T> void printAllNamed(List<T> items) {
    for (T item : items) {
        System.out.println(item);
    }
}
```

This version is still valid. However, `T` appears in only one position in the signature and expresses no needed type relationship; `List<?>` is usually shorter, easier to read, and states the intent more clearly.

### Why not use `List<Object>`?

```java
List<String> names = List.of("An", "Bình");

List<?> anyItems = names;         // Hợp lệ
// List<Object> objects = names;  // Lỗi biên dịch
```

Java generics are **invariant** (*invariance*): `List<String>` is not a subtype of `List<Object>`, even though `String` is a subtype of `Object`. `List<?>` means "a list with an unknown element type" and accepts every reference type argument.

With `List<?>`, an arbitrary `String` or `Object` cannot be added because the real element type could be different:

```java
static void inspect(List<?> items) {
    Object first = items.isEmpty() ? null : items.get(0);
    // items.add("mới"); // Lỗi biên dịch
}
```

`null` can be added within type-checking limits, though the concrete collection may reject `null` or not support modification. Operations that do not require knowing the element type (such as `clear`, `remove(int)` on a mutable `List`) can still be used. Therefore, wildcards are not a mechanism for creating strictly *read-only* collections.

## 4. Bounded Wildcards: Choosing by Data Usage Direction

The two important bounded wildcard forms are:

- `? extends T`: an unknown type that is `T` or a subtype of `T`.
- `? super T`: an unknown type that is `T` or a supertype of `T`.

The common rule is **PECS — Producer Extends, Consumer Super**. A "producer" is an object supplying elements to the method; a "consumer" is an object receiving elements from the method.

### 4.1. Read-only: `? extends T`

```java
import java.util.Collection;

static double total(Collection<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}
```

```java
double a = total(List.of(1, 2, 3));     // List<Integer>
double b = total(List.of(1.5, 2.5));   // List<Double>
```

The method only reads elements through the `Number` interface, with no need to name the collection's exact type. `Collection<? extends Number>` is more flexible than `Collection<Number>`, because it accepts collections of subtypes.

```java
static void cannotAppend(List<? extends Number> values) {
    // values.add(1);   // Lỗi biên dịch
    // values.add(1.5); // Lỗi biên dịch
}
```

The `extends` bound does not guarantee the actual list can receive an arbitrary `Number` value: for example, it could be `List<Double>` or `List<Integer>`. Therefore, we can **read elements as `Number`** yet cannot add an arbitrary `Number` element.

### 4.2. Primarily writing: `? super T`

```java
static void addDefaults(Collection<? super Integer> target) {
    target.add(0);
    target.add(10);
}
```

```java
List<Integer> integers = new java.util.ArrayList<>();
List<Number> numbers = new java.util.ArrayList<>();
List<Object> objects = new java.util.ArrayList<>();

addDefaults(integers);
addDefaults(numbers);
addDefaults(objects);
```

Because `Integer`, `Number`, and `Object` can all receive `Integer` values, writing is safe. However, reading elements from `Collection<? super Integer>` only guarantees type `Object`:

```java
static void showReceiver(List<? super Integer> target) {
    target.add(42);
    Object item = target.get(0);
    // Integer n = target.get(0); // Không hợp lệ: chỉ bảo đảm Object
}
```

Note: *producer/consumer* describes the parameter's role in the algorithm; it does not mean Java forbids every mutating method on `extends` or forbids every read operation on `super`.

## 5. Named Type Parameters: When a Type Appears in Multiple Related Positions

When the argument's element type must link to the return type, declare `T`:

```java
import java.util.NoSuchElementException;

public static <T> T first(List<T> items) {
    if (items.isEmpty()) {
        throw new NoSuchElementException("Danh sách rỗng");
    }
    return items.get(0);
}
```

```java
String name = first(List.of("An", "Bình"));
Integer score = first(List.of(8, 9));
```

At the first call, the compiler infers `T = String`; at the second call, `T = Integer`. The caller receives the exact element type declared on the list, without manual casting.

If replaced with a wildcard on input and `Object` on output:

```java
static Object firstUnknown(List<?> items) {
    return items.get(0);
}

Object any = firstUnknown(List.of("An"));
// String name = firstUnknown(List.of("An")); // Lỗi biên dịch
```

This version loses the useful type relationship between the collection and the result. Returning `T` is a major reason to name a type parameter.

### 5.1. When two input positions must share the same type

```java
static <T> void replaceFirst(List<T> items, T replacement) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    items.set(0, replacement);
}
```

```java
List<String> names = new java.util.ArrayList<>(List.of("An", "Bình"));
replaceFirst(names, "Chi"); // Hợp lệ
// replaceFirst(names, 10); // Không phù hợp với List<String>
```

This signature expresses a relationship: the replacement value must be compatible with the list's element type. An equivalent link cannot be expressed by placing two independent wildcards `List<?>` and `Object`.

However, `T` should not be understood as requiring two objects to always have **the same concrete runtime class**. With a parameter directly taking type `T`, the compiler can infer a common supertype; the actual condition is that the expressions must be compatible with the same inferred type `T` and its bounds.

### 5.2. Named bounds to use a specific capability

`T` does not always have to appear twice in the parameter list. It can be needed to express a constraint between the type and itself:

```java
static <T extends Comparable<? super T>> T maximum(
        Collection<? extends T> items) {
    java.util.Iterator<? extends T> it = items.iterator();
    if (!it.hasNext()) {
        throw new NoSuchElementException("Danh sách rỗng");
    }

    T best = java.util.Objects.requireNonNull(it.next());
    while (it.hasNext()) {
        T candidate = java.util.Objects.requireNonNull(it.next());
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

The `Comparable<? super T>` bound ensures elements can be compared against themselves or a supertype of themselves. `T` both links the result type with the input type and permits calling `compareTo` safely at compile time.

## 6. Combining `<T>` with Wildcards for Better Reusability

This is the most frequent situation when designing collection APIs. Suppose we need to copy elements from a source list to a destination list:

```java
static <T> void copySame(List<T> source, List<T> target) {
    target.addAll(source);
}
```

This method is valid when both lists are declared with the same type argument, yet fails to accept a `List<Integer>` source and `List<Number>` destination:

```java
List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new java.util.ArrayList<>();

// copySame(integers, numbers); // Không biên dịch vì List<T> bất biến
```

In a copying problem, what truly needs to be guaranteed is that **every element read from the source is accepted by the destination**. The signature below expresses that exact relationship:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {
    for (T element : source) {
        destination.add(element);
    }
}
```

```java
appendAll(integers, numbers); // Hợp lệ
System.out.println(numbers); // [1, 2, 3]
```

Component-by-component explanation:

1. `<T>` **names** the data type transferred from source to destination.
2. `? extends T` allows the source to contain `T` or subtypes of `T`.
3. `? super T` allows the destination to accept `T` or supertypes of `T`.
4. The compiler checks for the existence of a matching type relationship before accepting the call.

That is how **named type parameters** and **wildcards** complement one another. You do not need to pick only one for the entire signature.

### Adding a single element from a generic API

For the task of inserting a value into any collection capable of receiving it:

```java
static <T> void addOne(Collection<? super T> destination, T value) {
    destination.add(value);
}
```

Callers can pass `List<Number>` and an `Integer`:

```java
List<Number> values = new java.util.ArrayList<>();
addOne(values, 12);
```

When the element type to add is fixed—for instance, always `Integer`—declaring `Collection<? super Integer>` suffices and `<T>` is unnecessary. When you need to keep a link to **an arbitrary `value` parameter's type**, `<T>` becomes useful.

## 7. Multiple Type Parameters: Input, Result, and Callback Relationships

Consider a method converting a collection into a list of another type via a caller-provided function. There are two distinct types:

- `T`: the input data type.
- `R`: the return data type after conversion.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> mapAll(
        Iterable<? extends T> source,
        Function<? super T, ? extends R> mapper) {
    List<R> result = new ArrayList<>();
    for (T item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}
```

```java
List<Integer> ids = List.of(101, 202, 303);
List<String> labels = mapAll(ids, id -> "ID-" + id);
System.out.println(labels); // [ID-101, ID-202, ID-303]
```

The signature combines both tools:

- `<T, R>` links **the source with the function's input** and **the function's output with the result list**.
- `Iterable<? extends T>` allows the source to supply `T` or a subtype.
- `Function<? super T, ? extends R>` allows the function to accept `T` through a supertype, and return `R` or a subtype.
- `List<R>` is a clearly typed result, convenient for callers.

`Function`, lambdas, and method references appeared in Java 8; these are common APIs in modern Java. In Java 5, the same idea still applies if `Function` is replaced with an application-defined interface.

Standard APIs like `Comparator<? super T>` also use wildcards because a comparator able to compare a supertype can compare subtype objects:

```java
static <T> void sortWith(
        List<T> items,
        java.util.Comparator<? super T> order) {
    items.sort(order);
}
```

In this example, `List<T>` represents the list that will actually be sorted, while `Comparator<? super T>` accepts a comparator capable of handling `T`. `List.sort` has existed since Java 8.

## 8. When `List<T>` Fits Better Than `List<? extends T>`

Not every input collection needs a wildcard. If a method both **reads** and **writes values of the same type `T`** in that exact collection, `List<T>` makes the intent clearer.

```java
static <T> void replaceAt(List<T> items, int index, T newValue) {
    items.set(index, newValue);
}
```

Here the method must insert `newValue` into the list, so if written as `List<? extends T>`, writing `newValue` generally cannot be safely checked:

```java
static <T> void cannotReplace(
        List<? extends T> items, int index, T newValue) {
    // items.set(index, newValue); // Không biên dịch
}
```

Reason: the list might be `List<SomeSubtypeOfT>`, not guaranteed to hold every `T` value.

Conversely, if the method is **read-only** on the list, `List<? extends T>` may be more appropriate. What must be evaluated are the operations and type relationships that the API contract must allow.

### Class-level type parameters

Another easily confused point is when type `T` of a class is already defined by the class itself:

```java
final class Box<T> {
    private T value;

    void set(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

In `set(T value)`, `T` appears only once in **the method signature** yet still links with the `value` field and `get()` method of the entire `Box<T>` class. It cannot be arbitrarily replaced with a wildcard; wildcards are not used to **declare** type parameters of a class or method.

## 9. Do Not Return Wildcards If the API Knows the Result Type

Most APIs are easier to use when the return type clearly expresses the value callers receive:

```java
static List<String> getNames() {
    return List.of("An", "Bình");
}
```

Callers receive `List<String>` and can use it directly:

```java
List<String> names = getNames();
String name = names.get(0);
```

If declared as:

```java
static List<? extends CharSequence> getNamesWildcard() {
    return List.of("An", "Bình");
}
```

then callers only know the elements are an **unknown** subtype of `CharSequence`:

```java
List<? extends CharSequence> names = getNamesWildcard();
CharSequence name = names.get(0);
// names.add("Chi"); // Không biên dịch
```

Use a wildcard as a return type when the goal is genuinely to **hide the concrete element type** or when the contract only guarantees a limited set of capabilities. If the result is known to be `List<String>`, publish `List<String>` and address whether the list may be modified as a separate policy.

**Do not equate "using `List<?>`" with "returning an immutable collection"**. Unmodifiability depends on the returned object or using APIs that create unmodifiable copies, rather than being completely guaranteed by wildcards.

If an API is able to return the exact element type passed in by the caller, a named type parameter protects that relationship:

```java
static <T> List<T> singletonList(T value) {
    return List.of(value);
}
```

### Cases where a wildcard in the return type still makes sense

For instance, a general API only knows the result is a set of objects of an undetermined type, and callers only need to iterate and view them:

```java
static Iterable<?> previewItems() {
    return List.of("one", 2, true);
}
```

In this case, the wildcard accurately expresses the contract's limitation. Do not cast the list to `Iterable<String>` just to give a concrete impression, because the actual data carries no such guarantee.

## 10. Wildcard Capture: When `?` Needs a Name Inside the Implementation

A wildcard represents a **concrete yet unknown type**. Sometimes outside the API there is no need to name that type, while internal code must read and write values **to the exact same type position**.

Example of a method swapping the first two elements of a list:

```java
static void swapFirstTwo(List<?> items) {
    if (items.size() < 2) {
        return;
    }
    swapCaptured(items);
}

private static <T> void swapCaptured(List<T> items) {
    T first = items.get(0);
    items.set(0, items.get(1));
    items.set(1, first);
}
```

Call:

```java
List<String> words = new java.util.ArrayList<>(List.of("A", "B", "C"));
swapFirstTwo(words);
System.out.println(words); // [B, A, C]
```

The compiler applies **capture conversion**: it temporarily assigns an internal type name to the `?` wildcard when passing `List<?>` to the generic method `swapCaptured`. Inside the helper, `T` links the retrieved value and the write slot in the same list.

We do not need to create a `List<Object>` type or perform unsafe casts. This also illustrates an important design decision:

- **Public API:** `swapFirstTwo(List<?>)`, because callers do not need to know the element type name.
- **Private helper:** `<T> void swapCaptured(List<T>)`, because the implementation needs to preserve the type relationship across operations.

In practice, to swap arbitrary positions, you can use Java's built-in `Collections.swap(List<?>, int, int)`. The helper example above serves to explain the wildcard capture mechanism that still applies today.

## 11. Pitfalls When Deciding Signatures

### 11.1. Two independent wildcards cannot preserve a same-type relationship

```java
static void badCopy(List<?> source, List<?> destination) {
    // destination.add(source.get(0)); // Không biên dịch
}
```

Each wildcard can represent a **different** element type. Elements cannot be safely transferred from source to destination without a type relationship. Use:

```java
static <T> void goodCopy(
        Collection<? extends T> source,
        Collection<? super T> destination) {
    for (T element : source) {
        destination.add(element);
    }
}
```

### 11.2. Do not add `<T>` just to make a signature look generic

The following signature is valid, yet `T` connects no other type positions and has no specific bound:

```java
static <T> int count(Iterable<T> values) {
    int total = 0;
    for (T ignored : values) {
        total++;
    }
    return total;
}
```

Usually, a wildcard signature expresses intent more clearly:

```java
static int countAny(Iterable<?> values) {
    int total = 0;
    for (Object ignored : values) {
        total++;
    }
    return total;
}
```

### 11.3. Do not use raw types to avoid choosing generics

```java
// static void printRaw(List values) { ... } // Nên tránh
static void printTyped(List<?> values) { /* ... */ }
```

Raw types like `List` lose type information and can cause warnings or runtime errors. `List<?>` still preserves the contract that this is a list with some element type, even if the exact type is unknown.

### 11.4. Do not interpret `? super T` as a way to read out `T`

```java
static void writeAndRead(List<? super Integer> target) {
    target.add(10);
    Object value = target.get(0); // Chỉ bảo đảm Object
}
```

If read results must have type `Integer`, require a `List<Integer>` or design an appropriate `T` relationship; do not cast arbitrarily because the list may hold various `Number` or `Object` values.

### 11.5. Type erasure does not make these rules optional

Generics are checked by Java primarily at compile time. After **type erasure**, bytecode does not store type arguments in a way that permits verifying at runtime that a list currently contains strictly `T` elements. Do not infer that `List<?>`, `List<Integer>`, and `List<? extends Number>` are freely interchangeable simply because all are `List` after type erasure.

```java
Object unknown = List.of(1, 2, 3);
boolean isList = unknown instanceof List<?>; // Hợp lệ
// unknown instanceof List<Integer>            // Không hợp lệ
```

Compile-time checking, input data validation, and `null`-handling policies are separate concerns; wildcards do not solve all of them on their own.

## 12. Integrated Example: API Signatures That Are Flexible Yet Preserve Type Relationships

The example below runs on Java 9+ (since it uses `List.of`), combining common decisions: using `?` when merely inspecting data, `<T>` when needing to return the exact type, and combining both when copying or transforming.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.function.Function;

public class WildcardOrTypeParameterDemo {
    static void printAll(Iterable<?> items) {
        for (Object item : items) {
            System.out.println(item);
        }
    }

    static <T> T first(List<T> items) {
        if (items.isEmpty()) {
            throw new NoSuchElementException("Danh sách rỗng");
        }
        return items.get(0);
    }

    static <T> void appendAll(
            Collection<? extends T> source,
            Collection<? super T> destination) {
        for (T item : source) {
            destination.add(item);
        }
    }

    static <T, R> List<R> mapAll(
            Iterable<? extends T> source,
            Function<? super T, ? extends R> mapper) {
        List<R> result = new ArrayList<>();
        for (T item : source) {
            result.add(mapper.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> scores = List.of(8, 9, 10);
        List<Number> history = new ArrayList<>();

        appendAll(scores, history);         // Integer -> Number
        Number firstScore = first(history); // Kiểu kết quả là Number
        System.out.println(firstScore);    // 8

        List<String> labels = mapAll(scores, n -> "Score " + n);
        printAll(labels);                  // Score 8, Score 9, Score 10
    }
}
```

In this example, `printAll` does not need to name the element type; `first` preserves the exact result type; `appendAll` allows differing yet compatible source and destination types; `mapAll` preserves relationships across input type, transformation function, and return type. No unsafe casts or raw types are needed.

## 13. Quick Decision Guide When Writing New APIs

| Question to Answer | Preferred Choice |
| --- | --- |
| Does the method only inspect each element without needing to know its type? | `Iterable<?>`, `Collection<?>`, `List<?>`. |
| Does the method only read elements as a fixed supertype? | `Collection<? extends Base>`. |
| Does the method insert a fixed value type into a collection? | `Collection<? super Value>`. |
| Must the element type match the return type or another parameter? | Declare `<T>` and repeat `T` in the linked positions. |
| Are there both a read source and write destination with compatible types? | `<T>` along with `? extends T` and `? super T`. |
| Need to connect a mapper's input type with its output type? | `<T, R>` and `Function<? super T, ? extends R>`. |
| Does the implementation need to put elements back into the same `List<?>`? | Generic helper using wildcard capture when needed. |
| Does the API know the exact element type of the result? | Return `List<T>` or `List<SpecificType>`, avoiding redundant wildcards. |
| Must a type be used consistently at the class level? | Declare a class type parameter, e.g., `class Box<T>`. |

### Self-Check Quiz

**Question 1.** Should a method that only counts elements in `Collection<String>` or `Collection<Long>` use `<T> int count(Collection<T>)` or `int count(Collection<?>)`?

**Answer:** `Collection<?>` is usually clearer because the element type plays no role in the result and does not need to be linked with any other type position.

**Question 2.** Why is `<T> T first(List<T>)` more useful than `Object first(List<?>)`?

**Answer:** The form with `T` ensures the return type matches the list's element type at compile time, sparing the caller from casting.

**Question 3.** To transfer elements from `List<Integer>` to `List<Number>`, which signature fits?

**Answer:** `<T> void appendAll(Collection<? extends T> source, Collection<? super T> destination)`. The source supplies values of type `T`, and the destination can accept `T`.

**Question 4.** Does `List<? extends Number>` mean adding `Integer` is always permitted?

**Answer:** No. The actual element type could be `Double` or another subtype of `Number`; thus `Integer` cannot be added arbitrarily.

**Question 5.** Why can a `<T> void swap(List<T>)` helper be useful when the external API accepts `List<?>`?

**Answer:** The helper names the *captured* element type so values read out can be written back into the exact same list without unchecked casts.

**Question 6.** When can a wildcard in the return type be an intentional choice?

**Answer:** When the API genuinely guarantees only an undetermined element type and wants to limit what callers may assume. If the result type is known, return a concrete type for caller convenience.

## Key Takeaways

When designing Java API signatures, start from **the type relationships the method must guarantee**. Wildcards express flexibility at individual positions: `?` when the type does not need to be known, `? extends T` when retrieving data, and `? super T` when supplying data to a destination. Named parameters like `T` and `R` preserve type links across multiple parameters, results, or bounds. **A well-designed signature often uses both tools** so callers can pass compatible types while the compiler still catches errors before execution.
