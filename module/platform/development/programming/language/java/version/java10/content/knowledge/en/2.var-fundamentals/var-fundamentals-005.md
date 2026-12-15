# Distinguishing `var` from Dynamic Typing and `Object` in Java (Java 10+)

## 1. Objectives

After this lesson, you will be able to:
- Explain why `var` is **compile-time local type inference**, and does not turn Java into a dynamically typed language.
- Distinguish the **static type of a variable** from the **actual runtime type of an object**.
- Choose properly between `var`, explicit type declarations, and `Object`, especially when working with methods, generics, and polymorphism.
- Recognize invalid `var` declarations and misleading type-inference cases.

This lesson applies to modern Java (Java 17+); the `var` feature for local variables dates from Java 10.

## 2. Quick comparison of the three concepts

| Criterion | `var` in Java | `Object` in Java | Variables in dynamically typed languages (e.g., JavaScript) |
| --- | --- | --- | --- |
| Nature | Syntax for the compiler to **infer a static type** from the initializer expression | Named **reference type**, the root class of Java classes | A variable can hold values of different types; checking many operations depends on runtime |
| Determining variable type | Right when compiling the declaration | Explicitly `Object` at compile time | Does not fix a static type for the variable in Java's manner |
| Can assign a value of another type? | Only if the value is **compatible with the inferred type** | Can assign references of subclasses of `Object` (including boxed primitives), yet the variable still has static type `Object` | Yes, for example a string and then a number in JavaScript |
| Allowed method calls | Based on the **inferred** static type | Based on static type `Object`; using subclass-specific APIs requires an appropriate check/cast | Typically checked at execution time |
| Does it make Java dynamically typed? | No | No | This is the mechanism of dynamically typed languages themselves, not Java |

**Core principle:** `var` is not a data type named "var"; `Object` actually is a type. Java still checks type compatibility at compile time in both declaration forms.

## 3. `var`: the compiler infers one type and keeps that type

Example:

~~~java
var language = "Java";   // Compiler infers String
language = "Java 21";    // Valid: still String
// language = 21;        // Compile error: int cannot be assigned to String

var count = 10;          // Infers int, not Integer or Object
count = count + 5;       // Valid
// count = 10L;          // Compile error: does not implicitly convert long to int

var boxed = Integer.valueOf(10); // Infers Integer
~~~

In terms of type checking, `var language = "Java";` is equivalent to `String language = "Java";`. The type is decided **once from the initializer expression's type**, not re-inferred from later assigned values. `var` does not implicitly convert every value to `Object`.

`var` does not mean a constant either: the variable can still be reassigned a compatible value. If you want to forbid reassignment, use `final var language = "Java";`.

**Inference follows static type, not runtime type:** with `var element = getElement();`, the inferred type depends on the **declared** return type of `getElement()`, even though the concrete runtime object may belong to a subclass.

## 4. `Object`: broad static type, runtime object may vary

~~~java
Object value = "hello"; // Static type: Object; runtime object: String
value = 42;             // Valid: int is boxed to Integer
value = null;           // Valid for a reference type
// value.toUpperCase(); // Compile error: Object does not declare toUpperCase()
~~~

The variable `value` **always has static type `Object`**, even as it points sequentially to a `String`, an `Integer`, or `null`. The ability to assign objects of different classes stems from inheritance and boxing, not from the variable's type changing dynamically as in JavaScript.

To invoke behavior specific to `String`, check the actual type and use a narrowed variable:

~~~java
Object value = "hello";

if (value instanceof String text) {
    System.out.println(text.toUpperCase()); // HELLO
}
~~~

This is pattern matching for `instanceof`, supported in modern Java (since Java 16). It ensures operations on `text` are safe when the condition holds; it does not turn `Object` into dynamic typing.

Notes:
- `Object` holds references, not primitive values `int`, `boolean`, ... directly; Java uses boxing when needed—for example, `Object o = 42;` creates/obtains an `Integer`.
- Calling `getClass()` reveals the class of a **non-null** object at runtime; it does not change the static type used to check method calls.
- Assigning `Object` to a variable of a narrower type requires an appropriate check/cast; a bad cast can throw `ClassCastException`. In application code, prefer specific interfaces/types when the data contract is known.

## 5. Complete example, compilable and runnable on Java 17+

Create a file named **VarVsObjectDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class VarVsObjectDemo {
    public static void main(String[] args) {
        var text = "Java 10"; // Static type String
        text = text.toUpperCase();
        System.out.println("var text: " + text);

        var number = 10; // Static type int
        number += 5;
        System.out.println("var number: " + number);

        Object value = "hello"; // Static type Object
        value = 42;             // Runtime: Integer via boxing
        System.out.println(
                "Object runtime class: " + value.getClass().getSimpleName());

        value = "hello";
        if (value instanceof String s) {
            System.out.println("Pattern match: " + s.toUpperCase());
        }

        var names = new ArrayList<String>();
        names.add("An");
        System.out.println(
                "Inferred list item: " + names.get(0).toUpperCase());

        var objectTyped = (Object) "start"; // Infers Object, not String
        objectTyped = 99;
        System.out.println(
                "Cast to Object => " + objectTyped.getClass().getSimpleName());

        List<String> asInterface = new ArrayList<>();
        asInterface.add("Binh");
        System.out.println("Interface type item: " + asInterface.get(0));
    }
}
~~~

Run in the directory containing the file, with JDK 17 or newer:

~~~bash
javac VarVsObjectDemo.java
java VarVsObjectDemo
~~~

Exact output:

~~~text
var text: JAVA 10
var number: 15
Object runtime class: Integer
Pattern match: HELLO
Inferred list item: AN
Cast to Object => Integer
Interface type item: Binh
~~~

Explanation of differences:
1. `text` and `number` have clear static types despite being declared with `var`; `toUpperCase()` is valid because `text` is inferred as `String`.
2. `value` is always `Object`; `getClass()` reflects the `Integer` class at runtime, while `instanceof String s` is what lets you safely use string APIs.
3. `names` is inferred as **ArrayList<String>**, so retrieved elements have type `String`, requiring no cast.
4. `objectTyped` is inferred as **Object** because the initializer expression is cast to `Object`. This proves `var` does not automatically favor the runtime type `String`.
5. `asInterface` has static type `List<String>`, while the actual object is `ArrayList<String>`. The explicit syntax keeps the API contract at the interface level.

## 6. Why does `var` easily cause confusion with generics?

Consider two declarations:

~~~java
var data = new ArrayList<>(); // Usually inferred as ArrayList<Object>
data.add("Java");             // Valid
data.add(10);                 // Valid: boxed to Integer, which is also an Object

List<String> names = new ArrayList<>(); // Target type is List<String>
names.add("Java");                      // Valid
// names.add(10);                       // Compile error
~~~

In the first declaration, there is no sufficiently specific target element type, so the diamond operator `<>` infers `Object`. Being able to accept both strings and numbers **does not prove `var` is dynamically typed**: the structure is `ArrayList<Object>`, and each element is a reference type compatible with `Object`.

To preserve element type checking, state generic type information on one side or the other:

~~~java
var names1 = new ArrayList<String>(); // ArrayList<String>
List<String> names2 = new ArrayList<>(); // List<String>
var names3 = List.of("An", "Binh");      // List<String>
~~~

`List.of` creates a list that does not allow adding or removing elements. Even when using `var`, that property of the object **does not change**.

Note on abstraction: `var names1 = new ArrayList<String>();` infers the implementation type `ArrayList<String>`, whereas `List<String> names2 = new ArrayList<>();` declares via the `List<String>` interface. If the code contract should depend on an interface, an explicit declaration is often easier to maintain.

## 7. Syntactic limits of `var` to remember

`var` enables type inference for **local variables with an initializer expression**; it can be used in method bodies, blocks, `for` loop initializers, `for-each` loops, and suitable resource declarations in `try-with-resources`. It does not substitute for types on fields, return types, method parameters, or `catch` parameters.

Examples that **intentionally do not compile**:

~~~java
var missing;                  // Missing initializer expression
var nothing = null;           // Cannot infer type from null alone
var numbers = {1, 2, 3};      // Array initializer needs a suitable type/array creation
var mapper = s -> s.length(); // Lambda lacks a target functional interface
~~~

Correct ways to write those cases:

~~~java
String missing;
String nothing = null;
var numbers = new int[] {1, 2, 3};
java.util.function.Function<String, Integer> mapper = s -> s.length();
~~~

Since Java 11, `var` can also be used in **lambda parameters** under its own rules (parameters in the same lambda must use consistent declaration styles). This feature does not make `var` valid for parameters of a regular Java method.

You cannot directly assign a lambda or method reference to a `var` variable without a target functional interface; use a type such as `Function<String, Integer>` when needed.

## 8. Comparison with dynamic typing in JavaScript

The JavaScript code below is a **cross-language comparison**, not Java code:

~~~javascript
let value = "Java";
value = 42; // Valid: the same variable can hold a string and then a number
~~~

In Java:

~~~java
var value = "Java";
// value = 42; // Compile error, because value already has static type String

Object other = "Java";
other = 42;   // Valid, because both String and Integer are compatible with Object
~~~

The decisive distinction is **compile-time method and conversion checking**: declaring `Object` does not allow directly calling `String`-specific methods, regardless of whether the variable points to a string at runtime.

Java's runtime polymorphism is not dynamic typing either: an interface- or superclass-typed variable can reference a subclass object and invoke the subclass's overridden method version, yet the call must still be valid according to the variable's static type.

## 9. Choosing `var`, explicit type, or `Object`?

| Situation | Preferred approach | Reason |
| --- | --- | --- |
| Local variable whose type is immediately clear from the creation expression | `var user = new User(...);` | Reduces type-name repetition while keeping static type checking |
| Public API or variable meant to express an interface and improve clarity | `List<String> users = new ArrayList<>();` | Exposes the intended abstract contract and generics |
| Expression returns a hard-to-guess type or risks inferring `Object` | Write the explicit type and generic arguments | Helps readers and the compiler stay aligned with the goal |
| Need to store references to objects sharing no suitable common interface | `Object` within a scope with clear type checks | This is an explicit choice of a broad type, with API and casting trade-offs |
| Variable used only in one block and never reassigned | `final var` or `final String` | `final` controls reassignment, independent of type inference |

Do not choose `Object` just to "be able to assign anything" when the data genuinely has a clear structure. Use appropriate interfaces, classes, or generics to avoid pervasive casts and reduce runtime errors.

## 10. Quick self-check

**Question 1.** Given `var x = "hello";`, is `x = 100;` valid? **No.** `x` has static type `String` and does not accept `int`.

**Question 2.** Given `Object x = "hello";`, is calling `x.length()` valid? **No.** Static type `Object` has no `length()`; you must check the type and use a `String` variable.

**Question 3.** Given `var x = (Object) "hello";`, is `x = 100;` valid afterward? **Yes.** The initializer expression has static type `Object`, so `x` is also `Object`; `100` is boxed.

**Question 4.** Why can `var list = new ArrayList<>();` accept both `"A"` and `1`? Because the element type is inferred as `Object` when target information is missing, **not** because the variable's type changes at runtime.

**Key takeaway:** `var` = having the compiler **write the static type name for you**; `Object` = **the name of a broad static type**; dynamic typing = a different mechanism, not enabled by `var` or `Object` in Java.