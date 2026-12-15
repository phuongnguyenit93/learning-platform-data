# `var` in Java: Type Is Determined at Compile Time

## Lesson objectives

After this lesson, you will be able to explain why `var` (local variable type inference, introduced in Java 10) **remains a static type-checking mechanism**, predict a variable's type from its initializer expression, distinguish a variable's static type from the actual runtime class of the object, and recognize type-inference cases that cause errors or are inappropriate.

## 1. How does the compiler determine the type of `var`?

For a local variable declaration of the form `var variableName = expression;`, the Java compiler analyzes the **type of the right-hand expression** during compilation and uses that type as the **static type of the variable**. From that point on, every assignment, method call, and operation on the variable is checked against the inferred type, just as when you write an explicit type.

~~~java
var soLuong = 10;       // Inferred type: int
var ten = "Java";       // Inferred type: String
var tyLe = 1.5;         // Inferred type: double

soLuong = 20;           // Valid: int -> int
ten = "Java 17";        // Valid: String -> String
// soLuong = "hai mươi"; // Compile error: cannot assign String to int
~~~

Three points to remember:

1. `var` **is not a dynamic data type** and does not make a variable automatically change type on a new assignment.
2. `var` **does not default to Object**. The inferred type can be a primitive type (`int`, `double`, ...), class, interface, array, or parameterized generic type.
3. **The static type is fixed at compile time**. The value and object referenced by the variable may change while the program runs, but every use of the variable must still be compatible with that static type.

The first example above is just a snippet placed inside a method; a full program to compile and run follows later.

## 2. Runnable Java 17+ example

Save the following entire code to a file named **VarCompileTimeDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class VarCompileTimeDemo {
    public static void main(String[] args) {
        var count = 10;                       // int
        count += 5;

        var title = "Java";                   // String
        var names = new ArrayList<String>(); // ArrayList<String>
        names.add("An");
        names.add("Bình");

        List<String> view = names;
        var first = view.get(0);              // String, because view is List<String>

        System.out.println(count);
        System.out.println(title.toUpperCase());
        System.out.println(first);
        System.out.println(names.size());
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac VarCompileTimeDemo.java
java VarCompileTimeDemo
~~~

Exact output:

~~~text
15
JAVA
An
2
~~~

Explanation:

- The expression `10` has type `int`, so `count` is `int`; compound addition assignment preserves `int` type checking.
- The string `"Java"` has type `String`; the compiler knows `title.toUpperCase()` exists.
- The expression `new ArrayList<String>()` has type `ArrayList<String>`; `var` preserves this concrete type, including generic information.
- `view` is declared as `List<String>`, so `view.get(0)` returns `String` per the API's static type, and `first` is also inferred as `String`.

Replacing `var count = 10;` with `int count = 10;` does not make the variable "more static": both are type-checked right at compile time. `var` simply omits the repeated type name when the type is already clear from the expression.

## 3. Static type differs from the runtime object's class

Java supports polymorphism: a variable can have a broader static type than the class of the referenced object. `var` infers from the **static type of the initializer expression**, not by inspecting the actual object to guess a more specific type.

Save this standalone example to **StaticVsRuntimeDemo.java**:

~~~java
public class StaticVsRuntimeDemo {
    public static void main(String[] args) {
        Object source = "Java";

        var fromObject = source;           // Static type: Object
        var fromCast = (String) source;    // Static type: String

        System.out.println(fromObject.getClass().getSimpleName());
        System.out.println(fromCast.toUpperCase());
    }
}
~~~

~~~bash
javac StaticVsRuntimeDemo.java
java StaticVsRuntimeDemo
~~~

~~~text
String
JAVA
~~~

Although `fromObject.getClass()` shows that the current object is a `String`, calling `fromObject.toUpperCase()` **does not compile**, because that method is not declared on the static type `Object`. Conversely, the cast `(String) source` gives the initializer expression the type `String`, so `fromCast.toUpperCase()` is valid. Casting is only safe when the object is actually compatible; otherwise, Java may throw a `ClassCastException` at runtime.

Therefore, distinguish two questions: **"Which methods does the compiler allow calling?"** (based on static type) and **"Which class does the object belong to?"** (checked at runtime). `var` participates only in the first question.

## 4. Inspecting the initializer expression to predict the type

| Declaration | Inferred static type | Notes |
| --- | --- | --- |
| `var n = 10;` | `int` | An integer literal defaults to `int` when its value fits. |
| `var n = 10L;` | `long` | The `L` suffix specifies a `long` literal. |
| `var p = 2.5;` | `double` | A decimal literal defaults to `double`. |
| `var p = 2.5f;` | `float` | The `f` suffix produces a `float`. |
| `var s = "Hello";` | `String` | Not `Object`. |
| `var a = new int[]{1, 2};` | `int[]` | Array creation expression has an explicit type. |
| `var x = new ArrayList<String>();` | `ArrayList<String>` | Preserves the concrete type and generic type argument. |
| `var x = List.of("An", "Bình");` | `List<String>` | Generic method return type is inferred from the arguments. |

Two examples showing that **type inference does not change Java's evaluation rules**:

~~~java
var a = 7 / 2;     // int, value 3: integer division
var b = 7.0 / 2;   // double, value 3.5
~~~

The compiler also applies standard generic inference rules. For instance:

~~~java
var list1 = new ArrayList<>();          // ArrayList<Object>
List<String> list2 = new ArrayList<>(); // List<String>
~~~

In `list1`, there is no target type `List<String>` to guide the diamond operator `<>`, so the element type is inferred as `Object`; adding both `String` and `Integer` will be accepted. In `list2`, the explicit declaration provides generic context and blocks wrong element types right at compile time. **Do not assume `var` will infer the element type you expect if the initializer expression does not carry enough information.**

## 5. Cases where valid type inference is not possible

`var` requires an initializer expression with sufficient type information. The snippets below **intentionally demonstrate compile errors** (do not merge them directly into the runnable program in section 2):

~~~java
var x;                 // Error: no initializer expression
var y = null;          // Error: cannot infer type from null alone
var a = 1, b = 2;      // Error: cannot declare multiple variables with var in one declaration
var numbers = {1, 2};  // Error: array initializer has no target type
~~~

Valid ways to write them when needed:

~~~java
String y = null;
var numbers = new int[]{1, 2};
~~~

Lambdas and method references also need a **target functional type** to determine how they are invoked; the following example cannot use `var` directly for the lambda expression:

~~~java
// var doubleIt = n -> n * 2;  // Error: lambda has no target type
java.util.function.IntUnaryOperator doubleIt = n -> n * 2;
~~~

In modern Java, `var` is used for **local variables** whose type can be inferred, including `for` loop variables, `for-each` loop variables, and resources declared in `try-with-resources` when syntactically valid. `var` is not used as the type of fields, method return types, or regular method parameters. Since Java 11, `var` syntax is also supported for **explicitly declared lambda parameters**; this syntax is separate from inferring a type from a local variable initializer expression.

## 6. When to use `var` vs. writing an explicit type?

Consider `var` if the right-hand expression makes the type clear to the reader and the variable has a short scope:

~~~java
var names = new ArrayList<String>();
var total = invoiceCount + pendingCount; // Suitable if the operands have clear types in context
~~~

Prefer an explicit type when **the type is part of the design intent**, such as wanting to depend on an interface instead of a concrete implementation class:

~~~java
List<String> names = new ArrayList<>();
~~~

Here, the variable has static type `List<String>`. If you write `var names = new ArrayList<String>();`, the static type will be `ArrayList<String>`; later lines of code might accidentally rely on methods available only on that concrete class. Choose syntax based on what the maintainer needs to understand, not merely the number of characters typed.

You should also write explicit types or clear literals when it is easy to confuse `int`/`long`, `float`/`double`, or generic element types. `var` does not make risky conversions valid and does not replace API design: parameter types, return types, and public contracts still need to be declared clearly.

## 7. Self-check understanding

Given the following lines, determine the compile-time types and which lines report errors:

~~~java
var id = 100;
var label = "item";
var value = (Object) label;

id = 101;
// id = 101L;
// value.toUpperCase();
~~~

Answer: `id` has type `int`, `label` has type `String`, and `value` has type `Object` due to the cast expression. `id = 101` is valid; `id = 101L` will report an error because a `long` value cannot be automatically assigned to an `int` variable that way. `value.toUpperCase()` will also report an error because type `Object` does not declare that method, even though the underlying object may be a `String`.

**Conclusion:** In Java 10 and above, `var` is a way for the compiler to **infer the static type once at a local variable declaration**. It helps reduce repeated type names, while preserving Java's type-checking system throughout compilation and execution.