# `yield` as a Contextually Restricted Identifier (Java 14+)

## 1. The Problem to Understand

Starting in Java 14, `switch` expressions can use the `yield expression;` statement to produce the result for the entire `switch` expression. However, Java also has legacy codebases that name variables, fields, or methods `yield`. To let both usages coexist, the language **does not unconditionally ban** the character sequence `yield` everywhere; instead, it gives `yield` special meaning only inside a **`yield` statement**, while restricting a few naming positions.

This is the meaning of **"contextually restricted identifier"** in Java 14:

- `yield` can be a **local variable name, parameter, field**, and **declared method name**.
- `yield` **cannot** be used as a **type name** (such as `class yield`) or a **type parameter name** (`<yield>`).
- If a method is named `yield`, **calling** it must have a qualifying prefix, such as `obj.yield(3)`, `this.yield(3)`, or `TypeName.yield(3)` for a `static` method. An unqualified call `yield(3)` is invalid.
- `yield value;` is a **statement** producing the value of the enclosing `switch` expression, completely distinct from calling a method.

**Terminology note:** The Java 14 specification refers to `yield` as a *restricted identifier*; newer editions of the Java Language Specification, such as Java 25, classify `yield` under *contextual keywords*. Despite the shift in terminology, **the practical restrictions on type names and method calls still apply**. This lesson uses standard syntax from Java 14 rather than preview features or obsolete usage.

## 2. Why Can't `yield` Be Treated Like a Regular Reserved Keyword?

A reserved keyword such as `class` or `return` cannot be used to name variables; for example, `int return = 1;` is invalid. `yield` differs in the following ways:

~~~java
// The following lines are valid inside an appropriate class/method:
int yield = 10;        // "yield" is a local variable name.
int score = yield + 2; // "yield" is used as an expression reading the variable.
~~~

Yet when placed inside a block branch of a `switch` expression:

~~~java
int result = switch (status) {
    case 1 -> {
        int score = 20;
        yield score; // Statement: supplies score as the switch expression value.
    }
    default -> 0;
};
~~~

The snippet above is **illustrative code placed inside a method**, assuming `status` has type `int`. In `yield score;`, `yield` is the start of the special statement rather than a variable name or function call. The `switch` expression's result is assigned to `result`.

This design allows Java to introduce new syntax while maintaining compatibility with many existing identifiers. Still, **being allowed** to use a name does not mean **new code should** choose it: `yield` easily creates confusion when reading code with `switch` expressions.

## 3. Permitted vs. Restricted Positions

| Occurrence | Valid? | Meaning |
| --- | --- | --- |
| `int yield = 4;` | Yes | Local variable named `yield` |
| `int process(int yield)` | Yes | Method parameter named `yield` |
| `private int yield;` | Yes | Class field named `yield` |
| `int yield(int x) { ... }` | Yes | Declaration of a method named `yield` |
| `this.yield(3)` | Yes | Method call via `this` |
| `obj.yield(3)` | Yes | Method call via an object reference |
| `MyType.yield(3)` | Yes, if `yield` is `static` in `MyType` | Qualified method call via class name |
| `yield(3)` | **No** | Cannot invoke a `yield` method unqualified |
| `class yield { }` | **No** | `yield` cannot be a type name |
| `class Box<yield> { }` | **No** | `yield` cannot be a type parameter name |
| `yield value;` inside an eligible `switch` expression branch | Yes | `yield` statement producing the `switch` result |

In the Java grammar, two identifier categories explain this rule:

- **`TypeIdentifier`**: names used when declaring or referencing types. `yield` cannot be used in this category.
- **`UnqualifiedMethodIdentifier`**: names of methods invoked without `object.` or `ClassName.` in front. `yield` cannot be used in this category either.

The specification does not forbid `yield` in other identifier contexts, such as field names or declared method names. That is why legacy code containing a `yield` method can still exist, though callers must qualify it with an object or class name.

## 4. Compilable, Runnable Example: Variable, Field, Method, and `yield` Statement

Create the file **`YieldIdentifierDemo.java`** with all of the code below. The code uses standard Java 14 syntax and also runs on newer JDKs.

~~~java
public final class YieldIdentifierDemo {
    private final int yield = 5;

    // Declaring a method named yield: valid.
    int yield(int extra) {
        return this.yield + extra;
    }

    int calculate(int code) {
        // Declaring a local variable named yield: valid.
        int yield = 4;

        return switch (code) {
            case 1 -> {
                int doubled = yield * 2;
                yield doubled; // First yield is a statement.
            }
            case 2 -> this.yield(yield); // Qualified method call with this.
            case 3 -> {
                yield yield + 1; // Second yield is the variable name!
            }
            default -> -1;
        };
    }

    public static void main(String[] args) {
        YieldIdentifierDemo demo = new YieldIdentifierDemo();

        System.out.println("Field yield: " + demo.yield);
        System.out.println("Method yield: " + demo.yield(3));
        System.out.println("Yield statement: " + demo.calculate(1));
        System.out.println("Qualified call: " + demo.calculate(2));
        System.out.println("Yield yield: " + demo.calculate(3));
    }
}
~~~

Compile and run with JDK 14 or later:

~~~bash
javac -encoding UTF-8 --release 14 YieldIdentifierDemo.java
java YieldIdentifierDemo
~~~

**Exact stdout:**

~~~text
Field yield: 5
Method yield: 8
Yield statement: 8
Qualified call: 9
Yield yield: 5
~~~

Explanation of each occurrence of `yield`:

1. `private final int yield = 5;`: `yield` is a **field name**. `demo.yield` reads the value `5`; there is no method call.
2. `int yield(int extra)`: `yield` is a **declared method name**. `demo.yield(3)` invokes the method and returns `5 + 3 = 8`.
3. `int yield = 4;`: `yield` is a **local variable name** inside `calculate`. It shadows the same-named field for unqualified access, so reading the field uses `this.yield`.
4. `case 1`: `yield * 2` uses the local variable `yield = 4` to compute `doubled = 8`. Then `yield doubled;` is the **statement** terminating the branch, supplying `8` as the `switch` result.
5. `case 2`: `this.yield(yield)` is a **qualified method invocation**. `this.yield` refers to the method, while the argument `yield` reads the local variable `4`. The method returns `5 + 4 = 9`.
6. `case 3`: `yield yield + 1;` is completely valid: the first `yield` is the **statement**, and the second `yield` is the **local variable**, giving `4 + 1 = 5`. This example is meant to illustrate parsing; **naming variables this way in new code is discouraged** because it hurts readability.

The pattern `yield yield + 1;` demonstrates that **syntactic position** determines the meaning of the token `yield`, rather than the compiler treating every appearance of the word `yield` as a keyword unusable as a name.

## 5. Two Cases That Fail to Compile and How to Fix Them

### 5.1. Cannot declare a type named `yield`

~~~java
// INVALID: illustrates a compile error; do not merge into the runnable file above.
class yield {
}
~~~

When compiling with `--release 14`, the compiler rejects this class name: `yield` is a **restricted type identifier**. Likewise, you cannot declare `interface yield` or a type parameter `class Container<yield>`.

Fix by choosing a domain-meaningful type name, such as:

~~~java
class YieldResult {
    private final int value;

    YieldResult(int value) {
        this.value = value;
    }

    int value() {
        return value;
    }
}
~~~

`YieldResult` is a valid type name because it is not identical to the restricted identifier `yield`.

### 5.2. Cannot call a `yield` method unqualified

~~~java
// INVALID: illustrates a compile error; do not merge into the runnable file.
class InvalidCall {
    int yield(int number) {
        return number + 1;
    }

    int run() {
        return yield(3); // Invalid: unqualified method name.
    }
}
~~~

Declaring `int yield(int number)` is **valid**. The error is `yield(3)`: Java forbids using `yield` as the name in an unqualified method invocation. This holds **even when the call is outside a `switch` expression**.

Fix by specifying the receiver explicitly:

~~~java
class ValidCall {
    int yield(int number) {
        return number + 1;
    }

    int run() {
        return this.yield(3); // Valid; returns 4.
    }
}
~~~

For a `static` method named `yield`, use `ClassName.yield(...)`; for an eligible inherited method, `super.yield(...)` can be used. Even though Java permits declaring a method named `yield`, new APIs should choose descriptive action names such as `calculateYield`, `nextValue`, or `produce`.

## 6. Distinguishing Three Commonly Confused Usages

**Case A — `yield` statement:**

~~~java
int result = switch (code) {
    case 1 -> {
        int value = 10;
        yield value;
    }
    default -> 0;
};
~~~

Used to return a result from a **branch block** to a `switch` expression. `yield` is neither a method `return` nor `break`; it only terminates evaluation of its enclosing `switch` expression.

**Case B — Arrow branch expression (`->`):**

~~~java
int result = switch (code) {
    case 1 -> 10;
    default -> 0;
};
~~~

No `yield` is needed because a value expression appears immediately after `->`. `yield` is only needed inside a block containing statements executed before producing the result.

**Case C — Calling a method named `yield`:**

~~~java
int value = obj.yield(10);
~~~

This is a **method invocation**; it is valid only if `obj` is an object variable with a matching `yield(int)` method. The `.` in front distinguishes it from a `yield ...;` statement. This line requires no `switch`.

The snippets above are **illustrative code**; `code`, `obj`, and corresponding methods must be defined in a full program.

## 7. Scope Boundaries and Common Pitfalls

### `yield` must target a `switch` expression

A `yield 10;` statement placed directly inside a method body outside any `switch` expression is a compile error. It also cannot cross the boundary of a method or lambda inside a branch to deliver a value to an outer `switch`. For a method, use `return`; for a lambda, use the lambda's return syntax; for a `switch` expression with a block, use `yield` directly inside the appropriate block.

When multiple `switch` expressions are nested, a `yield` statement applies to the **innermost enclosing `switch` expression** to which it belongs.

### The yielded value must match the type and not be `void`

~~~java
// Illustrative snippet inside a method with an int variable code.
int result = switch (code) {
    case 1 -> {
        int value = 7;
        yield value; // int, compatible with result.
    }
    default -> 0;
};
~~~

If a `switch` expression branch can complete normally without producing a result, or `yield` receives a `void`-typed expression, the compiler reports an error. `yield` itself does not turn arbitrary statements into a value.

### Do not assume every `yield` word is the same construct

For example, `int yield = 4;`, `this.yield(4)`, and `yield 4;` are respectively a **variable declaration**, a **method call**, and a **control-flow statement**. The compiler relies on syntactic position. When reading code, check what follows or precedes `yield`: `(` in a qualified call, an operator such as `+` in a variable expression, or a value expression after a `yield` statement.

### Do not guess and rewrite existing `yield` identifiers

Legacy code containing a variable, field, or method named `yield` is **not necessarily wrong**. If refactoring, change it based on functionality and check all references. Current rules forbid **type names** and **unqualified method calls**, not all identifiers spelled `yield`.

## 8. Self-Check

Determine whether each snippet is **valid** or **invalid** in Java 14+, assuming any other required declarations exist:

1. `int yield = 9;`
2. `int yield(int x) { return x + 1; }` (method declaration in a class)
3. `return yield(3);` (unqualified call inside a method)
4. `return this.yield(3);` (calling the current object's method)
5. `class yield { }`
6. `case 1 -> { yield 12; }` (branch of a `switch` expression returning a number)

**Answers:** (1) valid, `yield` is a variable; (2) valid, method name declaration; (3) **invalid**, missing receiver object/class name when calling a `yield` method; (4) valid when an accessible `yield(int)` method exists; (5) **invalid**, restricted type name; (6) valid when the `switch` expression has a compatible target type.

## 9. Practical Takeaways

- `yield` carries **special syntactic meaning** in `yield expression;` inside a `switch` expression, yet remains **allowed as a name** in positions such as variables, fields, parameters, and method declarations.
- Do not use `yield` for **type names** or **type parameter names**; do not invoke a method named `yield` in unqualified `yield(...)` form.
- If you need to call a legacy method named `yield`, write `this.yield(...)`, `obj.yield(...)`, or `ClassName.yield(...)` as appropriate.
- When writing new code, choose clear names such as `value`, `result`, or domain-specific names to avoid confusion with the `yield` statement.

**Official specification references:**
- [Java SE 14 Language Specification — `3.8, Identifiers](https://docs.oracle.com/javase/specs/jls/se14/html/jls-3.html#jls-3.8) — `restricted identifier` terminology when the feature became standard.
- [Java SE 25 Language Specification — `3.8–3.9, Identifiers and Keywords](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html) — `TypeIdentifier`, `UnqualifiedMethodIdentifier`, and `contextual keyword` rules.
- [Java SE 25 Language Specification — `14.21, The `yield` Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.21) — semantics and target boundaries of the `yield` statement.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361) — standard `switch` expressions in Java 14.