# Boxing, Unboxing, and Numeric Conversions in Initializer Expressions with `var`

## 1. Problem: Which Expression Determines the Type of a `var` Variable?

Since **Java 10**, `var` lets the compiler infer the type of a local variable from its **initializer expression**. When that expression contains primitive numbers, wrapper objects, or mixed operations, three related mechanisms must be understood:

1. **Boxing**: converting a primitive value to its corresponding wrapper object, such as `int` to `Integer`.
2. **Unboxing**: extracting the primitive value from a wrapper, such as `Integer` to `int`.
3. **Numeric conversions and numeric promotion**: determining the type used to evaluate an operation, such as `byte + short` yielding `int`, and `int + long` yielding `long`.

All of these are language and library rules that **still apply in modern Java**. `var` does not alter them: **the compiler determines the initializer's type according to Java rules, then assigns that type to the declared variable**.

This lesson focuses on **"Boxing, unboxing, and numeric conversions in initializer expressions"**, within the parent topic **"`var` and expressions"**. Examples use Java 17+ and supported standard library APIs.

### After This Lesson, You Should Be Able To

- Distinguish types `int` and `Integer` for a variable declared with `var`.
- Explain when an operation with a wrapper performs unboxing, and what type the operation yields.
- Predict whether `var` infers `int`, `long`, `float`, or `double` in numeric operations.
- Explain the difference between **converting before an operation** and **casting after an operation**, especially with integer division and overflow.
- Recognize the risk of `NullPointerException` when unboxing a wrapper holding `null`.
- Read and run a program verifying types, values, and common errors.

## 2. Distinguishing Primitives and Wrappers

Directly related numeric primitive and wrapper types:

| Primitive | Wrapper | Example creating a wrapper value |
| --- | --- | --- |
| `byte` | `Byte` | `Byte.valueOf((byte) 2)` |
| `short` | `Short` | `Short.valueOf((short) 2)` |
| `int` | `Integer` | `Integer.valueOf(2)` |
| `long` | `Long` | `Long.valueOf(2L)` |
| `float` | `Float` | `Float.valueOf(2.0f)` |
| `double` | `Double` | `Double.valueOf(2.0)` |
| `char` | `Character` | `Character.valueOf('A')` |

`Boolean` is also the wrapper for `boolean`, though not a numeric type; it appears in logical expressions and does not participate in arithmetic addition.

**Primitives** store values directly as primitive types (`int`, `double`, ...). **Wrappers** are reference objects (`Integer`, `Double`, ...), so they can be `null` and commonly appear in generic collections: `List<Integer>`, `Map<String, Double>`. Java generics do not directly use primitive type arguments like `List<int>`.

Wrappers **are not drop-in replacements identical to primitives**: they have reference semantics, can hold `null`, expose methods, and carry allocation/storage or unboxing costs depending on context. For frequently computed numeric data, primitives are usually more suitable when absence is not needed.

## 3. Boxing: Converting a Primitive to a Wrapper

### 3.1. Boxing in Assignment Contexts

~~~java
// Illustrative statements placed inside a method:
int count = 7;
Integer boxed = count;  // boxing conversion: int -> Integer

Long boxedLong = 7L;    // boxing conversion: long -> Long
~~~

The compiler can perform boxing conversion when the target type is the matching wrapper. Writing `Integer boxed = count;` clearly states that variable `boxed` has type `Integer`.

In modern code, wrappers can be created via factory methods:

~~~java
var boxed = Integer.valueOf(7);
~~~

Here `Integer.valueOf(7)` **returns `Integer`**; hence `var boxed` infers **`Integer`**. Do not equate a factory method call with automatic boxing of the whole declaration: the initializer already has a wrapper type.

**There is no need to use deprecated wrapper constructors** like `new Integer(7)`. Factory `valueOf` methods and automatic boxing remain essential knowledge.

### 3.2. `var` Does Not Automatically Box Literals

These two declarations have **different types**:

~~~java
var primitive = 7;                 // int
var wrapper = Integer.valueOf(7);  // Integer
~~~

The literal initializer `7` has type `int`. Because no wrapper type is declared on the left-hand side, `var primitive = 7;` does not trigger boxing to turn it into `Integer`.

Compare:

~~~java
Integer explicitTarget = 7;  // has target type Integer: boxing
var inferredPrimitive = 7;   // infers int, no boxing to create variable
var inferredWrapper = Integer.valueOf(7); // infers Integer
~~~

Rule to remember: **to know the type of `var`, ask what type the initializer has after conversions inside the expression itself; do not mentally insert boxing by thinking `var` is `Object`.**

### 3.3. Boxing Does Not Mean Every Conversion Combination Is Valid

~~~java
Long valid = 7L;     // long -> Long
// Long invalid = 7; // error: int literal does not auto-widen then box to Long
~~~

`7` is `int`, while `7L` is `long`. If `Long` is needed, use an appropriate `long` value (such as `7L`) or a method returning `Long`. Do not assume Java always chains multiple conversions arbitrarily.

With `var`:

~~~java
var n1 = 7;                // int
var n2 = 7L;               // long
var n3 = Long.valueOf(7L); // Long
~~~

All three are valid, yet carry different types.

## 4. Unboxing: Wrappers in Numeric Operations

Unboxing converts a wrapper's value into its corresponding primitive when the context requires a primitive value:

~~~java
Integer boxed = Integer.valueOf(7);
int primitive = boxed;       // unboxing Integer -> int
~~~

In an arithmetic expression:

~~~java
var boxed = Integer.valueOf(7); // Integer
var result = boxed + 2;         // int
~~~

How `boxed + 2` is analyzed:

1. The `+` operator here is **arithmetic addition**.
2. `boxed` has type `Integer`, so it is **unboxed** to `int` to participate in the operation.
3. Literal `2` has type `int`.
4. Adding `int + int` yields a result of type `int`.
5. `var result` infers **`int`**, **not `Integer`**.

Key point: **an initializer using a wrapper does not mean the `var` variable always gets a wrapper type**. The final type is the type of the **entire expression**.

~~~java
var a = Integer.valueOf(3); // Integer
var b = Integer.valueOf(4); // Integer
var sum = a + b;            // int: unbox both then add
var product = a * b;        // int: unbox then multiply
var comparison = a < b;     // boolean: unbox for numeric comparison
~~~

Compare two contexts:

~~~java
var sameReferenceValue = a;  // Integer: copies reference value, no addition needed
var numericValue = a + 0;    // int: arithmetic addition forces unboxing
~~~

To extract a primitive value explicitly, you can call the method directly:

~~~java
var number = Integer.valueOf(12).intValue(); // int
~~~

### 4.1. Autoboxing/Unboxing in Expressions Does Not Mutate a Variable's Type

~~~java
var boxed = Integer.valueOf(5); // compile-time type: Integer
var plusOne = boxed + 1;        // compile-time type: int

boxed = Integer.valueOf(6);    // still Integer
// boxed = 6.5;                // type error: double cannot be assigned to Integer
~~~

With `var`, the variable's type is locked from the initial initializer. Subsequent expressions may **unbox** the value when needed without changing the variable's type definition.

## 5. Numeric Conversions and Binary Numeric Promotion

In arithmetic operations on primitive values, Java applies **binary numeric promotion** to determine a common computation type. When an operand is a numeric wrapper or `Character`, the expression may need to **unbox** before applying promotion.

An easy-to-remember model for binary arithmetic operators `+`, `-`, `*`, `/`, `%`:

1. Unbox wrapper operands if needed.
2. If an operand is `double`, compute using `double`.
3. Else if an operand is `float`, use `float`.
4. Else if an operand is `long`, use `long`.
5. All remaining integer cases promote to `int`.

This summarizes **numeric promotion** for the arithmetic operators listed above. Some other Java operators have separate rules (for example, bit-shift operators), so do not generalize this list to every operator.

| Expression | Initializer type | Why |
| --- | --- | --- |
| `3 + 4` | `int` | `int + int`. |
| `3 + 4L` | `long` | Has a `long` operand. |
| `3 + 4.0f` | `float` | Has `float` and no `double`. |
| `3 + 4.0` | `double` | Has `double`. |
| `3.0f + 4.0` | `double` | `double` takes precedence over `float`. |
| `(byte) 3 + (short) 4` | `int` | Both `byte`/`short` promote to `int`. |
| `'A' + 1` | `int` | `char` in arithmetic promotes to `int`. |
| `Integer.valueOf(3) + 4` | `int` | `Integer` unboxes to `int`, then adds. |
| `Long.valueOf(3L) + 4` | `long` | `Long` unboxes to `long` and `int` widens to `long`. |

Hence the variables below carry different types:

~~~java
var first = (byte) 3;          // byte
var second = (short) 4;        // short
var sum = first + second;      // int
var widened = second + 1L;    // long
~~~

**There is no rule that automatically returns `byte` simply because both operands are `byte`.** Even `(byte) 3 + (byte) 4` creates an expression of type `int`.

### 5.1. Unary Numeric Promotion

Unary operators such as `+` and `-` also have numeric promotion rules:

~~~java
var small = (byte) 3; // byte
var promoted = +small; // int
var negative = -small; // int
~~~

Expressions `+small` or `-small` do not preserve type `byte`; the result type is `int`. For `Byte` or `Short` wrappers, a numeric operator context similarly unboxes and promotes.

### 5.2. `char` and `Character` Wrapper in Arithmetic

~~~java
var letter = 'A'; // char
var numeric = letter + 1; // int: code of 'A' is 65 => 66

var boxedLetter = Character.valueOf('A'); // Character
var nextCode = boxedLetter + 1;          // int: unboxing + promotion
~~~

Both `var` variables on the left infer from the **entire initializer**. `numeric` and `nextCode` have type `int`, not `char` or `Character`.

## 6. Widening, Narrowing, and Cast Placement

**Widening primitive conversion** converts from a narrower range type to a wider one for pairs permitted by Java, such as `int` to `long` or `float` to `double`. **Narrowing primitive conversion** goes the opposite way and can lose information; it usually requires an explicit cast in an expression.

~~~java
var small = 10;           // int
var wide = (long) small;  // long: cast determines initializer type
var fraction = (double) small; // double
~~~

If you want `var` to infer a specific type, place the conversion **directly inside the initializer**:

~~~java
var a = 10;        // int
var b = 10L;       // long
var c = (short) 10; // short
var d = (byte) 10;  // byte
~~~

Not every conversion preserves value:

~~~java
var narrowed = (byte) 128; // byte, value -128
~~~

Here `128` is an integer outside the representable range of `byte`. The cast truncates the value per narrowing rules; it **does not** enable `byte` to store 128.

### 6.1. Casting Before vs. After an Operation Yields Different Results

~~~java
var early = (long) 2_000_000_000 + 1_000_000_000; // long, 3000000000
var late = (long) (2_000_000_000 + 1_000_000_000); // long, -1294967296
~~~

In `early`, one operand is already `long` **before addition**, so the operation executes in `long`. In `late`, `int + int` addition **overflows** before the negative result is converted to `long`.

More natural syntax when `long` is known to be needed:

~~~java
var safe = 2_000_000_000L + 1_000_000_000; // long
~~~

**`var` does not automatically choose `long` because the mathematical result "looks too large" for `int`.** It infers the exact type of the compiled Java expression.

### 6.2. Casting the Result vs. Casting Operands When Adding `byte`s

~~~java
var sum = (byte) 127 + (byte) 1; // int, value 128
var forced = (byte) ((byte) 127 + (byte) 1); // byte, value -128
~~~

Even when each operand is `byte`, addition is performed in `int`. Only a final cast turns the result back into `byte`, potentially losing data. Use narrowing casts only with clear justification and acceptable value bounds; if you want an exception instead of silent overflow in integer addition, consider `Math.addExact` for `int` or `long`.

## 7. Integer Division and Inferring Types from Computed Results

~~~java
var quotient = 5 / 2;            // int, value 2
var fraction = 5 / 2.0;         // double, value 2.5
var earlyCast = (double) 5 / 2; // double, value 2.5
var lateCast = (double) (5 / 2); // double, value 2.0
~~~

- `5 / 2`: both operands are `int`. Java performs integer division, truncating the fractional part toward 0. `quotient` has type `int`.
- `5 / 2.0`: one operand has type `double`; division runs in `double`. `fraction` has type `double`.
- `(double) 5 / 2`: casts the operand **before division**, preserving the fractional part.
- `(double) (5 / 2)`: performs integer division **first, then casts**, unable to recover the lost fraction.

A confusing case with wrappers:

~~~java
var boxedFive = Integer.valueOf(5); // Integer
var ratio = boxedFive / 2;          // int, 2; unboxing then integer division
var preciseRatio = boxedFive / 2.0; // double, 2.5
~~~

There is no "wrapper division" returning `Integer` here; the expression unboxes and applies numeric operator rules.

## 8. Ternary Conditionals Can Trigger Numeric Conversion Rules

The conditional operator `condition ? expression1 : expression2` has its own type rules. If both branches form a **numeric conditional expression**, the result can require unboxing and numeric conversion.

Examples:

~~~java
var numeric = true ? Integer.valueOf(7) : 0; // int
var nullable = true ? Integer.valueOf(7) : null; // Integer
~~~

Key difference:

- `numeric`: the `Integer` branch and `int` literal branch form a numeric conditional expression; the inferred type is `int`.
- `nullable`: the wrapper branch and `null` form a reference conditional expression; the type is `Integer`, which can receive `null` if that branch is chosen.

In real code, if one branch may lack a value, consider resolving `null` explicitly before performing arithmetic to avoid unexpected unboxing.

## 9. Unboxing `null`: A Runtime Error to Prevent

Wrappers can be `null`; primitives cannot. If an operation needs to unbox a wrapper that is currently `null`, the program throws **`NullPointerException`**.

~~~java
Integer missing = null;
// var total = missing + 1; // compiles yet throws NPE at runtime
~~~

`var` does not protect against this error:

~~~java
var missing = (Integer) null; // valid: type is explicitly Integer
// var total = missing + 1;   // runtime error on unboxing
~~~

Distinguish clearly:

- `var missing = null;`: **compile error** because standalone `null` carries no type to infer.
- `var missing = (Integer) null;`: **valid at compile time**; variable has type `Integer` and value `null`.
- `var total = missing + 1;`: valid syntax/types if `missing` is `Integer`, yet **throws `NullPointerException` at runtime** due to unboxing `null`.

Business-appropriate handling options:

~~~java
Integer maybeCount = null;

// If business logic allows defaulting to 0:
int count = maybeCount != null ? maybeCount : 0;

// If a missing value must fail explicitly:
int required = java.util.Objects.requireNonNull(
        maybeCount, "count is required");
~~~

This is an illustrative snippet; the `requireNonNull` line throws an error with a message if `maybeCount` is still `null`. Do not default to 0 if 0 means something different from "no data". With inputs from JSON, databases, or collections holding wrappers, define the semantics of absence before applying numeric operators.

## 10. Common Misconceptions Related to `var`

| Misconception | Accurate understanding |
| --- | --- |
| "`var number = 7` creates an `Integer` via boxing." | Literal `7` is `int`, so `number` is `int`. |
| "If the initializer contains `Integer`, `var` must be `Integer`." | `var x = Integer.valueOf(7) + 1` is `int` due to unboxing and addition. |
| "`byte + byte` has type `byte`." | With normal addition, both promote to `int`. |
| "`Integer` can safely be used everywhere like `int`." | `Integer` can be `null`; unboxing can throw `NullPointerException`. |
| "Casting to `long` after addition fixes `int` overflow." | Once addition overflows, a later cast merely converts the wrong value to `long`. |
| "`var ratio = 5 / 2` becomes `double` because it's division." | `int / int` yields `int`; the result is 2. |
| "Java automatically chains widening + boxing for any value." | Conversions must follow context rules; `Long value = 7;` is not a valid declaration. |
| "`var` is dynamically typed so it can switch from `Integer` to `Double`." | The variable's type is inferred **once at compile time**; later assignments must be compatible. |
| "Wrappers are immutable so `==` always compares numbers accurately." | `==` between two wrapper references tests object identity; use `equals` or compare primitives after handling `null` appropriately. |

## 11. Complete Java 17+ Example and Predicted Output

Create a file **`VarBoxingNumericDemo.java`**:

~~~java
public class VarBoxingNumericDemo {
    static String kind(int value) {
        return "int";
    }

    static String kind(long value) {
        return "long";
    }

    static String kind(double value) {
        return "double";
    }

    static String kind(Integer value) {
        return "Integer";
    }

    public static void main(String[] args) {
        Integer boxedViaAssignment = 7;       // automatic boxing
        var boxed = Integer.valueOf(7);       // Integer
        var sum = boxed + 2;                  // int
        var widened = boxed + 2L;             // long
        var promoted = (byte) 3 + (short) 4;  // int

        var divided = 5 / 2;                  // int: 2
        var fraction = 5 / 2.0;               // double: 2.5
        var tooLate = (double) (5 / 2);       // double: 2.0

        var overflow = 2_000_000_000 + 1_000_000_000;  // int overflow
        var safe = 2_000_000_000L + 1_000_000_000;     // long

        System.out.println("assignment wrapper=" + kind(boxedViaAssignment));
        System.out.println(
                "boxed=" + kind(boxed)
                + ", sum=" + kind(sum)
                + ", widened=" + kind(widened)
        );
        System.out.println("promoted=" + promoted + ", type=" + kind(promoted));
        System.out.println(
                "division=" + divided
                + ", fraction=" + fraction
                + ", castAfter=" + tooLate
        );
        System.out.println("overflow=" + overflow + ", safe=" + safe);

        var missing = (Integer) null;
        try {
            var invalid = missing + 1; // unboxing null
            System.out.println(invalid);
        } catch (NullPointerException ex) {
            System.out.println("null unboxing: NullPointerException");
        }
    }
}
~~~

Run in the file's directory using JDK 17 or newer:

~~~bash
javac VarBoxingNumericDemo.java
java VarBoxingNumericDemo
~~~

**Expected stdout:**

~~~text
assignment wrapper=Integer
boxed=Integer, sum=int, widened=long
promoted=7, type=int
division=2, fraction=2.5, castAfter=2.0
overflow=-1294967296, safe=3000000000
null unboxing: NullPointerException
~~~

### Why Use Overloads of `kind`?

Java selects the `kind(...)` overload matching the **type of the passed expression**:

- `boxedViaAssignment` and `boxed` have type `Integer` → `kind(Integer)` overload.
- `sum` and `promoted` have type `int` → `kind(int)` overload.
- `widened` has type `long` → `kind(long)` overload.

This lets the output show **compile-time types** rather than guessing from printed values. This example verifies that `var` infers types after the conversions actually occurring in the initializer.

### Why Is the Overflow `-1294967296`?

Adding two `int` numbers happens in 32-bit `int` arithmetic and does not automatically widen to `long`. The mathematical sum `3_000_000_000` is outside the `int` range, so the `int` value wraps around to `-1_294_967_296`. Only when `L` is added to an operand does addition execute in `long` and yield `3_000_000_000`.

### Why Didn't the Unboxing Line Halt the Program?

`missing` has type `Integer` with value `null`. The expression `missing + 1` requires primitive `int`, so unboxing throws `NullPointerException`. The `catch` block specifically catches this exception and prints a fixed message, allowing the demo to finish.

## 12. Practice Analyzing Initializers Without Running Code

Before looking at the answers, predict each variable's type:

~~~java
var a = Byte.valueOf((byte) 4);
var b = a + 1;
var c = 1 + 2L;
var d = 1.0f + 2.0;
var e = Character.valueOf('A') + 1;
var f = (short) (4 + 5);
var g = (short) 4 + (short) 5;
var h = true ? Integer.valueOf(7) : 0;
var i = true ? Integer.valueOf(7) : null;
var j = Integer.parseInt("12");
var k = Integer.valueOf("12");
~~~

**Answers with explanations:**

| Variable | Type | Why |
| --- | --- | --- |
| `a` | `Byte` | `Byte.valueOf(...)` returns the wrapper. |
| `b` | `int` | `Byte` unboxes to `byte`, then promotes to `int` to add `1`. |
| `c` | `long` | `int + long` executes in `long`. |
| `d` | `double` | `float + double` executes in `double`. |
| `e` | `int` | `Character` unboxes to `char`, then promotes to `int`. |
| `f` | `short` | Cast is applied **after** addition. |
| `g` | `int` | Each `short` operand promotes to `int` before addition. |
| `h` | `int` | Numeric conditional expression unboxes the wrapper and has type `int`. |
| `i` | `Integer` | Wrapper branch and `null` form a reference conditional expression. |
| `j` | `int` | `Integer.parseInt` returns a primitive. |
| `k` | `Integer` | `Integer.valueOf(String)` returns a wrapper. |

Try replacing `var` with your predicted type name and compiling to verify. When an expression is unclear, trace **each operand → conversions → operator kind → result type**, and only then infer the variable's type.

## 13. Applying to Real-World Code

**Choose primitives for pure numeric calculations.** For instance, row counts, indices, and retry attempts can usually use `int` or `long`. `var` fits well when the initializer makes the type obvious:

~~~java
var retryCount = 3;  // int
var maxBytes = 1024L; // long
~~~

**Use wrappers only with a clear reason.** Such as generic collections, API signatures, or representing missing data. Guard against `null` before applying numeric operators; never assume automatic unboxing is always safe.

**Make types explicit for critical numeric expressions.** If counting or summing risks exceeding `int`, make an operand `long` **before the operation**. If fractional parts must be kept, use `double` or a business-appropriate decimal type before dividing. For currency requiring exact decimal math, consider `BigDecimal` created from decimal strings or suitable numeric sources, rather than trusting `double` to represent every tenth exactly.

**Do not overuse `var` to obscure important types.** For example, a calculation returning `double` when `long` was intended can be hard to spot if variable names and expressions are unclear. Explicit types or descriptive variable names sometimes improve readability.

**Evaluate against supported JDKs and APIs.** The rules in this lesson do not require installing JDK 10; Java 17 and newer JDKs enforce them. Do not use deprecated wrapper constructors to learn boxing/unboxing.

## 14. Self-Check Checklist

- [ ] Determine the **exact type of the initializer**, rather than guessing from the `var` variable name.
- [ ] Distinguish `var a = 7;` (**`int`**) from `var b = Integer.valueOf(7);` (**`Integer`**).
- [ ] Know when numeric operators need to **unbox** wrappers and when `null` might be encountered.
- [ ] Apply **binary numeric promotion** following `double → float → long → int` for relevant arithmetic operations.
- [ ] Remember `byte`, `short`, and `char` normally promote to `int` in arithmetic.
- [ ] Do not cast **after** an overflowing addition or integer division expecting to recover the result.
- [ ] Know when to use `L`, `f`, `d` literals or cast **before** the operation.
- [ ] Avoid using `==` to compare values of two wrapper references when value equality is intended.
- [ ] Verify types using overloads or the IDE/compiler rather than relying solely on `println` values.

## 15. Official References for Deeper Reading

- [JLS Java 25 §14.4 — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): type inference for local variable declarations using `var`.
- [JLS Java 25 §5.1.7 — Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7): primitive-to-wrapper conversions.
- [JLS Java 25 §5.1.8 — Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.8): wrapper-to-primitive conversions and the `null` case.
- [JLS Java 25 §5.6 — Numeric Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.6): numeric promotion in operations.
- [JLS Java 25 §15.17 and §15.18 — Multiplicative/Additive Operators](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html): division, addition, operand type conversions, and results.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): semantic foundation of `var` since Java 10.

**Takeaway:** `var` does not perform boxing, unboxing, widening, or narrowing by itself. **The initializer expression itself follows Java's conversion rules**, and that expression's result type is the static type that `var` infers for the variable.
