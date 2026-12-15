# Type Inference, the Diamond Operator, and Choosing Type Parameters in Java 27

In the **Generics and Type System** chapter of Java 27, an important skill is writing generic code that is **type-safe without repeating information the compiler already knows**. Java can infer types when calling generic methods, instantiating generic classes with the **diamond** operator (`<>`), and declaring local variables with `var`. All three are mechanisms for **determining types at compile time**, not dynamic typing.

However, inference has limits: the result also depends on expression position, arguments, the *target type*, generic bounds, and overloads. A misplaced `var` or diamond can cause the type to be inferred as broadly as `Object`; conversely, adding a type parameter `<T>` to an API for the wrong reason can make it harder for users to understand.

This article applies current **Java SE 27** rules, uses modern APIs such as `List.of`, `List.copyOf`, records, streams, and method references, and avoids raw types/unchecked casts unless genuinely necessary.

## 1. Distinguishing Type Parameter, Type Argument, and Type Inference

These three terms are related but not synonymous:

| Term | Meaning | Example |
| --- | --- | --- |
| **Type parameter** | Type variable declared by a class, interface, or method | `<T>` in `class Box<T>` |
| **Type argument** | Concrete type passed in place of a type parameter | `<String>` in `Box<String>` |
| **Type inference** | The compiler deduces the type argument/expression type from constraints and context | `new Box<>("Hi")`, `List.of(1, 2)` |

Example:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<String> greeting = new Box<>("Hello");
String text = greeting.get();
```

`T` is declared on `Box<T>`. In `Box<String>`, the type argument is `String`. The syntax `new Box<>("Hello")` lets the compiler infer the type argument of the **constructor invocation** instead of rewriting `new Box<String>(...)`.

**Important:** After inference, `greeting` still has static type `Box<String>`; using the diamond operator does not make Java check types at runtime like a dynamic language. The compiler still rejects `greeting = new Box<>(42)` because the types are incompatible.

### 1.1. Mental Diagram

```text
Generic type / method declaration
          │
          ├── T, K, V, E, R: type parameters
          │
          v
Call or object creation expression
          │
          ├── Type argument written explicitly: <String>
          └── Type argument inferred: <>, generic method call
          │
          v
Compiler solves constraints + inspects necessary context
          │
          v
Static type of the expression is determined
```

## 2. Type Inference When Calling Generic Methods

A generic method declares its own type parameters immediately before the return type:

```java
import java.util.List;

public class GenericMethodExample {
    static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("List must not be empty");
        }
        return values.get(0);
    }

    public static void main(String[] args) {
        String name = first(List.of("An", "Bình"));
        Integer id = first(List.of(101, 102));

        System.out.println(name); // An
        System.out.println(id);   // 101
    }
}
```

The compiler infers `T = String` in the first call and `T = Integer` in the second call. There is no need to write `GenericMethodExample.<String>first(...)` or `GenericMethodExample.<Integer>first(...)`.

A generic method can be declared inside a non-generic class; conversely, a generic class can still declare generic methods with **their own type parameters**.

### 2.1. Information the Compiler Uses for Inference

Type inference during a method call can rely on:

1. **Argument types** passed in, including constraints from other generic arguments.
2. **Method declaration**, type parameter upper bounds (`extends`), and relationships among parameters.
3. **Target context** in cases where the call is a *poly expression*, such as the right-hand side of an assignment, `return`, or an argument to another call.
4. **Overload rules**, boxing/unboxing, lambdas, and method references if present.

Not every Java expression is target-typed; the compiler only uses the target type at positions and expression kinds permitted by the specification.

### 2.2. Target Typing: How the Expected Result Affects Inference

`Collections.emptyList()` is a generic method declared roughly as:

```java
public static <T> List<T> emptyList();
```

In the two calls below, the compiler can use the target type to choose the type argument:

```java
import java.util.Collections;
import java.util.List;

List<String> names = Collections.emptyList();
List<Integer> ids = Collections.emptyList();
```

The first call is inferred as `List<String>`, while the second is compatible with `List<Integer>`. Since Java 9, when a special factory is not required, you can use `List.of()` to create an empty unmodifiable list:

```java
List<String> tags = List.of();
```

Type inference is not an arbitrary cast. For instance, `List<String>` cannot be converted into `List<Integer>` simply because you want the result to have that type.

### 2.3. Explicit Type Witness When Resolving Ambiguity

Usually you should let the compiler infer types. However, Java allows supplying an explicit type argument before the method name:

```java
List<String> a = Collections.<String>emptyList();
List<Long> b = Collections.<Long>emptyList();
```

This `<String>` syntax is called an **explicit type witness**. It is useful when a call sits in a position that does not provide enough constraints, or when you want to express intent explicitly. When unnecessary, writing `Collections.emptyList()` is shorter and still type-safe.

Example with a custom factory we write:

```java
import java.util.ArrayList;
import java.util.List;

class GenericFactories {
    static <T> List<T> mutableEmptyList() {
        return new ArrayList<>();
    }

    static void demonstrate() {
        List<String> labels = mutableEmptyList();
        var strings = GenericFactories.<String>mutableEmptyList();
        strings.add("Java");
    }
}
```

`labels` and `strings` are both `List<String>`. In the first call, the target from variable `labels` assists inference; in the second call, `<String>` specifies the type explicitly so `var` infers `List<String>` even without a declared target type on the left.

## 3. The Diamond Operator `<>` When Creating Generic Objects

The diamond operator is used in the **type arguments position of a class instance creation expression**: the compiler infers the type arguments of the class being instantiated. It is not syntax for declaring a generic class or method.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> names = new ArrayList<>();
Map<String, List<Integer>> index = new HashMap<>();
```

In `new ArrayList<>()`, the compiler uses the target type `List<String>` to infer `ArrayList<String>`. In `new HashMap<>()`, the compiler uses the target type `Map<String, List<Integer>>` to determine `HashMap<String, List<Integer>>`.

The equivalent but more verbose form:

```java
List<String> names = new ArrayList<String>();
Map<String, List<Integer>> index =
    new HashMap<String, List<Integer>>();
```

### 3.1. Diamond Is Completely Different from a Raw Type

```java
List<String> safe = new ArrayList<>();     // Generic with diamond

// List<String> raw = new ArrayList();    // Raw type: unchecked conversion
```

`new ArrayList<>()` has an empty `<>`, yet the compiler still infers a concrete type argument. `new ArrayList()` omits the type argument completely and is therefore a **raw type**, which can lead to unchecked warnings and loss of type safety elsewhere.

Avoid raw types in new Java 27 code. If you must interact with legacy raw APIs, establish clear validation and conversion boundaries rather than letting unchecked casts spread across the codebase.

### 3.2. Diamond with Multiple Type Parameters

```java
record Pair<A, B>(A first, B second) { }

Pair<String, Integer> pair = new Pair<>("Java", 27);
System.out.println(pair.first());  // Java
System.out.println(pair.second()); // 27
```

The compiler infers **both** type arguments. Diamond can appear in constructor invocations of generic records or generic classes; it is not just for `ArrayList`.

### 3.3. Diamond with Modern Anonymous Classes

Since Java 9, diamond can be used with an anonymous class when the inferred type satisfies the language requirements:

```java
import java.util.Comparator;

Comparator<String> byLength = new Comparator<>() {
    @Override
    public int compare(String a, String b) {
        return Integer.compare(a.length(), b.length());
    }
};
```

There is no need to repeat `new Comparator<String>() { ... }`. However, when using diamond in an anonymous class, non-`private` methods declared by the class body must obey rules as if annotated with `@Override`, and the inferred type argument must be *denotable*. Therefore, do not add an arbitrary package-private method to an anonymous class using diamond and expect it to always compile.

For a simple `Comparator`, a clearer modern Java idiom is:

```java
Comparator<String> byLength = Comparator.comparingInt(String::length);
```

## 4. `var`: Local Variable Type Inference, Not Dynamic Typing

`var` lets the compiler infer the type of a **local variable from its initializer expression**. It does not declare a new generic type and does not turn Java into a dynamic language.

```java
var count = 42;                    // int
var title = "Java 27";            // String
var ids = List.of(10, 20, 30);    // List<Integer>
var text = new StringBuilder();    // StringBuilder

// count = "forty two";           // Type error: count is already int
```

`var` determines the static type at compile time; subsequent reassignments must respect that type. It is not `Object` and is not re-inferred upon each assignment.

### 4.1. `var` and Diamond Infer from Opposite Sides

```java
List<String> explicit = new ArrayList<>();

var precise = new ArrayList<String>();

var tooBroad = new ArrayList<>();
tooBroad.add("A");
tooBroad.add(123); // Valid: inferred as ArrayList<Object>
```

- `explicit` line: the variable's target type is `List<String>`; diamond infers `String`.
- `precise` line: the type argument `String` is written explicitly in the `new` expression; `var` infers the variable as `ArrayList<String>`.
- `tooBroad` line: neither side provides `String` as a constraint, so it infers `ArrayList<Object>`.

This is a subtle design bug if you only check whether the code compiles. The list can end up accepting unintended object types. When pairing `var` with a generic constructor that lacks type-hinting arguments, **write the type argument explicitly on the `new` side**:

```java
var users = new ArrayList<String>();
var counters = new HashMap<String, Long>();
```

If the API's goal is to expose an interface rather than an implementation, an explicit declaration is also often easier to read:

```java
List<String> users = new ArrayList<>();
Map<String, Long> counters = new HashMap<>();
```

### 4.2. Cases Where `var` Is Invalid

```java
// var missing;             // Invalid: must have an initializer
// var absent = null;       // Invalid: no type can be inferred from null
// var a = 1, b = 2;        // Invalid: multiple declarators in a single var declaration
// var numbers = {1, 2};   // Invalid: direct array initializer
// var handler = s -> s;    // Invalid: lambda without a target functional interface

var numbers = new int[] {1, 2}; // Valid: int[]
```

`var` is primarily used for local variables, loop variables, and resources in try-with-resources. Do not use `var` as a field type, method return type, or regular method parameter. A separate case supported since Java 11 is writing `var` for lambda parameters (see Section 6).

### 4.3. Comparing Three Declaration Styles

| Code | Chosen Static Type | Notes |
| --- | --- | --- |
| `List<String> a = new ArrayList<>();` | `List<String>` | Clearly reads contract via interface; diamond has target |
| `var a = new ArrayList<String>();` | `ArrayList<String>` | Implementation type is exposed on local variable |
| `var a = new ArrayList<>();` | `ArrayList<Object>` | Easily broader than intended if list starts empty |
| `List<String> a = List.of();` | `List<String>` | Empty list has target type |
| `var a = List.of();` | `List<Object>` | No element type evidence |
| `var a = List.of("A", "B");` | `List<String>` | Elements aid type inference |

## 5. Target Typing and Overly Broad Type Inference

Java infers a **type argument that satisfies the constraints**, not necessarily the type the author had in mind if explicit information is absent.

```java
List<Number> numbers = List.of(1, 2.5);

var mixed = List.of(1, 2.5);
```

The first line has target `List<Number>`, so `List.of` can be inferred compatibly with `List<Number>`. The second line **has no `List<Number>` target**. When multiple argument types have complex inheritance relationships, the compiler may infer an intersection type or a least upper bound more complex than `Number`; you should not guess the exact declared type of `mixed` merely from the shape of the variable.

If a downstream API expects `List<Number>`, write that explicitly at the data boundary:

```java
List<Number> values = List.of(1, 2.5);

var explicitValues = List.<Number>of(1, 2.5);
```

### 5.1. Inference in Assignments, Return Statements, and Nested Calls

```java
static List<String> defaultNames() {
    return List.of();           // Target from return type
}

static void printNames(List<String> names) {
    names.forEach(System.out::println);
}

printNames(List.of("An", "Bình")); // Target from method parameter
```

A generic method call can be a *poly expression*, receiving type information from its enclosing context. However, in certain intermediate expressions, the target type no longer propagates back to where you might expect. When encountering inference errors, extract the call into an explicitly typed local variable or use an explicit type witness rather than casting blindly.

### 5.2. Type Inference Does Not Make Generics Covariant

`Integer` is a subtype of `Number`, yet `List<Integer>` is **not** a subtype of `List<Number>`:

```java
List<Integer> integers = List.of(1, 2, 3);

// List<Number> invalid = integers; // Does not compile

List<? extends Number> readable = integers; // Valid
Number first = readable.get(0);
```

Just because the compiler can infer `List<Number>` for **a new call** like `List.of(1, 2.5)` does not mean any existing `List<Integer>` may be assigned to `List<Number>`. Generic types in Java are generally **invariant** in their type arguments.

## 6. Lambdas, Method References, and Functional Interface Inference

Lambdas and method references generally require a **target functional interface** to determine parameter and result types.

```java
import java.util.Comparator;
import java.util.List;
import java.util.function.Predicate;

Predicate<String> nonBlank = value -> !value.isBlank();
Comparator<String> byLength = Comparator.comparingInt(String::length);

List<String> names = List.of("An", "", "Bình");
List<String> cleaned = names.stream()
    .filter(nonBlank)
    .map(String::strip)
    .toList();

System.out.println(cleaned); // [An, Bình]
```

In `filter`, the target type is the appropriate `Predicate<? super String>`; the compiler knows `value` is `String`. In `map(String::strip)`, the compiler infers the output element type as `String`. `Stream.toList()` returns an unmodifiable list; it is not a promise that the result is a mutable `ArrayList`.

`var` cannot be used directly to declare a lambda without a target:

```java
// var predicate = value -> !value.isBlank(); // Does not compile

Predicate<String> predicate = value -> !value.isBlank();
```

### 6.1. `var` in Lambda Parameter Lists

Java supports `var` on **lambda parameters** to allow writing modifiers or annotations consistently:

```java
import java.util.function.BiFunction;

BiFunction<String, String, Integer> totalLength =
    (var left, var right) -> left.length() + right.length();

System.out.println(totalLength.apply("Java", "27")); // 6
```

The types of `left` and `right` are still inferred **from the target `BiFunction<String, String, Integer>`**, not `Object`. If choosing `var` syntax, all parameters in the same lambda must use it consistently; you cannot mix `(var a, String b)` or `(var a, b)`.

When annotations or modifiers are not needed on lambda parameters, the `(a, b) -> ...` syntax is usually clear enough and more concise.

## 7. Choosing Type Parameters for Classes and Methods

The starting point of generic design is not "the more `<T>` the more general", but asking **which values must share a type relationship with one another?**

### 7.1. When the Type Parameter Belongs to the Entire Object

If an instance stores and processes **the same kind of data** across multiple methods, the type parameter should live at the class/interface level:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }

    static <U> Box<U> of(U value) {
        return new Box<>(value);
    }
}

Box<String> message = Box.of("Java 27");
var number = Box.of(27); // Box<Integer>
```

`T` is the type parameter of the **`Box<T>` instance**. A `static` method cannot directly use the class's `T` as its own type parameter, so the `of` factory declares its own `<U>`. In `Box.of("Java 27")`, the compiler infers `U = String`, and inside `new Box<>(value)` uses diamond to infer `Box`'s type argument.

### 7.2. When the Type Relationship Exists Only Within a Single Call

If the type only links the **input and output** of a single method, declare the type parameter at the method level:

```java
import java.util.List;

static <T> T last(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    return values.get(values.size() - 1);
}

String lastName = last(List.of("An", "Bình"));
Integer lastId = last(List.of(10, 20));
```

`T` expresses the promise that the return value has the same element type as the passed list. Replacing `T` with `Object` weakens the contract and forces callers to cast.

### 7.3. When `<T>` Is Not Needed

If a method only reads/uses elements without needing to express a relationship across multiple type positions, a wildcard is usually the clearer choice:

```java
static void printAll(List<?> values) {
    values.forEach(System.out::println);
}
```

There is no need to write `static <T> void printAll(List<T> values)` simply because one parameter is a `List`. If `T` does not link input to output, attach a bound, or carry algorithmic meaning, a wildcard makes the API shorter while still accepting `List<String>`, `List<Integer>`, and many other types.

**Rule of thumb:** Use **a type parameter when a type relationship must be preserved**, use **a wildcard when you only need to describe a read/write position**, and use **a concrete type when the domain truly accepts only that type**.

## 8. Bounded Type Parameters: Restricting Valid Types

An unbounded `<T>` defaults to an upper bound of `Object`. If an algorithm requires a specific capability such as comparison, do not use `<T>` and cast internally. Express the requirement in the type parameter declaration.

```java
static <T extends Comparable<? super T>> T largest(List<? extends T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }

    T best = values.get(0);
    for (T candidate : values) {
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}

String greatestName = largest(List.of("An", "Bình", "Chi"));
Integer greatestId = largest(List.of(7, 12, 3));
```

`Comparable<? super T>` expresses that `T` can be compared to a value of type `T` via the `Comparable` contract. This is a more flexible bound than `Comparable<T>` in some type hierarchies, because a subclass can inherit comparability against a superclass.

### 8.1. Bounds by Class or Interface

```java
static <T extends Number> double doubled(T value) {
    return value.doubleValue() * 2;
}

double a = doubled(12);   // Integer -> Number
double b = doubled(2.5);  // Double -> Number
```

This method illustrates a bound but **does not strictly need to be generic**: if the API only reads `doubleValue()` and returns `double`, the signature `static double doubled(Number value)` may be simpler. Use `<T extends Number>` when you need to preserve a type relationship between parameter and result or across multiple parameters, not merely to accept multiple subtypes.

### 8.2. Multiple Bounds

Java allows one class bound (which, if present, must come first) followed by interface bounds:

```java
static <T extends Number & Comparable<T>> T larger(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}

Integer winner = larger(15, 27); // 27
```

The example requires `T` to be both `Number` and `Comparable<T>`. `Integer` satisfies both. Do not add bounds just to make an API look general; every bound narrows the set of allowed argument types and should reflect a genuine requirement.

### 8.3. Type Parameters for Keys and Values

Two independent type parameters should have clear names and meanings:

```java
import java.util.Map;

static <K, V> Map<K, V> oneEntry(K key, V value) {
    return Map.of(key, value);
}

Map<String, Integer> counts = oneEntry("java", 27);
Map<Integer, String> labels = oneEntry(27, "java");
```

`K` and `V` relate to their respective positions without needing to share the same type. Using a single `<T>` for both key and value could force the caller into an unintended broader common type.

## 9. Wildcards and the PECS Principle When Designing Parameters

Type parameters and wildcards serve different purposes:

- **`List<T>`**: a list whose element type `T` is linked to other `T` positions in the same API.
- **`List<? extends T>`**: a list whose elements belong to an unknown subtype of `T`, typically used as a **read source**.
- **`List<? super T>`**: a list whose elements belong to an unknown supertype of `T`, typically used as a **write destination**.
- **`List<?>`**: no need to know the concrete type argument; elements can be read as `Object`.

The mnemonic **PECS: Producer Extends, Consumer Super** helps choose parameter types based on data direction.

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = List.of(1, 2, 3);

List<? extends Number> source = integers;
Number value = source.get(0); // Read as Number
// source.add(4);             // Does not compile: concrete subtype unknown

List<? super Integer> destination = new ArrayList<Number>();
destination.add(4);           // Can write Integer
Object item = destination.get(0); // Safe read only as Object
```

`? extends` **does not mean an immutable collection**: it only restricts which operations the compiler can prove type-safe through that wildcard reference. The underlying object may still be mutable through another reference.

### 9.1. When `<T>` Is Needed to Connect Two Wildcards

A copy function for multiple data types needs a relationship between the input element type and the destination type:

```java
static <T> void appendAll(
        List<? super T> destination,
        List<? extends T> source) {
    for (T element : source) {
        destination.add(element);
    }
}

List<Number> numbers = new ArrayList<>();
List<Integer> ints = List.of(10, 20, 30);

appendAll(numbers, ints);
System.out.println(numbers); // [10, 20, 30]
```

Here `<T>` is genuinely useful: it expresses that the type from `source` must be writable into `destination`. The compiler can pick `T = Integer` to accept `List<Integer>` at the source and `List<Number>` at the destination.

If a method only receives a list to print/log, `List<?>` is enough. If it only receives a list of `Number` values to sum, `List<? extends Number>` is generally preferable to `<T extends Number>` when returning `T` itself is unnecessary.

### 9.2. Deciding via Selection Table

| API Goal | Suggested Signature | Why |
| --- | --- | --- |
| Print all elements without modifying | `void log(List<?> items)` | No named type parameter needed |
| Sum numbers of different subtypes | `double sum(List<? extends Number> xs)` | Read `Number` from various list types |
| Get an element and preserve output type | `<T> T first(List<T> xs)` | Tie return type to element type |
| Write `Integer` into a broader container | `void addOne(List<? super Integer> out)` | Destination accepts `Integer` |
| Generic copy between source and target | `<T> void copy(List<? super T> out, List<? extends T> in)` | Link type relationship of two parameters |
| Handle only `String` lists | `void validate(List<String> names)` | Domain requires exact `String` type |

Wildcards are not the only option. If an API truly lets callers operate bidirectionally on the exact same type, a named type parameter may convey the intent better.

## 10. Inference with Streams and Chained APIs

Type inference is very helpful in pipelines: the element type of one step constrains the input type of the next step.

```java
import java.util.Comparator;
import java.util.List;

record User(String name, int score) { }

List<User> users = List.of(
    new User("An", 95),
    new User("Bình", 70),
    new User("Chi", 90)
);

List<String> excellentNames = users.stream()
    .filter(user -> user.score() >= 90)
    .sorted(Comparator.comparing(User::name))
    .map(User::name)
    .toList();

System.out.println(excellentNames); // [An, Chi]
```

`users.stream()` produces `Stream<User>`; `filter` keeps the element type; `sorted` uses `Comparator<User>`; `map(User::name)` transforms to `Stream<String>`; `toList()` returns `List<String>`. The result can be inferred with `var`:

```java
var excellentNames = users.stream()
    .filter(user -> user.score() >= 90)
    .map(User::name)
    .toList();
```

In this alternative example, the local variable is inferred as `List<String>`. However, for public APIs or where the contract type should be visible, explicit `List<String>` may be easier to maintain than `var`.

### 10.1. When Lambdas Are Too Long or Inference Is Hard to Read

In cases with multiple levels of generics and method references, splitting the pipeline can help readers see the type flow:

```java
List<User> topUsers = users.stream()
    .filter(user -> user.score() >= 90)
    .toList();

List<String> topNames = topUsers.stream()
    .map(User::name)
    .toList();
```

There is no rule requiring every local type to be replaced with `var`. Prioritize domain clarity and type visibility at each boundary, especially when pipelines are complex or compiler error messages are difficult to analyze.

## 11. Type Erasure: Type Inference Does Not Preserve All Information at Runtime

Java generics are largely implemented via **type erasure**. Type inference resolves information for compile-time type checking, which does not mean every type argument remains intact at runtime.

Example:

```java
List<String> strings = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();

System.out.println(strings.getClass() == numbers.getClass()); // true
```

In this example, both are instances of `ArrayList`. The runtime class does not become two separate classes `ArrayList<String>` and `ArrayList<Integer>` simply because their type arguments differ.

The following operations are **invalid** or require a different design:

```java
// if (obj instanceof List<String>) { ... } // Invalid
// T object = new T();                       // Invalid for type variable T
// T[] values = new T[10];                   // Cannot create a generic array this way
// void process(List<String> x) { }
// void process(List<Integer> x) { }         // Cannot overload solely by type argument
```

You can check whether a reference is a `List<?>`:

```java
if (obj instanceof List<?> list) {
    System.out.println("Elements: " + list.size());
}
```

However, from `List<?>` you cannot deduce that **every element** is a `String` without checking each element. Do not substitute arbitrary unchecked casts for validation:

```java
// List<String> unsafe = (List<String>) obj; // May produce an unchecked warning
```

If you need to instantiate a value of type `T`, accept a factory like `Supplier<? extends T>` or `Class<T>` when appropriate, rather than assuming the compiler can generate `new T()` after inference.

```java
import java.util.function.Supplier;

static <T> T create(Supplier<? extends T> factory) {
    return factory.get();
}

StringBuilder builder = create(StringBuilder::new);
```

### 11.1. Primitive Types with Generics

In standard Java 27 generic syntax, type arguments must be reference types, not primitives:

```java
List<Integer> counts = List.of(1, 2, 3); // Valid
// List<int> counts = ...;                 // Invalid
```

The compiler performs boxing/unboxing when interacting with `Integer` where appropriate. For high-volume numeric processing where performance and boxing matter, consider `int[]`, `IntStream`, and appropriate primitive APIs. Do not confuse Java 27's preview feature **primitive types in patterns, `instanceof`, and `switch`** with support for primitive type arguments across all generic classes.

## 12. Common Type Inference Errors

Messages such as *cannot infer type arguments*, *incompatible types*, or *inference variable has incompatible bounds* usually indicate that the compiler cannot find a type assignment satisfying all constraints.

| Case | Cause | Solution |
| --- | --- | --- |
| `var list = new ArrayList<>()` then adding both `String` and `Integer` | Inference picks `Object` when there is no target | Write `List<String> list = new ArrayList<>()` or `var list = new ArrayList<String>()` |
| `var list = List.of()` | No element type to infer concretely | Declare `List<String> list = List.of()` or `List.<String>of()` |
| `var fn = x -> x` | Lambda has no target functional interface | Declare `Function<String, String> fn = x -> x` |
| `List<Number> xs = List.<Integer>of(1, 2)` | Explicit witness locks result to `List<Integer>`, which is not `List<Number>` | Remove witness if you want the compiler to use target `List<Number>`; or choose a wildcard if only reading |
| `List<Number> xs = integerList` | Generics are invariant | Use a wildcard or create a new list of the target type |
| `new ArrayList()` | Raw type, unchecked conversion | Use `new ArrayList<>()` |
| `new T()` in a generic method | Cannot instantiate an erased type variable | Pass a `Supplier<T>` or factory |
| Overloading two methods differing only by `List<String>`/`List<Integer>` | Both signatures have the same erasure | Rename, add a distinguishing parameter, or redesign the API |
| `List<String> xs = new ArrayList<Integer>()` | Conflicting type arguments | Align types or revise the data model |

### 12.1. Reading Errors Along the Constraint Chain

When the compiler reports that it cannot infer types, check sequentially:

1. Which type parameter needs to be solved (`T`, `U`, `K`, `V`)?
2. What types do the actual arguments have? Are there `null`, lambdas, method references, or raw types?
3. Does the expression position have a target type? When using `var`, an initial target type is usually absent.
4. Which bound (`extends`, wildcard, `Comparable`) is excluding the expected type?
5. Are there competing overloads causing the compiler to select or fail to select a suitable method?
6. Can the expression be extracted into an explicitly typed variable to clarify constraints?

The right fix is usually to **supply the right type information at the boundary** or adjust the API signature, not to use casts or `@SuppressWarnings("unchecked")` to mask inference errors.

### 12.2. Static Types and Overloading

Java selects overloads at compile time based on the static type of expressions and overload resolution rules. `var` does not make Java pick overloads based on an object's runtime type:

```java
static String describe(Number value) {
    return "number";
}

static String describe(Integer value) {
    return "integer";
}

Number explicit = Integer.valueOf(42);
var inferred = Integer.valueOf(42);

System.out.println(describe(explicit)); // number
System.out.println(describe(inferred)); // integer
```

`explicit` has static type `Number`, whereas `inferred` has static type `Integer`. Both hold an `Integer` object, yet the compiler picks different overloads. This is why choosing `var` vs. an explicit type declaration can sometimes change which API is called, even though the object itself has not changed.

## 13. Principles for Choosing Type Parameters and Inference Levels in APIs

When designing a new generic API, prioritize **the meaning of type relationships** before trying to write concise code. A named type parameter should serve a concrete purpose, not appear merely to make a method look general.

### 13.1. Selection Levels

| Problem | First Option to Consider | Avoid |
| --- | --- | --- |
| Return a value of the same type as input | `<T> T transform(T item)` | Returning `Object` and casting |
| An instance holds one data type across its lifetime | `Repository<T>`, `Box<T>` | Having every API accept `Object` |
| Only read an arbitrary collection | `Collection<?>` | Declaring an unnecessary `<T>` |
| Read subtypes of a base type | `Collection<? extends Number>` | Forcing callers into exact `Collection<Number>` |
| Write elements of type `T` to a destination | `Collection<? super T>` | Using `Collection<T>`, making the API needlessly narrow |
| Align source and destination type relationship | `<T> copy(Collection<? super T>, Collection<? extends T>)` | Two unrelated wildcards |
| Need support for behavior like comparison | `<T extends Comparable<? super T>>` | Casting to `Comparable` at runtime |
| Domain only accepts `String` | `String`, `List<String>` | `<T>` allowing unrelated inputs |

### 13.2. Naming Type Parameters

Common letters in Java are `T` (a data type), `E` (element), `K` (key), `V` (value), `R` (result), `U` (another type parameter). These are conventions, not special keywords.

If a method has multiple type parameters, choose names matching their roles:

```java
import java.util.function.Function;

static <T, R> R mapValue(T input, Function<? super T, ? extends R> mapper) {
    return mapper.apply(input);
}

Integer length = mapValue("Java 27", String::length);
```

`T` expresses the input type, and `R` expresses the result type. The signature uses `Function`'s variance to accept functions taking supertypes of `T` and returning subtypes of `R` safely.

### 13.3. Let Inference Work, Without Hiding the Contract

```java
// Usually good: the variable's contract type is easy to read
List<String> tags = new ArrayList<>();

// Also good in local code where the initializer clearly shows the type
var tagsCopy = new ArrayList<String>();

// Needs caution: the compiler infers Object instead of String
var tagsUnknown = new ArrayList<>();
```

`var` is useful when the type is already obvious or overly verbose in a small scope. Conversely, where variable names like `data`, `value`, `result` do not convey the domain, explicit declarations can reduce reading effort. Do not place "fewer keystrokes" above type safety and API clarity.

## 14. Comprehensive Example: Type Inference, Diamond, `var`, and PECS

The following program can be placed in `GenericsInferenceDemo.java` and run with Java 27. It illustrates a generic record, a type-inferred factory, diamond, `var`, generic copying with PECS, and a bounded generic method.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class GenericsInferenceDemo {
    record Result<T>(T value, List<String> warnings) {
        Result {
            Objects.requireNonNull(value, "value");
            warnings = List.copyOf(warnings);
        }
    }

    static <T> Result<T> success(T value) {
        return new Result<>(value, List.of());
    }

    static <T> void appendAll(
            List<? super T> destination,
            List<? extends T> source) {
        for (T item : source) {
            destination.add(item);
        }
    }

    static <T extends Comparable<? super T>> T greatest(
            List<? extends T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("values must not be empty");
        }

        T best = values.get(0);
        for (T candidate : values) {
            if (candidate.compareTo(best) > 0) {
                best = candidate;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        List<Integer> scores = List.of(10, 20, 30);

        // T is inferred from the List<Integer> argument.
        // Diamond in new Result<>(...) gets its type from the constructor context.
        var result = success(scores); // Result<List<Integer>>

        // Avoid var new ArrayList<>(): lacks Integer type info.
        var work = new ArrayList<Integer>();
        appendAll(work, result.value());

        // Can write Integer into a List<Number>.
        List<Number> numbers = new ArrayList<>();
        appendAll(numbers, work);

        Integer maximum = greatest(work);
        var labels = work.stream()
            .map(score -> "score:" + score)
            .toList(); // List<String>

        System.out.println("scores=" + work);
        System.out.println("numbers=" + numbers);
        System.out.println("maximum=" + maximum);
        System.out.println("labels=" + labels);
    }
}
```

Output:

```text
scores=[10, 20, 30]
numbers=[10, 20, 30]
maximum=30
labels=[score:10, score:20, score:30]
```

Key takeaways in the program:

1. `success(scores)` infers `T = List<Integer>`, yielding return type `Result<List<Integer>>`.
2. Inside `success`, `new Result<>(value, List.of())` uses diamond and constraints from arguments/return type to instantiate `Result<T>`.
3. `var work = new ArrayList<Integer>()` preserves the `Integer` element type; this is a clear choice when wanting to use `var` with an empty collection constructor.
4. `appendAll(numbers, work)` is accepted even though `numbers` is `List<Number>` and `work` is `List<Integer>`, because the signature uses **PECS** and links both positions with `<T>`.
5. `greatest(work)` preserves the `Integer` return type because `T` is constrained by the input list and `Comparable`.
6. `.map(score -> "score:" + score).toList()` infers `List<String>` for `labels`.

The example does not require Java 27 preview features and does not rely on raw types. When implementing in a project, add tests for empty data, `null`, and other input types to verify each method's contract.

## 15. Checklist When Using Type Inference in Java 27

- [ ] Does the type parameter represent a **genuine type relationship** among parameters, results, or object state?
- [ ] If the method only reads a `Collection`, can `Collection<?>` or `Collection<? extends X>` be used instead of an unnecessary `<T>`?
- [ ] If data is written into a collection, does the signature sensibly use `? super T`?
- [ ] With diamond `<>`, does the compiler have sufficient type argument information from the target or constructor arguments?
- [ ] When using `var` for an empty collection, has the type accidentally become `Object`?
- [ ] Are there any raw types (`new ArrayList()`, unparameterized `List`) that need to be removed?
- [ ] When using lambdas or method references, is the target functional interface clear?
- [ ] Are there any overloads where differences between static and runtime types cause unexpected results?
- [ ] Do the bounds of `T` accurately reflect the capabilities the algorithm needs?
- [ ] Are there any unsafe casts masking type-inference errors instead of fixing the API signature?
- [ ] When using `var` in public-facing logic, can readers easily recognize the type and contract?

## 16. Self-Check Questions

**Question 1.** Does the compiler infer the same type for the two lines below? Why?

```java
List<String> first = new ArrayList<>();
var second = new ArrayList<>();
```

*Hint:* `first` provides target `List<String>` for diamond. `second` provides no target; the element type is inferred broadly as `Object`.

**Question 2.** Why cannot `List<Integer>` be assigned directly to `List<Number>` even though `Integer extends Number`?

*Hint:* Ordinary generic class `List<E>` is invariant in `E`. If the assignment were valid, `List<Number>` would allow adding a `Double` to a list actually declared to hold only `Integer`.

**Question 3.** When should you write `static void logAll(List<?> xs)` and when do you need `static <T> T first(List<T> xs)`?

*Hint:* `logAll` does not need to link the type to a result. `first` must preserve the result type matching the input element type.

**Question 4.** Is `var task = x -> x.toString()` valid? How do you fix it?

*Hint:* A lambda needs a target functional interface, such as `Function<String, String> task = x -> x.toString();`.

**Question 5.** For a method copying from `List<Integer>` to `List<Number>`, why are `List<? extends T>` for the source and `List<? super T>` for the destination usually more useful than two `List<T>` parameters?

*Hint:* The source supplies `T` or a subtype; the destination must accept `T`. The two lists do not need to have the same type argument.

**Question 6.** What problem does a generic method with `<T extends Comparable<? super T>>` solve?

*Hint:* The compiler only accepts types `T` with comparison capability compatible with `T`, eliminating the need for dangerous casts inside the method body.

## Official References

- [Java Language Specification 27 — Chapter 18: Type Inference](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-18.html): constraints and type inference steps for generic methods.
- [Java Language Specification 27 — §15.9: Class Instance Creation Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.9): diamond, target typing, and anonymous classes.
- [Java Language Specification 27 — §15.12: Method Invocation Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.12): overload selection and method invocation typing.
- [Java Language Specification 27 — §14.4: Local Variable Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.4): type inference with `var` and prohibited cases.
- [Java Language Specification 27 — §4.5: Parameterized Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.5): type arguments, wildcards, and type containment.
- [Java Language Specification 27 — §8.4.4: Generic Methods](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.4): method type parameter declarations.
- [Java SE 27 API — List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): generic collections and factory methods.
- [Java SE 27 API — Comparator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html): comparison and factories with method references.
- [Java SE 27 API — Stream.toList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#toList()): lists returned from streams.
- [Java SE 27 Language Updates](https://docs.oracle.com/en/java/javase/27/language/index.html): context on stable and preview language features.
