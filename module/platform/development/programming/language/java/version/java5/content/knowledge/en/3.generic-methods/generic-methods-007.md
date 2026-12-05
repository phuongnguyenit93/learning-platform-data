# Multiple Bounds and Class/Interface Ordering in Intersection Bounds

> **Chapter:** Generic Methods  
> **Context:** Generics knowledge introduced in Java 5 remains the foundation of modern Java. This lesson focuses on **generic methods** with multiple type constraints, how to write `T extends Class & Interface1 & Interface2`, and the impact of bound ordering. Examples use APIs and syntax relevant on supported JDKs.

## 1. The problem: one type parameter must satisfy multiple capabilities

Suppose a system processes a document that needs to simultaneously:

- Extend class `BaseDocument` to have an identifier.
- Implement `Describable` to provide a description.
- Implement `Validatable` to self-validate data.

A type parameter constrained only by `BaseDocument` can use `id()`, yet the compiler **cannot deduce** that the object also has `description()` and `isValid()`. Java solves this with **multiple bounds**: using the `&` operator to join multiple bounds after `extends`.

```java
static <T extends BaseDocument & Describable & Validatable>
String summarize(T document) {
    if (!document.isValid()) {
        throw new IllegalArgumentException("Invalid document");
    }
    return document.id() + ": " + document.description();
}
```

Here, every actual type argument substituted for `T` must satisfy all three conditions simultaneously. As a result, the method safely calls methods from the superclass and the two interfaces **directly inside the method body**, without manual casting.

This feature is often called an *intersection bound* because `T`'s bound can be understood as the intersection of the sets of types:

```text
                     T
                     |
             phải đáp ứng đồng thời
                     |
     +---------------+---------------+
     |               |               |
 BaseDocument     Describable     Validatable
 (lớp)            (giao diện)     (giao diện)
```

**Note:** `T` is still **one type variable**. The `&` sign joins requirements that must hold together; it does not create multiple type parameters and does not mean `T` may choose just one of the bounds.

## 2. Standard syntax of a generic method with multiple bounds

General syntax:

```java
[modifiers] <T extends FirstBound & InterfaceA & InterfaceB> ReturnType method(T value)
```

In real Java code, `modifiers` are keywords such as `public` or `static`; `ReturnType` can be `T` or another type. The **method's** type parameter list is placed **before the return type**:

```java
public static <T extends Runnable & java.io.Serializable> T keep(T task) {
    return task;
}
```

Important rules:

| Case | Valid? | Reason |
| --- | --- | --- |
| `<T extends A>` | Yes | A single bound that is a class or an interface. |
| `<T extends A & B>`, both `A` and `B` are interfaces | Yes | A type must implement both interfaces. |
| `<T extends Base & A & B>`, `Base` is a class, `A`/`B` are interfaces | Yes | At most one class in the **first position**, followed by interfaces. |
| `<T extends A & Base & B>`, `Base` is a class | No | A class cannot be placed after an interface. |
| `<T extends Base1 & Base2>`, both are classes | No | Java does not allow a class to directly extend multiple classes. |
| `<T implements A & B>` | No | In type parameter declarations, `extends` must be used even when only interfaces are present. |
| `<T extends A, B>` if intending combined constraints on `T` | Not what was intended | A comma begins declaring **another type parameter**; use `&` to add bounds to the same `T`. |

### Why is `extends` always used with interfaces?

In the context of **type parameter declarations** (`<T extends ...>`), `extends` means “`T` is a subtype of ...”. It applies to both classes and interfaces. The `implements` keyword is only used when declaring a **class** implementing interfaces, e.g., `class Invoice implements Describable`.

### Must there be a class bound?

No. Both of the following are valid:

```java
static <T extends CharSequence & Comparable<T>> T choose(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

```java
static <T extends Number & Comparable<T>> T bigger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

The first example has **two interfaces**, while the second has class `Number` before interface `Comparable<T>`. `String` fits the first example, whereas `java.math.BigDecimal` fits the second.

When no class bound is declared, the object's implicit superclass remains `Object`. You do not need to write `Object` at the beginning for a declaration consisting solely of interfaces.

## 3. Bound ordering: class always first, interfaces interchangeable

Two rules should be separated:

1. **If there is a class bound, the class must be in the first position.** Then come the interfaces. Writing `<T extends A & Base>` when `Base` is a class will not compile.
2. **If the remaining bounds are all interfaces, in terms of type-satisfaction conditions, interface order usually does not change the set of accepted types.** For example, `<T extends Describable & Validatable>` and `<T extends Validatable & Describable>` both require `T` to implement both.

However, ordering **is not merely a formatting detail**. In Java, the *type erasure* of a type variable with multiple bounds is the **first bound** (*leftmost bound*):

| Declaration | First bound | Erasure of `T` |
| --- | --- | --- |
| `<T extends BaseDocument & Describable & Validatable>` | `BaseDocument` | `BaseDocument` |
| `<T extends Describable & Validatable>` | `Describable` | `Describable` |
| `<T extends Validatable & Describable>` | `Validatable` | `Validatable` |
| `<T extends CharSequence & Comparable<T>>` | `CharSequence` | `CharSequence` |

**Consequence in a public API:** changing the order of two interface bounds can change the JVM signature (*method descriptor*) after erasing generic info, thereby affecting binary compatibility with already-compiled code.

Example:

```java
interface Describable {
    String description();
}

interface Validatable {
    boolean isValid();
}

// Bản đầu:
static <T extends Describable & Validatable> void inspect(T value) {
    // ...
}

// Nếu sửa chữ ký sang:
// static <T extends Validatable & Describable> void inspect(T value) { ... }
```

The original version has an erased parameter of `Describable`; the modified version has `Validatable`. Although both accept classes implementing both interfaces, this **is not necessarily an ABI-safe change**. Once a library is released, stabilize bound ordering, verify binary compatibility, and avoid treating reordering as a harmless formatting tweak.

Interface order also appears in generic metadata in the class file and can be observed via reflection (`TypeVariable.getBounds()`). Placing the primary interface first is a readable convention when not constrained by an existing API; once the API is published, prefer keeping the signature stable.

## 4. Complete example: combining one class and two interfaces

Save the snippet below into **`IntersectionBoundsDemo.java`**. This is a standalone program; all illustrative classes/interfaces are placed inside the main class for easy compilation.

```java
public class IntersectionBoundsDemo {

    interface Describable {
        String description();
    }

    interface Validatable {
        boolean isValid();
    }

    static abstract class BaseDocument {
        private final long id;

        protected BaseDocument(long id) {
            this.id = id;
        }

        public long id() {
            return id;
        }
    }

    static final class Invoice extends BaseDocument
            implements Describable, Validatable {

        private final String code;

        Invoice(long id, String code) {
            super(id);
            this.code = code;
        }

        @Override
        public String description() {
            return "Hoa don " + code;
        }

        @Override
        public boolean isValid() {
            return code != null && !code.trim().isEmpty();
        }
    }

    // T phải kế thừa BaseDocument và triển khai cả hai giao diện.
    static <T extends BaseDocument & Describable & Validatable>
    String summarize(T document) {
        if (!document.isValid()) {
            throw new IllegalArgumentException("Invalid document");
        }

        return "Ho so #" + document.id()
                + ": " + document.description();
    }

    // Không có lớp làm bound; T phải thỏa cả hai giao diện.
    static <T extends CharSequence & Comparable<? super T>>
    T choose(T first, T second) {
        if (first.length() != second.length()) {
            return first.length() > second.length() ? first : second;
        }

        return first.compareTo(second) >= 0 ? first : second;
    }

    public static void main(String[] args) {
        Invoice invoice = new Invoice(42L, "INV-42");

        System.out.println(summarize(invoice));
        System.out.println(choose("java", "kotlin"));

        try {
            summarize(new Invoice(43L, ""));
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected invalid invoice");
        }
    }
}
```

**Compile with a supported JDK**, such as JDK 21 or 25; there is no need to install JDK 5:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all IntersectionBoundsDemo.java
java IntersectionBoundsDemo
```

`--release 8` is used here to illustrate a compatibility level compilable on modern JDKs; the generic and multiple bounds syntax being studied has existed since Java 5. If your `javac` tool does not support `--release 8`, check `javac --help` and the project's target version policy. Do not use `--release 5` on modern JDKs.

**Expected output:**

```text
Ho so #42: Hoa don INV-42
kotlin
Rejected invalid invoice
```

### How it works

- `summarize(invoice)`: the compiler infers `T = Invoice`. Since `Invoice extends BaseDocument` and `implements Describable, Validatable`, all three conditions are satisfied.
- Inside `summarize`: `document.id()` comes from `BaseDocument`, `description()` from `Describable`, `isValid()` from `Validatable`. No casts needed.
- `choose("java", "kotlin")`: `String` implements `CharSequence` and `Comparable<String>` so it satisfies both bounds; `kotlin` is longer than `java`.
- `Comparable<? super T>`: allows a type to compare against `T` or a supertype of `T`. In general-purpose libraries, this bound is usually more flexible than `Comparable<T>`, while still allowing `compareTo(second)` to be called safely.
- `new Invoice(43L, "")`: the document satisfies the **type** requirement, but fails the **data** requirement `isValid()`. Generic bounds guarantee method-calling capability; they cannot automatically guarantee every business value is valid.

### Variable type at the call site also determines compilation

Consider:

```java
Invoice invoice = new Invoice(42L, "INV-42");
summarize(invoice); // Hợp lệ: kiểu khai báo là Invoice.

BaseDocument asBase = invoice;
// summarize(asBase); // Lỗi biên dịch: BaseDocument không cam kết
                       // triển khai Describable và Validatable.
```

Even though the runtime object is still an `Invoice`, the compiler can only rely on the **static type** `BaseDocument` of variable `asBase`. Avoid using hasty casts to bypass this error; the right design is usually keeping the parameter sufficiently typed or declaring a suitable combined subtype/contract.

A similar example:

```java
CharSequence text = "java";
// choose(text, text); // Không hợp lệ: CharSequence không extends Comparable.

String string = "java";
choose(string, string); // Hợp lệ.
```

## 5. Distinguishing multiple bounds from multiple type parameters

The following two declarations solve **two different problems**:

```java
// Một T phải thỏa đồng thời A và B.
static <T extends A & B> void first(T value) {
    // ...
}

// Hai kiểu T, U độc lập: T thỏa A, U thỏa B.
static <T extends A, U extends B> void second(T a, U b) {
    // ...
}
```

Suppose `A` and `B` are both interfaces. `first(...)` only accepts one object possessing **both capabilities**. `second(...)` accepts two objects, each only needing to satisfy its own requirement. `&` cannot replace a comma, and vice versa.

Multiple bounds in a **generic class declaration** follow the exact same rules:

```java
final class Registry<T extends BaseDocument & Describable & Validatable> {
    private final T current;

    Registry(T current) {
        this.current = current;
    }

    T current() {
        return current;
    }
}
```

The difference is that `Registry`'s `T` belongs to the **class**, whereas `summarize`'s `T` is declared whenever defining the **method**. A `static` method can declare its own `<T ...>` without depending on the enclosing class's type parameter.

## 6. Limitations and mistakes to avoid

### 6.1. Cannot have two class bounds or place a class after an interface

```java
// Sai: hai giới hạn là lớp.
static <T extends Number & Thread> void bad1(T value) { }

// Sai: Number là lớp nhưng không nằm đầu danh sách.
static <T extends Comparable<T> & Number> void bad2(T value) { }

// Đúng về mặt thứ tự: lớp đứng đầu, sau đó là giao diện.
static <T extends Number & Comparable<T>> void good(T value) { }
```

These lines **illustrate errors**: only copy the `good` version into code to compile. Even when the order is right, the actual types must still admit a subtype that can satisfy all bounds.

### 6.2. Interfaces must be compatible

A type cannot simultaneously implement the same generic interface with **two incompatible type arguments**, for example:

```java
// Sai: hai cách triển khai Comparable có cùng erasure.
static <T extends Comparable<String> & Comparable<Integer>>
void invalid(T value) { }
```

Similarly, if two bounds require methods with the same name and parameter list but incompatible return types, the intersection type declaration will be invalid. Design consistent contracts; multiple bounds cannot make two conflicting interfaces compatible.

### 6.3. Cannot use intersections directly in every type position

Java allows `&` in **type parameter bounds**, such as `<T extends A & B>`. However, you cannot freely put `A & B` in every type declaration position:

```java
// Sai: không thể khai báo tham số phương thức trực tiếp bằng A & B.
// static void inspect(A & B item) { }

// Sai: wildcard không chấp nhận cú pháp này.
// List<? extends A & B> values;
```

If you need to work with elements of a list and call methods from both interfaces, use an explicitly declared type parameter:

```java
import java.util.List;

static <T extends Describable & Validatable>
void inspectAll(List<T> values) {
    for (T value : values) {
        if (value.isValid()) {
            System.out.println(value.description());
        }
    }
}
```

`Describable` and `Validatable` in this short example are the interfaces from the previous section. The snippet shows a **method pattern**; when applying it, place it inside a class containing the proper declarations and needed imports.

Since Java 8, there is also an **intersection cast** such as `(A & B) object` in valid cases, but that is a different construct and can fail at runtime if the object does not satisfy the bounds. Generic bounds checked by the compiler right at the method call are usually safer and easier to maintain.

### 6.4. Erasure does not disappear just because there are multiple bounds

In the JVM, a generic type variable does not become a new runtime type named `A & B`. The type `T` in a method declaration is erased to its first bound; the compiler may insert appropriate casts when accessing members of other bounds.

Example:

```java
static <T extends Runnable & java.io.Serializable> void run(T task) {
    task.run();
}
```

The method's parameter in the descriptor after erasure is `Runnable`. `java.io.Serializable` remains a compile-time type-checking condition, yet does not create an extra separate runtime parameter.

Therefore, you **cannot overload** two methods differing only in generic declaration if their erasures result in the same signature. For instance, a regular `run(Runnable)` version would collide with the generic method in the example above.

### 6.5. Cannot replace null checks or data validation

Multiple bounds only verify subtype relationships. The call `summarize(null)` can in principle still compile when the compiler infers `T`; without a null check, calling `document.isValid()` will throw a `NullPointerException`. In real APIs, define a clear null policy, use proper input validation, and uphold business invariants.

## 7. How to choose ordering and design modern APIs

When writing or reviewing a method with multiple constraints:

1. **Choose only capabilities actually used.** If a method only needs `description()`, `<T extends Describable>` is enough; do not add `BaseDocument` or `Validatable` unnecessarily.
2. **Put the class bound first**, if present. Then order interface bounds by primary role, readability, and API meaning.
3. **Keep the first bound stable** for public methods in a library, because it determines erasure and can affect binary compatibility.
4. **Prefer small, single-responsibility interfaces** to compose multiple independent behaviors. If a bound combination recurs frequently and genuinely expresses a stable abstraction, consider creating a dedicated composite interface.
5. **Let the compiler infer `T`** when possible. Use explicit type arguments only when inference does not meet the goal, while keeping type semantics consistent.
6. **Check interface compatibility** before adding multiple bounds, especially when they extend generic interfaces or declare methods with overlapping signatures.

For example, if very many methods require the same two behaviors:

```java
interface Processable extends Describable, Validatable {
}
```

When a type implements `Processable`, methods can use `<T extends Processable>`. This is useful **when the combination is a reusable business domain concept**; there is no need to create a new interface solely because one method uses two capabilities together.

Intersection bounds are the right tool to combine multiple **existing contracts** without forcing the entire class model to depend on a new composite interface.

## 8. Practice exercises

### Exercise 1 — Fix bound ordering error

What is wrong with the declarations below? Identify classes/interfaces and rewrite with valid syntax:

```java
interface Named { String name(); }
interface Tagged { String tag(); }
class Entity { long id() { return 1L; } }

// A: sai thứ tự lớp.
// static <T extends Named & Entity & Tagged> void show(T value) { }

// B: sai từ khóa.
// static <T implements Named & Tagged> void print(T value) { }

// C: một T, hai interface.
// static <T extends Named & Tagged> void check(T value) { }
```

**Hint:** The valid version of A must start with `Entity`; B uses `extends`; C already has valid syntax.

### Exercise 2 — Add a required interface

Add the interface:

```java
interface AuditEnabled {
    String auditCode();
}
```

Modify `summarize` in the complete example to also require `AuditEnabled`, and add the implementation to `Invoice`. Print `auditCode()` in the result string.

**Pass criteria:** no manual casting, call with `Invoice` compiles, a class not implementing `AuditEnabled` is rejected at compile time.

### Exercise 3 — Observe erasure

Compare two hypothetical signatures:

```java
static <T extends CharSequence & Comparable<T>> T pickA(T value) {
    return value;
}

static <T extends Comparable<T> & CharSequence> T pickB(T value) {
    return value;
}
```

State the erased type of `T` in each method. After compiling in a test class, use `javap -s` to inspect descriptors:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all BoundsExperiment.java
javap -s BoundsExperiment
```

**Guided answer:** `pickA` erases to `CharSequence`; `pickB` erases to `Comparable`. Both declarations are equivalent in requiring implementation of both interfaces, yet have different descriptors. If putting both methods in the same class, keep the names `pickA` and `pickB` as above to avoid confusion with changing the signature of a single API.

### Exercise 4 — Choose the right bound scope

You need to write a method that only calls `description()` on its argument; consider whether to declare `<T extends BaseDocument & Describable & Validatable>`. Then add requirements to call `id()` and `isValid()` and raise the bounds only as far as needed.

**Pass criteria:** every bound has a purpose, no unchecked casts, able to explain why adding or removing a bound changes which types are accepted.

## 9. Knowledge self-check

| Question | Answer to master |
| --- | --- |
| What does `<T extends A & B>` say? | The same `T` must be a subtype of both `A` and `B`. |
| Can two classes be placed in multiple bounds? | No. At most one class, and if present it must come first. |
| What if there are only interfaces? | You can declare `<T extends A & B & C>`. |
| Is reordering interface bounds always harmless? | No. The first bound determines erasure, so it can change the descriptor and ABI. |
| Why is `<T extends A, U extends B>` not equivalent to `<T extends A & B>`? | The first is two independent type variables; the second is one type variable with two bounds. |
| Can you write `List<? extends A & B>`? | No. Use a type parameter `<T extends A & B>` in the method signature if this combination of requirements is needed. |
| Does the program need Java 5 to practice? | No. Generics and multiple bounds are still supported in modern JDKs. |

### Standard references for deeper study

- [Java Language Specification — §4.4 Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): syntax and validity of bounds.
- [Java Language Specification — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): rule for erasing types to the first bound.
- [Java Language Specification — §4.9 Intersection Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.9): properties of intersections of multiple types.
- [Java Language Specification — §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): type parameter declarations on methods.
- [`javac` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): compiler options and `--release` levels.

In modern practice, the ability to express that **a type must simultaneously satisfy multiple contracts** remains the core reason for using intersection bounds. Remember three technical points: **use `&` to join bounds, put classes before interfaces, and keep the first bound stable in public APIs due to type erasure effects**.
