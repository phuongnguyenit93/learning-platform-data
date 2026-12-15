# Constructor References (`Type::new`) in Java 8

## 1. Concept and Objectives

A **constructor reference** is a form of Java **method reference**, commonly written as `ClassName::new` or `ArrayType::new`. It lets you represent **object or array creation** as a function and pass that action to APIs expecting a **functional interface**. This feature was introduced in Java 8 and remains common, valid syntax in modern Java.

Instead of writing a lambda that directly calls a constructor:

```java
java.util.function.Supplier<Order> factory = () -> new Order();
```

when an appropriate target type is present, you can write:

```java
java.util.function.Supplier<Order> factory = Order::new;
```

The two lines above assume **class `Order` has an accessible no-argument constructor**; they are not a standalone runnable program. In both expressions, declaring `factory` **does not create an `Order` immediately**. Each call to `factory.get()` executes the object construction behavior according to the constructor's contract.

This lesson helps you:

- Recognize the syntax `ClassName::new`, `GenericClass<T>::new`, and `ArrayType::new`.
- Understand why a constructor reference **depends on target typing** and how the compiler selects an overloaded constructor.
- Use `Supplier<T>`, `Function<A,T>`, `BiFunction<A,B,T>`, and `IntFunction<T[]>` with matching signatures.
- Apply constructor references in Streams, collections, helper factories, and generic APIs.
- Distinguish constructor references from **method references to static factories** and from **lambdas with extra logic**.
- Handle limitations regarding access modifiers, exceptions, generics, overloaded constructors, array allocation, and side effects.

**Version scope:** the lesson focuses on Java 8 semantics that continue to apply; examples run on JDK 17+ and require no deprecated APIs.

## 2. Syntax and Execution Model

A constructor reference has the structure:

```java
TypeName::new
```

When `TypeName` is a suitable class, this reference represents an action invoking **a constructor of that class**. The array form `TypeName[]::new` represents an array creation action.

Comparing three approaches:

| Expression | Meaning |
| --- | --- |
| `new Account()` | Calls the constructor **immediately**, returning a new object at that expression. |
| `() -> new Account()` | Creates a lambda whose behavior invokes the constructor when executed. |
| `Account::new` | Creates a method reference representing the behavior of invoking the constructor when executed. |

The table assumes `Account()` exists and is accessible; the lambda and reference must be placed in a **context with a functional-interface target type**, such as `Supplier<Account>`.

**Core point:** `Account::new` **has no constructor call parentheses**. It is not `Account::new()`, `new Account::new`, or `Account.new`. The reference describes behavior; the target functional interface specifies the parameter count, parameter types, and return type.

Example:

```java
Supplier<Account> create = Account::new;
Account first = create.get();
Account second = create.get();
```

This is an illustrative snippet inside a method with `Supplier` and `Account` imported. `first` and `second` are created through **two executions of the constructor**; referencing a constructor does not automatically create a singleton. Ordinarily, each execution of a class constructor to instantiate an object produces a new object. Do not equate the identity of the **functional interface object** (which the runtime may optimize or reuse) with the identity of **the object created by the constructor**.

## 3. A Constructor Reference Requires a Target Functional Interface

In Java, lambdas and constructor references are **poly expressions**: the compiler needs a **target type** to determine the signature to satisfy. The common target type is a functional interface with a single abstract method.

### Zero-Parameter Constructor: `Supplier<T>`

```java
Supplier<Profile> factory = Profile::new;
Profile value = factory.get();
```

When `Profile` has a no-argument constructor, `Supplier<Profile>.get()` takes no arguments and returns `Profile`. The compiler selects the constructor usable without passing arguments.

### One-Parameter Constructor: `Function<A,R>`

```java
Function<String, Profile> byName = Profile::new;
Profile value = byName.apply("An");
```

The target type is `String -> Profile`. The compiler looks for a constructor compatible with a `String` and a result assignable to `Profile`.

### Two-Parameter Constructor: `BiFunction<A,B,R>`

```java
BiFunction<String, Integer, Profile> full = Profile::new;
Profile value = full.apply("Binh", 21);
```

The target type requires two inputs: `String` and `Integer`. The constructor may be declared as `(String, int)`, and the compiler uses unboxing from `Integer` to `int` per overload/method invocation rules.

The code snippets above are **illustrations** assuming a `Profile` class with matching constructors; the complete example in Section 6 demonstrates actual results.

### When a Constructor Needs Three or More Parameters

The JDK provides `Supplier` (0), `Function` (1), `BiFunction` (2), along with specialized interfaces. There is no standard `TriFunction` interface in `java.util.function`. When a three-argument constructor is needed, you can define an interface with a single abstract method:

```java
@FunctionalInterface
interface TriFactory<A, B, C, R> {
    R create(A a, B b, C c);
}
```

Then, if a class has a compatible three-argument constructor, use `TriFactory<String, Integer, Boolean, RecordItem> factory = RecordItem::new;`. This is an **illustration** with an application-defined `RecordItem` class having a matching constructor.

**Do not force** a three-parameter constructor into `BiFunction` if the target contract lacks sufficient inputs. Choose a clear callback signature or a suitable named factory API.

## 4. Overloaded Constructors and Target Typing

A class can define multiple constructors with the same name but different parameter counts or types:

```java
class Profile {
    Profile() { /* default */ }
    Profile(String name) { /* name */ }
    Profile(String name, int age) { /* name + age */ }
}
```

This is an **illustrative example**, not a full class with output methods. All three constructors are referenced with **the exact same syntax** `Profile::new`; the target type determines the overload:

| Target type | Matching constructor |
| --- | --- |
| `Supplier<Profile>` | `Profile()` |
| `Function<String,Profile>` | `Profile(String)` |
| `BiFunction<String,Integer,Profile>` | `Profile(String,int)` (unboxing allowed). |

If the target lacks enough information or multiple overloads apply without a unique most-specific overload per Java rules, the compiler reports an **ambiguous** error. A constructor reference does not infer which overload you meant from a variable's name.

You can resolve this by **declaring a clear target type** or writing a lambda with parameter types and an explicit constructor call when you need to control conversions:

```java
Function<String, Profile> explicit = name -> new Profile(name);
```

Some lambda/method reference expressions in calls to overloaded methods taking different functional interfaces can also be ambiguous. Extract a concretely typed variable or use a valid type witness instead of unchecked casts.

**Caution with `var`:** you cannot write `var maker = Profile::new;` expecting the compiler to pick an overload because there is no target functional interface. You could write `var maker = (Supplier<Profile>) Profile::new;`, though declaring `Supplier<Profile>` directly is usually easier to read. `var` is Java 10+ syntax, not required in Java 8.

## 5. Differences Between Constructor References and Lambdas

When a lambda merely invokes a constructor directly with the passed parameters, a constructor reference is usually more concise:

```java
Function<String, Profile> a = s -> new Profile(s);
Function<String, Profile> b = Profile::new;
```

Both lines share the goal of creating a `Profile` from a `String`. However, a constructor reference **cannot replace every lambda**.

If you need to normalize input before creating the object:

```java
Function<String, Profile> normalized =
        s -> new Profile(s.trim());
```

You cannot replace this with `Profile::new` while preserving the `trim()` step; doing so alters behavior. Similarly, when there is an `if`, null check, exception catching, timing log, or conditional default value, a lambda or named factory method is usually clearer.

### Referencing a Constructor Is Not Equivalent to a Static Factory

`Profile::new` selects a **constructor**; `Profile::fromName` (if it exists) is a **method reference** to a static method. Both might return a `Profile`, yet their contracts differ:

- A constructor reference calls an accessible constructor.
- A static factory can have a clearer business name, validate, cache, return subtypes, or hide implementation classes.
- A constructor reference does not inherently support singletons or caching; if you want a different object-creation policy, switch to a method reference of an appropriate factory.

Use a constructor reference when an API genuinely needs **constructor-based allocation/initialization**, rather than forcing every object-creation policy through `::new`.

## 6. Standalone Program: Overloaded, Generic, Array, and Stream

Create **`ConstructorReferenceDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntFunction;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ConstructorReferenceDemo {
    static final class Profile {
        private final String name;
        private final int age;

        Profile() {
            this("Guest", 0);
        }

        Profile(String name) {
            this(name, 0);
        }

        Profile(String name, int age) {
            this.name = Objects.requireNonNull(name);
            if (age < 0) {
                throw new IllegalArgumentException("age");
            }
            this.age = age;
        }

        @Override
        public String toString() {
            return name + ":" + age;
        }
    }

    static final class Box<T> {
        private final T item;
        Box(T item) { this.item = item; }
        T value() { return item; }
    }

    static <T> List<T> copy(List<? extends T> input,
                            Supplier<? extends List<T>> factory) {
        List<T> result = factory.get();
        result.addAll(input);
        return result;
    }

    public static void main(String[] args) {
        Supplier<Profile> guest = Profile::new;
        Function<String, Profile> named = Profile::new;
        BiFunction<String, Integer, Profile> full = Profile::new;
        System.out.println("guest=" + guest.get());
        System.out.println("named=" + named.apply("An"));
        System.out.println("full=" + full.apply("Binh", 21));

        Function<String, Box<String>> wrap = Box<String>::new;
        System.out.println("box=" + wrap.apply("OK").value());

        IntFunction<String[]> arrayFactory = String[]::new;
        String[] cells = arrayFactory.apply(3);
        cells[0] = "A";
        System.out.println("array=" + Arrays.toString(cells));

        List<Profile> profiles = Stream.of("Mai", "Lan")
                .map(Profile::new).collect(Collectors.toList());
        System.out.println("stream=" + profiles);

        List<String> names = copy(Arrays.asList("x", "y"), ArrayList::new);
        System.out.println("copy=" + names);

        IntFunction<ArrayList<String>> capacity = ArrayList::new;
        System.out.println("capacitySize=" + capacity.apply(5).size());
    }
}
```

Compile and run with JDK 17+ (the code above uses only features/APIs available in Java 8):

```bash
javac ConstructorReferenceDemo.java
java ConstructorReferenceDemo
```

**Expected output:**

```text
guest=Guest:0
named=An:0
full=Binh:21
box=OK
array=[A, null, null]
stream=[Mai:0, Lan:0]
copy=[x, y]
capacitySize=0
```

Explanation:

1. `guest`, `named`, and `full` all write `Profile::new` yet map to **0-, 1-, and 2-parameter** constructors according to their different target types.
2. `Objects.requireNonNull(name)` and the `age < 0` check still execute in the constructor when the factory is called. A constructor reference **does not bypass validation**.
3. `Box<String>::new` shows how to reference the constructor of a **generic class with an explicit type argument**. `wrap.apply("OK")` creates a `Box<String>` holding `"OK"`.
4. `String[]::new` creates an array of length matching the `int` argument; a reference array initializes elements to `null`. After assigning `"A"` to slot 0, the result is `[A, null, null]`.
5. `Stream.of(...).map(Profile::new)` applies the constructor to each name when the **terminal operation** `collect` triggers the pipeline. It creates two `Profile` instances in the data order of this sequential stream.
6. `copy(..., ArrayList::new)` uses the no-argument constructor to create the output list via `Supplier`. The helper uses `<T>` to link the source element type, result, and collection.
7. `IntFunction<ArrayList<String>> capacity = ArrayList::new` selects the **constructor accepting `int initialCapacity`**. `capacity.apply(5).size()` equals **0**, because initial capacity **is not element count**. This is an important pitfall to avoid.

**Takeaway:** stdout reflects the exact code; never assume a particular constructor is selected just because `::new` looks the same.

## 7. Generic Constructor References and Type Inference

Generics make constructor references useful for APIs accepting an **abstract factory** instead of depending on a concrete implementation.

In the main program:

```java
Function<String, Box<String>> wrap = Box<String>::new;
```

`Box<T>` declares a constructor taking `T`. The syntax `Box<String>::new` binds type argument `String` to the class and creates a callback of type `String -> Box<String>`.

In a generic API:

```java
static <T> List<T> copy(
        List<? extends T> source,
        Supplier<? extends List<T>> factory)
```

`factory` must create a list compatible with elements of type `T`. An `ArrayList::new` reference can be inferred as a supplier of `ArrayList<T>` and used here without raw casts. `List<? extends T>` allows accepting a source containing subtypes of `T`.

**Do not treat raw types and wildcards as equivalent.** `new Box()` or raw `Box` without type arguments can lose type checks and produce warnings. Use explicit type parameters or inference from the target type to preserve compile-time type safety.

When authoring libraries, if a callback's sole role is to **create a result object**, `Supplier<? extends R>` is usually appropriate. If an input must be passed to construct the object, choose `Function<? super A, ? extends R>` or `BiFunction<? super A, ? super B, ? extends R>` per the contract. Apply wildcards based on data flow direction rather than adding them arbitrarily.

## 8. Array Constructor References: `T[]::new`

Unlike regular class constructors, an **array constructor reference** can express allocating an array by **length**:

```java
IntFunction<String[]> makeArray = String[]::new;
String[] values = makeArray.apply(3);
```

The target interface `IntFunction<String[]>` has SAM `String[] apply(int length)`. When called, a `String[3]` is created. Elements of a reference array are initialized to `null`; for primitive arrays like `int[]`, elements are initialized to `0`.

Primitive array example:

```java
IntFunction<int[]> makeNumbers = int[]::new;
int[] numbers = makeNumbers.apply(2); // [0, 0]
```

These snippets are **illustrations inside a method** with `import java.util.function.IntFunction;`. Calling with a negative length causes `NegativeArraySizeException` at runtime, not when creating the reference.

A modern use case is APIs needing to know the returned array type. For instance, since Java 11 `Collection.toArray(IntFunction<T[]> generator)` allows `collection.toArray(String[]::new)`. Since Java 8, `Stream.toArray(IntFunction<A[]> generator)` has supported the same pattern:

```java
String[] names = java.util.stream.Stream.of("A", "B")
        .toArray(String[]::new);
```

This is a runnable snippet inside a method (requiring no custom class). The array generator takes the required length and returns an array with the proper runtime component type.

**Do not confuse `String[]::new` with a `String` constructor.** One creates a **`String[]` array**, whereas `String::new` (given a suitable target type) creates a **`String` object** via a constructor. The two APIs differ in both input and return type.

## 9. Constructor References in Streams: When Are Objects Actually Created?

A Stream pipeline is typically **lazy**: intermediate operations like `map` merely describe processing steps and do not run until a terminal operation is invoked.

Example:

```java
Stream<String> words = Stream.of("Mai", "Lan");
Stream<Profile> pipeline = words.map(Profile::new);
// No terminal operation called yet: constructor has not been run by map.
List<Profile> result = pipeline.collect(Collectors.toList());
```

This is an illustrative snippet inside a method importing `Stream`, `Collectors`, `List`, and a suitable `Profile` class. When `collect` executes the pipeline, the constructor is invoked for the elements actually processed.

**Notes on side effects and performance:**

- Object creation has a cost; avoid unnecessary allocations when a pure data transformation suffices.
- Do not put side effects inside a constructor merely to observe when a Stream runs; Streams may optimize pipelines or handle elements differently depending on the terminal operation.
- With parallel streams, constructors may be invoked across multiple threads, and object creation order must not be relied upon as a business contract. If a constructor accesses shared mutable state, design proper synchronization and tests.
- `map(Profile::new)` only works when a constructor accepts the element type and returns a type matching `map`'s result. Arbitrary overloads cannot be chosen at will.

## 10. Limitations: Accessibility, Uninstantiable Types, Exceptions

### The Constructor Must Exist and Be Accessible

`Type::new` does not bypass access modifier rules. If a constructor is `private` in another class and the lexical context lacks access permission, the reference will not compile. Package-private, `protected`, and `public` constructors obey normal access rules.

An interface or abstract class has no concrete constructor to instantiate via `InterfaceType::new` or `AbstractType::new`. Reference the constructor of an **implementation class**:

```java
Supplier<List<String>> makeList = ArrayList::new;
```

This illustration requires importing `Supplier`, `List`, and `ArrayList`. You cannot write `List::new` because `List` is an interface. Similarly, you cannot reference an enum constructor in the normal way: creating enum constants is managed by Java under special rules.

### Checked Exceptions in Constructors

If a constructor declares `throws IOException`, the referenced callback must have a **functional method compatible with that checked exception**. `Supplier<T>.get()` does not declare checked exceptions, so a constructor reference to a constructor throwing a checked exception cannot be directly assigned to `Supplier<T>` normally.

One design approach is to create a functional interface describing the exception:

```java
@FunctionalInterface
interface ThrowingFactory<T> {
    T create() throws java.io.IOException;
}
```

This is a complete standalone interface; if class `Resource` has an accessible matching constructor `Resource() throws IOException`, you can write `ThrowingFactory<Resource> resourceFactory = Resource::new;`.

Do not use unchecked casts to "dodge" checked exceptions. If an API only accepts `Supplier`, decide at an adapter layer whether to catch/convert the exception, or adjust the design so errors propagate according to the proper contract.

### Runtime Exceptions and Validation

Even when code compiles, a constructor can throw `IllegalArgumentException`, `NullPointerException`, or other exceptions when executed. The main example validates non-null `name` and non-negative `age`. `Profile::new` **does not pre-validate values before calling** and does not turn failures into `Optional` or default values.

If a factory is a key part of business processing, establish clear contracts for input validation, exceptions, and ownership/lifecycle of allocated objects.

## 11. Common Mistakes

| Mistake | Correct understanding |
| --- | --- |
| Writing `User::new()` | Constructor reference syntax is `User::new`, without `()` after `new`. |
| Thinking `User::new` creates an object immediately | It only creates a function expression; the constructor executes when the corresponding SAM is called. |
| Omitting the target functional interface | `User::new` requires a target type to infer the signature and choose an overload. |
| Assuming every `::new` picks the no-arg constructor | The signature of `Supplier`, `Function`, `BiFunction`, etc. determines the constructor parameters. |
| Treating `ArrayList::new` with `IntFunction` as pre-populating N elements | The `ArrayList(int)` constructor allocates **initial capacity**; `size()` is still 0. |
| Using `Interface::new` or `Abstract::new` | Only valid construction expressions can be referenced; use a concrete implementation's constructor. |
| Using `Supplier::get` for a constructor throwing unhandled checked exceptions | The SAM must be compatible with checked exceptions; use a suitable interface or explicit adapter. |
| Replacing a lambda containing validation/normalization with `Type::new` | A reference does not execute extra lambda logic; replace only when behavior is truly identical. |
| Confusing `String[]::new` with `String::new` | One creates a `String` array; the other invokes a `String` constructor. |
| Relying on constructor execution order in parallel Streams | Do not rely on that order; write code without order-dependent side effects. |
| Confusing functional object identity with newly created object identity | Optimizing/reusing the reference object does not turn the constructor into a singleton. |

## 12. When to Use and When to Avoid?

**Use a constructor reference** when the behavior to pass is strictly *creating an object from the SAM's arguments*, the constructor signature is clear, and you want to use it as a factory for helpers, Streams, dependency providers, or collections.

**Use a lambda or static factory** when additional steps are needed, such as normalizing input, conditionally choosing a subtype, caching, branching validation, lifecycle management, dependency lookup, or catching/converting exceptions.

**Prefer testable designs:** instead of scattering `new` calls inside hard-to-replace logic, a method taking `Supplier<T>` or `Function<A,T>` allows passing a constructor reference in production and a controllable factory in tests. For example, `copy(..., ArrayList::new)` in the main program expresses choosing an implementation via a supplier. However, do not overuse factory abstractions for a simple expression that only runs in one place.

## 13. Self-Check Questions

**Question 1:** `Person` has `Person()` and `Person(String)`. Which does `Supplier<Person> a = Person::new` select? **Answer:** `Person()`, because `Supplier.get()` takes no parameters.

**Question 2:** Does `Function<String,Person> a = Person::new` run the constructor on the assignment line? **No.** The constructor is invoked when `a.apply("An")` executes.

**Question 3:** Given `Person(String,int)`, can you use `BiFunction<String,Integer,Person>`? **Yes**, provided the constructor is accessible and no other constraint makes the reference incompatible; Java can unbox `Integer` to `int`.

**Question 4:** What is `IntFunction<ArrayList<String>> f = ArrayList::new; f.apply(100).size()`? **0**, because `100` is the *capacity*, not the element count.

**Question 5:** Why does `Supplier<List<String>> factory = List::new` fail? **Because `List` is an interface**. Use `ArrayList::new` or another suitable implementation.

**Question 6:** Given `Stream<String>`, does `map(Person::new)` invoke the constructor right when `map` is written? **No**; intermediate pipelines are lazy, so the constructor runs when a suitable terminal operation executes.

**Question 7:** When should you avoid turning `s -> new Person(s.trim())` into `Person::new`? **When you want to preserve the `trim()` step**, because a constructor reference does not contain that normalization.

## 14. Conclusion and Official Documentation

**`Type::new` is a target-typed factory expression**, not an immediate constructor call. The number and types of the SAM's parameters determine which constructor is chosen; the object created by the constructor must be compatible with the functional interface's return type. For generic classes, keep valid type arguments; for arrays, use `ArrayType::new` and a suitable target such as `IntFunction<T[]>`.

When using constructor references in real systems, verify **target typing**, overloads, constructor accessibility, checked exceptions, side effects, and object lifecycles. Use a lambda when extra logic is needed, and a static factory when specialized object-creation policies are required. These principles all continue to apply in modern Java.

References: [Java Language Specification §15.13 — Method Reference Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.13), [JLS §15.9 — Class Instance Creation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.9), [java.util.function — package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html), [Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).