# Standalone and Poly `switch` Expressions (Java 14+)

Starting in **Java 14**, the `switch expression` became a standard Java feature (JEP 361). Unlike a `switch statement` used for control flow, a `switch expression` **returns a value** and therefore must have a **static data type** determined at compile time. That type does not always depend solely on the values after `case`: sometimes the expected type at the usage site is propagated down into the branches.

This lesson explains the two mechanisms still used by the Java Language Specification:

- **Standalone switch expression** (*independent expression*): the result type is computed from the result expressions returned in the `case`/`yield` branches. No specific target type is passed down to type each branch.
- **Poly switch expression** (*context-typed expression*): a **target type** from an assignment, return, or invocation context is used to check and type the result expressions across all branches.

These are two **ways the compiler processes the same syntax**, not two different keywords or two kinds of runtime objects. Which branch is chosen at runtime does not change the fact that the compiler has already checked **all branches** beforehand. The examples use **JDK 17+**, compiled directly with `javac`, without requiring preview flags or deprecated syntax.

## 1. Background: what does a switch expression produce?

Illustrative example inside a method that has `int status`:

```java
// Statement: controls flow, has no result type for the whole switch.
String oldStyle;
switch (status) {
    case 0:
        oldStyle = "NEW";
        break;
    default:
        oldStyle = "OTHER";
}

// Expression: the entire switch produces a value for assignment.
String newStyle = switch (status) {
    case 0 -> "NEW";
    default -> "OTHER";
};
```

In a `switch expression`, three components must be distinguished:

1. **Selector** inside `switch (selector)`, which determines which branch runs. The selector type does not have to be the result value type; an `int` selector can still produce `String`, `long`, `List<String>`, etc.
2. **Result expressions**, which are the expressions in `case ... -> expression` or `yield expression` inside a branch block. These are what get checked for compatibility and determine the result type.
3. **Exhaustiveness**: all selector values must be handled. For example, with `int`, `default` is typically required; with an enum, you can list all enum constants without `default`.

If a branch needs multiple statements, use a `{ ... }` block and `yield`:

```java
String message = switch (status) {
    case 0 -> "ready";
    case 1 -> {
        String temporary = "pending";
        yield temporary;
    }
    default -> throw new IllegalArgumentException("Bad status");
};
```

In the snippet above, the two result expressions are `"ready"` and `temporary`. The `throw` branch does not return a value; it completes abruptly. `yield` sends a result back to the **enclosing switch expression**, unlike `return`, which exits the method. A `switch expression` must have at least one result expression; a branch block must not fall off the end without yielding a value or completing abruptly in a valid way.

**Note:** the examples in this section are **embedded code snippets**, meant to be placed inside a method where `status` is declared. Full standalone programs, with filenames and stdout, appear below.

## 2. Distinguishing the two context-based typing modes

Rule in the **Java Language Specification (JLS) 15.28.1**:

> A `switch` expression is a **poly expression** if it appears in an *assignment context* or an *invocation context*; otherwise, it is a **standalone expression**.

**Assignment context**: the value is assigned to a variable of a known type or returned from a method with a declared return type. **Invocation context**: the value is passed as an argument to a method or constructor call with a corresponding parameter type. For overloaded or generic calls, the compiler must also resolve the appropriate method before completing type checking.

| Position of the `switch` expression | Processing mode | Source of type information |
| --- | --- | --- |
| `String text = switch (n) { ... };` | **Poly** | Target type `String` |
| `text = switch (n) { ... };` where `text` is declared `String` | **Poly** | Type of the variable on the left-hand side |
| `return switch (n) { ... };` in a method returning `String` | **Poly** | Return type of the method |
| `consume(switch (n) { ... });` | **Poly** | Parameter type of the `consume` call |
| `var text = switch (n) { ... };` | **Standalone** | `var` requires inferring the type from the initializer; there is no target type |
| `int x = 1 + switch (n) { ... };` | **Standalone** for `switch` | Immediate context is an operand of `+` |
| `String x = "value=" + switch (n) { ... };` | **Standalone** for `switch` | Immediate context is string concatenation |
| `String x = (String) (switch (n) { ... });` | **Standalone** for `switch` | Immediate context is a cast, not an assignment context for `switch` |

**For a poly switch:** call the target type `T`. Every result expression is checked as if it appeared in an assignment/invocation context with target `T`; if any result expression is incompatible, the entire expression fails to compile. **The static type of the entire poly switch is `T`.** Branches may have different source types as long as each branch converts validly to `T`.

**For a standalone switch:** no target type is propagated into each branch. The compiler computes the type from the **set** of result expressions using the specific rules in section 3.

Plain parentheses **do not erase the target type**: `String s = (switch (n) { ... });` is still poly. However, a cast, string concatenation, numeric addition, or another operation creates a different immediate context. When analyzing code, look at where the **`switch` expression itself** appears, not just the final variable being assigned.

## 3. Type determination algorithm for a standalone switch

According to the JLS, when `switch` is standalone, the compiler inspects the result expressions in order:

1. **Same type**: if all result expressions have the same type, that is the type of the switch (including the `null` type case in the language specification).
2. **Boolean**: if every result expression has type `boolean` or `Boolean`, `Boolean` values are unboxed as needed; the result type is **`boolean`**.
3. **Numeric**: if every result expression is convertible to a numeric type, Java applies **general numeric promotion**. For example, `int` and `long` become `long`, and `int` and `double` become `double`.
4. **All other types**: Java boxes primitive results, then computes the **least upper bound** (LUB) of the reference types and applies **capture conversion**. The result can be a common interface or a generic type with wildcards, not necessarily `Object` by default.

Examples:

| Expressions in the branches | How standalone is typed |
| --- | --- |
| `"A"` and `"B"` | `String` |
| `1` and `2` | `int` |
| `1` and `2L` | `long` |
| `1` and `2.5` | `double` |
| `true` and a `Boolean` expression | `boolean`, with possible unboxing |
| `"abc"` and `new StringBuilder("def")` | Common type via LUB, at least related to `CharSequence` |
| `List.of()` and `List.of("Java")` | Generic LUB/capture; may be broader than `List<String>` |
| Two lambdas without a target functional interface | **Compile error**: cannot infer lambda type |

**Important:** the static type is determined by the compiler across **all branches**, which is different from the runtime class of the actual object returned by the selected branch. Just because a branch does not execute during a test run does not mean the compiler ignores it.

## 4. Runnable example: same branch, different static and runtime types

**File `SwitchTypesDemo.java` (JDK 17+):**

```java
import java.util.List;
import java.util.function.IntSupplier;
import java.util.function.Supplier;

public class SwitchTypesDemo {
    static void printValue(Supplier<String> supplier) {
        System.out.println("invocation=" + supplier.get());
    }

    static Supplier<String> chooseMessage(int code) {
        return switch (code) {
            case 0 -> () -> "return-context";
            default -> () -> "other";
        };
    }

    static String status(int code) {
        return switch (code) {
            case 0 -> "ready";
            case 1 -> {
                String result = "pending";
                yield result;
            }
            default -> throw new IllegalArgumentException("invalid");
        };
    }

    public static void main(String[] args) {
        int mode = 0;

        var standaloneNumber = switch (mode) {
            case 0 -> 1;
            default -> 2.5;
        };
        Number polyNumber = switch (mode) {
            case 0 -> 1;
            default -> 2.5;
        };
        System.out.println("standaloneNumber=" + standaloneNumber);
        System.out.println("polyNumber=" + polyNumber.getClass().getSimpleName()
                + ":" + polyNumber);

        short small = switch (mode) {
            case 0 -> 12;
            default -> 30;
        };
        var inferred = switch (mode) {
            case 0 -> 12;
            default -> 30;
        };
        System.out.println("small=" + small + ", inferred=" + inferred);

        List<String> words = switch (mode) {
            case 0 -> List.of();
            default -> List.of("Java");
        };
        System.out.println("words=" + words);

        IntSupplier action = switch (mode) {
            case 0 -> () -> 10;
            default -> () -> 20;
        };
        System.out.println("action=" + action.getAsInt());

        printValue(switch (mode) {
            case 0 -> () -> "method";
            default -> () -> "other";
        });
        System.out.println("return=" + chooseMessage(mode).get());
        System.out.println("status=" + status(1));

        CharSequence text = switch (mode) {
            case 0 -> "abc";
            default -> new StringBuilder("def");
        };
        System.out.println("text=" + text);
    }
}
```

Run:

```bash
javac -encoding UTF-8 SwitchTypesDemo.java
java SwitchTypesDemo
```

**Exact stdout:**

```text
standaloneNumber=1.0
polyNumber=Integer:1
small=12, inferred=12
words=[]
action=10
invocation=method
return=return-context
status=pending
text=abc
```

### 4.1. Why does standalone print `1.0` while poly prints `Integer:1`?

Both switches have the exact same two result expressions `1` (`int` literal) and `2.5` (`double` literal); `mode = 0` causes the same first branch to be selected.

- `var standaloneNumber` makes the `switch` **standalone**. Due to mixed `int`/`double`, numeric promotion determines the whole switch type to be `double`; the value `1` is converted to `1.0`.
- `Number polyNumber` makes the `switch` **poly** with target type `Number`. `1` is compatible with `Number` via boxing to `Integer`; `2.5` is compatible via boxing to `Double`. When the first branch executes, the runtime object is `Integer`, while the variable `polyNumber` has **static type `Number`**.

Key takeaway: this has a real effect on conversions, not just “nicer-looking type names.” So do not assume two statements differing only in `var` versus `Number` will have identical runtime effects even when taking the same branch.

### 4.2. Why is `short small` valid?

The results `12` and `30` are `int` **constant expressions** whose values fit within the range of `short`. A poly switch in an **assignment context** allows each `int` constant to be narrowed to `short` under the constant assignment rules. The whole switch has type `short`.

With `var inferred`, there is no `short` target; the two `int` branches remain `int`. Both print `12`, yet they have different static types. Replacing one constant with `40000` in `short small` will cause a compiler error because it exceeds the `short` range.

### 4.3. Return types, parameter types, and interfaces

- `List<String> words`: the `List<String>` target is passed down to both the empty `List.of()` branch and the `List.of("Java")` branch, which aids generic type inference.
- `IntSupplier action`: the lambdas in both branches receive the target functional interface `IntSupplier`, which has the method `getAsInt()`.
- `printValue(switch (...))`: because `printValue` accepts `Supplier<String>`, the call establishes an invocation context for the entire switch and each lambda.
- `return switch (...)` in `chooseMessage`: the return type `Supplier<String>` is propagated down to the result expressions, even without a local target variable.
- `CharSequence text`: both `String` and `StringBuilder` implement `CharSequence`, so both branches are valid for this target interface; there is no need to fall back to `Object`.
- `status` shows that `yield` produces a value of the expected `String` type, while `throw` is simply an abrupt exit path.

## 5. Another example: generics and `var` are not equivalent

**File `GenericSwitchDemo.java`, standalone program (Java 17+):**

```java
import java.util.List;

public class GenericSwitchDemo {
    public static void main(String[] args) {
        int selection = 0;

        List<String> typed = switch (selection) {
            case 0 -> List.of();
            default -> List.of("Java");
        };

        var inferred = switch (selection) {
            case 0 -> List.of();
            default -> List.of("Java");
        };

        System.out.println("typed=" + typed);
        System.out.println("inferred=" + inferred);
    }
}
```

```bash
javac GenericSwitchDemo.java
java GenericSwitchDemo
```

Output:

```text
typed=[]
inferred=[]
```

Both runtime values are empty lists, yet:

- In `typed`, the target `List<String>` is propagated to each `List.of(...)`, including the empty factory call, so the result has static type `List<String>`.
- In `inferred`, `var` does not supply a `List<String>` target. The branches infer their types first; the compiler computes the LUB/capture of those inferred generic types. Therefore, in this example, you **cannot** add the line below to the program:

```java
// COMPILE ERROR example, do not add to the runnable program above:
List<String> copy = inferred;
```

`javac` reports `List<CAP#1> cannot be converted to List<String>` or an equivalent wildcard capture error. Using an unchecked cast would mask the loss of type information; the clearest solution is to declare the result variable with target `List<String>` up front.

This matters whenever branches invoke generic factory methods (`List.of`, `Set.of`, `Optional.empty`, etc.). Do not use `var` mechanically if downstream APIs expect a specific parameterized type.

## 6. Lambdas and method references require a target type

A lambda `() -> 10` does not by itself carry information about whether it is an `IntSupplier` or a `Supplier<Integer>`. The functional interface is determined by the **target type**.

**Poly** example, already shown in the complete program:

```java
IntSupplier action = switch (mode) {
    case 0 -> () -> 10;
    default -> () -> 20;
};
```

The compiler propagates `IntSupplier` to both lambdas and verifies that both return `int` matching the abstract method `getAsInt()`. In a method invocation, the target functional interface comes from the parameter type; in `return switch`, it can come from the declared return type.

Conversely, this **does not compile**:

```java
// Invalid example: var => standalone, lambdas have no target.
var action = switch (mode) {
    case 0 -> () -> 10;
    default -> () -> 20;
};
```

The compiler cannot infer a type from lambdas without a functional interface. Fix it with `IntSupplier action = switch (...) { ... };`, or produce branch values that already have an explicit functional interface type.

**An outer cast does not replace an assignment context:**

```java
// Still DOES NOT compile: the cast is applied outside the switch.
IntSupplier action = (IntSupplier) (switch (mode) {
    case 0 -> () -> 1;
    default -> () -> 2;
});
```

At this position, the `switch` is in a **casting context**, which is standalone; therefore the inner lambdas have no target type and are invalid. Use `IntSupplier action = switch (...) { ... };` so the compiler supplies the target at the right level.

Method references such as `String::trim` also require a target functional interface; they can be used in poly switch branches when all branches are compatible with the target interface type.

## 7. Assignment and invocation contexts have different conversion rules

Being poly in both cases does not mean the two contexts allow **every** conversion identically.

- **Assignment context**: allows identity, widening, appropriate boxing/unboxing, and—within specific limits—**narrowing an integer constant expression** to `byte`, `short`, or `char` when the value fits in range.
- **Invocation context**: conversions are governed by strict/loose invocation; widening and (depending on the phase) boxing/unboxing are allowed. It does **not** automatically narrow an `int` constant to `short` just because the method parameter is `short`.

The following code is **illustrative only within a class**:

```java
static void accept(short value) {
    System.out.println(value);
}

// Inside a method with variable int mode:
short direct = switch (mode) {
    case 0 -> 12;
    default -> 30;
}; // Valid: assignment context narrows the int constants to short.

// accept(switch (mode) {
//     case 0 -> 12;
//     default -> 30;
// }); // Error: invocation context does not narrow int constants.

// Valid invocation: each branch has type short.
accept(switch (mode) {
    case 0 -> (short) 12;
    default -> (short) 30;
});
```

Do not deduce from `short x = ...` compiling that `accept(...)` must also compile. In real APIs, if an `int` parameter makes more sense, designing the parameter as `int` can be cleaner than scattering casts.

## 8. `Boolean`, `null`, and common pitfalls

### 8.1. Boolean unboxing can throw NullPointerException

A standalone switch with both `boolean` and `Boolean` has type `boolean` if every branch belongs to one of those two types. If a `Boolean` branch containing `null` is selected, unboxing will throw `NullPointerException`.

```java
// Illustrative snippet that INTENTIONALLY fails at runtime when code = 1.
Boolean boxed = null;
int code = 1;
var value = switch (code) {
    case 0 -> true;
    default -> boxed;
};
```

If you intentionally want to keep an optional value, use poly `Boolean value = switch (...) { ... };`; then handle the possibility of `null` before calling code that needs a primitive. Target typing does not make `null` data safe automatically.

### 8.2. Null literals and target types

```java
String message = switch (code) {
    case 0 -> null;
    default -> "ready";
}; // Poly: both are compatible with String.

// Does not compile: var cannot infer a local type from all nulls.
// var unknown = switch (code) {
//     case 0 -> null;
//     default -> null;
// };
```

The snippet above is illustrative inside a method that has `code`; the `null` branch of `message` still needs to be checked before dereferencing. If every branch returns `null`, standalone typing provides no concrete reference type for `var` to infer.

### 8.3. Not every value converts automatically to String

```java
// DOES NOT compile: the default branch has type int, incompatible with String.
String status = switch (code) {
    case 0 -> "OK";
    default -> 404;
};
```

Fix it with `default -> "404";` or, if multiple value kinds are genuinely needed, pick a meaningful common target type. Do not blindly force `Object` just to avoid examining what each result means.

### 8.4. `yield` in a block must obey the target type just like `case -> expression`

```java
String label = switch (code) {
    case 0 -> "OK";
    case 1 -> {
        String tmp = "PENDING";
        yield tmp;
    }
    default -> throw new IllegalArgumentException("Unknown code");
};
```

In this poly example, the compiler checks both `"OK"` and `tmp` against the target type `String`. If you change `yield tmp;` to `yield 123;`, the program will not compile, even if a specific run never enters `case 1`.

### 8.5. Static type is not the runtime class

`Number n` can point to an `Integer` or a `Double`; `getClass()` reports the **runtime class of the object**, not the static type of the expression. A primitive `double` cannot invoke `getClass()` directly. When reading output, distinguish branch selection, conversion during result evaluation, and the type assigned by the compiler.

### 8.6. Overloads and generics can complicate the target type

When passing a poly switch into an overloaded method, the compiler must consider overload applicability and candidate parameter types; there is not always a single target type that is obvious at a glance. In critical APIs, you can extract the result into a variable with an **explicitly declared type**, then call the method. This reduces generic inference errors and makes code easier to read during review.

## 9. Workflow for choosing result types in applications

Before writing a value-returning `switch`, run through this checklist:

1. **Does the output already have a clear type?** If it is `String`, `List<Order>`, or `Supplier<Result>`, put that type on the variable, parameter, or return type to get the benefits of poly typing.
2. **Is every branch actually compatible with the target?** Check rarely executed branches, `yield` blocks, generic factories, boxing/unboxing, and possible `null` values.
3. **If using `var`, how will the compiler unify the types?** For numeric branches, consider numeric promotion; for reference branches, consider LUB and wildcard capture; for lambdas, a target functional interface is required.
4. **Does the common type reflect the domain semantics?** A specific interface or domain type is usually better than `Object`, and handling data properly is better than casting to silence compiler errors.
5. **Have you tested compiling with your project's JDK?** Java 14 standardized `switch expression`, so use the standard syntax on JDK 17+; do not use old preview syntax.

| Need | Recommendation |
| --- | --- |
| All branches produce `String` | `String result = switch (...)` or `var` when inference is obvious |
| Numeric branches `int` and `double`; want a floating-point result | `double result = switch (...)`, or `var` if promotion is acceptable |
| Want to preserve per-branch `Integer`/`Double` wrappers | `Number result = switch (...)` |
| Branches create empty and populated generic collections | `List<String> result = switch (...)` |
| Branches create lambdas or method references | Declare a target functional interface |
| Branches instantiate multiple classes sharing an interface | Choose an appropriate target interface, e.g., `CharSequence` |
| Branch has multi-statement logic | `case x -> { ... yield value; }` |
| Invalid branch should fail | `default -> throw new IllegalArgumentException(...)` |

## 10. Exercises and verification guide

1. **Numeric promotion:** given `var n = switch(flag) { case 0 -> 2; default -> 4L; };`, determine the static type and output when `flag=0`. Then change `var` to `Number` and observe the runtime object.
2. **Generic target:** write `List<String> list = switch(flag) { case 0 -> List.of(); default -> List.of("A"); };`; change it to `var` and try assigning the result to `List<String>`.
3. **Functional target:** write `IntSupplier f = switch(flag)` with two lambdas; replace the target type with `var` and explain the compiler error.
4. **Method return:** write a method `static CharSequence display(int x)` using `return switch`, where one branch returns `String` and another returns `StringBuilder`.
5. **Assignment vs. invocation:** test `short a = switch(flag) {case 0 -> 1; default -> 2;};` and then try passing the same expression directly to `accept(short)`. Fix it according to JLS 5.2/5.3.
6. **Type and runtime:** run `SwitchTypesDemo` with `mode=0` and `mode=1`, compare `standaloneNumber`/`polyNumber`, and explain using numeric promotion versus boxing.
7. **Yield:** write one case that uses `yield String` and one case that uses `yield int`; determine when a `String` target from an assignment context causes a compiler error.

**Answer hints:** (1) with `var` the result is `long`, whereas target `Number` can box `Integer`/`Long`; (2) `var` may infer a broader generic wildcard; (3) lambdas without a target functional interface cannot have their type inferred; (4) `CharSequence` is compatible with both branches; (5) only an assignment context allows constant narrowing within range, not an invocation context; (6) standalone `int/double` yields `double`, while poly `Number` boxes per branch; (7) all result expressions must be compatible with the target, including branches not selected at runtime.

## 11. Official references

- **JLS Java 25, sections 15.28 and 15.28.1:** result expressions; poly/standalone; result type; `yield`; exhaustiveness. https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28
- **JLS Java 25, sections 5.2 and 5.3:** assignment/invocation contexts; widening, boxing/unboxing, and constant narrowing rules. https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html
- **JLS Java 17, section 15.28:** language rules still applicable in widely used Java LTS releases. https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28
- **OpenJDK JEP 361 — Switch Expressions:** stable feature since Java 14. https://openjdk.org/jeps/361

**Takeaway:** before asking “what type does `switch` return?”, ask **“is this `switch` standalone or poly?”**. Only then should you apply the standalone inference algorithm or check each result expression against the poly target type.