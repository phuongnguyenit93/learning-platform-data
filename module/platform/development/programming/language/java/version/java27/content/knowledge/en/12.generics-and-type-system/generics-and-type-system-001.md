# Generic Classes, Interfaces, and Methods in Java 27

**Generics** allow you to declare classes, interfaces, methods, and constructors with one or more *type parameters*. Instead of repeating a structure for each data type, you define a general type contract; the compiler verifies that contract at compile time.

In Java 27, generics continue to be Java SE's **static type-checking** mechanism. The examples in this article use stable syntax and do not rely on preview features or legacy raw-type techniques. The scope of this article covers how to **declare and use generic classes, generic interfaces, and generic methods**, while also explaining the type-system rules that developers need to understand to design APIs properly.

Code snippets containing only variable declarations or method calls are **example fragments placed inside a method body** (such as `main`). Snippets with complete `class`/`interface` declarations are presented so they can be separated into their corresponding source files; when placed in the same project, consistent class and package names must be used.

## 1. Why Do We Need Generics?

Suppose an application needs to store a value, where the value can be a `String` book code, an `Integer` quantity, or a business object.

If an API only accepts and returns `Object`, the caller must cast it and may discover errors too late:

```java
Object value = "Java 27";
Integer count = (Integer) value; // ClassCastException at runtime
```

With a generic class, the relationship between the input type and the output type is clearly expressed:

```java
Box<String> title = Box.of("Java 27");
String name = title.get(); // The compiler knows the result is String

// Integer count = title.get(); // Compile error: String cannot be assigned to Integer
```

**Key benefits:**

- **Type safety:** detects many type-mismatched assignments or calls at compile time instead of waiting until runtime.
- **Reusability:** a single class/interface/method can be used for multiple data types without duplicating logic.
- **Readable APIs:** `Repository<String, Book>` clearly shows the key type and the returned data type.
- **Fewer casts:** work with `T` through a concrete type argument without writing casts at every call site.
- **Integration with modern libraries:** `List<E>`, `Map<K,V>`, `Optional<T>`, `Stream<T>`, and functional interfaces all leverage generics.

Generics do not mean the compiler generates a separate runtime class for each type such as `Box<String>` or `Box<Integer>`. Java uses *type erasure*; its limitations are explained later.

## 2. Reading Type Parameter and Type Argument Syntax

Example declaration:

```java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

- `Box<T>` is a **generic class declaration**.
- `T` is a **type parameter**: a placeholder name representing a reference type supplied by the user.
- `Box<String>` is a **parameterized type**: the `Box` type with the **type argument** `String`.
- `Box<Integer>` is another parameterization of the same `Box<T>` declaration.
- A declaration can have multiple type parameters: `Pair<K,V>`, `Mapper<I,O>`, or `Repository<ID,E>`.

Common naming conventions table:

| Name | Common Meaning | Example |
| --- | --- | --- |
| `T` | Type — general data type | `Box<T>` |
| `E` | Element — collection element | `List<E>` |
| `K` | Key — key | `Map<K,V>` |
| `V` | Value — value | `Map<K,V>` |
| `R` | Result — transformed result type | `<R> R map(...)` |
| `ID`, `SOURCE`, `TARGET` | Multi-letter names that describe roles more clearly | `Repository<ID,ENTITY>` |

A type parameter name is a valid Java identifier and does not have to be a single letter. Use short names when the role is obvious; for multi-parameter APIs, meaningful names can be used to avoid confusing the order.

**Important:** in Java 27's standard generics model, a normal type argument must be a reference type, not a primitive. Therefore, write `Box<Integer>` instead of `Box<int>`. When passing an `int` where an `Integer` is expected, Java can perform autoboxing.

## 3. Generic Class: Defining a Reusable Structure

### 3.1. Single Type Parameter Example

A complete generic class that is immutable after creation:

```java
// Box.java
import java.util.Objects;
import java.util.function.Function;

public final class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    public T get() {
        return value;
    }

    public <R> Box<R> map(Function<? super T, ? extends R> mapper) {
        Objects.requireNonNull(mapper, "mapper");
        return Box.of(mapper.apply(value));
    }

    public static <U> Box<U> of(U value) {
        return new Box<>(value);
    }
}
```

Usage:

```java
Box<String> title = new Box<>("Generics");
String text = title.get();

Box<Integer> quantity = Box.of(27);
int count = quantity.get(); // Unboxing Integer -> int

Box<String> label = quantity.map(number -> "Quantity = " + number);
System.out.println(label.get()); // Quantity = 27
```

Explanation:

1. `T` is in scope within the appropriate instance members of the class, so it can be used as the type of `value`, the constructor parameter, and the return type of `get()`.
2. When creating `Box<String>`, the compiler checks operations on `get()` against `String`. With `Box<Integer>`, the corresponding return type is `Integer`.
3. `map` has its **own type parameter** `R`: it can transform a `Box<T>` into a `Box<R>` without changing the class declaration.
4. `of` is a **generic static method** with its own `U`; it does not depend on the `T` of a `Box<T>` instance.
5. The current constructor rejects `null` via `Objects.requireNonNull`; this is a design choice of the example, **not** a general constraint of Java generics.

### 3.2. Multiple Type Parameters

```java
record Pair<K, V>(K key, V value) {
}

class PairExample {
    public static void main(String[] args) {
        Pair<String, Integer> stock = new Pair<>("notebooks", 27);

        String product = stock.key();
        Integer amount = stock.value();

        System.out.println(product + ": " + amount);
    }
}
```

A `record` can declare type parameters just like a regular generic class. `Pair<String,Integer>` indicates that the `key` field has type `String` and the `value` field has type `Integer`.

Type arguments cannot be swapped arbitrarily. For example, `Pair<Integer,String>` is a different parameterized type and will not be compatible where `Pair<String,Integer>` is required.

### 3.3. Type Inference with the Diamond Operator `<>`

When the type argument is already clear from the **context**, a constructor call can use the diamond operator:

```java
Box<String> name = new Box<>("Java");
java.util.List<String> tags = new java.util.ArrayList<>();
java.util.Map<String, Integer> counts = new java.util.HashMap<>();
```

The compiler infers `String` from the target variables of `Box<String>` and `List<String>`, as well as the pair `String,Integer` from `Map<String,Integer>`.

**Do not confuse diamond with a raw type:**

```java
java.util.List<String> good = new java.util.ArrayList<>(); // Generic, type-safe

// java.util.List<String> bad = new java.util.ArrayList();
// The form without <> is a raw type: it can generate an unchecked warning.
```

If `var` is used when the right-hand side does not provide enough type constraints, the inferred result may be too broad:

```java
var values = new java.util.ArrayList<>();       // ArrayList<Object>
var names = new java.util.ArrayList<String>(); // ArrayList<String>
java.util.List<String> moreNames = new java.util.ArrayList<>();
```

Use an explicit target type when the API needs to guarantee that elements are `String` or another specific type.

## 4. Generic Interface: Declaring Implementation-Independent Contracts

A generic interface places its type parameters after the interface name. Implementing classes must fulfill the contract with the corresponding types.

### 4.1. Generic Functional Interface

```java
@FunctionalInterface
interface Converter<I, O> {
    O convert(I input);
}

class ConverterExample {
    public static void main(String[] args) {
        Converter<String, Integer> parse = Integer::parseInt;
        Converter<Integer, String> label = n -> "Value: " + n;

        Integer number = parse.convert("27");
        String output = label.convert(number);

        System.out.println(output); // Value: 27
    }
}
```

`I` is the input type and `O` is the output type. The same `Converter<I,O>` declaration works with different pairs of types. A lambda or method reference is checked against the concrete functional interface type at the assignment site.

### 4.2. Interface with Multiple Type Roles and Implementing Class

Example of a data store keyed by a key type and an entity type:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

interface Repository<ID, E> {
    Optional<E> findById(ID id);
    void save(ID id, E entity);
}

final class InMemoryRepository<ID, E> implements Repository<ID, E> {
    private final Map<ID, E> values = new HashMap<>();

    @Override
    public Optional<E> findById(ID id) {
        return Optional.ofNullable(values.get(id));
    }

    @Override
    public void save(ID id, E entity) {
        values.put(
                Objects.requireNonNull(id, "id"),
                Objects.requireNonNull(entity, "entity")
        );
    }
}

record Book(String isbn, String title) {
}

class RepositoryExample {
    public static void main(String[] args) {
        Repository<String, Book> books = new InMemoryRepository<>();

        books.save("978-000", new Book("978-000", "Java 27"));
        Book book = books.findById("978-000").orElseThrow();

        System.out.println(book.title()); // Java 27
    }
}
```

Key points to remember:

- `Repository<ID,E>` represents a general contract; it does not need to know the concrete key/entity types.
- `InMemoryRepository<ID,E>` preserves the type parameters when doing `implements Repository<ID,E>`.
- `Repository<String,Book>` fixes the key type to `String` and the entity type to `Book`, so calling `save(27, book)` is invalid.
- `Optional<E>` clearly expresses the case where an entity is not found without forcing the caller to assume a value is always present. This example only illustrates the type system; `HashMap` does not inherently guarantee thread safety.

A class can also choose concrete type arguments at implementation time, for example `class StringConverter implements Converter<Integer,String>`. If it continues to use a type parameter `T`, the class must declare `<T>` itself; it does not automatically inherit type parameters from the interface.

### 4.3. Generic Interfaces Can Also Have Generic Methods

A method on an interface can declare a type parameter **independent** of the interface's type parameters:

```java
import java.util.Optional;
import java.util.function.Function;

interface ReadableStore<ID, E> {
    Optional<E> findById(ID id);

    default <R> Optional<R> findMapped(
            ID id, Function<? super E, ? extends R> mapper) {
        return findById(id).map(mapper);
    }
}
```

Here `ID` and `E` belong to the interface, whereas `R` belongs only to the `findMapped` method. For example, with `ReadableStore<String,Book>`, a caller can obtain an `Optional<String>` by mapping the `Book` entity to its title, or an `Optional<Integer>` by mapping it to the title length.

## 5. Generic Methods: Where to Place Type Parameters?

A method is generic when **the method itself** declares at least one type parameter. The `<T>` part appears before the **return type**:

```java
import java.util.List;

final class GenericMethods {
    private GenericMethods() {
    }

    static <T> T firstOrDefault(List<T> items, T fallback) {
        return items.isEmpty() ? fallback : items.get(0);
    }

    static <T> List<T> singleton(T item) {
        return List.of(item);
    }
}
```

When calling:

```java
String first = GenericMethods.firstOrDefault(
        java.util.List.of("A", "B"), "(empty)");

Integer number = GenericMethods.firstOrDefault(
        java.util.List.of(10, 20), -1);

java.util.List<String> one = GenericMethods.singleton("Java");
```

In `firstOrDefault`, the type parameter `T` links the type relationship among the list elements, the fallback value, and the return value. Writing it to return `Object` instead of `T` would fail to preserve this contract.

**Easily confused syntax:**

```java
static <T> T identity(T input) { return input; } // Generic method

// static T identity(T input) { return input; }
// Error if the method is in a class that does not declare T and the method itself also does not declare <T>.
```

### 5.1. A Generic Method Does Not Have to Be in a Generic Class

A non-generic class like `GenericMethods` can still have multiple generic methods. Conversely, a method inside a generic class is not necessarily a generic method:

```java
class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    T get() {                  // Uses the class's T; the method itself is not generic
        return value;
    }

    <R> R convert(java.util.function.Function<? super T, ? extends R> fn) {
        return fn.apply(value); // R is declared by the method itself
    }

    static <U> Holder<U> of(U value) {
        return new Holder<>(value);
    }
}
```

`get()` returns `T` declared by the class. `convert` has its own `R`, and `of` has its own `U`. **A static method cannot use the instance-level type parameter `T` of a generic class**; to be generic, a static method must declare its own type parameter.

### 5.2. Explicit Type Arguments and Type Inference

Usually, the compiler infers the type argument when calling a method:

```java
String text = GenericMethods.firstOrDefault(
        java.util.List.of("first", "second"), "unknown");
```

You can specify the type argument explicitly when needed:

```java
String text = GenericMethods.<String>firstOrDefault(
        java.util.List.of("first"), "unknown");

java.util.List<String> words = GenericMethods.<String>singleton("Java");
```

`<String>` in the call is a **type argument**, not a new type parameter declaration. Type inference examines the method parameters, argument expressions, and in appropriate situations the target type. You should not assume the compiler will always infer the exact type you want when the arguments provide too little information; supply an explicit variable/target type declaration or explicit type arguments when needed.

For example, `List.of()` has no elements and thus lacks type evidence from its contents:

```java
java.util.List<String> strings = java.util.List.of();
var noElements = java.util.List.of(); // Inferred as List<Object> if there is no target type
```

### 5.3. Generic Constructors Are a Related Concept

A constructor can also have its own type parameters separate from the class. It is not a method, but the type declaration syntax is similar:

```java
final class Tagged<T> {
    private final String label;
    private final T value;

    <S extends CharSequence> Tagged(S label, T value) {
        this.label = java.util.Objects.requireNonNull(label).toString();
        this.value = value;
    }

    T value() {
        return value;
    }

    String label() {
        return label;
    }
}

class TaggedExample {
    public static void main(String[] args) {
        Tagged<Integer> tagged = new Tagged<>("requests", 27);
        System.out.println(tagged.label() + " = " + tagged.value());
    }
}
```

In the example, `T` belongs to the class while `S` belongs to the constructor. The compiler infers `S` as `String` from the argument `"requests"`. For a non-generic constructor, there is no need to declare `<S>`.

## 6. Type Bounds: Restricting Accepted Types

By default, a type parameter has an upper bound of `Object`. If an algorithm needs to call a method of a specific interface or class, declare a bound:

```java
final class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    double asDouble() {
        return value.doubleValue();
    }
}

NumericBox<Integer> count = new NumericBox<>(27);
NumericBox<java.math.BigDecimal> amount =
        new NumericBox<>(new java.math.BigDecimal("27.5"));

// NumericBox<String> invalid = new NumericBox<>("27");
// Error: String does not extend Number.
```

`<T extends Number>` restricts `T` to subtypes of `Number`. Therefore `doubleValue()` is valid in the class body. For interfaces as well, use the keyword **`extends`**, not `implements`, in a type parameter bound.

### 6.1. Multiple Bounds with the `&` Symbol

```java
import java.math.BigDecimal;

final class Numbers {
    static <T extends Number & Comparable<T>> T larger(T left, T right) {
        return left.compareTo(right) >= 0 ? left : right;
    }
}

Integer greaterInt = Numbers.larger(10, 27);
BigDecimal greaterAmount = Numbers.larger(
        new BigDecimal("15.25"),
        new BigDecimal("27.50")
);
```

Explanation:

- `Number` is a class bound and must come before interface bounds.
- `Comparable<T>` is an interface bound, allowing `compareTo` to be called on type `T`.
- When there are multiple interfaces, use `T extends SomeClass & FirstInterface & SecondInterface` (provided the bounds are valid).
- There can be **at most one class bound**, in the first position. A set of bounds may consist solely of interfaces, for example `T extends CharSequence & Comparable<T>`.
- The `<T extends A & B>` part is an **intersection bound**; it is not the bitwise `&` operator of expressions.

### 6.2. Bounds Referencing Another Type Parameter

Bounds can also depend on previously declared type parameters:

```java
interface Entity<ID> {
    ID id();
}

final class EntityCache<ID, E extends Entity<ID>> {
    private final java.util.Map<ID, E> entries =
            new java.util.HashMap<>();

    void put(E entity) {
        entries.put(entity.id(), entity);
    }

    E find(ID id) {
        return entries.get(id);
    }
}
```

`E extends Entity<ID>` guarantees that every entity has an `id()` method returning the exact type `ID`. This relationship is part of the API contract, not merely a documentation note.

For types participating in complex relationships, use bounds that express the exact required capability and avoid overly specific constraints that reduce reusability. When only reading, writing, or comparing is needed, choose the corresponding abstraction rather than forcing callers to depend on an implementation class.

## 7. Type Relationships: Invariance and Wildcards

Generic parameterizations are **not automatically covariant**. Even though `Integer extends Number`, `List<Integer>` is **not** a subtype of `List<Number>`:

```java
java.util.List<Integer> integers = java.util.List.of(1, 2, 3);

// java.util.List<Number> numbers = integers; // Compile error
java.util.List<? extends Number> numbers = integers; // Valid
```

Why is this rule needed? If `List<Integer>` were treated as `List<Number>`, other code could add a `Double` into a list that actually holds only `Integer`. The compiler prevents this loss of type safety.

However, `ArrayList<Integer>` is still a subtype of `List<Integer>`: generic invariance applies to **changing the type argument** (`Integer` to `Number`), and does not negate inheritance relationships between collection classes/interfaces with the same type argument.

### 7.1. `? extends T` for Reading, `? super T` for Writing

Wildcards allow an API to express variance at the **use site** (*use-site variance*):

```java
import java.util.List;

final class NumberOperations {
    static double sum(List<? extends Number> numbers) {
        double result = 0;
        for (Number number : numbers) {
            result += number.doubleValue();
        }
        return result;
    }

    static void addDefaults(List<? super Integer> destination) {
        destination.add(1);
        destination.add(2);
    }
}
```

Trying it out:

```java
List<Integer> integers = List.of(3, 5, 7);
double total = NumberOperations.sum(integers); // 15.0

List<Number> values = new java.util.ArrayList<>();
NumberOperations.addDefaults(values);         // Integer can be added
```

- `List<? extends Number>`: elements have some type that is a subtype of `Number`. They can be read as `Number`; generally, you **cannot add** an arbitrary `Integer` or `Double` (an exception is adding `null`).
- `List<? super Integer>`: elements are declared with some type that is a supertype of `Integer`. You can add `Integer`; when reading in a general type-safe way, the retrieved type is only guaranteed to be `Object`.
- `List<?>`: the concrete type argument is unknown; reading yields `Object`, and you cannot safely add any element other than `null`.

Common mnemonic rule: **PECS** (*Producer Extends, Consumer Super*). If an API only consumes data from a collection, prefer `? extends T`; if it only writes values of type `T` into it, prefer `? super T`. When you need to both read exact `T` and write `T`, `List<T>` is usually more appropriate.

In Java, wildcards are only used as **type arguments** at use sites, such as `List<? extends Number>`. You cannot declare a type parameter by writing `class Box<?>`.

### 7.2. Choosing a Type Parameter or a Wildcard?

Use a **type parameter** when you need to give a name to relate multiple type positions:

```java
static <T> T firstOrDefault(java.util.List<T> list, T fallback) {
    return list.isEmpty() ? fallback : list.get(0);
}
```

Use a **wildcard** when you only want to accept a family of types without needing to retain a type variable name:

```java
static int countAll(java.util.Collection<?> items) {
    return items.size();
}
```

Choosing a wildcard does not replace declaring a type relationship between input and output. If a method returns the exact type from a parameter, a generic method with `<T>` usually expresses the contract better than returning `Object`.

## 8. Type Erasure and Limitations to Know

Generics in Java 27 remain based on **type erasure** (JLS §4.6). Simply put, at compile time the compiler checks generic constraints; when generating bytecode, type parameters are mapped to the erasure of their corresponding bound (by default `Object`).

For example, here is a conceptual model to understand erasure, **not source code that a developer has to write manually**:

```text
class Holder<T> { T value; }                 --> field has erasure Object
class NumericBox<T extends Number> { T v; }  --> field has erasure Number
ArrayList<String>                             --> runtime class java.util.ArrayList
ArrayList<Integer>                            --> runtime class java.util.ArrayList
```

Consequences:

1. There is no separate runtime class for each of `Box<String>` and `Box<Integer>` solely because their type arguments differ.
2. You cannot write `new T()` or `T.class` to instantiate/access the runtime class of a type parameter. If you need to create instances, pass a factory such as `Supplier<? extends T>` or a clearly defined object-creation mechanism.
3. You cannot use `instanceof List<String>` to check an exact type argument at runtime; `instanceof List<?>` is valid.
4. You cannot directly create an array with a non-*reifiable* component type such as `new List<String>[10]` or `new T[10]`. Usually `List<List<String>>` or an appropriate collection is used instead of a generic array.
5. You cannot overload two methods that differ only by `List<String>` and `List<Integer>` because after erasure they have conflicting signatures.
6. Generic information may still exist in declaration signatures for reflection or analysis tools to read; that does **not** make `List<String>` and `List<Integer>` two different runtime classes.

Checking properly when element types are unknown at runtime:

```java
Object candidate = java.util.List.of("Java", "27");

if (candidate instanceof java.util.List<?> list) {
    System.out.println(list.size()); // 2
    Object first = list.get(0);
    System.out.println(first);       // Java
}
```

If the program needs to check each element, inspect each value individually with pattern matching or business logic, rather than trying to cast the entire collection to `List<String>` without proof.

### Raw Types Are No Longer a Recommended Choice for New APIs

A raw type is the use of a generic type without providing type arguments (for example, writing `List` instead of `List<String>`). This mechanism still exists to preserve compatibility with legacy code, but it bypasses many type checks and typically produces **unchecked warnings**.

**In new Java 27 code, declare full type arguments or appropriate wildcards**, such as `List<String>`, `List<?>`, `Map<String,Integer>`, and avoid using raw types just to make compile errors disappear. Do not use `@SuppressWarnings("unchecked")` out of habit; when integrating with libraries lacking type information, isolate the unchecked conversion, verify safety conditions, and restrict suppression to the smallest possible scope.

## 9. Common Errors and How to Fix Them

| Symptom | Cause | Solution |
| --- | --- | --- |
| `Box<int>` does not compile | Primitives are not valid type arguments in standard Java 27 generics | Use `Box<Integer>`, with boxing/unboxing as needed |
| `static T current;` inside `class Box<T>` fails | Static members do not have a specific instance type parameter `T` | Use a static generic method with its own type parameter, or place state at the instance level |
| `T value = new T();` fails | Type erasure does not provide a constructor for `T` at runtime | Pass a `Supplier<? extends T>`/factory or an already created instance |
| Assigning `List<Integer>` to `List<Number>` fails | Generic type arguments are invariant | Use `List<? extends Number>` when reading, or design the API with appropriate wildcards |
| Calling `compareTo` on an unbounded `T` | `T` by default only guarantees `Object` behavior | Declare `T extends Comparable<? super T>` when needed |
| Bound order `T extends Runnable & Number` fails | If there is a class bound, the class must come before interfaces | Write `T extends Number & Runnable` when the type truly has both characteristics |
| Method `T copy(T x)` does not recognize `T` in a non-generic class | The method has not declared a type parameter | Write `<T> T copy(T x)` |
| Two overloads taking `List<String>` and `List<Integer>` report `name clash` | Both signatures collide after erasure | Use different method names or design different input contracts |
| `instanceof List<String>` or `new T[10]` reports an error | The type argument is not reifiable at runtime | Check `List<?>`, and use collections instead of generic arrays |
| Receiving an `unchecked warning` from using a bare `List` | Raw types bypass generic constraints | Replace with type arguments/wildcards and remove unverified casts |
| `var items = new ArrayList<>()` gives an unwanted result | Missing target type; compiler infers `Object` | Declare `List<String> items = new ArrayList<>()` when a specific element type is needed |

Do not resolve generics errors by casting to `Object` or defaulting to raw types. An error usually indicates that the API's type relationships have not yet been designed or expressed properly.

## 10. Practice: Designing a Generic API

Problem: we need a method that gets the first element in a list, uses a fallback value when the list is empty, and preserves the exact result type.

An approach with limited safety:

```java
static Object firstOrDefault(
        java.util.List<?> items, Object fallback) {
    return items.isEmpty() ? fallback : items.get(0);
}
```

The caller must handle `Object` and can pass a fallback incompatible with the elements. The generic form expresses the relationship more clearly:

```java
static <T> T firstOrDefault(
        java.util.List<T> items, T fallback) {
    return items.isEmpty() ? fallback : items.get(0);
}

String name = firstOrDefault(java.util.List.of("Lan", "Mai"), "(none)");
Integer score = firstOrDefault(java.util.List.of(27, 25), 0);
```

Note: if arguments of different types are passed without a specific target type, the compiler may sometimes still infer a common supertype like `Object` for `T`. Declare an explicit target type and keep type arguments consistent to protect domain meaning.

Rules to apply when developing projects:

1. **Place the type parameter at the right level:** if instance state must hold the same type, declare it on the class/interface; if only a single operation needs a type variable, declare it on the method.
2. **Use the smallest useful bounds:** constrain only the capabilities genuinely needed, such as `Comparable<? super T>` when comparing or `Number` when processing numbers.
3. **Express input–output relationships:** use the same `T` when the result has the same type as the argument; use `<R>` when there is a transformation step to another type.
4. **Prefer interfaces in public APIs:** let callers depend on `List<T>`/`Collection<T>` or domain interfaces rather than forcing them to use a concrete implementation class.
5. **Choose wildcards according to data flow:** `? extends T` to read; `? super T` to write; consider `T` when both directions must be linked exactly.
6. **Do not use raw types to bypass the compiler:** fix invalid constraints or build a clearly checked adapter at the boundary with legacy code.
7. **Choose clear names:** `K,V` is usually sufficient for a key–value map, but `ID,ENTITY` can be easier to read in a repository.
8. **Distinguish compile-time from runtime:** when runtime metadata is needed, explicitly pass a type token or factory; do not expect erasure to preserve every type argument on every object.
9. **Keep examples and configuration current:** Java 27 supports generic classes/interfaces/methods, generic records, lambdas, the diamond operator, and type inference without requiring `--enable-preview`.

## Official References

- [Java Language Specification — Java SE 27, §4.4 Type Variables](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.4) — type parameters, bounds, and type scope.
- [Java Language Specification — Java SE 27, §4.5 Parameterized Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.5) — type arguments and parameterized types.
- [Java Language Specification — Java SE 27, §4.6 Type Erasure](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.6) — compile-time type erasure mechanism.
- [Java Language Specification — Java SE 27, §8.1.2 Generic Classes and Type Parameters](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.1.2) — generic classes and type parameter declarations.
- [Java Language Specification — Java SE 27, §8.4.4 Generic Methods](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.4) — generic methods and type parameter scope.
- [Java Language Specification — Java SE 27, §8.8.4 Generic Constructors](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8.4) — constructors with their own type parameters.
- [Java Language Specification — Java SE 27, §9.1.2 Generic Interfaces and Type Parameters](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.1.2) — generic interfaces.
- [Java Language Specification — Java SE 27, Chapter 18 Type Inference](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-18.html) — type inference rules from arguments and context.
