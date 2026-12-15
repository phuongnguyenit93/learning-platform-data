# Combining Numeric Results and Type Conversions in `switch` Expressions

## 1. Objective: know how the result type is determined

Since Java 14, `switch` expressions are stable syntax: every selected branch must produce **a value** (using `case ... -> expression` or `yield expression` inside a block). The result can have type `int`, `long`, `double`, `Integer`, `Number`, or an appropriate reference type. **The selector type** in `switch (selector)` and **the result type** of `switch` are two separate concerns.

For example, the selector here is `int`, but the required result is `double`:

~~~java
double price = switch (choice) {
    case 0 -> 10;     // int is widened to double
    case 1 -> 12.5;   // double
    default -> 0.0;   // double
};
~~~

This is an illustrative snippet placed inside a method with variable `int choice`, not a standalone program. Java checks **all result expressions** for type compatibility at compile time; at runtime, Java **evaluates only the selected branch**. Two mechanisms must be distinguished:

- **Poly expression (target-typed expression):** `switch` appears in an assignment or invocation context with a target type, such as `double total = switch (...) { ... };` or `acceptNumber(switch (...) { ... });`. The target type is passed into each result expression; each branch must be compatible with that type.
- **Standalone expression (self-inferred type):** there is no suitable target context, typically `var total = switch (...) { ... };`. Java infers **a single common type** from the branches according to language rules. `var` is not a known target type that forces the branches.

Consequently, the exact same set of branches can lead to **different** types and boxing/unboxing behavior depending on where `switch` is used. These rules are defined in the current Java Language Specification (§15.28 and §5.6), not a deprecated legacy mechanism.

## 2. Target-typed case: checking conversions per branch

When writing `T result = switch (...) { ... };` with a concrete type `T`, `switch` is a poly expression with target type `T`. Every `case ->` expression and every `yield` expression is checked for compatibility with `T`.

Key conversion categories:

| Target type and branch | Outcome | Mechanism |
| --- | --- | --- |
| `double` ← `int` branch | Valid | Widening primitive `int -> double` |
| `long` ← `int` branch | Valid | Widening primitive `int -> long` |
| `byte` ← `int` constant branch `100` | Valid | Narrowing of *an integer constant within representable range* |
| `byte` ← `int` constant branch `128` | Compile error | `128` exceeds `byte` range (−128…127) |
| `int` ← `double` branch `2.5` | Compile error | No automatic narrowing `double -> int` |
| `Number` ← `int` branch `7` | Valid | Boxing `int -> Integer`, then reference widening to `Number` |
| `Number` ← `double` branch `2.5` | Valid | Boxing `double -> Double`, then reference widening to `Number` |
| `Long` ← `int` branch `1` | Compile error | No implicit assignment conversion `int -> long -> Long` |
| `Long` ← `long` branch `1L` | Valid | Boxing `long -> Long` |

**Integer constants must be in range:** this special allowance applies to *integer constant expressions* fitting into `byte`, `short`, or `char`; Java does not permit arbitrary narrowing. For example:

~~~java
byte level = switch (choice) {
    case 0 -> 10;
    default -> 100;
};
~~~

This is valid because both result expressions `10` and `100` are `int` constants within the `byte` range. Changing `100` to `128`, however, fails to compile. If a branch returns an **`int` variable** (even if at runtime it holds `10`), there is no special narrowing rule for that variable; use a wider target type or an explicit cast with range validation.

For a `yield` branch inside a block, target-type compatibility rules are **identical** to direct arrow branches:

~~~java
long count = switch (choice) {
    case 0 -> {
        int initial = 12;
        yield initial; // int -> long under target type long
    }
    default -> 100L;
};
~~~

These two snippets are examples inside a method with `int choice`. Using `yield` does not create a "separate type" and does not bypass type checking.

## 3. `var` / standalone case: Java finds a common type from the results

With `var value = switch (choice) { ... };`, `switch` is a standalone expression. The specification evaluates in order:

1. If **all result expressions have the same type**, use that exact type. For example, if both branches are `Integer`, the type is `Integer`, **without automatic unboxing**.
2. If the results have different types but all are `boolean`/`Boolean`, the result is `boolean` (unboxing the `Boolean` branch when selected). This is a dedicated rule, **not numeric promotion**.
3. If the results have different types and all are convertible to a numeric type (including numeric wrappers), apply **general numeric promotion** (§5.6). Wrapper branches may require unboxing; the common type can be `double`, `float`, `long`, `int`, or in certain constant cases `byte`, `short`, `char`.
4. If none of the above apply, primitive branches are boxed as needed, and Java finds a common reference type via the *least upper bound* (LUB). For instance, mixing a string with a number does not infer `double` merely because a numeric branch exists.

**General numeric promotion rules** for a standalone `switch` with numeric results:

- `double` present ⇒ common type `double`.
- No `double`, but `float` present ⇒ `float`.
- Neither present, but `long` present ⇒ `long`.
- For the remaining smaller numeric types, usually `int`, **with exceptions preserving `byte`/`short`/`char`** under the numeric choice rules: for example, one `byte` branch and one `int` constant fitting in `byte` can keep the common type as `byte`; combining `byte` and `short` can yield `short`. If a **non-constant `int`** expression is present, the rule for these small types typically yields `int`.

All examples below are standalone expressions when declared with `var`:

| Branch result expressions | Inferred type | Reason |
| --- | --- | --- |
| `int 7` and `double 2.5` | `double` | `double` branch present |
| `short 2` and `long 3L` | `long` | `long` branch present |
| `byte 5` and `int` constant `6` | `byte` | `6` fits within `byte` range |
| `byte 5` and `int` constant `200` | `int` | `200` does not fit within `byte` range |
| `byte 5` and `short 6` | `short` | Numeric choice preserves `short` when applicable |
| `Integer` and `Long` | `long` | Different wrappers; unboxed then numerically promoted |
| `Integer` and `int` | `int` | Different types; `Integer` branch must unbox |
| `Integer` and `Integer` | `Integer` | Branches have the **same type**; numeric promotion not applied |

Entries in the table like `byte 5` denote **an expression of type `byte`**, such as `(byte) 5`; an unsuffixed integer literal `5` defaults to `int`. For `short 6`, use `(short) 6`. This is an important distinction when checking types by hand.

Do not memorize the wrong rule that "`byte` and `short` always become `int`": arithmetic operations like `byte + short` follow different rules from certain **numeric choice** situations across `switch` branches.

## 4. Java 14+ program: target types, `var`, boxing, and unboxing

Create the file `SwitchNumericTypes.java`:

~~~java
public class SwitchNumericTypes {
    static Number asNumber(int selection) {
        return switch (selection) {
            case 0 -> 7;
            case 1 -> 2.5;
            default -> 9L;
        };
    }

    static void acceptNumber(Number value) {
        System.out.println("invoke=" + value.getClass().getSimpleName());
    }

    public static void main(String[] args) {
        var sameByte = switch (0) {
            case 0 -> (byte) 5;
            default -> (byte) 6;
        };
        byte a = sameByte;

        var byteAndConstant = switch (0) {
            case 0 -> (byte) 5;
            default -> 6;
        };
        byte b = byteAndConstant;

        var byteAndShort = switch (1) {
            case 0 -> (byte) 5;
            default -> (short) 6;
        };
        short s = byteAndShort;

        var toLong = switch (0) {
            case 0 -> (short) 2;
            default -> 3L;
        };
        long l = toLong;

        var toDouble = switch (0) {
            case 0 -> 7;
            default -> 2.5;
        };
        double d = toDouble;

        byte directNarrowing = switch (0) {
            case 0 -> 10;
            default -> 100;
        };

        System.out.println("byte=" + a + "," + b
            + ";short=" + s + ";long=" + l
            + ";double=" + d + ";byteTarget=" + directNarrowing);

        Number asNum = asNumber(1);
        System.out.println("target=" + asNum.getClass().getSimpleName()
            + ":" + asNum);

        acceptNumber(switch (2) {
            case 0 -> 7;
            default -> 2.5;
        });

        Integer nullable = null;
        Integer nullableResult = switch (1) {
            case 0 -> 5;
            default -> nullable;
        };
        System.out.println("boxedTarget=" + nullableResult);

        var allInteger = switch (1) {
            case 0 -> Integer.valueOf(5);
            default -> nullable;
        };
        Integer sureIntegerType = allInteger;
        System.out.println("sameType=" + sureIntegerType);

        try {
            var mixed = switch (1) {
                case 0 -> 5;
                default -> nullable;
            };
            System.out.println(mixed);
        } catch (NullPointerException ex) {
            System.out.println("standaloneUnboxing=NPE");
        }

        int truncated = switch (1) {
            case 0 -> 5;
            default -> (int) 2.9;
        };
        System.out.println("explicitCast=" + truncated);
    }
}
~~~

Compile and run with a JDK supporting Java 14 or newer; `--release 14` verifies accurately that the code requires no newer features:

~~~bash
javac --release 14 -encoding UTF-8 SwitchNumericTypes.java
java SwitchNumericTypes
~~~

Exact stdout:

~~~text
byte=5,5;short=6;long=2;double=7.0;byteTarget=10
target=Double:2.5
invoke=Double
boxedTarget=null
sameType=null
standaloneUnboxing=NPE
explicitCast=2
~~~

Explanation of non-obvious points:

- `sameByte` is `byte` because both branches have type `byte`; `byteAndConstant` is also `byte` because the constant `6` fits in `byte`. `byteAndShort` has type `short`, while `toLong` becomes `long` and `toDouble` becomes `double`.
- `directNarrowing` accepts two constants matching target type `byte`. That **does not turn every `int` expression into `byte`**.
- `asNumber(1)` is a poly `switch` because the method declares return type `Number`. The `double 2.5` branch is boxed to `Double`; `asNumber(0)` similarly returns `Integer`. The static type seen by the caller is `Number`.
- The argument in `acceptNumber(switch ...)` also gets target type `Number` from the method parameter, so the `2.5` branch becomes a `Double` object.
- `Integer nullableResult = switch (...)` uses target `Integer`: branch `5` is boxed, while branch `nullable` can return `null` as-is. This assignment **does not require unboxing**, so it prints `null`.
- `var allInteger = switch (...)` has two branches of the same type `Integer`, so the inferred result is `Integer` and can be `null`.
- However, `var mixed = switch (...)` combines `int 5` with `Integer nullable` ⇒ standalone has type `int`. When the `nullable` branch holding `null` is chosen, Java must unbox it and throws NPE. Thus, **replacing `Integer` with `var` can alter runtime behavior**.
- `(int) 2.9` is an explicit cast and yields `2` (truncating toward zero), not rounding to `3`.

Only one chosen branch executes its code, yet every branch must **pass type checking at compile time**.

## 5. Three compile errors caused by invalid conversions

The lines below **illustrate compile errors**; do not add them to the working program above:

~~~java
// 1. Constant out of byte range:
byte a = switch (choice) {
    case 0 -> 128;   // compile error: possible lossy conversion from int to byte
    default -> 1;
};

// 2. No automatic conversion from double to int:
int b = switch (choice) {
    case 0 -> 1;
    default -> 2.5;  // compile error: double -> int
};

// 3. No automatic widening followed by boxing to Long:
Long c = switch (choice) {
    case 0 -> 1;     // compile error: int does not implicitly convert to Long
    default -> 2L;
};
~~~

In these illustrative snippets, `choice` is an `int` variable declared outside. All three cases are rejected by `javac --release 14`. Proper fixes:

- If the result must hold `128`, choose `short`/`int` instead of `byte`; only cast `(byte) 128` when you **truly** want wrap-around overflow to `-128`.
- If fractional digits must be kept, choose `double`; if an integer is needed, make the conversion rule explicit (e.g., `(int) 2.5` → `2`) and accept potential information loss.
- If the target is `Long`, change `1` to `1L` so the branch has type `long` and boxes to `Long`. Do not assume any arbitrary chain of "widening then boxing" is allowed in an assignment context. If only an integer number is needed, primitive `long` can accept both `1` and `2L` via widening.

## 6. Valid conversions can still lose data

Successful compilation does not guarantee numeric values are preserved. In particular, **the target type does not change how the expression inside a branch computes its value**. The standalone example below uses class `SwitchNumericEdges.java`:

~~~java
public class SwitchNumericEdges {
    static Number asNumber(int selection) {
        return switch (selection) {
            case 0 -> 7;
            default -> 2.5;
        };
    }

    public static void main(String[] args) {
        var biggerThanByte = switch (0) {
            case 0 -> (byte) 3;
            default -> 200;
        };
        int provenInt = biggerThanByte;

        var mixedBoxes = switch (0) {
            case 0 -> Integer.valueOf(9);
            default -> Long.valueOf(10);
        };
        long provenLong = mixedBoxes;

        long wrong = switch (0) {
            case 0 -> Integer.MAX_VALUE + 1;
            default -> 0L;
        };
        long correct = switch (0) {
            case 0 -> (long) Integer.MAX_VALUE + 1;
            default -> 0L;
        };

        float imprecise = switch (0) {
            case 0 -> 16_777_217;
            default -> 1.0f;
        };

        System.out.println("large=" + provenInt + ";boxesLong=" + provenLong);
        System.out.println("Number0=" + asNumber(0).getClass().getSimpleName()
            + ";Number1=" + asNumber(1).getClass().getSimpleName());
        System.out.println("overflow=" + wrong + ";correct=" + correct);
        System.out.println("float=" + imprecise);
    }
}
~~~

~~~bash
javac --release 14 -encoding UTF-8 SwitchNumericEdges.java
java SwitchNumericEdges
~~~

Exact stdout:

~~~text
large=3;boxesLong=9
Number0=Integer;Number1=Double
overflow=-2147483648;correct=2147483648
float=1.6777216E7
~~~

Interpretation:

1. `biggerThanByte` is `int` even though the `(byte) 3` branch is taken: the other branch `200` cannot fit in `byte`. Typing rules inspect **all branches at compile time**, not just the executed branch.
2. `mixedBoxes` mixes `Integer` and `Long`, so standalone typing uses unboxing and numeric promotion to produce `long`. On this run only `Integer.valueOf(9)` is evaluated and converted to `9L`.
3. In `wrong`, `Integer.MAX_VALUE + 1` already performed `int` addition and overflowed to `-2147483648` **before converting to `long`**. In `correct`, casting the first operand to `long` before the addition yields `2147483648`. The variable's `long` type cannot repair an `int` addition that already overflowed.
4. `16_777_217` cannot be represented exactly in `float` (24 bits of significand precision). The closest result displays `1.6777216E7`, i.e., `16_777_216`. Widening from an integer type to floating-point can be valid yet still lose precision; this also warrants attention for `long -> double` at very large values.

## 7. Analysis and design workflow

When reading or writing a `switch` with numeric results, answer these in order:

1. **What result expressions exist?** List all `case -> ...` and `yield ...` branches (including `default`); note the exact type of each expression, distinguishing `5` as `int`, `5L` as `long`, `5.0` as `double`, and `5.0f` as `float`.
2. **Is there a target type?** `Number n = switch ...` differs from `var n = switch ...`. When a target type exists, check **each branch's** conversion to the target type. When standalone, apply same-type → boolean → general numeric promotion → reference LUB in order.
3. **Are wrappers involved?** Watch out for `Integer` or `Long` potentially being `null`. Two `Integer` branches stay `Integer`, whereas mixing `Integer` and `int` in standalone mode can force unboxing on the selected branch.
4. **Is there any invalid narrowing or boxing?** Check whether constants fit within `byte`/`short`/`char`, and avoid expecting automatic `double -> int` or `int -> Long`.
5. **What type do operations inside branches use?** Convert **operands before the operation** when preventing overflow, such as `(long) a + b`; do not wait until assigning the `switch` result to `long`.
6. **Is precision loss acceptable?** Avoid floating-point numbers for calculations requiring exact decimal representation (such as monetary amounts). When the domain requires decimal exactness, use `BigDecimal` with clear construction/rounding rules; if only magnitude or measurement is needed, `double` may be suitable.

Separating **the desired result type** from **how each branch computes its value** helps prevent three distinct classes of bugs: compilation failures, unboxing NPEs, and silent wrong values from overflow or precision loss.

## Current Java specification references

- Java Language Specification 26, §15.28 *switch Expressions* (poly/standalone and result rules): https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.28
- Java Language Specification 26, §5.6 *Numeric Contexts* (general numeric promotion, numeric choice, and constant exceptions): https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html#jls-5.6
- Java Language Specification 26, §5.2 *Assignment Contexts* (widening, boxing/unboxing, constant narrowing): https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html#jls-5.2
- Java Language Specification 26, §5.1.2–§5.1.3 (numeric widening/narrowing): https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html