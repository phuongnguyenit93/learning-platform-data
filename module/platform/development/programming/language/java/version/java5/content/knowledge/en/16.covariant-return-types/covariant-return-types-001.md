# Overriding Methods with More Specific Reference Return Types

In Java object-oriented programming, a subclass often **overrides** a superclass method to provide a specialized implementation. Since Java 5, Java allows an overriding method to declare a **more specific reference return type** than the return type of the overridden method. This mechanism is called **covariant return types**.

For example, if the superclass method returns `Animal`, the subclass can return `Dog` when `Dog extends Animal`. As a result, code using the subclass directly receives an object of the more specific type without manual casting, while code using the interface/superclass continues to work according to the general contract.

This is one of the improvements from Java 5 that remains practical in modern Java, especially when building **factories**, polymorphic APIs, interface implementation classes, and methods returning specialized objects. This lesson focuses on overriding rules, how methods are selected at runtime, type checking at compile time, and important limitations with primitives, overloading, and generics.

## 1. Concept of covariant return types

Consider the inheritance relationship:

```text
Animal (lớp cha)
   ^
   |
  Dog (lớp con)

AnimalFactory.create(): Animal
       ^
       |
DogFactory.create(): Dog
```

Here, the method `DogFactory.create()` can **override** `AnimalFactory.create()` because `Dog` is a subtype of `Animal`.

Basic rules when overriding a method with a reference return type:

- The subclass method must satisfy Java's overriding rules (name, parameter list, and related constraints).
- The return type of the overriding method must be **substitutable** for the return type of the superclass method. In the regular reference case, the subclass can return the same type or **a subtype**.
- The more-specific relationship is determined by the **Java type system**, not by class names or an intuitive sense of being business-"related".
- This mechanism only allows narrowing the return type when overriding; it **does not allow arbitrarily changing** it to an incompatible reference type.

Compare two valid forms:

```java
class Animal { }
class Dog extends Animal { }

class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

class AnotherAnimalFactory extends AnimalFactory {
    @Override
    Animal create() { // Cùng kiểu trả về: hợp lệ.
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() { // Kiểu cụ thể hơn: hợp lệ từ Java 5.
        return new Dog();
    }
}
```

`@Override` helps the compiler verify that the method actually overrides a valid method. This is a style that should be applied when designing modern APIs.

### Why is it called "covariant"?

As the object type specializes from `AnimalFactory` to `DogFactory`, the return data type can also specialize from `Animal` to `Dog`. Both relationships vary **in the same direction along the subtype relationship**:

```text
DogFactory  <:  AnimalFactory
Dog         <:  Animal
```

The `<:` symbol in the diagram means "is a subtype of". This is a type-relationship notation, not Java syntax.

## 2. Complete Java example: a factory returning a specialized product

The following snippet can be saved as `CovariantReturnDemo.java` and run with a modern JDK; the core components use syntax available since Java 5.

```java
interface Report {
    String render();
}

final class TextReport implements Report {
    @Override
    public String render() {
        return "Plain text report";
    }
}

final class PdfReport implements Report {
    @Override
    public String render() {
        return "PDF report";
    }

    public int pageCount() {
        return 3;
    }
}

class ReportFactory {
    public Report create() {
        return new TextReport();
    }
}

class PdfReportFactory extends ReportFactory {
    @Override
    public PdfReport create() {
        return new PdfReport();
    }
}

public class CovariantReturnDemo {
    public static void main(String[] args) {
        PdfReportFactory concrete = new PdfReportFactory();
        PdfReport pdf = concrete.create();
        System.out.println(pdf.pageCount()); // 3

        ReportFactory general = concrete;
        Report report = general.create();
        System.out.println(report.render()); // PDF report

        System.out.println(report instanceof PdfReport); // true
    }
}
```

Explanation:

1. `ReportFactory.create()` returns `Report` so that every kind of report can be used through a unified contract.
2. `PdfReportFactory.create()` returns `PdfReport`, which is a type implementing `Report`. This is a **more specific** return type and is valid when overriding.
3. With the variable `concrete` of static type `PdfReportFactory`, the call `concrete.create()` has a **compile-time result type of `PdfReport`**. Therefore, `pageCount()` can be called immediately without casting.
4. With the variable `general` of static type `ReportFactory`, the call `general.create()` has a **compile-time result type of `Report`**. At runtime, the overridden version in `PdfReportFactory` still runs and returns a `PdfReport`.

The core point is that **the result type the compiler sees** depends on the static type of the receiver expression, while **the implementation that gets executed** depends on the actual object when calling an overridden instance method.

## 3. How do compile time and runtime view the method?

Suppose we still use the `ReportFactory` and `PdfReportFactory` classes from the previous section:

```java
PdfReportFactory pdfFactory = new PdfReportFactory();
PdfReport pdf = pdfFactory.create(); // Kiểu tĩnh của kết quả: PdfReport.

ReportFactory factory = pdfFactory;
Report report = factory.create();    // Kiểu tĩnh của kết quả: Report.
```

Both calls execute `PdfReportFactory.create()` in the example, yet the ability to use the result directly is not the same:

```java
pdf.pageCount(); // Hợp lệ vì pdf là PdfReport.

// report.pageCount(); // LỖI BIÊN DỊCH:
// Report không khai báo pageCount().
```

If we are certain the actual result is a `PdfReport`, the code can check the type and then cast:

```java
if (report instanceof PdfReport) {
    PdfReport actualPdf = (PdfReport) report;
    System.out.println(actualPdf.pageCount());
}
```

However, the benefit of covariant return types is **reducing the need for casting in code that already knows the exact factory type**. When code only works through `ReportFactory`, it should prefer the public behaviors in the `Report` contract.

| Receiver variable | Static type of variable | Method executed in example | Result type used by compiler |
| --- | --- | --- | --- |
| `pdfFactory` | `PdfReportFactory` | `PdfReportFactory.create()` | `PdfReport` |
| `factory` | `ReportFactory` | `PdfReportFactory.create()` | `Report` |

**Do not confuse:** Java does not select an overload based on the type of the variable receiving the result. In this example there is only **one overridden instance method signature**; the runtime object decides the implementation. Overloading is a different mechanism; see section 5.

## 4. What conditions must an overriding method obey?

A more specific return type is a permitted change, but the subclass method must still conform to the overriding contract.

| Element | Rule to remember |
| --- | --- |
| **Method name** | Keep the same name |
| **Parameter list** | Keep a matching signature for overriding; do not arbitrarily add or change parameter types and call it an override |
| **Reference return type** | Same type or valid subtype/substitutable type |
| **Access level** | Must not narrow access privileges compared to the overridden method |
| **`final` method** | Cannot be overridden |
| **`static` method** | Uses hiding, not dynamic dispatch via overriding |
| **`private` method** | Is not overridden like a normal inherited method |
| **Checked exceptions** | An overriding method must not arbitrarily widen the declared set of checked exceptions |

Example of validly widening access scope:

```java
class BaseBuilder {
    protected Report build() {
        return new TextReport();
    }
}

class PdfBuilder extends BaseBuilder {
    @Override
    public PdfReport build() { // public rộng hơn protected; PdfReport cụ thể hơn.
        return new PdfReport();
    }
}
```

In the same override, Java allows simultaneously **widening the access level** and **narrowing the return type**, provided all other constraints hold.

### Is returning `null` still valid?

Yes. The return type `PdfReport` does not guarantee a non-`null` value:

```java
class OptionalPdfFactory extends ReportFactory {
    @Override
    public PdfReport create() {
        return null; // Hợp lệ về mặt kiểu, nhưng hợp đồng API cần xác định.
    }
}
```

If callers expect a report to always be present, doing this can cause a `NullPointerException` at the call site. Covariant return types only address **return type compatibility**; they do not automatically enforce a non-null contract or business correctness.

## 5. Distinguishing overriding, overloading, and static methods

### 5.1. Changing only the return type does not create a new overload

Two methods in the same class cannot differ only in their return types:

```java
// KHÔNG hợp lệ:
// class InvalidFactory {
//     Report create() { return new TextReport(); }
//     PdfReport create() { return new PdfReport(); }
// }
```

Having the same name and the same parameter list causes the two declarations to have duplicate signatures. Java does not use the type of the variable receiving the result to distinguish them.

### 5.2. Changing parameters creates an overload, no longer an override

```java
class GeneralFactory {
    Report create() {
        return new TextReport();
    }
}

class SpecialFactory extends GeneralFactory {
    PdfReport create(String format) {
        return new PdfReport();
    }
}
```

`SpecialFactory.create(String)` is a **new overload**. It does not override `GeneralFactory.create()` because it adds a `String` parameter:

```java
SpecialFactory factory = new SpecialFactory();

Report ordinary = factory.create();     // Phương thức thừa kế từ lớp cha.
PdfReport special = factory.create("pdf"); // Phương thức riêng của lớp con.
```

If you add `@Override` on `create(String)`, the compiler will detect that the method does not override anything and report an error. This is a practical benefit of `@Override`.

### 5.3. Static method hiding differs from overriding

```java
class GeneralVersion {
    static String label() {
        return "general";
    }
}

class SpecializedVersion extends GeneralVersion {
    static String label() {
        return "special";
    }
}
```

`static` methods are selected by the **static type or class name at the call site**:

```java
GeneralVersion a = new SpecializedVersion();
System.out.println(a.label());                  // general
System.out.println(SpecializedVersion.label()); // special
```

In real code, static methods should be called via the **class name** for clarity. Do not use hiding examples to reason about dispatch of instance methods with covariant return types.

## 6. Overriding methods from interfaces and abstract classes

Not only concrete superclasses: methods declared in an interface or abstract class can also be implemented with a more specific return type.

### 6.1. Implementing an interface

```java
interface ReportProvider {
    Report generate();
}

final class PdfProvider implements ReportProvider {
    @Override
    public PdfReport generate() {
        return new PdfReport();
    }
}
```

`PdfProvider` satisfies the `ReportProvider` contract because `PdfReport` is a `Report`.

```java
PdfProvider concrete = new PdfProvider();
PdfReport pdf = concrete.generate();

ReportProvider provider = concrete;
Report general = provider.generate();
```

With an interface variable, the result is viewed as `Report`; with an implementation variable, the result is viewed as `PdfReport`.

### 6.2. Overriding an abstract method

```java
abstract class AbstractReportCreator {
    public abstract Report create();
}

final class ConcretePdfCreator extends AbstractReportCreator {
    @Override
    public PdfReport create() {
        return new PdfReport();
    }
}
```

This is a very fitting use case for covariant return types: the abstract class defines a **general contract**, while the subclass both implements the behavior and publishes a more useful return type.

### 6.3. Multiple interfaces with compatible return types

```java
interface GeneralName {
    CharSequence name();
}

interface SpecificName {
    String name();
}

final class NamedService implements GeneralName, SpecificName {
    @Override
    public String name() {
        return "order-service";
    }
}
```

`String` implements `CharSequence`, so a single `String name()` method can satisfy both contracts simultaneously. If two interfaces require **two incompatible reference return types**, matching name and parameters alone will not be enough to implement both with one valid method.

## 7. Primitives and `void` do not have a similar covariance rule

Covariant return types apply to **reference types**. Primitive types (`int`, `long`, `double`...) have no subtype relationship, even though Java allows primitive widening during assignment or argument passing.

Incorrect example:

```java
class IntCounter {
    int count() {
        return 10;
    }
}

// Không hợp lệ:
// class LongCounter extends IntCounter {
//     @Override
//     long count() {
//         return 10L;
//     }
// }
```

`int` can be converted to `long` in an assignment:

```java
int count = 10;
long widened = count; // Hợp lệ.
```

But that does not make `long count()` a valid override of `int count()`. Two primitive return types of an overriding method must be **identical**; a method returning `void` also cannot be overridden by a method returning a value or vice versa.

Similarly, unboxing/boxing does not turn a primitive type into a subtype of a wrapper:

```java
class NumberSupplier {
    Number get() {
        return Integer.valueOf(10);
    }
}

class IntegerSupplier extends NumberSupplier {
    @Override
    Integer get() { // Hợp lệ: Integer extends Number.
        return Integer.valueOf(10);
    }
}

// Không hợp lệ nếu đổi kiểu trả về thành int:
// @Override int get() { return 10; }
```

`Integer` is a reference subtype of `Number`; `int` is a primitive type and has **no** inheritance relationship with `Number`.

## 8. Covariant returns and generics: watch out for invariance

Generics were introduced in Java 5 around the same time as covariant returns. The two features work together in the type system, but **generic type arguments are usually invariant**.

Given:

```java
class Animal { }
class Dog extends Animal { }
```

Even though `Dog` is a subtype of `Animal`, `List<Dog>` is **not** a subtype of `List<Animal>`. Therefore, the return type below is **not considered covariant**:

```java
import java.util.List;

class AnimalDirectory {
    public List<Animal> members() {
        return java.util.Collections.emptyList();
    }
}

// KHÔNG hợp lệ:
// class DogDirectory extends AnimalDirectory {
//     @Override
//     public List<Dog> members() { ... }
// }
```

If `List<Dog>` were freely substitutable for `List<Animal>`, other code could assume it is allowed to add a `Cat` to a list that only holds `Dog`s. The invariance of generic type arguments prevents such unsafe situations.

### How to design a general contract with wildcards

When an API **only needs to read elements as `Animal`**, a more appropriate return type can be used:

```java
import java.util.Collection;
import java.util.Collections;
import java.util.List;

class AnimalDirectory {
    public Collection<? extends Animal> members() {
        return Collections.emptyList();
    }
}

class DogDirectory extends AnimalDirectory {
    @Override
    public List<Dog> members() {
        return Collections.singletonList(new Dog());
    }
}
```

In this case, `List<Dog>` is a subtype of `Collection<? extends Animal>`, so the override is valid. Code using `AnimalDirectory` can iterate and read each element as `Animal`, but cannot arbitrarily add a new `Animal` to a collection described by the wildcard `? extends Animal`.

**Do not automatically change every API to use wildcards** just to enable covariant returns. Choose the return type based on the operations you actually want to permit. If the superclass contract requires a `List<Animal>` to which any animal species can be added, the subclass cannot silently narrow it to a list containing only `Dog`s.

### Generics on interfaces can also yield specific types

```java
interface Repository<T> {
    T load(long id);
}

final class DogRepository implements Repository<Dog> {
    @Override
    public Dog load(long id) {
        return new Dog();
    }
}
```

Here, substituting `T` with `Dog` via the type parameter causes `DogRepository` to provide an API returning `Dog`. This is another modern way to design contracts with specific types, often used alongside covariant returns in class/interface hierarchies.

## 9. How the JVM implements covariant returns: bridge methods

An important implementation detail is that **the method signature used by the JVM includes the return type descriptor**. In Java source code, two overriding methods can return two different reference types, whereas at the bytecode level, the method descriptors are not completely identical.

To preserve polymorphic dispatch and compatibility with already-compiled code, the Java compiler may generate a **bridge method** in the subclass.

For example, with:

```java
class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() {
        return new Dog();
    }
}
```

When compiled, `DogFactory` may contain both the actual method returning `Dog` and a **bridge** method matching the descriptor returning `Animal`. The bridge forwards the call to the concrete implementation, so calls through `AnimalFactory` still invoke `DogFactory`'s behavior.

```text
Lời gọi được biên dịch qua AnimalFactory.create(): Animal
                        |
                        v
             bridge trong DogFactory (do compiler tạo)
                        |
                        v
               DogFactory.create(): Dog
                        |
                        v
                   đối tượng Dog
```

This is a compiler/JVM mechanism; **developers do not need to and should not write bridge methods manually**. When a bridge exists, Java reflection may observe the additional methods:

```java
import java.lang.reflect.Method;

for (Method method : DogFactory.class.getDeclaredMethods()) {
    if (method.isBridge()) {
        System.out.println("Bridge: " + method.getName());
    }
}
```

`Method.isBridge()` helps distinguish compiler-generated bridge methods from developer-declared APIs. Frameworks using reflection should pay attention to bridge/synthetic methods to avoid processing the same behavior twice.

**Compatibility:** changing the return type between public APIs can affect source or binary compatibility in many situations. Bridge methods help execute valid covariant-return overrides, but that does not mean every signature change, generic type change, or API contract change is backward-compatible. When modifying a published library, existing callers and contracts must be checked.

## 10. API design: when should you use a more specific return type?

| Situation | Considered design | Benefit |
| --- | --- | --- |
| General factory creating many kinds of `Report` | Superclass returns `Report`, specialized factory returns `PdfReport` | Specific callers avoid casting |
| Interface with a specialized result in an implementation | Interface returns contract type; implementation returns subtype | Preserves polymorphism and provides a richer API |
| Abstract creator in a library | Subclass returns a subtype of the general product type | Represents the result closely to the implementation |
| Read-only list of subtypes | Superclass considers `Collection<? extends Base>` | Allows valid overrides with `List<Child>` |
| Code only needing the general contract | Use the interface return type on the receiving variable | Reduces coupling to concrete implementation classes |

### When should you not narrow the return type?

Not every place needs to return a specialized type. Suppose an API wants users to program against `Report` without depending on how PDFs are created:

```java
ReportFactory factory = obtainFactoryFromConfiguration();
Report report = factory.create();
```

Here, having `ReportFactory`'s API return `Report` makes sense. Allowing a subclass to return `PdfReport` does not require callers to cast or handle every implementation by concrete class. Narrowed return types should only be leveraged when callers **truly know** and need the subtype's capabilities.

If changing the return type causes code outside the library to become tightly coupled to an implementation class, consider keeping the abstract contract at the public boundary and providing specialized APIs where needed.

### Substitutability and business contracts

Having an override compile successfully is not enough to guarantee the method behaves correctly for the business domain. `PdfReportFactory.create()` must still uphold the fundamental guarantees of `ReportFactory.create()`, such as valid data, error handling, and return conditions. Covariant returns allow increasing **type specificity**, not arbitrarily breaking invariants that superclass callers rely on.

For example, if `ReportFactory.create()` has a contract of "never returns `null`", an override declaring `PdfReport` that returns `null` still violates the contract even though Java allows it to compile.

## 11. Common mistakes

| Misconception | Why it is wrong | How to fix |
| --- | --- | --- |
| Thinking any different return type can override | Only the same type or a valid substitutable reference type works | Check the subtype relationship |
| Thinking changing parameters is still an override | Changing the parameter list usually creates an overload | Use `@Override` so the compiler catches it |
| Thinking `int` can be changed to `long` when overriding | Primitive widening is not a subtype relationship | Keep the primitive return type unchanged |
| Thinking `List<Dog>` is a subtype of `List<Animal>` | Generic type arguments are normally invariant | Consider wildcards/an appropriate API structure |
| Assuming a superclass variable can call subtype-specific methods | The compile-time result type still follows the superclass declaration | Use a variable of the specific type when the contract allows |
| Thinking static methods override like instance methods | Static hiding does not use runtime dispatch | Call static methods via the class name |
| Thinking a more specific return type guarantees non-null | `null` is still valid for reference types | Define and check non-null contracts |
| Assuming a bridge is an API to implement manually | The compiler generates bridges when needed | Do not add bridges manually; be careful when scanning via reflection |

## 12. Practice exercises

### Exercise 1 — Which return types are valid?

Given:

```java
class Vehicle { }
class Car extends Vehicle { }
class Bike extends Vehicle { }

class VehicleFactory {
    Vehicle create() {
        return new Vehicle();
    }
}
```

Evaluate the following overrides (considered **individually case by case**):

```java
// A. @Override Car create() { return new Car(); }
// B. @Override Vehicle create() { return new Car(); }
// C. @Override Object create() { return new Object(); }
// D. @Override int create() { return 1; }
// E. @Override Bike create() { return new Bike(); }
```

**Answer:** A, B, and E are valid: `Car` and `Bike` are both subtypes of `Vehicle`, while B keeps the same return type. C is invalid because `Object` is more general than `Vehicle`; D is invalid because `int` is not a reference subtype of `Vehicle`.

### Exercise 2 — Static type and runtime method

Suppose we use `ReportFactory` and `PdfReportFactory` from section 2:

```java
ReportFactory factory = new PdfReportFactory();
Report report = factory.create();
System.out.println(report.render());
```

Question: Which class's `create()` method runs? What type does the compiler consider the return value to be? Can `report.pageCount()` be called directly?

**Answer:** The code of `PdfReportFactory.create()` runs; the compiler views the result as `Report` because the receiver variable has type `ReportFactory`; `pageCount()` cannot be called directly through the `Report` variable. You can use the specific factory type or check and cast the object if the business logic truly requires it.

### Exercise 3 — Which generic is allowed?

Given `Dog extends Animal` and two return types:

```java
// (1) Lớp cha: List<Animal> findAll()
//     Lớp con: List<Dog> findAll()

// (2) Lớp cha: Collection<? extends Animal> findAll()
//     Lớp con: List<Dog> findAll()
```

**Answer:** (1) is invalid because `List<Dog>` is not a subtype of `List<Animal>`; (2) is valid because `List<Dog>` is compatible with `Collection<? extends Animal>`.

### Exercise 4 — Identifying overloading

```java
class Base {
    Number calculate() {
        return Integer.valueOf(1);
    }
}

class Derived extends Base {
    Integer calculate(String mode) {
        return Integer.valueOf(2);
    }
}
```

Question: Does `Derived.calculate(String)` override `Base.calculate()`? How do you create an override with a covariant return?

**Answer:** No, this is an overload because the parameter list differs. To override, declare `@Override Integer calculate()` in `Derived`, keeping the empty parameter list. `Integer` is a subtype of `Number`, so it is valid.

## Key Takeaways

- Covariant return types allow an **overriding** method to return a **more specific reference type** than the overridden method's return type; this feature has existed since Java 5 and remains practical.
- The **static type** of the receiver variable determines the result type the compiler sees; the **runtime object** determines which instance method implementation runs.
- Covariance rules apply when overriding classes or implementing interfaces, but do not turn primitive widening into subtyping or make `List<Dog>` a subtype of `List<Animal>`.
- `@Override` helps catch signature mismatches; a return type alone cannot create a new overload.
- The compiler may generate a **bridge method** to ensure dispatch at the bytecode level; you do not need to write bridges manually.
- Use specialized return types when they help specific callers avoid casts, while preserving the general contract and business guarantees of the API.
