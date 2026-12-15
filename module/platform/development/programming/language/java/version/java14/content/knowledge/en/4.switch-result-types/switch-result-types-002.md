# Target Types in Assignment, Method Invocation, and `return` — Result Types of `switch`

> **Scope:** This lesson belongs to the Java 14 topic and focuses on how a **`switch` expression** determines its result type when placed in a position that provides a target type. `switch` expressions and `yield` have been standard Java syntax since Java 14 and continue to be used in modern Java. The examples use standard syntax from Java 14 onward, without relying on legacy preview features or deprecated APIs.

## 1. Learning objectives

After this lesson, you will be able to:

1. Identify the **target type** of a `switch` from the receiving variable, method parameter, or method return type.
2. Understand why `switch` in those contexts is a **poly expression** (*context-dependent expression*), and when it is a **standalone expression** (*self-typed expression*).
3. Analyze whether each `case ... -> expression` or `yield expression;` branch is compatible with the target type.
4. Distinguish target typing, implicit type conversions, generic type inference, boxing/unboxing, and numeric widening/narrowing.
5. Pinpoint compile errors when one branch cannot convert to the target type, even if all other branches are valid.

The overarching question is: **When the same `switch` appears in an assignment, an argument, or a `return`, how does Java use external type information to check the internal results?**

## 2. Two foundational concepts: target type and poly `switch`

A **target type** is the type expected by the surrounding context. For example:

```java
String label = switch (status) {
    case 0 -> "NEW";
    default -> "DONE";
};
```

In this declaration, `String` is the target type `T`. The branch results must be compatible with `String`; the entire `switch` has type `String`.

According to the **Java Language Specification (JLS) §15.28**, a `switch` expression is a **poly expression** if it appears in an **assignment context** or an **invocation context**. In that case:

- Java propagates the same context kind and target type `T` down into the **result expressions** of the `switch`.
- Each result expression must be compatible with `T` under the conversion rules of that context kind.
- The type of the entire poly `switch` is **`T`**.
- If any branch returns an incompatible value, the program **fails to compile**; Java does not pick a type based only on the branch guaranteed to execute at runtime.

`return switch (...) { ... };` in a value-returning method is likewise checked against the **declared return type** of the method. JLS §14.17 specifies that the returned expression must be *assignment compatible* with the return type. Therefore, when reading code, start from the method signature to identify `T`.

**Result expressions** include: the expression immediately following the arrow `case ... -> ...`, or the expression in `yield ...;` inside a branch block. If a branch only `throw`s an exception, it does not supply a normal result value; that is a valid way for a branch to complete, provided the `switch` expression satisfies the remaining rules.

**Distinguish from the selector type:** In `switch (status)`, `status` is the **selector** used to choose a branch. The type of `status` determines which `case` labels are valid. The outer target type `String` determines which **result values** are accepted. These are two separate questions.

## 3. Table of three common contexts

| Usage site | Short example | Target type `T` | What is checked |
| --- | --- | --- | --- |
| **Variable initialization/assignment** | `String s = switch (x) { ... };` | `String` | Each branch result is assignable to `String`. |
| **Method call argument** | `printName(switch (x) { ... });` | Parameter type `String` of `printName(String)` | Each branch result is compatible with the chosen parameter. |
| **Expression in `return`** | `String name(int x) { return switch (x) { ... }; }` | Declared return type `String` | Each branch result can be returned as a `String`. |

For **overloaded** method calls, the compiler must also perform method selection (§15.12). Thus the target type can depend on which overload is chosen; sometimes a call becomes **ambiguous**. Do not assume every overload will accept a `switch` result merely because one branch has a matching type.

### 3.1. In assignment

```java
String result = switch (code) {
    case 200 -> "OK";
    case 404 -> "NOT_FOUND";
    default -> "OTHER";
};
```

The `String` type is already available on the left-hand side. There is no need to assign to an `Object` variable first and cast back; the compiler checks each branch directly against `String`.

This also applies to reassignment:

```java
String result;
result = switch (code) {
    case 200 -> "OK";
    default -> "ERROR";
};
```

**Note:** `int code` in the example does not determine the result type. `code` remains an `int` selector, while the `switch` result has type `String`.

### 3.2. In a method call

```java
static void display(String message) {
    System.out.println(message);
}

static void example(int code) {
    display(switch (code) {
        case 200 -> "Success";
        default -> "Failure";
    });
}
```

For `display(String)`, the `String` parameter type acts as the target type for `switch`. There is no need to create an intermediate variable to "help the compiler guess." If one branch returns a type with no valid invocation conversion to `String`, the call fails to compile.

In generic calls such as `accept(List<String>)`, the target type can also propagate down into generic branch expressions, aiding type argument inference. Do not confuse **branch type inference** with **overload resolution**: the compiler must satisfy all applicability rules of the method invocation.

### 3.3. In `return`

```java
static String toLabel(int code) {
    return switch (code) {
        case 200 -> "OK";
        case 404 -> "Missing";
        default -> "Unknown";
    };
}
```

The declared return type of `toLabel` is `String`; the `switch` results must be compatible with `String`. If you change only the `default` branch to `42`, the method will produce a **compile error**, even if you only intend to call it with `code == 200`. The compiler checks *every* result expression that can appear in the expression.

**Do not use `return` inside a branch block to supply a value for `switch`:** `return` exits the enclosing method or lambda and does not replace `yield`; the JLS also restricts where `return` may appear inside a `switch` expression. Use `case ... -> value` or `yield value;`.

## 4. Complete Java program: all three contexts

Save the file as **`SwitchTargetTypes.java`**:

```java
import java.util.List;

public class SwitchTargetTypes {
    static void display(String message) {
        System.out.println("argument=" + message);
    }

    static String labelOf(int mode) {
        return switch (mode) {
            case 0 -> "zero";
            case 1 -> {
                String computed = "one";
                yield computed;
            }
            default -> "other";
        };
    }

    static List<String> tagsOf(int mode) {
        return switch (mode) {
            case 0 -> List.of();
            default -> List.of("java", "switch");
        };
    }

    public static void main(String[] args) {
        int mode = 1;

        String assigned = switch (mode) {
            case 0 -> "zero";
            case 1 -> "one";
            default -> "other";
        };
        System.out.println("assignment=" + assigned);

        display(switch (mode) {
            case 0 -> "zero";
            default -> "one";
        });

        System.out.println("return=" + labelOf(mode));

        byte compact = switch (mode) {
            case 0 -> 10;
            default -> 20;
        };
        System.out.println("byte=" + compact);

        List<String> generic = switch (mode) {
            case 0 -> List.of();
            default -> List.of("java", "switch");
        };
        System.out.println("generic=" + generic);

        System.out.println("return-generic=" + tagsOf(mode));

        var inferred = switch (mode) {
            case 0 -> 10;
            default -> 20;
        };
        System.out.println("standalone=" + inferred);
    }
}
```

Compile and run on JDK 17+ supporting Java 14, or directly on your active JDK:

```bash
javac --release 14 SwitchTargetTypes.java
java SwitchTargetTypes
```

**Exact stdout:**

```text
assignment=one
argument=one
return=one
byte=20
generic=[java, switch]
return-generic=[java, switch]
standalone=20
```

Reading line by line:

1. **`assignment`** has type `String`, so every branch result is checked against `String`.
2. **`display(...)`** passes `switch` directly into the `String` parameter, which is an invocation context.
3. **`labelOf(...)`** uses `return switch`; `yield computed` delivers the block's `String` value to the `switch`, and the method returns that result.
4. **`compact`** has target type `byte`; each literal `10`/`20` is an `int` constant within the `byte` range and is allowed to narrow under assignment context rules.
5. **`generic`** and **`tagsOf`** use target type `List<String>`; the `List.of()` and `List.of("java", "switch")` calls undergo generic inference matching the target type.
6. With **`var inferred`**, there is no pre-declared variable type to serve as target `T`; `switch` is treated as a standalone expression. Both branches are `int`, so the inferred type of `inferred` is `int`.

The code does not need `--enable-preview`; Java 14 standardized switch expressions. For production projects, use a currently maintained Java toolchain; `--release 14` here only serves to verify backward compatibility for the lesson.

## 5. Why is `byte` valid in one case and an error in another?

Consider the following snippet:

```java
int choice = 1;

byte direct = switch (choice) {
    case 0 -> 10;
    default -> 20;
};
```

Because `switch` is a poly expression in an assignment context with target `byte`, and each branch result is an `int` constant representable by `byte`, **constant narrowing conversion** permits it. The type of the whole `switch` is `byte`.

Now consider:

```java
int choice = 1;

var intermediate = switch (choice) {
    case 0 -> 10;
    default -> 20;
};

// byte later = intermediate; // ERROR: intermediate has type int.
```

`var` does not supply a concrete target type to the initializer. The `switch` stands alone, and with two `int` branches it infers `int`. Subsequently assigning a **non-constant `int` variable** to `byte` is a narrowing conversion that is not performed implicitly. Do not assume that because `10`/`20` are within the `byte` range, every subsequent assignment path is valid.

**A boundary to remember:** a `switch` expression **is not a constant expression under JLS §15.29**, so constant narrowing rules cannot be applied to a standalone `switch` as if the whole expression were an integer literal.

Example of an immediate error in a poly `switch`:

```java
int choice = 1;

// Does not compile: 128 is outside the byte range.
byte invalid = switch (choice) {
    case 0 -> 10;
    default -> 128;
};
```

The compiler checks each branch against `byte`; it cannot ignore the `default` branch just because `choice` currently happens to be `1`. If the problem requires values outside `byte`, pick a sufficiently wide target type (such as `int`) rather than forcing a lossy cast.

## 6. How does a standalone `switch` differ from a poly `switch`?

If a `switch` is **not** in an assignment or invocation context, it is a standalone expression and must determine its type from its own result expressions. JLS §15.28 states the rules in order:

1. If all result expressions have the **same type**, that type is the type of the `switch`.
2. If all have type `boolean` or `Boolean`, unboxing is applied as needed to produce type `boolean`.
3. If all result expressions are convertible to a numeric type, **general numeric promotion** is applied.
4. Otherwise, primitives are boxed as needed and a common type is determined via the **least upper bound** (LUB) of the reference types.

Standalone example:

```java
int code = 1;

var value = switch (code) {
    case 0 -> (byte) 7;
    default -> (short) 9;
};

// value has type int due to numeric promotion.
int doubled = value * 2;
System.out.println(doubled);
```

**Stdout:**

```text
18
```

Even though the branches have types `byte` and `short`, numeric promotion in a standalone `switch` produces `int`. Conversely, when declaring `byte value = switch ...` with fitting branch results, the compiler applies assignment context rules with target type `byte`.

**Do not conflate the two operations:** one is typing a **poly expression** via target `T`; the other is typing a **standalone expression** and then checking whether it can convert to the type required by the outer context.

In particular, when wrapping a `switch` inside another expression such as an arithmetic operator, cast, or another call, inspect the **immediate context of the `switch` expression itself**, not just the outermost variable's type. For example, `int x = 1 + switch (...) { ... };` puts `switch` in the numeric context of `+`, rather than directly in an assignment to `int`. The typing rules can differ from `int x = switch (...) { ... };`.

## 7. Reference types, `null`, and generics

### 7.1. `null` is valid when the target is a reference type

```java
String message = switch (flag) {
    case 0 -> "ready";
    default -> null;
};
```

Target `String` allows a branch to return `null`. **This does not mean the result is safe to dereference:** if the `default` branch is selected, `message.length()` can throw `NullPointerException`.

Conversely:

```java
int amount = switch (flag) {
    case 0 -> 10;
    // default -> null; // ERROR: null cannot be assigned to primitive int.
    default -> 20;
};
```

The target is primitive `int`, so `null` is incompatible. If a branch returns wrapper `Integer` and the compiler unboxes it to `int`, a `null` wrapper value can still cause a `NullPointerException` at runtime. Type validity does not guarantee the absence of runtime errors.

### 7.2. Branches do not need the exact same concrete type

```java
Object value = switch (flag) {
    case 0 -> 123;
    default -> "ready";
};
```

Target `Object` allows `int` to be boxed to `Integer` and `String` to widen to `Object`. The compiler does not require every branch to be `String` or every branch to be `Integer`; **it requires each branch to be compatible with the target**.

However:

```java
// ERROR: branch 123 is incompatible with String.
String value = switch (flag) {
    case 0 -> 123;
    default -> "ready";
};
```

Java **does not automatically call** `String.valueOf(123)` and does not apply implicit string concatenation in a `String` assignment. If you want to display a number, return `"123"` or convert explicitly inside that branch.

### 7.3. Target type aids generic inference

```java
import java.util.List;

class GenericSwitch {
    static List<String> names(int kind) {
        return switch (kind) {
            case 0 -> List.of();
            default -> List.of("Ann", "Binh");
        };
    }
}
```

In this `return`, the target type is `List<String>`. The generic call `List.of()` in the first branch has no elements of its own to infer from; the target type enables inference to a result compatible with `List<String>`.

For complex generic types, **do not use `var` as a way to force the compiler to guess the type you want**. When a clear contract is needed for an API or variable, declare an explicit type such as `List<String>` and watch for unchecked conversion warnings, wildcards, and generic bounds.

## 8. `yield` in a block: the target type still reaches the produced value

Use a block when a branch needs multiple statements before producing a result:

```java
static String describe(int level) {
    return switch (level) {
        case 0 -> "low";
        case 1 -> {
            String prefix = "mid";
            yield prefix.toUpperCase();
        }
        default -> {
            String prefix = "high";
            yield prefix.toUpperCase();
        }
    };
}
```

Each `yield expression;` is a result of the `switch`, so each must match the target type `String` from `return`. `yield` completes the branch with a **value**; it does not itself replace `return` of the enclosing method.

The snippet below fails because the block reaches the end without `yield`/`throw`:

```java
// COMPILE ERROR:
String name = switch (code) {
    case 0 -> {
        System.out.println("processing");
        // missing yield or throw
    }
    default -> "other";
};
```

Correct fix:

```java
String name = switch (code) {
    case 0 -> {
        System.out.println("processing");
        yield "zero";
    }
    default -> "other";
};
```

A branch `case 0 -> throw new IllegalArgumentException("bad");` is also valid: this branch completes abruptly via an exception, with no normal returned value to convert to the target type. The remaining branches must still satisfy type-checking rules.

## 9. Compilation rules do not depend on the branch taken at runtime

A `switch` expression must be **exhaustive**: it must cover all selector cases possible under the rules for the selector's type. The `int` examples in this lesson use `default` to guarantee a result branch for every value.

You can write:

```java
static String state(int code) {
    return switch (code) {
        case 0 -> "NEW";
        case 1 -> "DONE";
        default -> throw new IllegalArgumentException("Unsupported: " + code);
    };
}
```

This is a clear expression: `0`/`1` yield `String` results, and other values are rejected with an exception. There is no need to fabricate dummy strings or return `null` just to fill out the branches.

If switching to `switch` on an enum or pattern, apply the exact exhaustiveness rules **of the Java release in use**. The examples in this lesson intentionally use an `int` selector and standard `case ... ->` syntax, avoiding preview features or reliance on differences between newer releases.

## 10. Common mistakes and how to read compiler errors

| Misconception | Example or symptom | Fix |
| --- | --- | --- |
| Thinking selector type equals result type | `switch (intCode)` while forcing an `int` result | Separate the `intCode` selector from the result target type (e.g., `String`). |
| Checking only the active branch | `String s = switch (...) { case 0 -> "ok"; default -> 42; };` | All result expressions must be compatible with target `String` at compile time. |
| Mixing up `return` and `yield` | `return` inside a block trying to "return the switch value" | Use `yield` inside the branch, and place `return switch (...)` outside. |
| Forgetting a block's result | `case 0 -> { doWork(); }` in a switch expression | Add `yield value;` or end the branch with `throw`. |
| Confusing `var` with target typing | `var x = switch (...) { ... };` expecting an arbitrary declared type | `var` infers from the standalone `switch` type; declare an explicit type if a target is needed. |
| Assuming any small number assigns to `byte` | Assigning an `int` variable to `byte` without casting | Distinguish *constant* narrowing in assignment from converting an `int` variable. |
| Thinking Java turns everything into `String` | One branch returns `int`, target is `String` | Convert to a string explicitly or adjust the target type. |
| Ignoring overloads | Passing `switch` to overloaded methods with equally viable parameters | Check each overload and invocation resolution rules; an explicit type may be needed. |
| Ignoring `null` and unboxing | Target is `int` but a branch returns a nullable `Integer` | Guarantee non-null values or handle `null` before unboxing. |

When a compiler error occurs, trace in order: **immediate context → target type `T` → each result expression → allowed conversions → exhaustiveness/control flow**. This finds the root cause faster than sprinkling casts into branches without understanding the type contract.

## 11. Self-check exercises

**Exercise 1 — Predict type and output**

```java
int k = 0;
byte a = switch (k) { case 0 -> 5; default -> 7; };
var b = switch (k) { case 0 -> 5; default -> 7; };
System.out.println(a + ":" + b);
```

**Answer:** `a` has type `byte` thanks to the assignment target and both `int` constants fitting in `byte`; `b` has type `int` from the standalone switch in `var`. Stdout: `5:5`.

**Exercise 2 — Which branch prevents compilation?**

```java
String s = switch (k) {
    case 0 -> "zero";
    case 1 -> null;
    default -> 2;
};
```

**Answer:** `default -> 2` because `int` does not implicitly convert to `String`. `null` is still assignable to reference type `String`, though runtime null risk must be considered.

**Exercise 3 — Purpose of `yield`**

```java
static int measure(int k) {
    return switch (k) {
        case 0 -> 0;
        default -> {
            int x = k * 2;
            yield x;
        }
    };
}
```

**Answer:** `yield x` sends the `int` value from the branch block back to `switch`; the outer `return` sends the `switch` result out of the method. `measure(3)` returns `6`.

**Exercise 4 — Method argument and target type**

```java
static void takeNumber(Number number) { }

static void test(int k) {
    takeNumber(switch (k) {
        case 0 -> 10;
        default -> 3.5;
    });
}
```

**Answer:** Calling `takeNumber(Number)` supplies target type `Number` to the poly `switch`; each branch can box (`int` to `Integer`, `double` to `Double`), both of which are subtypes of `Number`. Note: this differs from a standalone `switch` with two numeric values, which applies numeric promotion.

**Exercise 5 — Does the code run on Java 14?**

The `SwitchTargetTypes.java` program in section 4 uses `case ... ->`, `yield`, `var`, and `List.of()`. Check the syntax/API milestones and test `javac --release 14` with a supporting compiler.

**Answer:** All of these constructs are part of standard Java 14: `switch` expressions and `yield` are standard since Java 14, `var` since Java 10, and `List.of()` since Java 9. Therefore the program does not require preview mode. Verification with an actual build/test is still necessary to catch other dependencies beyond the example.

## 12. Official specification sources and further reading

- [Java Language Specification — §15.28 Switch Expressions (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28): poly/standalone conditions, definition of result expressions, and type determination.
- [JLS §5.2 Assignment Contexts (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.2): assignment conversions, including narrowing of constant literals within target range.
- [JLS §5.3 Invocation Contexts (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.3): method argument conversions; read alongside [§15.12 Method Invocation](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12) when overloads exist.
- [JLS §14.17 Return Statement (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.17): compatibility of the return expression with the declared return type.
- [JLS §15.29 Constant Expressions (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.29): explains why `switch` is not a constant expression.
- [JLS Java SE 14](https://docs.oracle.com/javase/specs/jls/se14/html/index.html): syntax reference if targeting Java 14 specifically.
- [Oracle JDK migration guide — changes in Java 14](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-14.html): confirms `switch` expressions are standardized and no longer preview as of Java 14.

**Review reminder:** For a `switch` expression, identify the **target type from the assignment, parameter, or `return`**, then inspect *each result-producing branch*. If there is no target under the two JLS-defined contexts, fall back to the standalone typing rules.