# Relationship Between the Initializer Expression's Type and the Variable's Type in Java 10+ (`var`)

In Java, `var` lets the compiler infer the **static type of a local variable** from the **type of its initializer expression**. This feature dates back to Java 10 and continues to apply in modern Java. Most importantly: the type is determined **once at compile time**, does not change with later assignments, and does not depend on the actual runtime class of the object.

## 1. Core inference rule

```java
var variableName = initializerExpression;
```

With this declaration, the compiler determines the type of `initializerExpression` as an independent expression, then infers the type for `variableName`. Afterward, every assignment and every method call on the variable is type-checked just as when you declare the type explicitly.

```java
var count = 10;          // type of count is int
count = 20;              // valid
// count = "hai mươi";  // compile error: String cannot be assigned to int
```

You can think of `var count = 10;` as type-equivalent to `int count = 10;`. `var` is not a default `Object` type, is not dynamic typing, and does not alter how Java checks types.

**Distinguish three concepts:**

- **Static type of the expression:** the type the compiler determines for the right-hand expression, based on language rules and the declared types of its operands/methods.
- **Static type of the variable:** the type the compiler assigns to the variable declared with `var`; it governs which assignments, members, and overloads are valid.
- **Actual runtime class:** the class of the object currently referenced by the variable; it may be a subclass of the static type and can change after a valid assignment.

According to the specification, given an initializer expression type `T`, Java applies *upward projection* to certain internal inferred types (such as capture types) to arrive at the variable's type. In ordinary cases, you can directly understand that **the variable's type is the static type of the initializer expression**.

## 2. Whatever type the initializer has, the variable receives the corresponding type

| Declaration | Inferred type | Why |
| --- | --- | --- |
| `var a = 10;` | `int` | Integer literal defaults to `int` when within range. |
| `var b = 10L;` | `long` | The `L` suffix makes the literal have type `long`. |
| `var c = 2.5;` | `double` | Floating-point literal defaults to `double`. |
| `var d = 2.5f;` | `float` | The `f` suffix specifies `float`. |
| `var enabled = true;` | `boolean` | Boolean expression. |
| `var title = "Java";` | `String` | String literal has type `String`. |
| `var codes = new int[]{1, 2};` | `int[]` | Array creation expression has type `int[]`. |
| `var users = new ArrayList<String>();` | `ArrayList<String>` | The `new` expression returns a concrete class type. |
| `var names = List.of("An", "Bình");` | `List<String>` | Return type of the generic call is inferred as `List<String>`. |

The table above describes **compile-time** types, not the class name that `getClass()` might return at runtime. For instance, `List.of(...)` returns an object of a library implementation class, yet the static type of the expression remains `List<String>`.

## 3. The type of the whole expression, not just individual values

Java operators apply rules such as *numeric promotion*, integer division, or casting before `var` performs inference. Therefore, you must ask: **what type does the entire right-hand expression have?**

```java
var quotient = 5 / 2;                 // int, value 2
var precise = 5.0 / 2;                // double, value 2.5
var promoted = (short) 1 + (short) 2; // int, value 3
var small = (short) 1;                // short
var widened = (long) 5;              // long
var decimal = 3 + 0.5f;               // float, value 3.5f
```

- `5 / 2` is division on two `int` values, so it produces `int`; `var` does not automatically pick `double` to keep the fractional part.
- In arithmetic addition, `byte`, `short`, and `char` are normally promoted to `int`; thus adding two `short` values still produces `int`.
- An explicit cast can change the type of the **initializer expression**. For example, `(long) 5` has type `long`, while `(short) 1` has type `short`.

```java
var amount = 10;        // int
// amount = 10L;        // error: long is not implicitly converted to int
var amountLong = 10L;   // long right from the declaration
```

If you need a specific numeric type, make the initializer expression's type clear or use an explicit type declaration.

## 4. Static type differs from runtime class and affects polymorphism

An object may belong to a subclass, yet if the initializer expression is declared to return a supertype or interface, the `var` variable also receives that **supertype/interface type**.

```java
static Number createNumber() {
    return Integer.valueOf(7);
}

// Inside a method:
var number = createNumber();   // static type: Number
number = Double.valueOf(3.5); // valid: Double is a Number
System.out.println(number.intValue()); // calls a member of Number
```

Even though `createNumber()` initially returns an `Integer` object, the type of the method call expression is `Number` per the method declaration. When `Double` is assigned later, the variable's type remains `Number`.

Conversely:

```java
var direct = Integer.valueOf(7); // type Integer
// direct = Double.valueOf(3.5); // error: Double is not an Integer

var fromCast = (Number) Integer.valueOf(7); // type Number
fromCast = Double.valueOf(3.5);             // valid
```

**Consequence for overloading:** Java selects overloads based on the static type of the argument at compile time, not based on the runtime class of the object.

```java
static String describe(Number n)  { return "Number"; }
static String describe(Integer n) { return "Integer"; }

// Inside a method:
var x = Integer.valueOf(1);           // Integer
var y = (Number) Integer.valueOf(1);  // Number
System.out.println(describe(x));      // Integer
System.out.println(describe(y));      // Number
```

When you want a variable to represent a general contract, an explicit declaration is often clearer and more flexible:

```java
List<String> names = new ArrayList<>();
names = new LinkedList<>();            // valid: both implement List<String>

var concrete = new ArrayList<String>(); // type ArrayList<String>
// concrete = new LinkedList<String>(); // error: LinkedList is not ArrayList
```

`var` does not automatically guess that you "want to use `List`" instead of `ArrayList`.

## 5. Generics: lacking a target type can lead to `Object` inference

This is where the relationship between the initializer expression and the variable is most easily misunderstood. With an explicit declaration, the type on the left can act as a **target type** to help infer type arguments. With `var`, the initializer expression is evaluated as an independent expression; the left-hand side provides no analogous target type.

```java
List<String> first = new ArrayList<>(); // diamond receives List<String> context
var second = new ArrayList<>();         // ArrayList<Object>
var third = new ArrayList<String>();    // ArrayList<String>
var fourth = List.of("A", "B");          // List<String>
```

In `second`, the diamond operator `<>` has no sufficiently specific constraint, so the generic constructor typically infers `Object`; the variable's type is `ArrayList<Object>`. This is **not** `ArrayList<String>`, nor does it turn into `ArrayList<String>` after `second.add("A")`. In `fourth`, the arguments `"A"` and `"B"` provide the information needed to infer `String`.

Similarly for generic methods with no input data to infer from:

```java
var empty1 = Collections.emptyList();             // List<Object>
var empty2 = Collections.<String>emptyList();     // List<String>
List<String> empty3 = Collections.emptyList();    // List<String> from target type
```

These examples require `import java.util.*;`. When a generic type parameter affects the API or type safety, specify the type argument or declare the type on the left; do not expect `var` to infer an intent that the expression does not express.

## 6. Method calls, conditional operator, casts, and arrays

**Method calls:** the variable's type is based on the return type *resolved at compile time*, including type arguments inferred from the call; it is not based on the actual object returned.

```java
var sizes = List.of("a", "bb").stream()
        .map(String::length)
        .toList(); // List<Integer> (toList exists since Java 16)
```

**Conditional operator `?:`:** both branches participate in the typing rules for the **entire** conditional expression. Only afterward does `var` receive the result.

```java
boolean flag = true;
var numeric = flag ? 1 : 2L;           // long, value 1L
var message = flag ? "OK" : "Retry";   // String
var floating = flag ? 1 : 2.5;        // double, value 1.0
```

When the two branches have different reference types, the common type can be complex (such as a supertype or an intersection type). Do not assume Java picks the type of the branch executed at runtime; both branches are checked at compile time.

**Casts:** a cast changes the static type of the expression when the cast is valid, so it can directly affect the variable's type:

```java
var value1 = Integer.valueOf(5);          // Integer
var value2 = (Number) Integer.valueOf(5); // Number
```

**Arrays:** the expression `new int[]{...}` has a definite type, whereas the shorthand initializer syntax `{...}` requires an explicit target type:

```java
var good = new int[]{1, 2, 3}; // int[]
int[] alsoGood = {1, 2, 3};
// var bad = {1, 2, 3};        // compile error
```

## 7. When an expression lacks enough information for a valid type

`var` cannot resolve every expression. The following declarations **do not compile**:

```java
// var noInitializer;                    // missing initializer expression
// var nothing = null;                   // null literal does not determine a specific type
// var handler = () -> System.out.println("hi"); // lambda requires a target type
// var comparer = String::compareTo;     // method reference requires a target type
// var values = {1, 2, 3};              // shorthand array initializer requires a target type
// var result = System.out.println("x"); // void expression has no value to assign
```

The fix is to supply a target type when the expression requires one:

```java
String nullable = null;
Runnable handler = () -> System.out.println("hi");
Comparator<String> comparer = String::compareTo;
int[] values = {1, 2, 3};

// var can be used if the expression already has a type via an appropriate cast:
var nullableWithType = (String) null; // String
var typedHandler = (Runnable) () -> System.out.println("hi"); // Runnable
```

The `Comparator` examples require `import java.util.Comparator;`. `var` does not prevent a reference-type variable from receiving `null` later; it simply cannot infer a type from **only the `null` literal** upon initialization.

## 8. Complete compilable and runnable example

Save the following code to `VarInitializerTypeDemo.java` (Java 17 or newer):

```java
import java.util.ArrayList;
import java.util.List;

public class VarInitializerTypeDemo {
    static Number makeNumber() {
        return Integer.valueOf(7);
    }

    static String choose(Number n) {
        return "Number";
    }

    static String choose(Integer n) {
        return "Integer";
    }

    public static void main(String[] args) {
        var count = 10;                         // int
        var total = 10L;                         // long
        var ratio = 5 / 2;                       // int
        var exactRatio = 5.0 / 2;                // double
        var text = "Java";                       // String

        var fixed = new ArrayList<String>();     // ArrayList<String>
        fixed.add("A");
        var inferred = List.of("A", "B");         // List<String>

        var empty = new ArrayList<>();           // ArrayList<Object>
        empty.add("C");

        var number = makeNumber();               // Number
        var overload = choose(number);           // selects choose(Number)
        number = Double.valueOf(3.5);            // Number remains the static type

        var choice = true ? 1 : 2.5;             // double
        var numbers = new int[]{1, 2, 3};        // int[]

        System.out.println("count=" + count + ", total=" + total);
        System.out.println("ratio=" + ratio + ", exactRatio=" + exactRatio);
        System.out.println("text=" + text);
        System.out.println("fixed=" + fixed + ", inferred=" + inferred);
        System.out.println("empty=" + empty);
        System.out.println("overload=" + overload);
        System.out.println("numberType=" + number.getClass().getSimpleName()
                + ", number=" + number);
        System.out.println("choice=" + choice + ", len=" + numbers.length);
    }
}
```

Compile and run:

```bash
javac VarInitializerTypeDemo.java
java VarInitializerTypeDemo
```

Exact output:

```text
count=10, total=10
ratio=2, exactRatio=2.5
text=Java
fixed=[A], inferred=[A, B]
empty=[C]
overload=Number
numberType=Double, number=3.5
choice=1.0, len=3
```

Key explanation: `number` has **static type `Number`** because `makeNumber()` is declared to return `Number`; the selected overload is `choose(Number)` right at compile time. After assigning `Double`, `number.getClass()` reports the runtime class as `Double`, yet the static type of `number` remains `Number`.

## 9. How to choose between `var` and an explicit type

- Use `var` when the initializer expression's type is immediately obvious and keeps the code readable, such as `var count = 0;` or `var names = List.of("A", "B");`.
- Use an explicit type when you want to emphasize an **interface/supertype contract**, such as `List<String> names = new ArrayList<>();`.
- Check numeric literals, the `/` operator, numeric promotion, `?:`, and casts carefully: they determine the expression's type **before** the variable's type is inferred.
- With generic factories/diamonds lacking strong context, write the type arguments or variable type explicitly to avoid unintended `Object` inference.
- With lambdas, method references, `null`, and `{...}` array initializers, supply a valid target type via declaration/cast or rewrite the expression.
- Do not rely on a second assignment, later method calls, or `getClass()` to guess the type that `var` inferred.

## 10. Self-check

Inside a method with a variable `boolean flag = true;`, determine the static types of the variables and indicate whether the last declaration compiles:

```java
var a = 2 + 3.0;
var b = (short) 1;
var c = List.of(1, 2);
var d = new ArrayList<>();
var e = flag ? 1 : 2L;
// var f = null;
```

Answer: `a` is `double` (`double` operand); `b` is `short` (cast); `c` is `List<Integer>` (`Integer` arguments via boxing and type inference); `d` is `ArrayList<Object>` (diamond lacking target type); `e` is `long` (numeric conditional expression); `f` is invalid because `null` provides no inferable type. Requires `import java.util.List;` and `import java.util.ArrayList;` for this example.

**Takeaway:** `var` omits repeating the type declaration, not Java's static type system. Determine **the type of the entire initializer expression at compile time**; that is the basis for understanding the variable's type, assignment behavior, and valid calls.

## Official references

- [Java Language Specification, §14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4.1).
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286).
- [OpenJDK FAQ on local-variable type inference](https://cr.openjdk.org/~briangoetz/jep-286/lvti-faq.html).