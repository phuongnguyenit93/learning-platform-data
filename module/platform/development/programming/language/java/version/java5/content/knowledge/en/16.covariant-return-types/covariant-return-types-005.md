# Combining Covariant Return Types with Interfaces

## 1. Context and objectives

**Covariant return types** allow an overriding (*override*) method to return a **more specific reference type** than the return type declared in the original method. Java has supported this capability since Java 5, and it remains especially useful when a class implements an `interface`, when interfaces have inheritance relationships, or when building object-oriented APIs in modern Java.

Suppose an interface only promises to return an `Animal`. A class specialized for dogs can implement that interface with a method returning `Dog`, provided `Dog` is a subtype of `Animal`. Users of the interface still receive an `Animal` according to the contract; users of the concrete class can receive `Dog` directly without casting.

By the end of this lesson, you should be able to:

- Understand the valid overriding conditions when changing the return type of an interface method.
- Distinguish the **return type seen at compile time** from the **object returned at runtime**.
- Combine multiple interfaces that have methods with the same name and parameter list but different return types.
- Recognize limitations with primitive types, invariant generics (`List<Dog>` and `List<Animal>`), and unresolvable conflicts.
- Understand the role of compiler-generated *bridge methods* for JVM compatibility.

## 2. Foundational rules when implementing an interface

Consider the declarations:

```java
interface Animal {
    String sound();
}

final class Dog implements Animal {
    @Override
    public String sound() {
        return "gâu";
    }

    public void bark() {
        System.out.println("Woof!");
    }
}

interface AnimalFactory {
    Animal create();
}
```

The implementing class can return `Dog`:

```java
final class DefaultDogFactory implements AnimalFactory {
    @Override
    public Dog create() {
        return new Dog();
    }
}
```

`DefaultDogFactory.create()` validly **overrides** `AnimalFactory.create()` because:

1. Both methods share the name `create` and have no parameters; they have matching signatures for overriding.
2. Type `Dog` implements `Animal`, so `Dog` is a subtype of `Animal`.
3. The implementing method is `public`, satisfying the access level of the interface method.

The replacement return type must satisfy Java's *return-type-substitutability* rule. For ordinary reference types, the key requirement is that the new return type must be a subtype of the old return type (or that same type). This is a condition about **type relationships**, not a requirement that two classes have similar names or the same data structure.

### Relationship diagram

```text
Animal <---------------- Dog implements Animal
  ^                              ^
  | returns                      | returns
AnimalFactory.create()    DefaultDogFactory.create()
    : Animal                      : Dog
          \_______ override _______/
```

In the example above, there is no need to declare two `create()` methods with two different return types in the implementing class. **A single `public Dog create()` method satisfies the contract to return `Animal`.**

## 3. Self-contained example: one class implementing two interfaces

A more practical case is two interfaces both providing access to an object but at different levels of specificity. Put the following code in `CovariantInterfaceDemo.java`:

```java
public class CovariantInterfaceDemo {

    interface Animal {
        String sound();
    }

    static final class Dog implements Animal {
        @Override
        public String sound() {
            return "gâu";
        }

        public void bark() {
            System.out.println("Woof!");
        }
    }

    interface AnimalFactory {
        Animal create();
    }

    interface DogFactory {
        Dog create();
    }

    static final class Factory implements AnimalFactory, DogFactory {
        @Override
        public Dog create() {
            return new Dog();
        }
    }

    public static void main(String[] args) {
        Factory concreteFactory = new Factory();
        Dog directDog = concreteFactory.create();
        directDog.bark(); // Woof!

        AnimalFactory generalFactory = concreteFactory;
        Animal animal = generalFactory.create();
        System.out.println(animal.sound()); // gâu

        DogFactory specificFactory = concreteFactory;
        Dog dog = specificFactory.create();
        dog.bark(); // Woof!
    }
}
```

Here, `AnimalFactory` and `DogFactory` are **two independent interfaces** that declare a `create()` method with the same parameter list. The `Factory` class uses **one implementation** returning `Dog` to satisfy both: `Dog` is both the exact return type required by `DogFactory` and an acceptable subtype for `AnimalFactory`.

All three `create()` calls in the example create a `Dog` object at runtime. However, the type of the **method invocation expression** depends on the **reference type at the call site**:

| Variable holding factory | Expression type of `create()` at compile time | Can `bark()` be called directly? |
| --- | --- | --- |
| `Factory concreteFactory` | `Dog` | Yes. |
| `AnimalFactory generalFactory` | `Animal` | No; `Animal` only declares `sound()`. |
| `DogFactory specificFactory` | `Dog` | Yes. |

The compiler relies on the contract of the reference type; the JVM performs **dynamic dispatch** to select the implementation corresponding to the `Factory` object. Covariant return types do not turn every `AnimalFactory` reference into a `DogFactory`-typed reference.

The following example is invalid at compile time:

```java
AnimalFactory factory = new Factory();
// Dog dog = factory.create(); // Lỗi: biểu thức có kiểu Animal
Animal animal = factory.create(); // Hợp lệ
```

The declarations `AnimalFactory`, `Dog`, and `Factory` in that short snippet are the types defined in the complete example. If you want to access `Dog`-specific features, obtain `DogFactory` or `Factory` through an appropriately typed API. Casting the result from `Animal` to `Dog` is safe only when you can actually verify the object's runtime type.

## 4. Subinterface narrowing a superinterface's return type

Not only implementing classes, an **interface extending another interface** can also redeclare a method with a more specific return type:

```java
interface Document {
    String text();
}

final class PdfDocument implements Document {
    @Override
    public String text() {
        return "Nội dung PDF";
    }

    public int pageCount() {
        return 3;
    }
}

interface DocumentLoader {
    Document load();
}

interface PdfLoader extends DocumentLoader {
    @Override
    PdfDocument load();
}

final class LocalPdfLoader implements PdfLoader {
    @Override
    public PdfDocument load() {
        return new PdfDocument();
    }
}
```

`PdfLoader` inherits the contract of `DocumentLoader`, while making a stronger promise that the result of `load()` is `PdfDocument`. A `LocalPdfLoader` implementation satisfies both contract levels. This is useful when building **specialized interfaces** while still allowing objects to be passed through a general API.

```java
PdfLoader pdfLoader = new LocalPdfLoader();
int pages = pdfLoader.load().pageCount(); // 3

DocumentLoader genericLoader = pdfLoader;
String content = genericLoader.load().text(); // "Nội dung PDF"
```

In this design, consider the scope of the interface's commitment: only declare `PdfDocument` when implementers **can genuinely always return an object satisfying that type**. A more specific return type is also part of the API that clients may rely on.

## 5. Multiple interfaces with different return types

When two interfaces have methods with the same signature, you must check whether **there is a return type that satisfies both**.

### 5.1. Two return types with a parent-child relationship

```java
interface NumberSource {
    Number get();
}

interface IntegerSource {
    Integer get();
}

final class FixedSource implements NumberSource, IntegerSource {
    @Override
    public Integer get() {
        return 42;
    }
}
```

`Integer` is a subtype of `Number`, so `Integer get()` is a valid implementation of both interfaces. No separate overload returning `Number` is needed.

### 5.2. Two return types that are unrelated interfaces directly

The return types do not necessarily need an inheritance relationship with each other. As long as there is **a concrete type** that is a subtype of both, one method can satisfy both contracts:

```java
import java.io.Serializable;

interface TextSupplier {
    CharSequence value();
}

interface SerializableSupplier {
    Serializable value();
}

final class MessageSupplier
        implements TextSupplier, SerializableSupplier {
    @Override
    public String value() {
        return "hello";
    }
}
```

`String` implements both `CharSequence` and `Serializable`, so `String value()` is accepted. This is a case showing that what needs to be checked is whether **the concrete return type satisfies all contracts**, not just whether the two original return types are parent and child.

### 5.3. Two return types that cannot substitute for each other

```java
interface StringSource {
    String read();
}

interface IntegerSource {
    Integer read();
}

// Không biên dịch:
// final class InvalidSource implements StringSource, IntegerSource {
//     @Override
//     public String read() { return "data"; }
// }
```

`String` is not a subtype of `Integer` and vice versa; both are `final` classes, so no common subclass exists to return. Therefore, one class cannot simultaneously satisfy both `read()` contracts as above.

You cannot fix this by declaring an additional `Integer read()` method in the same class:

```java
// Cũng không biên dịch vì Java không overload chỉ theo kiểu trả về:
// String read() { return "x"; }
// Integer read() { return 1; }
```

When two APIs have incompatible return contracts, change the design: differentiate method names, use separate adapters, or build clearer abstractions instead of trying to force return types to satisfy syntax.

## 6. Combining with generics: beware of invariance

Generics also appeared in Java 5, yet **generic types with different type arguments do not automatically have a parent-child relationship**.

Consider `Dog implements Animal`:

```java
import java.util.List;

interface AnimalCatalog {
    List<Animal> findAll();
}

// Không biên dịch:
// final class DogCatalog implements AnimalCatalog {
//     @Override
//     public List<Dog> findAll() {
//         return List.of(new Dog());
//     }
// }
```

Reason: `List<Dog>` is **not** a subtype of `List<Animal>`. If such substitution were permitted, code holding a `List<Animal>` could add another `Cat` to a list intended only for `Dog`s, breaking type safety.

Do not deduce from `Dog <: Animal` that `List<Dog> <: List<Animal>`. That is the difference between **covariant return** and **invariance of generic type arguments**.

### Using wildcards when the contract only needs to read from a collection

If the returned operation is simply providing `Animal` objects for reading, the interface can declare:

```java
import java.util.List;

interface ReadOnlyAnimalCatalog {
    List<? extends Animal> findAll();
}

final class DogCatalog implements ReadOnlyAnimalCatalog {
    @Override
    public List<Dog> findAll() {
        return List.of(new Dog());
    }
}
```

`List<Dog>` is a subtype of `List<? extends Animal>` under Java's type system, so this override is valid. Clients can iterate over elements as `Animal`:

```java
ReadOnlyAnimalCatalog catalog = new DogCatalog();
for (Animal animal : catalog.findAll()) {
    System.out.println(animal.sound());
}
```

Note that `List<? extends Animal>` **does not guarantee the list itself is immutable**; it only restricts what elements can be added via a wildcard reference (except `null`). `List.of(...)` used in the example returns an unmodifiable list; this is an API from Java 9, fitting modern Java style.

### Interface type parameters and covariant return types

```java
interface Provider<T> {
    T get();
}

final class DogProvider implements Provider<Animal> {
    @Override
    public Dog get() {
        return new Dog();
    }
}
```

In `Provider<Animal>`, `get()` has a contract return type of `Animal`. `DogProvider.get()` can still return `Dog`. Generics establish the constraint on `T`, while covariance lets the implementing class narrow from the effective type `Animal` down to `Dog`.

## 7. Interface default methods and covariant return types

Modern interfaces can declare `default` methods with a body. An implementing class can still override that method with a more specific return type:

```java
interface LabelProvider {
    default CharSequence label() {
        return "unknown";
    }
}

final class ProductLabel implements LabelProvider {
    @Override
    public String label() {
        return "product-001";
    }
}
```

`String` implements `CharSequence`, so the override is valid. When called via a `LabelProvider` reference, the expression type is `CharSequence`; when called via `ProductLabel`, the expression type is `String`.

If two interfaces provide **two default methods** with the same signature, the implementing class must resolve the default-method conflict according to Java rules; having compatible return types **does not automatically decide which default body to use**. A class can override with a single method having a valid return type and define the behavior itself:

```java
interface BaseText {
    default CharSequence text() {
        return "base";
    }
}

interface SpecificText {
    default String text() {
        return "specific";
    }
}

final class CombinedText implements BaseText, SpecificText {
    @Override
    public String text() {
        return "combined";
    }
}
```

`CombinedText.text()` returns `String` and overrides both default methods; the concrete body is clearly defined. Overriding rules for **instance methods** apply here. `static` methods in interfaces are not overridden by the same mechanism.

## 8. Why might the JVM need a bridge method?

In Java, method invocations at the bytecode level are bound to a method's type descriptor. When an overriding method's return type differs from the type declared in the interface, or when generics undergo type erasure, the compiler may generate a **bridge method** to preserve polymorphism and binary compatibility.

Example:

```java
interface ResultSource {
    Object result();
}

final class StringSource implements ResultSource {
    @Override
    public String result() {
        return "done";
    }
}
```

In the Java source model, `StringSource` only declares one method `String result()`. The compiler may generate an additional synthetic method with the appropriate JVM signature for `Object result()`, forwarding to the implementation returning `String`. Developers **do not write** this bridge method manually.

When building a reflection tool that scans `getDeclaredMethods()`, you will sometimes encounter both developer-declared methods and synthetic methods:

```java
for (java.lang.reflect.Method method
        : StringSource.class.getDeclaredMethods()) {
    if (method.isBridge() || method.isSynthetic()) {
        continue; // Ví dụ: bỏ qua phương thức do compiler sinh
    }
    System.out.println(method.getName());
}
```

Not every override case requires a bridge method. Use `Method.isBridge()` and `isSynthetic()` when your tool needs to distinguish source API methods from compiler implementation details, rather than inferring naively from method names.

## 9. Limitations and common mistakes

| Scenario | Result | Explanation |
| --- | --- | --- |
| Interface returns `Animal`, implementing class returns `Dog extends/implements Animal` | Valid. | Reference return type is narrowed. |
| Interface returns `Dog`, implementing class returns `Animal` | Compile error. | Return type is widened and fails to satisfy the specific contract. |
| Interface returns `int`, implementing class returns `long` | Compile error. | Primitive types do not support covariance like reference types. |
| Interface returns `void`, implementing class returns `Dog` | Compile error. | Cannot replace `void` with a value-returning type. |
| Interface returns `List<Animal>`, implementing class returns `List<Dog>` | Compile error. | Generics are invariant; no subtype relationship exists between those two types. |
| Interface returns `List<? extends Animal>`, implementing class returns `List<Dog>` | Valid. | Wildcard allows the needed subtype relationship. |
| Two interfaces return `String` and `Integer` for the same signature | Cannot be implemented together by one class under that signature. | No single return type fits both. |
| Class implements interface method as `protected` | Compile error. | A `public` interface method requires the implementation to remain `public`. |
| Overriding method changes parameter list and keeps `@Override` | Compile error if it fails to override a base method. | This changes the signature, not just the return type. |
| Overriding method widens the set of checked exceptions | May fail to compile. | Return-type covariance does not exempt `throws` constraints when overriding. |

### Covariant return types guarantee nothing beyond type relationships

- **Does not guarantee non-null:** a method declared as `Dog create()` can still return `null` unless a separate contract forbids it.
- **Does not change the interface type on the caller side:** a variable of type `AnimalFactory` still sees `create()` returning `Animal`.
- **Not overloading by return type:** you cannot declare two methods with the same name and parameters differing only in return type in the same class.
- **Does not automatically convert generic collections:** `List<Dog>` does not become `List<Animal>` merely because `Dog` is a subtype of `Animal`.

## 10. Design and verification guidelines

When needing to combine interfaces with covariant return types in an API, apply the following workflow:

1. **Define the interface's minimal contract.** For example, all factories return `Animal`, while only specialized factories need to promise `Dog`.
2. **Check return-type subtype relationships.** With two independent interfaces, pick a return type satisfying both; if none exists, adjust method names or API structure.
3. **Use `@Override` and the proper `public` scope.** The compiler will verify that the implementing method genuinely overrides validly.
4. **Separate general and specialized access.** Clients working with `AnimalFactory` should only depend on what `Animal` provides; clients needing `Dog` can use `DogFactory`.
5. **Review generics and wildcards.** Pay special attention when return types are `List<T>`, `Map<K,V>`, `Optional<T>`, or parameterized structures.
6. **Account for bridge methods if writing reflection tools.** Ignore or handle bridge methods separately according to the tool's purpose, avoiding treating them as independent business APIs.

A design may be valid at the language level yet still be too specific for future requirements. When choosing the return type of a public interface, balance **the precision clients need** against **the capabilities of implementations**. Use covariance to support specialization, not to force other implementations to return a type they cannot provide.

## 11. Check-your-understanding exercises

**Question 1.** Are `interface A { Number get(); }` and `class B implements A { public Integer get() { return 1; } }` valid?

**Answer:** Yes. `Integer` is a subtype of `Number`. `B.get()` is a valid override, and `B` only needs one implementing method.

**Question 2.** If `A a = new B();`, does the expression `a.get()` have type `Integer` or `Number` at compile time?

**Answer:** `Number`, according to the declaration of `A`. At runtime, the implementation in `B` returns an `Integer` object; dynamic dispatch does not change the expression's static type.

**Question 3.** Why does `List<Dog> findAll()` not validly override `List<Animal> findAll()` even though `Dog` implements `Animal`?

**Answer:** Because Java generics are invariant. `List<Dog>` is not a subtype of `List<Animal>`. If suitable for a read-only purpose, the interface can return `List<? extends Animal>`.

**Question 4.** Can a class implement two interfaces with `CharSequence value()` and `Serializable value()` using a single method `String value()`?

**Answer:** Yes. `String` implements both `CharSequence` and `Serializable`, so it satisfies both contracts.

**Question 5.** Why cannot a class implement both `String read()` and `Integer read()` from two interfaces using two `read()` methods with different return types?

**Answer:** Java does not allow overloading differing only in return type; there is no single concrete return type compatible with both unrelated `final` classes.

**Question 6.** An interface declares `default CharSequence label()`. Can an implementing class override it as `public String label()`?

**Answer:** Yes, because `String` is a subtype of `CharSequence`. A `default` method is still an instance method that can be overridden.

**Question 7.** Reflection lists two no-argument methods named `result` on a class with a covariant override. Is it certain that the developer wrote two methods?

**Answer:** No. The compiler may generate a bridge method. Check `Method.isBridge()` and `Method.isSynthetic()` before treating them as two independent business members.

## Key Takeaways

Covariant return types allow an implementing class or subinterface to **narrow a reference return type** in an overriding method while still adhering to the parent interface's contract. One implementation returning `Dog` can satisfy an interface returning `Animal` and an interface returning `Dog`, yet clients calling through the general interface still see the general return type at compile time. Distinguish this covariance from **generic invariance** and always check cases where multiple interfaces share the same signature. This is a foundation from Java 5 that remains practical when designing APIs, using `@Override`, wildcards, and reflection in modern Java.

### References

- [Java Language Specification, section 8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): return-type-substitutability rules and method return types.
- [Java Language Specification, section 8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): requirements for overriding methods.
- [Java Language Specification, section 9.4.1 — Inheritance and Overriding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1): interface methods and inheritance relationships.
- [Java SE API — `java.lang.reflect.Method.isBridge()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#isBridge()): identifying compiler-generated bridge methods.
