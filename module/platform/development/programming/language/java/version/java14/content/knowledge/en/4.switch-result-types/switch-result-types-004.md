# Boxing, Unboxing, and Reference Results of `switch expression`

## Objectives

When a `switch` is used as a **value-returning expression**, Java must determine the **type of the entire expression** and convert the selected branch's result to that type. If branches use `int`, `Integer`, `double`, `Double`, `String`, or `null`, the outcome can be affected by **boxing**, **unboxing**, **numeric promotion**, and **target typing**.

After this lesson, you will be able to:

- Distinguish the **selector type** (`switch (x)`) from the **result type** (`switch (x) { ... }`).
- Explain when a primitive value is **boxed** into a wrapper and when a wrapper is **unboxed** to a primitive.
- Understand the difference between a **poly switch expression** (with a target type from assignment/argument passing) and a **standalone switch expression** (where Java infers the type from the branches).
- Identify the impact of `null` results on reference types and the risk of `NullPointerException` during unboxing.
- Design APIs returning `Integer`, `Number`, `Object`, or specific domain types without introducing confusing conversions.
- Run Java 17+ examples and verify the exact output.

**Version scope:** `switch expression` has been a **standard feature since Java 14** ([JEP 361](https://openjdk.org/jeps/361)). The typing, boxing, unboxing, and reference result rules presented below remain part of modern Java. The runnable code uses standard syntax on **JDK 17 and newer**, without needing `--enable-preview`.

## 1. Selector type and result type are two separate concerns

In the expression:

~~~java
String label = switch (code) {
    case 1 -> "New";
    case 2 -> "Processing";
    default -> "Other";
};
~~~

- `code` is the **selector**: the value used to select a branch.
- `"New"`, `"Processing"`, and `"Other"` are the **result expressions**.
- `String label` specifies the **target type** of the `switch` expression in the assignment.
- The entire `switch (...) { ... }` produces **one value**; branch selection does not require the result type to match the selector type.

For example, an `int` selector can still yield a result of type `double`, `Integer`, `String`, or `Object`. Do not infer the result type solely from `switch (code)`.

When a branch uses a `{ ... }` block, the expression inside the `yield` statement is the **result expression** of that branch:

~~~java
Number quantity = switch (code) {
    case 1 -> 10;                   // result expression: 10
    default -> {
        double value = 2.5;
        yield value;                 // result expression: value
    }
};
~~~

The snippet above is **illustrative code** inside a method, assuming `code` has type `int`. The target type `Number` allows `10` to be boxed to `Integer` and `value` to be boxed to `Double`, after which both can be referenced through `Number`.

## 2. Boxing and unboxing in `switch` results

### 2.1. Boxing: primitive → wrapper

**Boxing** converts a primitive value to its corresponding wrapper:

| Primitive | Wrapper |
|---|---|
| `boolean` | `Boolean` |
| `byte` | `Byte` |
| `short` | `Short` |
| `char` | `Character` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |

For example, when the target type is `Integer`, an `int` branch result can be boxed automatically:

~~~java
// Illustrative code inside a method; code has type int.
Integer count = switch (code) {
    case 0 -> 10;                    // int -> Integer
    case 1 -> Integer.valueOf(20);   // already Integer
    default -> null;                 // valid for reference type Integer
};
~~~

Here `count` is a **reference of type `Integer`**, which can hold a wrapper value or `null`. Being able to return `null` is a property of **reference types**, not a special feature of `switch`.

Wrappers are immutable objects, yet **boxing does not guarantee creating a new object on every conversion**. Do not use `==` to check whether two wrappers have equal numeric values; when comparing values, prefer `equals`/`Objects.equals` or unbox after ensuring non-null.

### 2.2. Unboxing: wrapper → primitive

**Unboxing** extracts the primitive value from a wrapper:

~~~java
// Illustrative code: code has type int.
int count = switch (code) {
    case 0 -> Integer.valueOf(10);   // Integer -> int
    default -> 20;                   // already int
};
~~~

Here the variable `count` requires `int`, so the `Integer.valueOf(10)` branch must convert to `int`.

**Core hazard:** If the wrapper result being unboxed is `null`, Java throws `NullPointerException`.

~~~java
// Illustrative code: entering default will throw NullPointerException.
int count = switch (code) {
    case 0 -> 10;
    default -> (Integer) null;       // null Integer must unbox to int
};
~~~

`(Integer) null` is an expression of type `Integer` holding the value `null`. It is **different** from `default -> null` when the target type is `int`: `null` itself is incompatible with `int`, so the latter is a **compile error**, not a valid way to return an integer.

### 2.3. Distinguishing primitive and reference variables after `switch`

~~~java
// Illustrative code: k has type int.
Integer optional = switch (k) {
    case 0 -> null;
    default -> 100;
};

int required = switch (k) {
    case 0 -> Integer.valueOf(100);
    default -> 200;
};
~~~

- `optional` is `Integer`, so the `null` branch is valid; branch `100` is boxed.
- `required` is `int`, so the `Integer.valueOf(100)` branch is unboxed.
- Choosing `Integer` versus `int` is a **data contract**: `Integer` expresses the possibility of a missing value (`null`) but requires guarding against unboxing; `int` always holds an integer once the expression completes normally.

**Recommendation:** If `null` carries domain meaning, name it clearly and check it before computing. If missing data is not allowed, prefer a primitive result or throw a descriptive exception instead of silently using `null`.

## 3. Poly expressions and standalone expressions govern type inference

This is the most important part when `switch` branches have multiple result types.

### 3.1. Poly `switch expression`: target type propagates to branches

According to the Java Language Specification, a `switch expression` is a **poly expression** when it appears in an **assignment context** or an **invocation context**. The result expressions must be compatible with **the same target type `T`**; the type of the entire poly `switch` is `T`.

Example with an explicit target type:

~~~java
// Illustrative code: k has type int.
Number value = switch (k) {
    case 0 -> 10;                    // boxing int -> Integer -> Number
    case 1 -> 2.5d;                  // boxing double -> Double -> Number
    default -> Long.valueOf(99);    // Long is a Number
};
~~~

With `Number` as the target type, each branch is checked for assignability to `Number`. The actual runtime result of `case 0` is typically an `Integer`, and `case 1` is a `Double`, while the variable `value` has **static type `Number`**.

Similarly:

~~~java
Object payload = switch (k) {
    case 0 -> 42;                    // boxed to Integer
    case 1 -> "ready";               // String is an Object
    default -> null;                 // null is valid for Object
};
~~~

The result has **static type `Object`**; at runtime, the actual referenced object depends on the branch. For example, `case 0` yields an `Integer`. To call methods specific to `Integer`, you must check and cast appropriately; you cannot call `Integer`-only methods directly on an `Object` variable.

### 3.2. Standalone `switch expression`: type is inferred from the branches

If no assignment or invocation context supplies a target type to `switch` itself, it is a **standalone expression**. The most common case is using `var`:

~~~java
// Illustrative code: k has type int.
var amount = switch (k) {
    case 0 -> 5;     // int
    default -> 8L;   // long
};
~~~

Here the result has type **`long`** by **numeric promotion**; `var` infers `long`, rather than dynamically choosing between `int` and `long` at runtime.

Standalone `switch` typing rules, in order:

1. **All branches have the same type:** the type of `switch` is that common type.
2. **Branches consist solely of `boolean`/`Boolean` with differing types:** the `Boolean` wrapper is unboxed, and `switch` has type `boolean`.
3. **All branches have types convertible to numeric:** **general numeric promotion** is applied (which may unbox wrappers); for instance, `int` and `long` yield `long`.
4. **All other cases:** primitive results are boxed, then the **least upper bound (LUB)** of the reference types is computed and capture conversion is applied according to language rules.

Point 4 allows branches producing objects of different classes to coexist in one `switch`. **Do not assume `var` with differing branch types always infers `Object`**: the LUB may be a shared interface or a complex intersection type. When the desired contract is `Number`, `Object`, or an interface, declaring that target type explicitly usually makes the code easier to read.

> **Note on `return switch (...)`:** A `return` context is not one of the two contexts that make `switch` a poly expression under the rule above. Java determines the standalone type of `switch` first, then checks whether the returned value is compatible with the method's declared return type. To explicitly influence per-branch typing, use a variable with an explicit target type or place the expression in a suitable assignment context.

### 3.3. When does numeric promotion automatically unbox?

~~~java
// Illustrative code: k has type int.
var amount = switch (k) {
    case 0 -> Integer.valueOf(5);  // Integer
    default -> 8L;                 // long
};
~~~

Both `Integer` and `long` are result types usable in a numeric context, so the standalone `switch` applies **numeric promotion**. `Integer` is **unboxed to `int`** and widened to `long`; `amount` has type `long`.

Because unboxing occurs on the numeric typing path, an `Integer` branch holding `null` can throw `NullPointerException` as soon as the branch is selected, **even without explicitly writing `.intValue()`**.

### 3.4. Boolean also has a notable conversion

~~~java
// Illustrative code: k has type int.
var enabled = switch (k) {
    case 0 -> Boolean.TRUE;  // Boolean
    default -> false;        // boolean
};
~~~

This is a standalone `switch` with `Boolean` and `boolean` branches; the result type is **`boolean`**, so the `Boolean` branch is unboxed. If the wrapper branch returns `null`, unboxing throws `NullPointerException`.

Do not assume "seeing `Boolean` always means unboxing": if **every branch has the exact same type `Boolean`**, the same-type rule applies first, and the standalone `switch` has type `Boolean`. A `null` result can be preserved until a call site requires a primitive.

## 4. Reference results and `null`: valid or error depends on context

### 4.1. `null` is a valid reference result

~~~java
// Illustrative code: status is int.
String description = switch (status) {
    case 1 -> "Processing";
    case 2 -> "Completed";
    default -> null;
};
~~~

`null` in a **result branch** is valid when the target type is reference type `String`. However, calling `description.length()` when the `default` branch is selected will throw `NullPointerException`. Domain logic may choose a value like `"Unknown"` or use `Optional<String>` to represent missing data; that is an API design choice, not a requirement of `switch` syntax.

### 4.2. Same branches, different context can change the outcome

This example is especially important:

~~~java
// Illustrative code: k has type int and missing is an Integer with value null.
Integer missing = null;

Number referenceResult = switch (k) {
    case 0 -> missing;   // preserves reference type Integer under target Number
    default -> 2.5d;     // boxing double -> Double -> Number
};

var numericResult = switch (k) {
    case 0 -> missing;   // must unbox if this branch is selected
    default -> 2.5d;     // double
};
~~~

In the first expression, **`Number` is the target type**. The `missing` branch has reference type `Integer`, which is compatible with `Number`; if `k == 0`, `referenceResult` receives `null` **without unboxing**.

In the second expression, `var` forces Java to infer the type of a standalone `switch`. The two branches have types `Integer` and `double`, so numeric promotion applies and the result has type **`double`**. If `k == 0`, Java unboxes `missing == null` and throws **`NullPointerException`**.

In other words, **the difference is not in the `case` labels**, but in **the target type and result conversion rules**.

### 4.3. Do not confuse `null` in the selector with `null` in the result

- **Selector `null`:** In Java 17, `switch (nullableReference)` with a `null` selector throws `NullPointerException`; the `default` branch does not catch a `null` selector.
- **Result `null`:** a branch like `default -> null` can be valid if the target type accepts a null reference.
- **Unboxing result `null`:** if the result requires a primitive, or standalone numeric/Boolean promotion requires unboxing, `null` again causes `NullPointerException`.

Pattern matching for `switch` became standard in Java 21 and can handle `case null` for selectors in supported contexts. **Do not bring Java 21's `case null` syntax into examples meant to compile on Java 17.** This lesson focuses on result typing rules that have been standard since Java 14.

## 5. Complete runnable Java 17+ example

Save the following code as **`SwitchResultTypes.java`**:

~~~java
public final class SwitchResultTypes {

    enum Mode {
        PRIMITIVE, BOXED, ABSENT
    }

    // Target type Integer: boxes int, keeps Integer, and allows null.
    static Integer optionalCount(Mode mode) {
        Integer result = switch (mode) {
            case PRIMITIVE -> 12;
            case BOXED -> Integer.valueOf(24);
            case ABSENT -> null;
        };
        return result;
    }

    // Target type int: unboxes Integer.
    static int requiredCount(int code) {
        int value = switch (code) {
            case 1 -> Integer.valueOf(7);
            default -> 9;
        };
        return value;
    }

    // Target type Number: each branch returns a compatible subtype.
    static Number magnitude(int code) {
        Number result = switch (code) {
            case 0 -> 7;
            case 1 -> 2.5d;
            default -> Long.valueOf(99);
        };
        return result;
    }

    // Target type Object: boxed and reference values coexist.
    static Object mixedResult(int code) {
        Object result = switch (code) {
            case 0 -> 100;
            case 1 -> "ready";
            default -> null;
        };
        return result;
    }

    // var: standalone numeric promotion (Integer + long -> long).
    static long promotedAmount(int code) {
        var value = switch (code) {
            case 0 -> Integer.valueOf(5);
            default -> 8L;
        };
        return value;
    }

    public static void main(String[] args) {
        System.out.println("nullable=" + (optionalCount(Mode.ABSENT) == null));
        System.out.println("boxed=" + optionalCount(Mode.PRIMITIVE));
        System.out.println("unboxed=" + requiredCount(1));

        Number number = magnitude(1);
        System.out.println(
                "number=" + number + ", type=" + number.getClass().getSimpleName());

        Object item = mixedResult(0);
        System.out.println("objectType=" + item.getClass().getSimpleName());
        System.out.println("promoted=" + promotedAmount(0));

        Integer missing = null;

        // Poly switch: target type Number preserves the null reference.
        Number retained = switch (0) {
            case 0 -> missing;
            default -> 2.5d;
        };
        System.out.println("referenceNull=" + (retained == null));

        // Standalone switch: Integer + double -> double, must unbox.
        try {
            var promoted = switch (0) {
                case 0 -> missing;
                default -> 2.5d;
            };
            System.out.println("unexpected=" + promoted);
        } catch (NullPointerException ex) {
            System.out.println("standaloneNull=NullPointerException");
        }
    }
}
~~~

Compile and run on JDK 17 or newer:

~~~bash
javac --release 17 SwitchResultTypes.java
java SwitchResultTypes
~~~

**Exact output:**

~~~text
nullable=true
boxed=12
unboxed=7
number=2.5, type=Double
objectType=Integer
promoted=5
referenceNull=true
standaloneNull=NullPointerException
~~~

Step-by-step explanation:

1. `Mode.ABSENT` selects `null`; `optionalCount` returns `Integer`, so it can hold `null`.
2. `Mode.PRIMITIVE` returns `12` from an `int` branch, which is boxed when assigned to `Integer`.
3. `requiredCount(1)` receives `Integer.valueOf(7)`, unboxing it to `int`.
4. `magnitude(1)` returns `2.5d`, boxed to `Double`; the variable declared as `Number` still references a `Double` object.
5. `mixedResult(0)` boxes `100` to `Integer`, which is assignable to `Object`.
6. `promotedAmount(0)` infers `long` for `Integer` and `long`; the printed value is `5`.
7. `retained` preserves `null` under target type `Number`.
8. `promoted` inside `try` undergoes numeric promotion to `double`; the `Integer missing == null` branch must unbox, throwing `NullPointerException` and entering `catch`.

The program does not depend on preview flags or legacy JDK quirks. All behaviors it demonstrates are part of the current language specification.

## 6. Common pitfalls and how to fix them

### 6.1. Primitives do not automatically "turn into any other wrapper"

~~~java
// VALID: target Number accepts Integer via boxing and reference widening.
Number n = switch (k) {
    case 0 -> 1;        // int -> Integer -> Number
    default -> 2L;      // long -> Long -> Number
};
~~~

This snippet is illustrative, assuming `k` has type `int`.

Do not assume Java chains arbitrary conversions automatically. For example, **`Long boxed = 1;` is invalid**: the compiler does not perform "widening `int` → `long`, then boxing to `Long`" in this assignment context. If you want `Long`, use `1L` or `Long.valueOf(1L)`. When designing a `switch` targeting `Long`, each branch value must likewise be compatible with target `Long`.

### 6.2. `var` does not mean "keep each branch's own type"

~~~java
var number = switch (k) {
    case 0 -> 1;       // int
    default -> 2.5d;   // double
};
~~~

The static type of `number` is **`double`** due to numeric promotion, not a dynamic type changing per branch. When you need to preserve distinct wrappers, declare **`Number`** or an appropriate interface as the target type.

### 6.3. Reference results can return `null`, but `null` cannot be treated as a number

~~~java
Integer a = switch (k) {
    case 0 -> null;
    default -> 10;
};

// Invalid if writing int b with case 0 -> null:
// int b = switch (k) { case 0 -> null; default -> 10; };
~~~

Variable `a` has a reference type, which is allowed to hold `null`. Changing it to primitive `int` while keeping a branch returning `null` directly will not compile. Using `(Integer) null` to make the expression match the wrapper type **does not fix the logic bug**: unboxing to `int` will throw `NullPointerException` at runtime.

### 6.4. Avoid relying on overly complex inferred types

If branches return different reference classes:

~~~java
// Illustrative snippet: k has type int.
Object result = switch (k) {
    case 0 -> "text";
    case 1 -> 12;       // boxed to Integer
    default -> null;
};
~~~

Declaring `Object` makes the contract explicit. Replacing it with `var` causes the compiler to infer a type via standalone rules and **least upper bound**, which is not necessarily as simple as `Object`. Even better, if the results share a unified domain meaning, design a dedicated type or interface rather than relying on `Object` and casting at every usage site.

### 6.5. Wrappers affect behavior when the result is used later

~~~java
// Illustrative snippet: optional has type Integer.
Integer optional = null;

// Valid: reference comparison against null.
boolean missing = (optional == null);

// Can throw NPE because addition requires unboxing Integer.
// int total = optional + 1;
~~~

When `Integer`/`Boolean` is returned from a `switch`, unboxing does not happen only on the `switch` line. Subsequent arithmetic, logical, conditional, or method-call operations requiring primitives can also trigger unboxing. Check for `null` at **API boundaries** so exceptions do not surface far from where the data originated.

## 7. How to choose the result type of `switch`

| Business requirement | Recommended target type | Conversion effects to watch |
|---|---|---|
| Always has a valid integer | `int` | Branch wrappers will unbox; null wrappers throw NPE. |
| Integer may be absent | `Integer` | Branch primitives will box; check for null on use. |
| Same numeric meaning, different wrapper types per branch | `Number` | Primitives are boxed; preserves runtime `Integer`/`Double`/`Long` per branch. |
| Just a text label | `String` | All branches should return `String` or intentional null; avoid forcing unrelated types. |
| Branches return the same interface/domain type | Specific interface or domain type | Expresses the domain contract better than `Object`. |
| Heterogeneous results for technical reasons | `Object` (with care) | May require type checks at usage sites; harder to maintain. |
| Want Java to infer the type in a local declaration | `var` | Check numeric/Boolean promotion, LUB, and null unboxing before using. |

**Rule of thumb:** Decide the meaning and result type **before** writing individual branches. If multiple branches return unrelated kinds of data, the classification may actually need a clearer result structure (such as a `record` or shared interface) rather than `Object`.

## 8. Self-check exercises

**Question 1.** What static type does the result of the following snippet have?

~~~java
// Illustrative code: k is int.
var x = switch (k) {
    case 0 -> Integer.valueOf(4);
    default -> 6L;
};
~~~

**Answer:** `long`; `Integer` is unboxed and numeric promotion is applied with `long`. If the `Integer` branch is actually null, there is a risk of NPE.

**Question 2.** Is the following snippet valid, and can `x` be null?

~~~java
// Illustrative code: k is int.
Number x = switch (k) {
    case 0 -> 3;
    default -> null;
};
~~~

**Answer:** Valid. Branch `3` boxes to `Integer`, which is a `Number`; the `null` branch is assignable to a `Number` reference.

**Question 3.** Why can the two assignments below behave differently when `maybe` is null?

~~~java
// Illustrative code: k is int.
Integer maybe = null;
Number a = switch (k) { case 0 -> maybe; default -> 1.0d; };
var b = switch (k) { case 0 -> maybe; default -> 1.0d; };
~~~

**Answer:** `a` has reference target type `Number`, so the `maybe` branch can preserve `null`. `b` has type `double` via numeric promotion of the standalone `switch`; when `k == 0`, it must unbox `maybe` and throws NPE.

**Question 4.** Can you write `Long total = switch (k) { case 0 -> 1; default -> 2L; };`?

**Answer:** You cannot write it that way: `1` is an `int` literal and cannot automatically convert along `int → long → Long` via assignment conversion. Use `1L` in the first branch if the target requires `Long`.

**Question 5.** Does `default -> null` catch a `null` selector?

**Answer:** No. `default -> null` specifies the **result value after a branch is selected**, whereas a null selector is a separate concern. In Java 17, handle a null selector before the `switch`; in Java 21+ `switch` forms supporting `case null`, handle it explicitly using the appropriate syntax.

## 9. Reference documentation

- [JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): confirms `switch expression` became a standard feature in Java 14.
- [Java Language Specification SE 17 — §15.28: switch Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28): distinguishes poly/standalone, result type inference order, and result expression rules.
- [JLS — §5.1.7 Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.1.7): primitive → wrapper.
- [JLS — §5.1.8 Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.1.8): wrapper → primitive and null behavior.
- [JLS — §5.2 Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.2): target type, compatibility, and assignment conversions.
- [JLS — §5.6 Numeric Contexts](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.6): numeric promotion.
- [JLS — §4.10.4 Least Upper Bound](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.10.4): computing a common type when branches return different reference types.

**Remember:** A `switch expression` does not just "pick a branch"; it also has a **static type**. When branches return primitives, wrappers, and references together, inspect the **target type**, **inference rules**, and **unboxing paths that could encounter null** to avoid compile errors or unexpected `NullPointerException`s.