# Subtyping Relationships in Method Return Types

## 1. Why do covariant return types matter?

An API often returns an abstract type so that other parts of the system do not depend on concrete implementation classes. For instance, a method in a superclass promises to return an `Animal`; a subclass specialized for dogs can return a `Dog`, because every `Dog` is an `Animal`.

Since **Java 5**, Java allows the return type of an overriding (`override`) method to be **narrowed along the subtyping relationship** when using reference types. This mechanism is called a **covariant return type**. It is still used in modern Java to design factories, object builders, type-hierarchical APIs, libraries, and frameworks.

Example:

```java
class Animal {
    String sound() {
        return "?";
    }
}

class Dog extends Animal {
    @Override
    String sound() {
        return "woof";
    }

    void fetch() {
        System.out.println("Fetching");
    }
}

class AnimalFactory {
    public Animal create() {
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    public Dog create() {
        return new Dog();
    }
}
```

The method `AnimalFactory.create()` declares return type `Animal`; `DogFactory.create()` overrides that exact method while declaring return type `Dog`. Both declarations are valid because **`Dog extends Animal`**.

In the Java 5 learning module, this knowledge connects directly to classes/interfaces, generics, reflection, and polymorphism. This lesson focuses on rules that remain valid today, avoiding outdated techniques or unsafe casts.

## 2. Grasp subtyping relationships before reading override rules

A **subtype** is a type that can be used in a position where a supertype is expected, conforming to Java's type conversion rules.

Example:

```java
Dog dog = new Dog();

Animal animal = dog; // Hợp lệ: Dog là subtype của Animal.
Object object = dog; // Hợp lệ: Dog cũng là subtype của Object.
```

The relationship can be described as:

```mermaid
classDiagram
    Object <|-- Animal
    Animal <|-- Dog
    AnimalFactory <|-- DogFactory
    class AnimalFactory {
        +create() Animal
    }
    class DogFactory {
        +create() Dog
    }
```

In this example:

- `Dog <: Animal`: `Dog` is a subtype of `Animal`.
- `Animal <: Object`: `Animal` is a subtype of `Object`.
- `DogFactory <: AnimalFactory`: a `DogFactory` instance can be used in place of an `AnimalFactory`.
- The return type of `DogFactory.create()` is compatible with the contract of `AnimalFactory.create()` because `Dog` is a subtype of `Animal`.

The notation `A <: B` in this lesson is used to express a subtype relationship; it is not Java syntax.

General rule for **reference return types**:

> When a subclass overrides an instance method, the new return type may **keep** the original return type or be **more specific**, provided it satisfies the *return-type-substitutability* rule of the Java language.

In simple examples without raw types or unchecked conversions, this can be understood as: **the subclass method's return type must be a subtype of the overridden method's return type**.

Note: the Java specification includes additional compatibility cases involving generics and unchecked conversions to support legacy source code. When writing well-typed modern code, prefer safe subtyping relationships rather than relying on those exceptions.

## 3. Polymorphism and return types seen from the call site

Let us continue with `AnimalFactory` and `DogFactory`.

```java
DogFactory concrete = new DogFactory();
Dog dog = concrete.create(); // Hợp lệ, kết quả biên dịch là Dog.

AnimalFactory general = concrete;
Animal animal = general.create(); // Hợp lệ, kết quả biên dịch là Animal.

// KHÔNG BIÊN DỊCH:
// Dog anotherDog = general.create();
```

Why does `general.create()` still invoke `DogFactory`'s implementation, yet cannot be directly assigned to `Dog`?

We must distinguish **two points in time**:

| Point in time | What Java relies on | Consequence |
|---|---|---|
| Compiling the call | **Declared type of the reference variable** | `general` has type `AnimalFactory`, so the expression `general.create()` is treated as having type `Animal` |
| Executing the instance method call | **Actual type of the object receiving the call** | `general` points to a `DogFactory`, so the body of `DogFactory.create()` runs |
| After the call | **Actual object returned** | If the implementation returns `new Dog()`, the runtime object is a `Dog` |

Diagram:

```mermaid
flowchart LR
    A["AnimalFactory general = new DogFactory()"] --> B["general.create()"]
    B --> C["Kiểu biểu thức lúc biên dịch: Animal"]
    B --> D["Phương thức chạy: DogFactory.create()"]
    D --> E["Đối tượng kết quả: Dog"]
```

This is simply Java's normal polymorphism, **not** a new method-selection mechanism based on the target variable's type.

If the caller knows for sure it is using a `DogFactory`, keep a reference of type `DogFactory` when a `Dog` return is needed. Avoid arbitrarily casting from `Animal` to `Dog` if the API contract does not guarantee it.

## 4. Main rule: same method, narrower reference return type

A valid override must satisfy overriding conditions in general: matching name and parameter list, appropriate inheritance/implementation relationship, access level, and other conditions. Covariant return only changes the **return-type compatibility rule**.

Example illustrated with `Number` and `Integer`:

```java
class ValueProvider {
    public Number current() {
        return 0;
    }
}

class IntValueProvider extends ValueProvider {
    @Override
    public Integer current() {
        return 42;
    }
}
```

`Integer extends Number`, so `Integer` is a valid return type to override `Number`. The fact that `0` and `42` are boxed into wrappers when returned is merely a detail of the two method bodies; the **class relationship `Integer <: Number`** is what makes the override accepted.

Another case:

```java
class ObjectProvider {
    public Object get() {
        return "unknown";
    }
}

class StringProvider extends ObjectProvider {
    @Override
    public String get() {
        return "ready";
    }
}
```

`String <: Object`, so this override is valid. Callers directly using `StringProvider` can immediately use `String` methods without casting:

```java
StringProvider provider = new StringProvider();
int length = provider.get().length(); // 5
```

### 4.1. Keeping the same return type is also valid

It is not mandatory to narrow the return type in every override:

```java
class BaseParser {
    public String parse(String input) {
        return input.trim();
    }
}

class UppercaseParser extends BaseParser {
    @Override
    public String parse(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}
```

This is still a normal override. Covariant return provides the **option of a more specific type** when the hierarchy makes sense.

## 5. Subtyping relationships cannot be reversed

A subclass **cannot widen** the return type from more specific to more general.

```java
class BaseService {
    public String name() {
        return "base";
    }
}

// KHÔNG BIÊN DỊCH:
class InvalidService extends BaseService {
    @Override
    public Object name() {
        return "child";
    }
}
```

Why? Client code might write:

```java
BaseService service = new BaseService();
String label = service.name();
```

The contract of `BaseService.name()` promises to return a `String`. If a subclass were allowed to override it to return `Object`, code expecting `String` would lose type safety. The subtyping rule protects against that.

| Original method | Overriding method | Valid? | Reason |
|---|---|---|---|
| `Animal get()` | `Dog get()` | Yes | `Dog <: Animal` |
| `Object get()` | `String get()` | Yes | `String <: Object` |
| `Number get()` | `Integer get()` | Yes | `Integer <: Number` |
| `Dog get()` | `Animal get()` | No | Wider type |
| `String get()` | `Object get()` | No | Wider type |
| `Animal get()` | `Animal get()` | Yes | Same type |

The relationship to examine is the **declared return type**, not whether the method body has `return new Dog()` or an expression with a narrower type.

## 6. Distinguishing the return expression's type from the method's declared type

A method with return type `Animal` can **return a `Dog` object** even without overriding:

```java
class AnimalShelter {
    public Animal adopt() {
        return new Dog(); // Hợp lệ do gán Dog cho Animal.
    }
}
```

This is reference type conversion in the `return` expression, **not yet** a covariant return type. Covariant return happens when an **overriding method** declares a more specific return type:

```java
class DogShelter extends AnimalShelter {
    @Override
    public Dog adopt() {
        return new Dog();
    }
}
```

Comparison:

- `AnimalShelter.adopt()` has a **declared return type** of `Animal`; the body returns `new Dog()`.
- `DogShelter.adopt()` has a **declared return type** of `Dog`; this is where covariance lies.
- Both can return a `Dog` object at runtime. The runtime value alone does not determine whether something is a covariant return.

## 7. Not every return type can use this rule

Covariance in overriding applies to **reference types** according to Java's type compatibility rules. For **primitives** and `void`, an override must keep the exact same return type.

```java
class Counter {
    public int count() {
        return 1;
    }

    public void reset() {
    }
}

class ValidCounter extends Counter {
    @Override
    public int count() { // Đúng int.
        return 2;
    }

    @Override
    public void reset() { // Đúng void.
    }
}
```

Intentionally invalid examples:

```java
// KHÔNG BIÊN DỊCH:
class InvalidCounter extends Counter {
    @Override
    public long count() { // int -> long không hợp lệ khi override.
        return 2L;
    }

    @Override
    public int reset() { // void -> int không hợp lệ.
        return 0;
    }
}
```

And converting from a primitive to a wrapper also does **not** create a valid covariant return:

```java
// KHÔNG BIÊN DỊCH:
class AlsoInvalidCounter extends Counter {
    @Override
    public Integer count() { // int -> Integer: khác kiểu trả về.
        return 2;
    }
}
```

Java has auto-boxing/unboxing and widening in expression contexts, but they do **not** make `int` a subtype of `Integer`, or `int` a subtype of `long` in overriding rules.

**Remember:** `Integer` is a subtype of `Number`, but `int` is not a subtype of `Integer`. Those two things are very different.

## 8. Overriding vs. overloading; cannot overload by return type alone

**Overriding**: same name and matching parameter signature in an inheritance relationship. **Overloading**: same name but different parameter lists. Java does not use the return type to distinguish two overloads.

```java
class Processor {
    public Animal convert(String input) {
        return new Animal();
    }
}

class DogProcessor extends Processor {
    @Override
    public Dog convert(String input) { // Override đồng biến.
        return new Dog();
    }

    public Dog convert(int id) { // Overload: khác kiểu tham số.
        return new Dog();
    }
}
```

Attempting to declare two methods in the same class differing only in return type:

```java
// KHÔNG BIÊN DỊCH:
class InvalidOverloads {
    Animal find() {
        return new Animal();
    }

    Dog find() { // Trùng chữ ký find().
        return new Dog();
    }
}
```

Similarly, if you want to invoke a different overload based on the target variable's type, Java will not perform that selection:

```java
DogProcessor processor = new DogProcessor();

Dog fromName = processor.convert("item"); // convert(String)
Dog fromId = processor.convert(12);       // convert(int)
```

The two calls are selected by the **passed arguments and receiver type**, not by assignment to a `Dog` variable.

### 8.1. @Override helps catch signature mistakes

```java
class Parent {
    public Animal create(String id) {
        return new Animal();
    }
}

class Child extends Parent {
    // KHÔNG BIÊN DỊCH khi có @Override:
    // @Override
    // public Dog create() {
    //     return new Dog();
    // }
}
```

If `@Override` is omitted, a `create()` method with a different parameter list becomes a new overload, which can leave calls through `Parent` continuing to use the old method. Always place `@Override` on every overriding method so the compiler verifies the contract.

## 9. Interfaces also support covariant return types

Covariant returns are not limited to `extends` between classes. An interface implementation can use a narrower return type than the one required by the interface.

```java
interface AnimalSource {
    Animal next();
}

class DogSource implements AnimalSource {
    @Override
    public Dog next() {
        return new Dog();
    }
}
```

`DogSource.next()` still fulfills the `AnimalSource.next()` contract because `Dog` is an `Animal`. Callers can choose the level of abstraction:

```java
DogSource dogSource = new DogSource();
Dog concrete = dogSource.next();

AnimalSource generalSource = dogSource;
Animal generalAnimal = generalSource.next();
```

A subinterface can also redeclare a method with a narrower return type:

```java
interface Source {
    Animal next();
}

interface DogOnlySource extends Source {
    @Override
    Dog next();
}
```

This is very useful when an API needs to express a **meaningful specialization**, for example `DocumentRepository` returning `Document` while a general contract returns `Entity`.

## 10. When inheriting from multiple interfaces

A class can implement multiple interfaces that both require a method with the same name and parameters. The return type must then be compatible with **all** of the contracts.

Valid example:

```java
interface GeneralSupplier {
    Animal supply();
}

interface DogSupplier {
    Dog supply();
}

class DogProvider implements GeneralSupplier, DogSupplier {
    @Override
    public Dog supply() {
        return new Dog();
    }
}
```

`Dog` satisfies both `GeneralSupplier.supply()` and `DogSupplier.supply()`. Therefore only one method body `Dog supply()` is needed.

Cases where no suitable return type can be found can cause the compiler to reject combining the interfaces:

```java
final class Receipt {
}

final class Invoice {
}

interface ReceiptSource {
    Receipt load();
}

interface InvoiceSource {
    Invoice load();
}

// KHÔNG BIÊN DỊCH: Receipt và Invoice là hai class final khác nhau;
// không có kiểu class có thể là subtype của cả hai để làm kiểu trả về.
// class InvalidSource implements ReceiptSource, InvoiceSource {
// }
```

When designing interfaces that may be combined, treat return-type subtyping relationships as part of the **API contract**, rather than checking only method names.

## 11. Generics: do not confuse return covariance with List<Dog> <: List<Animal>

Java's generic `List<T>` is **invariant in its type parameter**. Even though `Dog extends Animal`:

```java
java.util.List<Dog> dogs = new java.util.ArrayList<>();

// KHÔNG BIÊN DỊCH:
// java.util.List<Animal> animals = dogs;
```

Because if that assignment were allowed, code could add a `Cat` to a list of `Dog`s. Therefore, an override's return type must respect the subtype relationship of the **entire generic type**, rather than inferring it from the element relationship.

### 11.1. Invalid override with two invariant generics

```java
import java.util.List;

class AnimalListProvider {
    public List<Animal> getAll() {
        return List.of(new Animal());
    }
}

// KHÔNG BIÊN DỊCH:
class InvalidDogListProvider extends AnimalListProvider {
    @Override
    public List<Dog> getAll() {
        return List.of(new Dog());
    }
}
```

Reason: `List<Dog>` is **not** a subtype of `List<Animal>`. Covariant return **does not** break generic invariance rules.

### 11.2. Using wildcards when the contract allows element subtypes

If an API only needs to read a collection of animals, the superclass can declare `List<? extends Animal>`:

```java
import java.util.List;

class ReadOnlyAnimalProvider {
    public List<? extends Animal> getAll() {
        return List.of(new Animal());
    }
}

class DogListProvider extends ReadOnlyAnimalProvider {
    @Override
    public List<Dog> getAll() {
        return List.of(new Dog());
    }
}
```

Here `List<Dog>` is a subtype of `List<? extends Animal>`, because the wildcard `? extends Animal` permits a matching type argument `Dog`.

Call via the superclass:

```java
ReadOnlyAnimalProvider provider = new DogListProvider();
java.util.List<? extends Animal> values = provider.getAll();

Animal first = values.get(0); // Hợp lệ.

// KHÔNG BIÊN DỊCH: không thể tùy ý thêm Animal vào List<? extends Animal>.
// values.add(new Animal());
```

A collection with `? extends Animal` is suitable for **reading `Animal`s**. Do not widen the API to a raw `List` just to allow an overriding method to return `List<Dog>`; raw types lose crucial generic type checking.

Note that `List.of` is an API introduced in Java 9; in Java 5 you can use `Collections.singletonList`. The rules of covariant return and generic invariance apply the same way in modern Java.

## 12. Generic classes and specializing return types by type parameter

A common pattern is a base class parameterized by the return type:

```java
abstract class Creator<T extends Animal> {
    public abstract T create();
}

class DogCreator extends Creator<Dog> {
    @Override
    public Dog create() {
        return new Dog();
    }
}
```

In `Creator<T>`, the method returns `T`. When the subclass `extends Creator<Dog>`, the contract is specialized to return `Dog`, so implementing it as `Dog create()` is natural.

```java
DogCreator dogCreator = new DogCreator();
Dog dog = dogCreator.create();

Creator<Dog> genericCreator = dogCreator;
Dog sameKind = genericCreator.create();
```

In this case, even a `Creator<Dog>` variable has a **call return type** of `Dog` thanks to generic type substitution. This is a benefit of designing generic contracts, especially when a library has multiple implementations returning different subtypes.

### 12.1. Generic methods and bounds

A method can declare its own type parameter:

```java
abstract class DefaultFactory<T extends Animal> {
    abstract T build();
}
```

In `class DogFactory extends DefaultFactory<Dog>`, the return type of `build()` is bound to `Dog`. This differs from a method declaring its own `<T extends Animal> T build()`: in the latter form, **the caller** can request multiple types `T`, and an implementation cannot arbitrarily replace it with `Dog build()` as an override of the same contract.

Intentionally invalid example:

```java
abstract class FlexibleFactory {
    abstract <T extends Animal> T build();
}

class IncorrectFlexibleFactory extends FlexibleFactory {
    // KHÔNG BIÊN DỊCH nếu gắn @Override:
    // @Override
    // Dog build() {
    //     return new Dog();
    // }
}
```

To specialize the return type per factory type/instance, place the type parameter on the **class/interface** like `Creator<T>`; do not confuse the caller's freedom to choose `T` in a generic method with a subclass's right to narrow a fixed result.

## 13. Arrays also have a subtyping relationship, but watch for runtime risks

In Java, for two reference types `Dog <: Animal`, the array relationship `Dog[] <: Animal[]` is also valid. Therefore, array return types can be covariant:

```java
class AnimalArraySource {
    public Animal[] load() {
        return new Animal[]{new Animal()};
    }
}

class DogArraySource extends AnimalArraySource {
    @Override
    public Dog[] load() {
        return new Dog[]{new Dog()};
    }
}
```

However, Java arrays are **covariant**, and writing an element of the wrong actual type is checked at runtime:

```java
Animal[] animals = new Dog[1];

// Biên dịch được, nhưng ném ArrayStoreException lúc chạy:
// animals[0] = new Animal();
```

Because array covariance can throw `ArrayStoreException`, consider returning `List<? extends Animal>` or a specialized data object when the API only needs to read a list and does not want callers to mutate the array.

Do not conclude that "since arrays are covariant, generic collections are also covariant". `List<Dog>` is still **not** a subtype of `List<Animal>`.

## 14. Return types and other override rules are independent

Covariant return does not allow breaking other overriding rules. A few rules must always be kept:

| Topic | Rule to follow |
|---|---|
| Access modifier | Must not reduce the accessibility of the overridden method |
| Parameters | Parameter list must match for overriding; changing parameters usually creates an overload |
| `final` method | Cannot be overridden |
| `private` method | Not overridden in the usual polymorphic sense |
| `static` method | Can *hide* a static method, not override via dynamic dispatch |
| Checked exceptions | Must not declare additional/broader checked exceptions beyond what override rules allow |
| Reference return type | Must satisfy return-type-substitutability |
| Primitive/`void` return type | Must remain identical |

Invalid example due to reducing access level:

```java
class PublicBase {
    public Animal get() {
        return new Animal();
    }
}

class InvalidAccess extends PublicBase {
    // KHÔNG BIÊN DỊCH: giảm public thành protected.
    @Override
    protected Dog get() {
        return new Dog();
    }
}
```

Changing it to `public Dog get()` makes both the return type and the access level compatible.

### 14.1. Do not use static methods to substitute for overriding

```java
class StaticBase {
    static Animal create() {
        return new Animal();
    }
}

class StaticChild extends StaticBase {
    // KHÔNG BIÊN DỊCH: không thể hide với kiểu trả về không tương thích.
    // static Object create() {
    //     return new Object();
    // }
}
```

Static methods do not use dynamic dispatch on the object. Return-type checking rules can also affect static method hiding, but that is **not** an example of covariant return in instance overriding. When teaching polymorphism, keep the two mechanisms distinct.

## 15. Bridge methods: the JVM and binary compatibility

Java compiles generics and covariant returns down to bytecode, where the JVM has a different method model from how Java source defines overrides. To preserve calling the right method through a superclass type or through generic APIs, the compiler can generate a **bridge method**.

Example:

```java
class Shelter {
    public Animal adopt() {
        return new Animal();
    }
}

class DogShelter extends Shelter {
    @Override
    public Dog adopt() {
        return new Dog();
    }
}
```

In source code, `DogShelter` has a clear override `Dog adopt()`. A Java compiler typically generates an additional synthetic method to forward the call:

```text
MÔ HÌNH BYTECODE, KHÔNG PHẢI JAVA SOURCE:

Shelter.adopt() : Animal
        |
        v
DogShelter.adopt() : Animal    [bridge, synthetic]
        |
        v
DogShelter.adopt() : Dog       [implementation thực sự]
```

The bridge uses the JVM-level method descriptor to invoke the implementation returning `Dog` and return a result matching the `Animal` contract. You cannot declare two methods differing only in return type like this in Java source; this diagram only describes the bridge's role at the bytecode level.

### 15.1. Observing via reflection

```java
import java.lang.reflect.Method;

for (Method method : DogShelter.class.getDeclaredMethods()) {
    if (method.getName().equals("adopt")) {
        System.out.println(
                method.getReturnType().getSimpleName()
                + ", bridge=" + method.isBridge()
                + ", synthetic=" + method.isSynthetic());
    }
}
```

With bytecode generated by `javac` for this example, you typically see one method returning `Dog` and one bridge returning `Animal`, marked `isBridge() == true` and `isSynthetic() == true`.

Practical implications:

- Calling `Shelter shelter = new DogShelter(); shelter.adopt();` is still routed to the correct implementation.
- When scanning a class via reflection, you may encounter **multiple `Method` objects with the same name and parameter list as in Java source** because bridges are generated at the bytecode level.
- A method-discovery framework often needs to account for `Method.isBridge()` and `isSynthetic()` to avoid registering the same operation twice.
- A bridge is an **implementation detail supporting compatibility**, not a business method for Java developers to call directly.

The exact bytecode shape and bridges depend on the compiler and context; the most important thing is understanding the relationship between **covariant overrides in source code** and **how the JVM invokes the right implementation**.

## 16. Reflection and generic return types

Reflection provides both the erased return type and generic metadata of a method:

```java
import java.lang.reflect.Method;

Method method = DogListProvider.class.getDeclaredMethod("getAll");

System.out.println(method.getReturnType().getTypeName());
// java.util.List

System.out.println(method.getGenericReturnType().getTypeName());
// java.util.List<java.lang.Dog> (tên đầy đủ tùy package)
```

The example above assumes `DogListProvider` from section 11. For a class declared in its own package, `getTypeName()` uses the corresponding package name of `Dog`.

It is also worth distinguishing:

- `getReturnType()` returns the `Class<?>` of the erased return type.
- `getGenericReturnType()` returns a `Type`, which can be a `ParameterizedType`, `TypeVariable`, or `Class<?>`.
- For generic methods or compiler-generated bridges, which method you are inspecting (bridge vs. implementation) can cause the observed type information to differ.
- You should not infer the concrete generic type of **an individual runtime object** solely from `Object.getClass()`; erasure still applies.

In reflection utilities, when finding an overridden business method, examine hierarchy, name, parameter types, return-type substitutability, and bridge methods rather than grouping solely by method name.

## 17. When should you narrow the return type in real-world design?

Consider a document factory API:

```java
abstract class Document {
    public abstract String render();
}

final class HtmlDocument extends Document {
    @Override
    public String render() {
        return "<p>Hello</p>";
    }

    public String contentType() {
        return "text/html";
    }
}

class DocumentFactory {
    public Document create() {
        throw new UnsupportedOperationException();
    }
}

class HtmlDocumentFactory extends DocumentFactory {
    @Override
    public HtmlDocument create() {
        return new HtmlDocument();
    }
}
```

When a client uses the general API:

```java
DocumentFactory factory = new HtmlDocumentFactory();
Document document = factory.create();
System.out.println(document.render());
```

When a client needs specialized operations:

```java
HtmlDocumentFactory factory = new HtmlDocumentFactory();
HtmlDocument document = factory.create();
System.out.println(document.contentType());
```

Advantages:

1. **Preserves the superclass contract**: every factory still guarantees returning a `Document`.
2. **Provides more type information in the subclass**: clients knowing `HtmlDocumentFactory` can use `HtmlDocument` directly.
3. **Reduces the need for casting**: code using the concrete implementation does not have to cast `Document` to `HtmlDocument`.
4. **Preserves polymorphism**: using the factory via the superclass type still works.

However, do not narrow a return type to an internal type just because you can. When a public API exposes `HtmlDocument`, clients may become more tightly coupled to the concrete class structure. If the goal is implementation substitutability, **a contract returning a stable interface** or a generic abstraction can be more flexible.

### 17.1. Should you use casting to "force" a narrower return type?

```java
DogFactory concrete = new DogFactory();
Dog safe = concrete.create();
```

This is the way to obtain `Dog` through a specific-type contract. Whereas:

```java
AnimalFactory general = concrete;
Dog castDog = (Dog) general.create();
```

The second snippet may run properly with the current `DogFactory`, but the compiler does not guarantee that every `AnimalFactory` returns a `Dog`. If the implementation changes, the cast can throw `ClassCastException`. Prefer using the right type signature rather than overusing casts at call sites.

## 18. Common misconceptions

| Statement | True or false? | Explanation |
|---|---|---|
| "A subclass may return any type as long as `return` compiles." | False | The declared return type of the overriding method must be compatible with the original method |
| "`Integer` can override a method returning `Number`." | True | `Integer <: Number` |
| "`long` can override `int` because of widening." | False | Primitive return types in overrides must be identical |
| "`Integer` can override `int` thanks to boxing." | False | Wrappers do not substitute for primitives under this rule |
| "`List<Dog>` can override `List<Animal>`." | False | Generic invariance |
| "`List<Dog>` can override `List<? extends Animal>`." | True | The subtype relationship of the full generic types matches |
| "Calling via an `AnimalFactory` variable gives the return expression type `Dog`." | False | The expression type is based on the declared type of the receiver at compile time |
| "Covariant return only applies to classes, not interfaces." | False | Interface methods can also be implemented with narrower return types |
| "Same name/arguments but different return types can overload." | False | You cannot overload by return type alone |
| "Bridge methods can appear when using reflection." | True | The compiler may generate synthetic methods to ensure dispatch and binary compatibility |

When encountering a compile error like "return type is not compatible", first check the **subtype relationship between the two full return types**, especially when generics, wildcards, or multiple interfaces are involved.

## 19. Applied exercises

**Scenario:** A record-processing application has an abstract class `Record`, a subclass `VerifiedRecord`, and multiple record sources.

### Exercise A: Create a covariant override

1. Define `class Record` and `class VerifiedRecord extends Record`.
2. Define `class RecordSource` with `Record load()`.
3. Create `class VerifiedRecordSource extends RecordSource`, override `VerifiedRecord load()`, and use `@Override`.
4. Try calling via a `RecordSource` variable and a `VerifiedRecordSource` variable. Record the static type of the two `load()` expressions and the runtime type of the returned object.

### Exercise B: Identify invalid cases

Given the following signatures, explain which ones are valid:

```java
// Giả định VerifiedRecord extends Record.

Record load();      // Ở lớp cha
VerifiedRecord load(); // Ở lớp con: hợp lệ.

// Giả định lớp cha có:
// int revision();
// Lớp con cố khai báo:
// long revision();     // Không hợp lệ khi override.

// Giả định lớp cha có:
// java.util.List<Record> loadAll();
// Lớp con cố khai báo:
// java.util.List<VerifiedRecord> loadAll(); // Không hợp lệ.
```

Fix `loadAll` by changing the superclass contract to `List<? extends Record>` if callers only need to read elements.

### Exercise C: Generics and reflection

1. Define `interface Provider<T extends Record> { T get(); }`.
2. Create `class VerifiedProvider implements Provider<VerifiedRecord>` and implement `VerifiedRecord get()`.
3. Call `VerifiedProvider.class.getDeclaredMethods()`, inspect `getReturnType()` and `isBridge()` of the methods named `get`.
4. Explain why the compiler may generate a bridge, and why the application does not need to call the bridge directly.

### Exercise D: API design

Compare two options:

- `DocumentFactory.create(): Document`, with a specialized class returning `HtmlDocument` via covariant return.
- `Factory<T extends Document>.create(): T`, and `HtmlFactory implements Factory<HtmlDocument>`.

Choose one option for your API, explaining in terms of **desired abstraction level**, number of implementation types, reuse needs, and coupling between modules.

**Self-check criteria:** be able to articulate return-type subtype relationships, distinguish instance overriding from overloading/static hiding, correctly apply primitive/generic rules, understand the difference between the static type of a call and its runtime value, and know the role of bridge methods.

## 20. Core Takeaways

- **Covariant return types** (since Java 5) allow an overriding method to use a **reference subtype** more specific than the overridden method's type, provided it satisfies *return-type-substitutability*.
- A narrower return type increases convenience for clients of specialized classes without breaking the superclass or interface contract.
- The type of a call expression is determined by the compiler from the **static type of the receiver**; the method body executed depends on the **runtime type of the object**.
- Primitive types and `void` cannot change return type when overriding; boxing or widening does not make it valid.
- Generics have their own subtyping rules: `List<Dog>` is not `List<Animal>`; `List<? extends Animal>` can be a suitable contract when reading subtypes is needed.
- Interfaces, generic classes, array return types, and bridge methods are places where this rule commonly appears in modern Java.
- Use `@Override`, keep the parameter signature accurate, and check access, `final`, and checked-exception constraints when overriding.
- Covariant return helps **express concrete results in the type system**, not an excuse for arbitrary casts or exposing internal implementation classes in public APIs.

### Standard References

- [Java Language Specification, section 8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5)
- [Java Language Specification, section 8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3)
- [Java Language Specification, section 9.4.1.3 — Requirements in Overriding (Interfaces)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1.3)
- [Java Language Specification, section 4.10 — Subtyping](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10)
- [Java Language Specification, section 4.5.1 — Type Arguments and Wildcards](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1)
- [Java API — java.lang.reflect.Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html)
