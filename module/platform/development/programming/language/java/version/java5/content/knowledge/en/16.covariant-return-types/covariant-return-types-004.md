# Static Type vs. Actual Runtime Type at Call Sites

## 1. Why can covariant return types be confusing?

A **covariant return type** allows an **overriding** method to return a more specific reference type than the return type of the method in the superclass or interface. This feature has existed since Java 5 and remains important when designing object-oriented APIs in modern Java.

The point of confusion is that **which method actually runs** and **what type the compiler considers the call result to have** are two different questions.

```java
class Document {}

class PdfDocument extends Document {
    void sign() {
        System.out.println("Sign PDF");
    }
}

class DocumentFactory {
    Document create() {
        return new Document();
    }
}

class PdfFactory extends DocumentFactory {
    @Override
    PdfDocument create() {
        return new PdfDocument();
    }
}
```

Consider the call:

```java
DocumentFactory factory = new PdfFactory();
Document value = factory.create(); // biên dịch được

// PdfDocument pdf = factory.create(); // lỗi biên dịch
// factory.create().sign();            // lỗi biên dịch
```

Even though the `factory` object is actually a `PdfFactory` and the executed method is `PdfFactory.create()`, the expression `factory.create()` still has **static type `Document`**. The compiler does not use the object's runtime type to alter the type-checking result on the call line.

After this lesson, you will be able to:

- Distinguish the static type of the receiver variable, the actual type of the receiving object, the static type of the result expression, and the actual type of the returned object.
- Explain the coordination between **compile-time method selection** and **runtime dynamic dispatch**.
- Recognize when covariant return types allow calling more specific methods without casting.
- Predict compile errors, `ClassCastException`, and the behavior of overloading, `var`, and reflection.
- Correctly apply overriding rules in modern APIs, including with interfaces and generics.

## 2. Four concepts to distinguish

For the expression `factory.create()`, **four questions** must be answered:

| Concept | When is it determined? | Example |
| --- | --- | --- |
| **Static type of the receiver** | At compile time, based on the type of the expression before the dot | `factory` is declared as `DocumentFactory` |
| **Actual type of the receiver** | At runtime, based on the object being referenced | `new PdfFactory()` |
| **Static type of the call result** | At compile time, from the method declaration resolved in the static-type context | `factory.create()` has type `Document` |
| **Actual type of the returned object** | At runtime, based on the object returned by the executed method | A `PdfDocument` object |

The relationship can be visualized as:

```text
DocumentFactory factory = new PdfFactory();
                |                 |
         kiểu tĩnh receiver    kiểu runtime receiver
                |                 |
  Biên dịch: DocumentFactory.create(): Document
                                  |
       Runtime: PdfFactory.create(): PdfDocument
                                  |
      Kết quả thực tế: đối tượng PdfDocument
      Kiểu tĩnh của factory.create(): Document
```

The **static type** determines which operations Java accepts in source code. The **runtime type** determines which overriding implementation is selected and which object actually exists. The returned object may also be an even deeper subtype, provided it satisfies the return-type contract.

### 2.1. Static type does not change when assigning a subclass object

```java
DocumentFactory factory = new PdfFactory();
```

The assignment is valid because `PdfFactory` is a subtype of `DocumentFactory`. However, the variable `factory` still has the declared type `DocumentFactory`. Java does not change the variable's type to `PdfFactory` just because a specific object was assigned to it.

Similarly, a cast used under proper conditions can change the **static type of an expression**, but does not transform the nature of the existing object.

## 3. Complete example: one object, two perceived types

Create the file `CovariantReturnDemo.java` (helper classes are nested so it can be run from a single file):

```java
public class CovariantReturnDemo {

    static class Document {
        String format() {
            return "generic";
        }
    }

    static final class PdfDocument extends Document {
        @Override
        String format() {
            return "pdf";
        }

        String sign() {
            return "PDF signed";
        }
    }

    static class DocumentFactory {
        Document create() {
            return new Document();
        }
    }

    static final class PdfFactory extends DocumentFactory {
        @Override
        PdfDocument create() {
            return new PdfDocument();
        }
    }

    public static void main(String[] args) {
        DocumentFactory general = new PdfFactory();
        Document first = general.create();

        System.out.println(first.format()); // pdf
        System.out.println(first.getClass().getSimpleName()); // PdfDocument

        PdfFactory specific = new PdfFactory();
        PdfDocument second = specific.create();
        System.out.println(second.sign()); // PDF signed

        // PdfDocument invalid = general.create(); // không biên dịch
        // general.create().sign();                // không biên dịch
    }
}
```

**Why does `first.format()` print `pdf`?**

1. In `general.create()`, the static type of `general` is `DocumentFactory`; the compiler sees this expression as returning `Document`.
2. At runtime, `general` points to a `PdfFactory`, so dynamic dispatch runs `PdfFactory.create()`; the result is a `PdfDocument`.
3. That value is stored in the variable `first` of static type `Document`.
4. When calling `first.format()`, the compiler knows `Document` has a `format()` method. At runtime, the actual object is `PdfDocument`, so the overridden `PdfDocument.format()` version runs.

**Why does `first.sign()` not compile?** Because the static type `Document` does not declare `sign()`. The fact that the actual object is a `PdfDocument` does not automatically expand the set of methods the compiler allows you to call.

### 3.1. Result table at the call site

| Expression | Static type of receiver | Method executed | Static type of result | Type of result object in example |
| --- | --- | --- | --- | --- |
| `general.create()` | `DocumentFactory` | `PdfFactory.create()` | `Document` | `PdfDocument` |
| `specific.create()` | `PdfFactory` | `PdfFactory.create()` | `PdfDocument` | `PdfDocument` |
| `new DocumentFactory().create()` | `DocumentFactory` | `DocumentFactory.create()` | `Document` | `Document` |
| `((PdfFactory) general).create()` | `PdfFactory` | `PdfFactory.create()` | `PdfDocument` | `PdfDocument` |

The last row is only valid at runtime when `general` actually references an object castable to `PdfFactory`. Otherwise, the cast throws `ClassCastException` **before** calling the method.

## 4. How does the compiler determine the type of a call?

For an instance method invocation, Java analyzes at compile time:

1. **The type of the receiver expression** and the scope of accessible members.
2. The method name, number, and types of arguments to find applicable methods.
3. If there are multiple overloaded methods, select the best-matching method according to language rules.
4. **The type of the invocation expression**, based on the return type of the selected method, along with generic/type inference rules if applicable.

At runtime, for an overridable instance method, Java determines the **implementation** based on the actual class of the receiver. Dynamic dispatch does not change back the static type that the compiler already checked.

```text
                  BIÊN DỊCH
   receiver expression: DocumentFactory
                 |
      chọn create(): Document
                 |
   kết quả biểu thức có kiểu Document

                   RUNTIME
   receiver thực tế: PdfFactory
                 |
       gọi PdfFactory.create()
                 |
       trả đối tượng PdfDocument
```

When speaking of "the selected method", one must distinguish **the declaration used for type checking at compile time** from **the implementation dispatched at runtime**. With generic methods or complex overloads, the compiler has an extra type-inference step, yet the principle of distinguishing the two phases remains the same.

### 4.1. Result type is not inferred from the left-hand assignment

```java
DocumentFactory general = new PdfFactory();
Document value = general.create(); // hợp lệ

// PdfDocument value2 = general.create(); // không biên dịch
```

Having the receiving variable be of type `PdfDocument` **does not cause the call** `general.create()` to automatically switch to a version with static type `PdfDocument`. To use the subtype result directly, the caller needs a receiver of an appropriate static type or a well-founded type check/cast.

## 5. Rules of covariant return when overriding

From Java 5 onward, when a subclass method overrides a superclass method, a **reference** return type can be narrowed to a valid subtype (*return-type-substitutable*).

```java
class Animal {}
class Dog extends Animal {}

class AnimalShelter {
    public Animal adopt() {
        return new Animal();
    }
}

class DogShelter extends AnimalShelter {
    @Override
    public Dog adopt() {
        return new Dog();
    }
}
```

`DogShelter.adopt()` is valid because `Dog` is a subtype of `Animal`. A `DogShelter` object can still be used via an `AnimalShelter` reference without breaking the contract of "returning an `Animal`".

Some rules to remember:

| Case | Valid when overriding? | Reason |
| --- | --- | --- |
| `Animal adopt()` → `Dog adopt()` | Yes | Reference return type is narrowed |
| `Object name()` → `String name()` | Yes | `String` is a subtype of `Object` |
| `Number value()` → `Integer value()` | Yes | `Integer` is a subtype of `Number` |
| `int count()` → `long count()` | No | For primitives, return types must match; widening does not apply to overrides |
| `void reset()` → `boolean reset()` | No | `void` cannot be changed to a value-returning type |
| `Dog adopt()` → `Animal adopt()` | No, if it is an override | Widening the return type weakens the overridden method's contract |

An overriding method must also obey other rules: matching signature, access level not narrowed, not broadening forbidden checked exceptions, and the superclass method must actually allow overriding. `@Override` helps the compiler detect many declaration mistakes.

**Cannot overload by return type alone.** Within the same class, two methods with the same name and parameter list differing only in return type do not form two valid overloads:

```java
// class InvalidFactory {
//     Document create() { return new Document(); }
//     PdfDocument create() { return new PdfDocument(); }
//     // Lỗi: hai phương thức có cùng signature
// }
```

Covariant return belongs to **overriding between types with an inheritance/implementation relationship**, not a way to declare two overloads.

## 6. Overloading uses static type; overriding uses runtime type

Overloading and overriding can appear at the same time, but they serve different roles:

```java
static String inspect(Document value) {
    return "Document overload";
}

static String inspect(PdfDocument value) {
    return "PdfDocument overload";
}

DocumentFactory general = new PdfFactory();
Document doc = general.create();

System.out.println(inspect(doc)); // Document overload
System.out.println(inspect((PdfDocument) doc)); // PdfDocument overload
```

This is an example where the `inspect` methods are declared in the same class enclosing the snippet. `doc` has static type `Document`, so the compiler picks the overload taking `Document`. Only when casting the expression to `PdfDocument` does the compiler pick the overload taking `PdfDocument`.

Comparison:

| Problem | Decision time | Primary basis |
| --- | --- | --- |
| Choosing overload `inspect(Document)` or `inspect(PdfDocument)` | Compile time | Static type of the argument |
| Choosing the overriding implementation of `create()` | Runtime | Actual type of the receiver |
| Determining the static type of `general.create()` | Compile time | Method type visible through receiver `DocumentFactory` |
| Determining the class of the returned object | Runtime | Actual value returned by the method body |

Do not predict overloading by `doc.getClass()`. The `getClass()` method can tell you the object's runtime class, but the compiler already decided the overload from the static type before the program ran.

### 6.1. Static methods do not have instance-style dynamic dispatch

`static` methods are **hidden** (*method hiding*), not overridden via the instance dispatch mechanism:

```java
class BaseNames {
    static String label() { return "base"; }
}

class SpecializedNames extends BaseNames {
    static String label() { return "special"; }
}

System.out.println(BaseNames.label());        // base
System.out.println(SpecializedNames.label()); // special
```

To make intent clear, call static methods via the class name. Do not use method-hiding examples to deduce rules for instance overriding; the two resolution mechanisms are different.

## 7. Using subtypes safely at the call site

When an API returns `Document` statically but the program needs operations available only on `PdfDocument`, there are several ways to handle it.

### 7.1. Use a receiver with a specific static type

```java
PdfFactory factory = new PdfFactory();
PdfDocument pdf = factory.create();
pdf.sign();
```

This is the direct benefit of covariant return: code working with `PdfFactory` can use the more specific result without casting.

### 7.2. Check the type before narrowing

```java
DocumentFactory general = new PdfFactory();
Document document = general.create();

if (document instanceof PdfDocument pdf) {
    System.out.println(pdf.sign());
} else {
    System.out.println("Not a PDF");
}
```

This is **pattern matching for `instanceof`** (official since Java 16). If using an older Java version, you can write `if (document instanceof PdfDocument) { PdfDocument pdf = (PdfDocument) document; ... }`.

Do not cast merely because you see one implementation kind during development:

```java
// Chỉ an toàn nếu kết quả thực là PdfDocument:
PdfDocument pdf = (PdfDocument) general.create();
```

Another implementation of `DocumentFactory` might return `Document` or another document type. When that happens, the cast throws `ClassCastException`. Use an API contract that expresses what needs to be guaranteed, or check the type before using it.

### 7.3. `null` has no object class to inspect

A method declared to return `PdfDocument` can still return `null` if the contract does not forbid it:

```java
class NullablePdfFactory extends DocumentFactory {
    @Override
    PdfDocument create() {
        return null; // hợp lệ về mặt kiểu tham chiếu
    }
}
```

When `null` is returned, there is no runtime object of type `PdfDocument`. `create()` still has the declared static type, but calling `sign()` on a null result throws `NullPointerException`. Covariant return **does not automatically create a non-null guarantee**.

## 8. `var` and inferred types on the caller side

Since Java 10, `var` allows local variable type inference from the **static type of the initializer expression**, not based on the runtime object:

```java
DocumentFactory general = new PdfFactory();
var first = general.create(); // được suy luận là Document

PdfFactory specific = new PdfFactory();
var second = specific.create(); // được suy luận là PdfDocument

// first.sign(); // lỗi biên dịch: first có kiểu Document
second.sign();   // hợp lệ: second có kiểu PdfDocument
```

`var` is not "dynamic typing"; Java remains a statically type-checked language in these cases. Immediately after inference, the variable has a definite type for checking subsequent calls.

This is useful when reading modern code: inspect the **type of the initializer expression**, rather than looking only at the `var` keyword to guess the variable's type.

## 9. Interfaces and factory APIs in real-world applications

Covariant returns are not limited to concrete classes. A class implementing an interface can also choose a more specific return type, provided it complies with the interface's contract.

```java
interface ExportResult {
    String location();
}

final class PdfExportResult implements ExportResult {
    private final String path;

    PdfExportResult(String path) {
        this.path = path;
    }

    @Override
    public String location() {
        return path;
    }

    public boolean hasPdfExtension() {
        return path.endsWith(".pdf");
    }
}

interface Exporter {
    ExportResult export(String name);
}

final class PdfExporter implements Exporter {
    @Override
    public PdfExportResult export(String name) {
        return new PdfExportResult(name + ".pdf");
    }
}
```

When used:

```java
Exporter generalExporter = new PdfExporter();
ExportResult generalResult = generalExporter.export("monthly");
System.out.println(generalResult.location()); // monthly.pdf

PdfExporter pdfExporter = new PdfExporter();
PdfExportResult pdfResult = pdfExporter.export("monthly");
System.out.println(pdfResult.hasPdfExtension()); // true

// generalExporter.export("monthly").hasPdfExtension(); // lỗi biên dịch
```

This design preserves two contract levels:

- **`Exporter`** suits general code that only needs `ExportResult`.
- **`PdfExporter`** lets callers that know for sure they are using a PDF exporter leverage the concrete result type `PdfExportResult`.

If calling code depends too heavily on methods available only on the subtype, consider whether the interface contract is missing an important common behavior. Do not force every caller to switch to the implementation type just because covariance is available.

## 10. Covariant return and generics: a common limitation

Covariant return types work with valid subtype relationships. However, **Java's generic type arguments are invariant by default**: `List<Integer>` is not a subtype of `List<Number>` merely because `Integer extends Number`.

The following example does not compile:

```java
import java.util.List;

class BaseNumbers {
    List<Number> values() {
        return List.of(1, 2);
    }
}

// class IntegerNumbers extends BaseNumbers {
//     @Override
//     List<Integer> values() {  // lỗi: List<Integer> không phải subtype của List<Number>
//         return List.of(1, 2);
//     }
// }
```

A design using wildcards can support narrowing the return type:

```java
class FlexibleNumbers {
    List<? extends Number> values() {
        return List.of(1.5, 2.5);
    }
}

class IntegerNumbers extends FlexibleNumbers {
    @Override
    List<Integer> values() {
        return List.of(1, 2);
    }
}
```

`List<Integer>` is compatible with `List<? extends Number>` in Java's subtyping relationship. Yet when holding a reference of type `FlexibleNumbers`, the expression `values()` still has static type `List<? extends Number>`; only when the receiver has static type `IntegerNumbers` is the expression result `List<Integer>`.

```java
FlexibleNumbers general = new IntegerNumbers();
List<? extends Number> first = general.values();

IntegerNumbers concrete = new IntegerNumbers();
List<Integer> second = concrete.values();
```

For complex generics, the standard term is **return-type-substitutability**, and there are additional source compatibility rules for generic/raw-type code. Avoid treating "covariant" as a license to arbitrarily change any generic type parameter when overriding.

## 11. Bridge methods: how does the compiler maintain overriding?

At the bytecode level, a JVM method signature contains return-type information, whereas at the Java source level, an override can narrow the return type. To ensure calls through a superclass type are still routed properly, the Java compiler may generate a synthetic **bridge method** (*synthetic bridge method*).

For example, with `DocumentFactory.create(): Document` and `PdfFactory.create(): PdfDocument`, the compiler typically generates an extra bridge method in the subclass so that calls following the superclass contract forward to the implementation returning `PdfDocument`. This is an implementation detail supporting JVM-level compatibility; developers do not need to write bridge methods by hand.

Java Reflection allows distinguishing compiler-generated methods:

```java
import java.lang.reflect.Method;

for (Method method : PdfFactory.class.getDeclaredMethods()) {
    if (method.getName().equals("create")) {
        System.out.println(
                method.getReturnType().getSimpleName()
                + ", bridge=" + method.isBridge()
                + ", synthetic=" + method.isSynthetic());
    }
}
```

The snippet above illustrates the `Method.isBridge()` and `isSynthetic()` APIs; the exact set of methods may depend on how the compiler emits bytecode. **Do not rely on the count of bridge methods or reflection ordering** to write business logic. If building a method-scanning framework, have a clear policy for handling synthetic/bridge methods to avoid duplicate registration.

Bridge methods **do not change** the static type of the expression `general.create()` in source code. They help maintain dispatch and compatibility, rather than automatically "upgrading" the return type seen by the caller.

## 12. Common errors and how to diagnose them

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| `factory.create().sign()` does not compile | Static type of result is `Document` | Use a specific receiver type or check/cast the result |
| Runtime returns `PdfDocument` but variable still has type `Document` | Variable type was determined at compile time | Distinguish declared type from `getClass()` |
| `var result` is mistaken for a runtime type | `var` infers from the static type of the initializer expression | Inspect initializer type and visible method signature |
| Overload does not call the `PdfDocument` version | Compiler selects overload from static type of argument | Adjust contract, use an appropriate static type |
| Casting to `PdfDocument` throws `ClassCastException` | Actual object is not a `PdfDocument` | Check with `instanceof` or avoid runtime assumptions |
| Method returns `null` and causes `NullPointerException` | Covariance does not guarantee non-null | Define and enforce nullability contracts |
| Overriding `int` with `long` is rejected | Primitive return types are not covariant | Keep the same return type |
| Overriding `List<Number>` with `List<Integer>` is rejected | Generics are invariant | Design appropriate subtyping/wildcards |
| Reflection sees an extra `create` method | Compiler generated a bridge method | Check `Method.isBridge()` / `isSynthetic()` |

When encountering an error, trace in order: **static type of receiver → method chosen by compiler → static type of call → actual object and implementation**. This approach usually explains both compile errors and runtime discrepancies.

## 13. Self-check exercises

### Exercise 1. Predict types and output

```java
class Item {
    String name() { return "item"; }
}

class Book extends Item {
    @Override
    String name() { return "book"; }
    int pages() { return 100; }
}

class Store {
    Item pick() { return new Item(); }
}

class BookStore extends Store {
    @Override
    Book pick() { return new Book(); }
}

Store store = new BookStore();
Item item = store.pick();
System.out.println(item.name());
// System.out.println(store.pick().pages());
```

**Answer:** `item.name()` prints `book` because the actual object is `Book` and `name()` is overridden. The call `store.pick()` has static type `Item`, so `store.pick().pages()` does not compile even though the runtime method returns `Book`.

### Exercise 2. Changing the receiver's static type

```java
BookStore concreteStore = new BookStore();
// A
Book book = concreteStore.pick();

Store genericStore = concreteStore;
// B
Item generalItem = genericStore.pick();
```

**Question:** Which implementation do `A` and `B` call? What are the static result types?

**Answer:** Both dispatch to `BookStore.pick()` because the actual receiver is `BookStore`. The result at `A` has static type `Book`, and at `B` has static type `Item`.

### Exercise 3. Which overload is chosen?

```java
static String show(Item item) { return "item overload"; }
static String show(Book book) { return "book overload"; }

Store store = new BookStore();
Item item = store.pick();
System.out.println(show(item));
```

**Answer:** Prints `item overload`. Overloading is decided by the compiler based on the static type `Item` of the argument. A runtime object of `Book` does not cause the compiler to switch to the `show(Book)` overload.

### Exercise 4. Which are valid overrides?

Given a superclass method declaration:

```java
Number evaluate();
```

**Question:** Can a subclass replace the return type with `Integer`, `Object`, `double`, or `Number`?

**Answer:** `Integer` and `Number` are valid under return-type rules; `Object` is wider than `Number`, so it is invalid; `double` is a primitive, so it is invalid. Besides the return type, an override must also have the right signature and obey all other rules.

### Exercise 5. `var` and generics

```java
FlexibleNumbers source = new IntegerNumbers();
var first = source.values();

var second = new IntegerNumbers().values();
```

**Question:** What are the static types of `first` and `second`?

**Answer:** `first` is `List<? extends Number>` because the receiver expression has static type `FlexibleNumbers`; `second` is `List<Integer>` because the receiver is compiled under type `IntegerNumbers`. Both can receive a list of integers from the corresponding implementation, yet their static types remain different.

## 14. Reference documentation

- [Java Language Specification — 8.4.5 Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): the concept of return-type-substitutability and covariant return.
- [Java Language Specification — 8.4.8.3 Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): return type requirements when overriding.
- [Java Language Specification — 15.12.2.6 Method Invocation Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2.6): determining the type of an invocation expression at compile time.
- [Java Language Specification — 15.12.4.4 Locate Method to Invoke](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.4): locating an instance method at runtime.
- [Java SE 25 API — java.lang.reflect.Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `isBridge()`, `isSynthetic()`, and reflection methods.

**Remember:** Covariant return allows an overriding method to return a more specific reference type. The **static type at the call site** is determined by the compiler from the receiver and visible method declaration; the **executed implementation** depends on the receiver's runtime type. A returned object actually belonging to a subclass does not automatically give the compiled expression the subclass's static type.
