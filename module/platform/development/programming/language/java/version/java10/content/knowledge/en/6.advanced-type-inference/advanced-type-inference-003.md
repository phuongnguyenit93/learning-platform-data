# Intersection Types and Non-Denotable Types in Declarations with `var`

## 1. Why Is This an Important Part of Advanced Type Inference?

In Java, most variables are declared using familiar type names:

~~~java
String name = "Java";
List<String> names = List.of("A", "B");
Runnable task = () -> System.out.println("run");
~~~

However, the Java compiler also works with **types that cannot be represented directly using ordinary type syntax at a local variable declaration site** (*non-denotable types*). Examples:

- **Intersection types**, representing a value that simultaneously satisfies multiple type constraints, such as `Runnable & AutoCloseable`.
- **Anonymous class types**, which have a compiler-generated type identity but no class name to write out.
- **Wildcard capture types**, such as an internal type formed when accessing `List<? extends Number>`; this case has its own rules to prevent internal type variables from "leaking" out of an expression.

Since Java 10, `var` allows inferring certain of these non-denotable types instead of forcing a local variable to have an explicit type name. This remains a mechanism of **statically typed Java**: the variable has a type determined at compile time, and accessible methods are decided based on that type. There is no runtime dynamic type named `var`.

**Learning goals:** After this lesson, you will be able to explain intersection types, distinguish *denotable/non-denotable*, use `var` safely with anonymous classes, understand upward projection of wildcard captures, predict compile errors, and choose explicit types when clear API design is needed.

This lesson uses only rules still valid in modern Java, cross-referenced against **Java Language Specification (JLS) `4.9, `4.10.5, and `14.4.1**.

## 2. What Does "Non-Denotable" Mean?

In the context of this lesson, a *denotable* type is one that can be expressed with valid type name syntax at the corresponding Java position, such as `String`, `List<String>`, `List<? extends Number>`, or `int[]`. A *non-denotable* type can exist during the compiler's type checking, yet has no equivalent explicit local variable declaration syntax.

**Three cases must be distinguished:**

| Case | Where can the type appear? | Can the exact type be written in the type position of a local variable declaration? |
| --- | --- | --- |
| `List<String>` | Declarations, parameters, return types... | Yes: `List<String> xs = ...;` |
| `Runnable & AutoCloseable` | Intersection casts, type parameter bounds, compiler-inferred types... | Cannot write `Runnable & AutoCloseable task = ...;` |
| Anonymous class type `new Object() { ... }` | Anonymous class creation expression; compiler assigns a type identity | No class name to write out in Java code |
| Capture of `? extends Number` | Internal type when the compiler processes generic wildcards | No ordinary Java name like `CAP#1` to put into source code |

**Not being writable in a declaration** does not mean the type "is not real," "is an error," or "Java automatically converts it to `Object`." It only refers to **source-syntax expressibility at a specific position**. Intersection types still have valid syntax in casts and generic bounds; wildcards have `? extends ...` syntax, whereas the **specific capture variable** created by the compiler does not.

Example of two declarations that are both valid yet have different properties:

~~~java
// Example inside a method body:
CharSequence text = "Java";                           // one explicit type
var both = (CharSequence & Comparable<String>) "Java"; // inferred intersection type
~~~

With `text`, only members permitted via `CharSequence` are visible at compile time. With `both`, the compiler knows the value is treated as **both** `CharSequence` and `Comparable<String>`.

## 3. Intersection Type: A Value Satisfying Multiple Types Simultaneously

### 3.1. Concept and syntax

An **intersection type** has the form:

~~~text
T1 & T2 & ... & Tn
~~~

and denotes a value satisfying **all** constraints `T1`, `T2`, ..., not merely one of them.

For example, `Runnable & AutoCloseable` requires the object to have both `run()` behavior and resource support for `close()`. It differs from an OR/union: an object that implements only `Runnable` without implementing `AutoCloseable` does not satisfy the intersection type.

JLS `4.9 specifies that intersection types can arise from generic bounds, casts, capture conversion, and least upper bound (LUB) computation.

### 3.2. Using an intersection cast with `var`

Consider a class implementing both interfaces:

~~~java
class WorkerResource implements Runnable, AutoCloseable {
    @Override
    public void run() {
        System.out.println("running");
    }

    @Override
    public void close() {
        System.out.println("closed");
    }
}
~~~

Inside a method, you can write:

~~~java
var resource = (Runnable & AutoCloseable) new WorkerResource();
resource.run();
resource.close();
~~~

Here:

1. `new WorkerResource()` creates an object satisfying both interfaces.
2. The cast `(Runnable & AutoCloseable)` tells the compiler to treat the expression as having an **intersection type**.
3. `var resource` preserves the appropriate intersection type of the initializer.
4. Therefore both `run()` and `close()` can be called through `resource`.

The snippet above illustrates syntax; wherever `close()` is called via `AutoCloseable`, `Exception` must be handled or declared if required by the method signature. The complete program in section 8 uses `main(... ) throws Exception` to address this.

You cannot write:

~~~java
// INVALID: an intersection is not valid explicit LocalVariableType syntax
// Runnable & AutoCloseable resource = new WorkerResource();
~~~

If you only declare `Runnable resource = new WorkerResource();`, the variable has compile-time type `Runnable`, so `resource.close()` cannot be called directly. If you only declare `AutoCloseable`, `run()` cannot be called directly. With `var` and an intersection cast initializer, both facets are preserved in the inferred type.

### 3.3. Intersection types in generic bounds

The `&` sign is also valid in another position: **the bound of a generic type parameter**:

~~~java
static <T extends Runnable & AutoCloseable> void execute(T task) throws Exception {
    task.run();
    task.close();
}
~~~

The `execute` method accepts only a type `T` satisfying both interfaces simultaneously. Here `T` is a **type parameter name writable in source**, while `Runnable & AutoCloseable` is an **intersection bound**. This syntax differs from writing `Runnable & AutoCloseable` directly as the type of a local variable.

When using a class bound and interface bounds, ordering and validity must also follow Java rules; for instance, the class bound must appear first in the list. For recurring API needs, creating **a named interface** extending the required interfaces makes signatures and documentation easier to understand.

### 3.4. Example with more than just simple marker interfaces

~~~java
var info = (CharSequence & Comparable<String>) "Java";
System.out.println(info.length());            // 4
System.out.println(info.compareTo("Java"));   // 0
~~~

`String` implements both `CharSequence` and `Comparable<String>`, so this cast is valid. The `info` variable allows calling:

- `length()` from `CharSequence`.
- `compareTo(String)` from `Comparable<String>`.

An intersection cast **does not create a new class or copy the object**. It provides a compile-time type expressing multiple constraints and, where appropriate, requires runtime cast checks.

### 3.5. Intersection types can arise from least upper bound (LUB) computation

When an expression can return multiple reference types, such as the two branches of a conditional operator, the compiler sometimes computes a **least upper bound**, and the result may contain multiple shared interfaces, represented as an intersection type.

Conceptually: if two different classes both implement `Serializable` and `CharSequence`, the common type computed by the compiler may contain both constraints, depending on the exact shapes of the input types and LUB rules.

**Do not guess** the exact type of a complex conditional expression solely from class names; consult JLS `4.10.4 or use the compiler/IDE. If the code only needs `CharSequence` functionality, an explicit declaration `CharSequence value = ...;` usually states intent more clearly than keeping a long, hard-to-predict intersection type.

## 4. Anonymous Class Type: A Real Type Without a Name to Write Back

### 4.1. Why is an anonymous class non-denotable?

Example:

~~~java
var report = new Object() {
    String title = "Java";
    String summary() {
        return title + " 10";
    }
};
System.out.println(report.summary()); // Java 10
~~~

The expression `new Object() { ... }` creates an **anonymous class** extending `Object`, with an added `title` field and `summary()` method. This anonymous class type is fully known to the compiler at the declaration site, yet the programmer **has no source class name** to write in a variable declaration.

With `var report`, Java infers the **actual anonymous class type**, so `report.summary()` is accepted by the compiler within the appropriate scope.

Meanwhile:

~~~java
Object report = new Object() {
    String title = "Java";
    String summary() {
        return title + " 10";
    }
};
// report.summary(); // compile error: Object does not have summary()
~~~

Both snippets create an anonymous class object, but the **declared types of the variables differ**. The second case only exposes the `Object` API through the `report` variable.

### 4.2. Important limitations

- An anonymous class has no Java name for the author to write as a data type for fields, parameters, or public return types.
- Custom members of an anonymous class can be accessed through a `var` variable in **contexts with appropriate access rights**; this does not mean all `private` members of an object automatically become public.
- If the object is assigned to `Object` or another interface, the compile-time type of the target variable only displays members of `Object`/that interface.
- Do not use anonymous class + `var` to bypass long-term API design. When data must be passed among multiple classes/methods, create an appropriate **named class, record, or interface**.

For small, immutable, modern data objects, a named `record` is often a clearer solution:

~~~java
record Report(String title, int count) {}

// Inside a method:
var report = new Report("Java", 10);
System.out.println(report.title()); // Java
~~~

Records are another feature of modern Java; the snippet above is only a design suggestion **when a named type is needed**, not a definition of a non-denotable type.

## 5. Wildcard Capture: Internal Types and Upward Projection

### 5.1. Wildcards `?` and capture types are different

Example:

~~~java
List<? extends Number> numbers = List.of(4, 5);
~~~

`List<? extends Number>` is **a denotable type**. It states that the list contains elements of some specific type that is a subtype of `Number`, though at the use site it is unknown whether that is `Integer`, `Double`, or another suitable subclass.

When accessing data or calling generic methods, the compiler may create a temporary internal type, often displayed in error messages as `CAP#1 extends Number`. This is called a **capture variable** and is not a type name you are allowed to type into source code.

Suppose:

~~~java
List<? extends Number> numbers = List.of(4, 5);
var first = numbers.get(0);
System.out.println(first.intValue()); // 4
~~~

The value from `get(0)` is analyzed with capture rules. In the declaration `var first`, **upward projection** eliminates the internal capture variable from the initializer's type, so `first` can be used as `Number` and `intValue()` can be called. This is a good case for understanding the mechanism; you should not rely on a `CAP#1` name shown by an IDE or compiler as a writable source type.

### 5.2. Why must the compiler perform upward projection?

JLS `14.4.1 specifies:

1. Take the type `T` of the initializer **when viewed as a standalone expression**, without a target type from the left-hand side of the declaration.
2. The type of the variable is the **upward projection** of `T` with respect to the synthetic type variables mentioned in `T`, per JLS `4.10.5.
3. If `T` is the *null type*, the `var` declaration is rejected.

Upward projection finds a suitable supertype that **no longer references synthetic capture variables**. Depending on the generic structure, projection may reduce the type to an upper bound or use wildcards (`? extends ...`, `? super ...`, `?`). It **does not mean every non-denotable type is turned into `Object`**.

**Why?** If a capture variable were kept across multiple statements, the scope of the internal type would extend beyond the expression that produced the capture. Upward projection maintains a safe boundary: capture variables do not "leak" into subsequent statements just because `var` was used.

### 5.3. Avoid misconceptions about permission to add elements

~~~java
List<? extends Number> source = List.of(4, 5);
var first = source.get(0); // Number via inference/projection rules
// source.add(first);       // compile error
~~~

Even though `first` is used as `Number`, the list `List<? extends Number>` can still be a list of a specific subtype unknown to the caller. You cannot add an arbitrary `Number` to it; `var` does not remove wildcard type-safety restrictions.

Conversely, you can write:

~~~java
Number value = source.get(0); // valid when only Number is needed
~~~

Using an explicit type is often easier to understand when the business logic only needs `Number` methods.

### 5.4. The `getClass()` example also shows a complex yet writable type

~~~java
var clazz = "Java".getClass();
~~~

Per JLS `14.4.1, `clazz` has an inferred type equivalent to `Class<? extends String>` (it does not automatically become `Class<String>`). Here the wildcard type **has writable syntax**; this example shows that `var` does not only infer simple types, not that `Class<? extends String>` itself is non-denotable.

## 6. Cases Where `var` Accepts and Rejects Initializers

The following table distinguishes **allowed non-denotable initializers** from **initializers that cannot be inferred**:

| Syntax (inside a method) | Valid? | Reason |
| --- | --- | --- |
| `var n = 10;` | Yes | Simple `int` type, denotable. |
| `var a = new Object() { int x = 1; };` | Yes | Preserves anonymous class type. |
| `var b = (Runnable & AutoCloseable) resource;` | Yes if cast is valid | Preserves intersection type. |
| `var c = "Java".getClass();` | Yes | Infers `Class<? extends String>`. |
| `var d = numbers.get(0);` | Yes if `numbers` is appropriate | Captures if present, upward-projected. |
| `var e = null;` | No | Initializer has the *null type*, rejected by the JLS. |
| `var f = () -> "Hello";` | No | Lambda lacks a target type in a standalone expression. |
| `var g = String::length;` | No | Method reference lacks a target type. |
| `var h;` | No | Missing initializer. |
| `var x = 1, y = 2;` | No | `var` does not support multiple declarators in one declaration. |

**Key distinction:** `null` is also a type without a name in Java's type model, yet `var x = null;` **is rejected**, while anonymous class types and intersection types **can be inferred**. Therefore one cannot claim "`var` accepts every non-denotable type."

If you want to use a lambda/method reference, provide a **target type**:

~~~java
java.util.function.Supplier<String> factory = () -> "Hello";
java.util.function.ToIntFunction<String> length = String::length;
~~~

Or you can write a functional cast so the initializer already has a clear type:

~~~java
var factory = (java.util.function.Supplier<String>) () -> "Hello";
~~~

This is a different usage from intersection type inference; choose whichever is clearest for the code being maintained.

## 7. Semantic Differences to Remember

### 7.1. `var` is not "dynamic typing"

~~~java
var text = "Java"; // String
// text = 10;       // error: int cannot be assigned to String
~~~

The variable's type is decided once by the initializer at **compile time**. For an anonymous class, the variable's type is that anonymous class type; for an intersection cast, the variable's type carries the intersection constraints. The compiler does not continually recompute the type after assignments.

### 7.2. Rewriting the type name on the left is not always equivalent

~~~java
var named = new java.util.ArrayList<String>(); // ArrayList<String>
java.util.List<String> asInterface = new java.util.ArrayList<>();
~~~

Two variables may refer to objects of the same kind yet have **different declared types**: one is `ArrayList<String>`, the other is `List<String>`. With anonymous classes and intersection types, sometimes it is **impossible** to write a local variable declaration with an exact equivalent explicit type.

### 7.3. Distinguish non-denotable types, inaccessible types, and erased types

- **Non-denotable**: the type cannot be expressed in source syntax at the declaration position under consideration, e.g., an anonymous class type or intersection type.
- **Inaccessible**: a type name may exist, but current code is restricted from accessing it by package/module/access modifiers.
- **Type erasure**: a compile-time generic implementation rule; it does not turn `var` into a runtime object holding a list of all interfaces in an intersection.

These concepts relate to the Java type system, yet are **not synonymous** with one another.

## 8. Standalone Program: Verifying Anonymous Classes, Intersection Types, and Projection

Create the file **`AdvancedVarTypesDemo.java`**:

~~~java
import java.util.List;

public class AdvancedVarTypesDemo {
    static final class Dual implements Runnable, AutoCloseable {
        @Override
        public void run() {
            System.out.println("run");
        }

        @Override
        public void close() {
            System.out.println("close");
        }
    }

    static void showFirst(List<? extends Number> numbers) {
        var first = numbers.get(0);
        System.out.println("first=" + first.intValue());
    }

    public static void main(String[] args) throws Exception {
        var both = (Runnable & AutoCloseable) new Dual();
        both.run();
        both.close();

        var text = (CharSequence & Comparable<String>) "Java";
        System.out.println(
                "intersection=" + text.length() + "/" + text.compareTo("Java"));

        var anonymous = new Object() {
            String title() {
                return "local";
            }
        };
        System.out.println("anonymous=" + anonymous.title());

        var clazz = "alpha".getClass();
        System.out.println("class=" + clazz.getSimpleName());

        showFirst(List.of(4, 5));
    }
}
~~~

Run with **JDK 17 or newer**:

~~~bash
javac AdvancedVarTypesDemo.java
java AdvancedVarTypesDemo
~~~

**Stdout output:**

~~~text
run
close
intersection=4/0
anonymous=local
class=String
first=4
~~~

### Exact explanation of the output lines

1. **`run` and `close`:** variable `both` has the intersection type `Runnable & AutoCloseable`, so both methods can be called. The signature `main throws Exception` satisfies the possibility of `close()` declaring a checked exception on the interface.
2. **`intersection=4/0`:** `text.length()` is 4 and `text.compareTo("Java")` is 0, demonstrating that both interfaces contribute API to the `text` variable.
3. **`anonymous=local`:** `anonymous` has the anonymous class type, so the `title()` method declared by the anonymous class can be called.
4. **`class=String`:** `clazz` has a type matching `Class<? extends String>`; the simple name of the runtime class is `String`.
5. **`first=4`:** `numbers.get(0)` originates from a wildcard; inference and upward projection allow `first` to be used as `Number` to call `intValue()`.

The example uses the standard Java library and still-supported features. It requires neither reflection nor declaring compiler-internal types such as `CAP#1`.

## 9. When to Use `var`, and When to Declare a Named Type?

| Purpose | Option to consider | Why |
| --- | --- | --- |
| Short local processing with an anonymous class | `var local = new Object() { ... };` | Allows accessing local members of the anonymous class. |
| Value must satisfy multiple interfaces simultaneously at one use site | `var both = (A & B) instance;` | Preserves intersection type after cast; avoids switching back and forth between A/B. |
| Generic constraint used across multiple methods | `<T extends A & B>` | The calling interface expresses the constraint via a type parameter. |
| Intersection type is a long-lived business contract | Declare a named interface/class | Easier to read, reuse, and document as an API. |
| Only need to read a `Number` element from `List<? extends Number>` | `Number item = source.get(0);` | Sufficiently expressive without exposing capture complexity. |
| Generic or wildcard type is non-obvious | Declare explicitly if it clarifies semantics | Reduces risk of misunderstanding the inferred type. |
| Public API, fields, parameters, or return types | Named and accessible type | Java 10's `var` is primarily for valid local declarations. |

**Practical rule:** use `var` because the code becomes clearer, not simply because type inference can produce a very complex type. When an API needs stability, a named abstraction is usually better than an overly detailed anonymous type or intersection type.

## 10. Common Errors and How to Diagnose Them

### "Because `var` is used, the variable's type must be `Object`"

False. With `var anonymous = new Object() { String title(){...} };`, the compiler can preserve the anonymous class type and allow calling `anonymous.title()`. With `Object anonymous = ...;`, that custom member is not in the variable's API. **Do not blindly replace `var` with `Object` assuming the code will behave equivalently.**

### "Intersection types cannot be written anywhere in Java"

False. `Runnable & AutoCloseable` is valid in **casts** and type parameter bounds such as `<T extends Runnable & AutoCloseable>`. What is invalid here is writing it verbatim as an **explicit local variable type**: `Runnable & AutoCloseable x = ...;`.

### "The inferred type must always have a writable Java name"

False. JLS `14.4.1 allows `var` to infer anonymous class types and intersection types. `var` itself does not force a conversion to `Object` if doing so would discard the expression's API.

### "Wildcard capture and wildcard are the same thing"

Not quite. `? extends Number` is a **writable** type argument; a capture variable like `CAP#1` is a compiler **internal** concept. Upward projection handles how synthetic capture types appear in the type of a `var` variable.

### "`var` preserves every capture variable as-is"

False. The variable's type is determined by upward projection with respect to synthetic type variables. This prevents internal capture variables from extending their scope past the original expression.

### "`var x = null;` infers a non-denotable type so it is valid"

False. The null type is **explicitly rejected** in the JLS. Likewise, standalone lambdas or method references lack an appropriate target type for inference in a `var` declaration.

### "An intersection type means any method of any object can be called"

False. Only members provided by the component types of the intersection and satisfying access/type-checking rules can be called. An intersection type is a **logical AND of constraints**, not a bypass of type checking.

## 11. Practice Questions

**Question 1.** Why do the two lines below behave differently at compile time?

~~~java
var a = new Object() {
    String name() { return "A"; }
};
Object b = new Object() {
    String name() { return "B"; }
};
System.out.println(a.name());
// System.out.println(b.name()); // compile error
~~~

**Answer:** `a` has the anonymous class type containing member `name()`. `b` is explicitly declared as `Object`, which does not have `name()`. The difference lies in the **compile-time type of the variable**, not that the runtime class lacks it.

**Question 2.** Why can `var both = (Runnable & AutoCloseable) value;` call both `run()` and `close()`, whereas `Runnable only = ...;` only sees `run()`?

**Answer:** The intersection type preserves both constraints of the cast expression; the explicit type `Runnable` specifies only one interface. The cast must also be valid for the runtime value.

**Question 3.** Is `Runnable & AutoCloseable x = ...;` valid as a local variable declaration?

**Answer:** No. An intersection type cannot be written in that syntax in a local variable type position. It can be expressed in a cast, generic bound, or inferred via `var`.

**Question 4.** How do `List<? extends Number>` and `CAP#1 extends Number` differ?

**Answer:** `List<? extends Number>` is a source type with a writable wildcard. `CAP#1` denotes a synthetic capture variable created by the compiler during generic analysis. `var` uses upward projection so that capture variables do not leak into subsequent statements.

**Question 5.** Can `var f = () -> 42;` be used to create a `Supplier<Integer>`?

**Answer:** No. A standalone lambda lacks a target type. Write `Supplier<Integer> f = () -> 42;` or cast the lambda to a functional interface if a typed expression is needed for `var` to infer.

**Question 6.** What type does `var clazz = "Java".getClass();` have, and is it an anonymous type?

**Answer:** The described type is `Class<? extends String>`. This is a **denotable** generic type, not an anonymous class type. One should not equate *complex types* with *non-denotable types*.

## 12. Application Checklist

- [ ] Determine the initializer's type by Java's rules, not by guessing from the word `var`.
- [ ] Understand an intersection type as a value satisfying **all** components `A & B`.
- [ ] Distinguish intersection cast/generic bound from local variable declaration syntax.
- [ ] Know that an anonymous class type can be preserved in a `var` variable and loses custom API when upcast.
- [ ] Distinguish source-syntax wildcards from compiler synthetic capture variables.
- [ ] Understand upward projection as removing synthetic type variables from the `var` variable's type.
- [ ] Remember that `var x = null;`, standalone lambdas, and standalone method references remain invalid.
- [ ] Consider a named interface/record/class if data extends beyond the local scope.
- [ ] Verify complex initializers with `javac` and the JLS when IDE-inferred types are hard to read.

## 13. Official References

- [Java Language Specification 25, `14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4.1): `var` type inference formula, intersection/anonymous type examples, and upward projection rules.
- [Java Language Specification 25, `4.9 — Intersection Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.9): definition of intersection types and where they arise.
- [Java Language Specification 25, `4.10.4 — Least Upper Bound](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10.4): how the compiler finds a common supertype of multiple types.
- [Java Language Specification 25, `4.10.5 — Type Projections](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10.5): upward/downward projection and synthetic type variables.
- [Java Language Specification 25, `5.1.10 — Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10): wildcard capture rules.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): design goals of `var` since Java 10.

**Final Takeaway:** `var` can hold an **intersection type** or **anonymous class type** that cannot be written directly in a local variable declaration; however, synthetic **capture variables** in the initializer's type are handled via **upward projection**, and certain expressions such as `null` or standalone lambdas remain ineligible for inference. This is a static type-checking mechanism that remains fully valid in modern Java.