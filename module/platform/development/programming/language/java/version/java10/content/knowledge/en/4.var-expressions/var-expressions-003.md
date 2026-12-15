# Difference Between `var` Inference and Constant Narrowing in Assignment in Java

## Lesson Objectives

When learning Java 10+ and declaring variables with `var`, a confusing question often arises: why does `byte a = 100;` compile whereas `var a = 100;` creates an `int` variable rather than a `byte`? Both are processed by the compiler before the program runs, yet **they are two distinct rules**.

After this lesson, you can:
- Determine a variable's type when using `var` and integer literals.
- Explain when Java allows automatic narrowing of *constant expressions* in assignment contexts.
- Distinguish `var`, explicit target types, `(byte)` casts, and the use of `final`.
- Recognize errors when a value exceeds range, when an expression is no longer constant, or when an expression has type `long`.

> The rules below still apply in modern Java. Examples run standalone on JDK 17 or later; `var` for local variables has been supported since Java 10.

## 1. Two Similar-Looking Declarations with Different Types

~~~java
byte small = 100;       // small has type byte
var number = 100;       // number has type int
var another = (byte) 100; // another has type byte
~~~

**`byte small = 100;` — conversion in an assignment context.** The left-hand side explicitly specifies the target type `byte`. On the right-hand side, `100` is an *integer literal* of type `int`, but it is also a constant expression whose value is known at compile time. Because 100 is within the range of `byte`, Java allows a special narrowing conversion from `int` to `byte` without writing `(byte)`.

**`var number = 100;` — local-variable type inference.** The left-hand side does not provide a `byte` target type. The compiler determines the type of the initializer expression `100` as `int` and infers that `number` also has type **`int`**. Java **does not choose the smallest primitive type capable of holding the value**.

**`var another = (byte) 100;` — inference from a cast expression.** The expression `(byte) 100` has type `byte`, so `another` is inferred as `byte`. Here, the `byte` type comes from the explicit cast written in the initializer expression, not from `var` narrowing `100`.

Important rule: **Whether a value fits in `byte` does not by itself determine the type of `var`**. The static type of the initializer expression determines the inferred type.

## 2. What Is Constant Narrowing in Assignment Contexts?

According to the *assignment contexts* rules in the Java Language Specification (JLS §5.2), a constant expression of type `byte`, `short`, `char`, or `int` can be narrowed to **`byte`, `short`, or `char`** when its value is representable in the target type.

Common limits to remember:

| Target type | Value range |
| --- | --- |
| `byte` | -128 to 127 |
| `short` | -32,768 to 32,767 |
| `char` | 0 to 65,535, representing a UTF-16 code unit |

All of the following examples are valid:

~~~java
byte a = 127;             // 127 is an int constant and fits in byte range
byte b = 40 + 2;          // 40 + 2 is an int constant expression with value 42
short c = 20_000 + 100;   // int constant expression with value 20_100
char letter = 65;         // Character 'A' has UTF-16 code 65
~~~

Key detail: `40 + 2` normally has **expression type `int`**; thanks to the `byte` target type and the fitting constant value, the declaration `byte b = 40 + 2;` is accepted. Do not interpret this as integer addition in Java producing a `byte` by itself.

**Not every small number is automatically narrowed.** The following declarations are **intentional compile errors**:

~~~java
// byte tooLarge = 128;  // 128 exceeds the maximum byte value
// short tooLarge = 32768;
// char negative = -1;    // char cannot hold negative values
// byte fromLong = 100L;  // 100L has type long, outside this constant narrowing rule
~~~

Even though the value of `100L` could fit in a `byte`, the special rule in §5.2 does not allow directly assigning a *`long` constant* to `byte` in that way.

## 3. Why Doesn't `var` Perform Constant Narrowing?

When declaring a local variable with `var`, JLS §14.4.1 specifies evaluating the initializer expression **as a standalone expression, without an assignment context toward a declared target type**. Hence there is no `byte` target type to trigger the constant narrowing rule of §5.2.

Comparison:

| Declaration | Result | Reason |
| --- | --- | --- |
| `byte x = 100;` | Valid, `x: byte` | Has target type `byte`; `int` constant is within range |
| `var x = 100;` | Valid, `x: int` | Literal `100` has type `int` |
| `var x = (byte) 100;` | Valid, `x: byte` | Cast expression has type `byte` |
| `short x = 10 + 20;` | Valid, `x: short` | `int` constant expression has value 30 |
| `var x = 10 + 20;` | Valid, `x: int` | Result of addition expression has type `int` |
| `char x = 65;` | Valid, `x: char` | `int` constant 65 fits `char` |
| `var x = 65;` | Valid, `x: int` | `var` infers from `int` literal |
| `var x = 'A';` | Valid, `x: char` | Character literal `'A'` already has type `char` |
| `var x = 100L;` | Valid, `x: long` | `L` suffix gives type `long` |
| `var x = 1.0;` | Valid, `x: double` | Floating-point literal defaults to `double` |

Treat each row in the table as an **independent declaration**; if copying into the same block, rename `x` to avoid duplicate declarations.

## 4. Compilable and Runnable Demonstration Program on Java 17+

Save as **VarAndConstantNarrowingDemo.java**:

~~~java
public class VarAndConstantNarrowingDemo {
    static String typeOf(byte value) {
        return "byte";
    }

    static String typeOf(int value) {
        return "int";
    }

    public static void main(String[] args) {
        byte explicitByte = 100;
        short explicitShort = 40 + 2;
        char letter = 65;

        var inferredInt = 100;
        var inferredByte = (byte) 100;
        var inferredFromByte = explicitByte;
        var promoted = explicitByte + 1;

        final int LIMIT = 120;
        byte fromConstant = LIMIT;
        Byte boxed = 42;

        System.out.println("byte explicit: " + typeOf(explicitByte));
        System.out.println("var literal: " + typeOf(inferredInt));
        System.out.println("var cast: " + typeOf(inferredByte));
        System.out.println("var from byte: " + typeOf(inferredFromByte));
        System.out.println("var byte + 1: " + typeOf(promoted));
        System.out.println("short value: " + explicitShort);
        System.out.println("char value: " + letter);
        System.out.println("from constant: " + fromConstant);
        System.out.println("boxed value: " + boxed);
    }
}
~~~

Open a terminal in the directory containing the file and run:

~~~bash
javac VarAndConstantNarrowingDemo.java
java VarAndConstantNarrowingDemo
~~~

Standard output:

~~~text
byte explicit: byte
var literal: int
var cast: byte
var from byte: byte
var byte + 1: int
short value: 42
char value: A
from constant: 120
boxed value: 42
~~~

**Observations:**

- The two methods `typeOf(byte)` and `typeOf(int)` demonstrate overload selection based on **compile-time static type**. The output `var literal: int` shows the compiler does not infer `byte` from the value 100.
- `var inferredFromByte = explicitByte;` has type `byte` because the initializer expression is a `byte` variable. Using `var` does not always infer `int`.
- `explicitByte + 1` has type `int` due to *binary numeric promotion* rules for integer operations; hence `promoted` is `int`.
- `final int LIMIT = 120;` is a primitive constant variable initialized with a constant expression; `byte fromConstant = LIMIT;` is valid because the value is known at compile time and fits within `byte`.
- `Byte boxed = 42;` is valid thanks to a special case in assignment contexts: from the `int` constant 42, Java allows narrowing to `byte` followed by boxing to `Byte`. Do not confuse this mechanism with `var` automatically inferring `Byte`.

These examples rely solely on Java language capabilities still used in current JDKs; no external libraries are needed.

## 5. When a Value Is Within `byte` Range Yet Still Cannot Be Assigned Directly

Constant narrowing **does not depend merely on the actual runtime value**, but on whether the right-hand side is a valid constant expression.

### 5.1. Ordinary `int` Variables Are Not Constant Expressions

~~~java
int ordinary = 100;
// byte a = ordinary;  // Compile error: int -> byte requires a suitable conversion

var inferred = 100;
// byte b = inferred;  // Similar error: inferred has type int

byte c = (byte) ordinary; // Valid: explicit cast
~~~

Even though both `ordinary` and `inferred` hold 100, they are ordinary `int` variables. Java does not use information about their *current value* to narrow automatically when assigning to `byte`.

### 5.2. `final` Only Helps If It Satisfies the Definition of a Constant Variable

~~~java
final int LIMIT = 127; // Constant variable: final, primitive, initializer is a constant expression
byte a = LIMIT;        // Valid

final int computed = 60 + 10;
byte b = computed;     // Valid, since 60 + 10 is a constant expression

final int runtime = Integer.parseInt("100");
// byte c = runtime;   // Error: initializer calls a method, not a constant expression
~~~

A `final` variable cannot be reassigned after initialization, but **not every `final` variable is a constant variable in the Java language**. When the value must be computed by a method call at runtime, the compiler does not apply the same constant narrowing exception.

Similarly, `final var k = 100;` still infers `k` as `int`; the `final` keyword does not cause `var` to choose a narrower type.

### 5.3. Non-Constant Expressions: `byte` with Addition

~~~java
byte a = 10;
byte b = 20;

// byte sum = a + b;   // Error: a + b has type int and is not a compile-time constant
var sum = a + b;       // Valid: sum has type int
byte narrowed = (byte) (a + b);
~~~

Even when both variables `a` and `b` have type `byte`, integer addition normally promotes operands to `int`. `var sum` accurately reflects the result type of the addition expression.

If storing the result in `byte` is required, check range conditions. Explicit casting can lose data: `(byte) 128` produces `-128`, whereas `byte x = 128;` reports a compile error. A safe choice during calculation is using `int` for the result and converting to `byte` only after confirming the result lies in `[-128, 127]`.

## 6. Constant Narrowing in Assignment Does Not Apply Everywhere Constants Are Used

Variable assignment contexts and method argument passing contexts follow different conversion rules.

The following example **demonstrates a compile error**:

~~~java
static void acceptByte(byte value) {
    System.out.println(value);
}

// acceptByte(100); // Error: passing an int literal to a byte parameter does not auto-narrow
~~~

For the method above, valid calls are:

~~~java
acceptByte((byte) 100);
byte value = 100;
acceptByte(value);
~~~

These two snippets are **illustrative code placed in an appropriate class and method**, not a standalone program. Likewise, assignment to a variable with an explicit target type should not be extrapolated into a rule for all expressions or all method calls.

In addition, compound assignment operators (e.g., `byte x = 1; x += 1;`) have their own conversion rules. That does not prove ordinary assignment `x = x + 1` is valid; in that case `x + 1` is `int`. When explaining `var` inference, inspect **the type of the initializer expression**, without mixing it with the compound-assignment exception.

## 7. Should You Choose `var` or an Explicit Type?

**Write `byte`, `short`, `char` explicitly when the storage type is part of the requirement**, such as binary protocols, data contracts, or APIs specifying exact types:

~~~java
byte protocolCode = 100;
short packetCount = 250;
char initial = 'A';
~~~

**Use `var` when the expression's type is clear** and you genuinely want to keep its type:

~~~java
var code = 100;             // int
var longCode = 100L;        // long
var byteCode = (byte) 100;  // byte
~~~

Do not choose `var` simply because the current number is small and assume it saves memory like `byte`. The purpose of `var` is to reduce repetitive type names, **not to optimize numeric type sizes**. For arithmetic expressions, especially literals and operators `+`, `-`, `*`, know the rules that determine an expression's type.

Also avoid using casts to hide potential out-of-range values. If data requires `byte` but input may exceed range, validate the range first, then cast intentionally.

## 8. Self-Check Questions

Read each line as an independent declaration and determine the type/result or compile error:

~~~java
byte a = 10 + 20;
var b = 10 + 20;
var c = (short) 10;
short d = 32767;
// short e = 32768;
int f = 12;
// byte g = f;
final int h = 12;
byte i = h;
// byte j = 12L;
var k = 12L;
~~~

**Answers:**

1. `a` is `byte`, because `10 + 20` is an `int` constant expression with value 30 and fits in `byte`.
2. `b` is `int`, because the result of adding two `int` literals has type `int`.
3. `c` is `short`, because the initializer expression has a `(short)` cast.
4. `d` is `short`; `e` errors because 32,768 exceeds `short`.
5. `f` is `int`; `g` errors because `f` is not a constant expression.
6. `h` is an `int` constant variable; `i` is `byte`, valid because 12 fits in `byte`.
7. `j` errors because `12L` has type `long`; `k` has type `long`.

## 9. Key Takeaways and Official References

- **`var`**: determines the variable's type from **the initializer expression's type**, with the expression evaluated standalone, rather than picking the smallest type that can hold the value.
- **Constant narrowing on assignment**: requires an **explicit target type**, a constant expression of an allowed type, and a value within the target type's range.
- **Casts `(byte)`, `(short)`, `(char)`**: explicitly change the expression's type, risking data loss if the value is out of range.
- **`final`**: does not make `var` infer a narrower type; only `final` variables satisfying the definition of a *constant variable* participate in constant expressions according to language rules.

References:
- [JLS §14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4.1): type of local variables declared with `var`.
- [JLS §5.2 — Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.2): conditions for narrowing constant expressions on assignment.
- [JLS §4.12.4 — `final` Variables](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.12.4): definition of constant variables.
- [JLS §15.29 — Constant Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.29): expressions evaluated as constants at compile time.

**Conclusion:** `byte x = 100;` and `var x = 100;` differ because the first has **target type `byte`** for the constant narrowing rule, whereas the second directly infers **type `int` of the expression `100`**. Both are statically type-safe and remain the rules of modern Java.
