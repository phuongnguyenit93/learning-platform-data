# Definite Assignment and Variables Initialized in `switch` Expression Branches (Java 14+)

> Focus: understand **definite assignment** rules to know when a local variable may be read, when it can be declared `final`, and how `case`, `yield`, and `throw` branches ensure the validity of a `switch` expression result. The syntax used is standard from Java 14 onward and remains applicable on JDK 17+.

## 1. What is definite assignment?

Java does not allow **reading a local variable's value** unless the compiler can prove the variable has been assigned on every possible execution path reaching the read point. This rule is called **definite assignment (DA)**. The compiler analyzes **static control flow**, rather than guessing based on values that "typically appear" at runtime.

```java
int amount;
if (isMember) {
    amount = 100;
}
System.out.println(amount); // Compile error: isMember might be false.
```

To fix it, ensure both paths assign before the read:

```java
int amount;
if (isMember) {
    amount = 100;
} else {
    amount = 150;
}
System.out.println(amount); // Valid.
```

For an **uninitialized `final` local variable** (blank `final`), Java additionally requires that the variable be assigned at most once on every valid execution path. At the assignment point, it must be **definitely unassigned (DU)**: guaranteed not to have been assigned earlier.

```java
final int tax;
if (isPremium) {
    tax = 20;
} else {
    tax = 10;
}
System.out.println(tax); // Valid: each path assigns exactly once.
```

**Scope:** the assign-before-read rule discussed here applies to **local variables**. Instance fields or static fields receive default values in Java when not explicitly initialized, though relying on defaults can still be a design flaw. Assigning `null` to a reference-type local variable also satisfies DA syntactically; it does **not** by itself guarantee null safety.

## 2. With a `switch` expression, the result variable is usually initialized once

A `switch` **expression** is an expression that produces **one result**, so the clearest, most idiomatic pattern is to declare and initialize immediately:

```java
final int fee = switch (service) {
    case "STANDARD" -> 20;
    case "EXPRESS" -> {
        int base = 40;
        int extra = 15;
        yield base + extra;
    }
    default -> throw new IllegalArgumentException("Unknown service: " + service);
};
System.out.println(fee); // Allowed to read if switch completes normally.
```

- The `STANDARD` branch supplies `20`; the `EXPRESS` branch supplies `55` via `yield`.
- The `default` branch rejects unknown values with `throw`: when this branch runs, the assignment does not complete normally and the print statement afterward does not execute.
- By the time execution reaches `System.out.println(fee)`, the `switch` expression has produced a result and initialization of `fee` has finished; there is no state where "only some branches assigned `fee`."
- Branch results must match the target type; that is **type checking**, separate from DA checking. For example, `yield "hello";` is incompatible with `int fee`.
- A `switch` expression must be **exhaustive** (covering all possible cases). For `String`, `default` is typically needed; an `enum` listing every possible constant does not require `default`.

In new code, `final int fee = switch (...) { ... };` is generally easier to read and verify than declaring a variable before a `switch` statement and mutating it inside branches.

## 3. Local variables declared inside a branch: must be assigned before `yield`

A `case ... -> { ... }` branch can contain multiple statements and temporary variables; `yield` returns a value to the enclosing `switch` expression. If `yield` reads a temporary variable, that variable must be definitely assigned on every path reaching `yield`.

```java
int points = switch (level) {
    case "SILVER" -> 10;
    case "GOLD" -> {
        final int base;
        if (promotionActive) {
            base = 50;
        } else {
            base = 40;
        }
        yield base + 5; // Valid: base is assigned in both if/else branches.
    }
    default -> 0;
};
```

By contrast, this snippet is **intentionally invalid and does not compile**:

```java
int points = switch (level) {
    case "GOLD" -> {
        int base;
        if (promotionActive) {
            base = 50;
        }
        yield base + 5; // Error: base might not have been initialized.
    }
    default -> 0;
};
```

Even if at runtime `promotionActive` is usually `true`, the compiler inspects the `false` path. You can fix it with `else { base = 40; }`, initialize the variable at declaration (`int base = 40;`), or place `yield` inside each path that assigns a value.

**Variable scope:** a variable declared inside a branch's `{ ... }` is usable only within that block; it cannot be accessed from another branch or outside the `switch`. Separate blocks can reuse the same temporary variable name without conflict.

```java
int score = switch (group) {
    case "A" -> { int local = 10; yield local; }
    case "B" -> { int local = 20; yield local; }
    default -> 0;
};
// Cannot use 'local' here: variable is out of scope.
```

## 4. Variables declared **before** `switch`: assigned on normally completing paths

Sometimes an outer variable must be set inside the branches—for example, when both the **`switch` result** and an additional attribute are needed together. To read that variable after the `switch`, all paths that can reach the read point must assign it.

Valid example with a blank `final`:

```java
final int surcharge;
final String label = switch (shipping) {
    case "STANDARD" -> {
        surcharge = 0;
        yield "standard";
    }
    case "EXPRESS" -> {
        surcharge = 25;
        yield "express";
    }
    default -> throw new IllegalArgumentException("Unsupported shipping");
};
System.out.println(label + ":" + surcharge);
```

Here `surcharge` is assigned on both paths **that can complete normally**. The `throw` branch never reaches the print statement, so it is not required to assign `surcharge`; that differs from a branch that yields a value while forgetting to assign the variable.

The snippet below **intentionally fails to compile**:

```java
int surcharge;
String label = switch (shipping) {
    case "STANDARD" -> { surcharge = 0; yield "standard"; }
    case "EXPRESS" -> "express"; // Completes without assigning surcharge.
    default -> throw new IllegalArgumentException("Unsupported shipping");
};
System.out.println(surcharge); // Error: surcharge might not have been initialized.
```

Fix it by assigning `surcharge` in the `EXPRESS` branch before `yield`, or redesign so a `switch` expression returns a structured result directly (a record holding `label` and `surcharge`), avoiding mutating multiple outer variables.

**The `final` case:** every execution path must assign exactly once before reading. Two mutually exclusive branches assigning the same `final` variable is valid; assigning a second time along **the same path** is an error:

```java
final int surcharge;
String label = switch (shipping) {
    case "EXPRESS" -> {
        surcharge = 25;
        surcharge = 30; // Compile error: final variable already assigned.
        yield "express";
    }
    default -> { surcharge = 0; yield "other"; }
};
```

**Important boundary:** it is not enough for each `case` branch to contain an assignment somewhere. You must trace **every actual path reaching the read**, including `if`, `else`, early `yield`, `throw`, calls that can complete normally, and variable scope.

## 5. Distinguishing `switch` expressions from `switch` statements

With a switch expression, the receiving variable is initialized by **the entire expression** when the expression completes normally:

```java
int fee = switch (method) {
    case "STANDARD" -> 0;
    case "EXPRESS" -> 25;
    default -> throw new IllegalArgumentException("Unsupported method");
};
```

With a switch **statement**, each branch executes statements; it does not itself produce a value. If `int fee;` is declared outside the statement, all paths that can fall through afterward must assign `fee` before reading it:

```java
int fee;
switch (method) {
    case "STANDARD" -> fee = 0;
    case "EXPRESS" -> fee = 25;
    default -> throw new IllegalArgumentException("Unsupported method");
}
System.out.println(fee); // Valid: all continuing paths have assigned fee.
```

If you omit `default` in a **regular switch statement** on `String`, a value of `method` matching no `case` can proceed directly to `System.out.println(fee)` unassigned; Java reports a DA error. An empty `default -> { }` also **does not** satisfy DA. Pattern-based switch statements in newer JDKs have their own exhaustiveness rules; do not generalize this remark to every statement form.

Syntax also differs: a `case ... -> { ... }` branch in a **switch expression** must `yield` a value or end with `throw`; a **switch statement** block can complete normally. `yield` cannot be used to return a value from a regular switch statement.

## 6. Complete, verifiable Java program

Create `SwitchAssignmentDemo.java` (matching the `public` class name) with the following content. All examples use syntax available since Java 14 and run on JDK 17 or newer:

```java
public class SwitchAssignmentDemo {
    static String summary(String shipping, int quantity) {
        if (shipping == null) {
            throw new IllegalArgumentException("shipping is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        final int surcharge;
        final String label = switch (shipping) {
            case "STANDARD" -> {
                surcharge = 0;
                yield "standard";
            }
            case "EXPRESS" -> {
                surcharge = 25;
                yield "express";
            }
            default -> throw new IllegalArgumentException(
                "Unsupported shipping: " + shipping);
        };

        final int total = 10 * quantity + surcharge;
        return label + ":" + total;
    }

    static int classify(int score) {
        return switch (score / 10) {
            case 10, 9 -> 1;
            case 8 -> {
                int offset;
                if (score == 89) {
                    offset = 2;
                } else {
                    offset = 1;
                }
                yield offset;
            }
            default -> 0;
        };
    }

    static int statementVersion(boolean express) {
        int fee;
        switch (express ? 1 : 0) {
            case 1 -> fee = 25;
            case 0 -> fee = 0;
            default -> throw new IllegalStateException("Unexpected option");
        }
        return fee;
    }

    public static void main(String[] args) {
        System.out.println(summary("STANDARD", 3));
        System.out.println(summary("EXPRESS", 3));
        System.out.println(classify(89));
        System.out.println(classify(80));
        System.out.println(statementVersion(true));
        try {
            summary("OVERNIGHT", 1);
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 SwitchAssignmentDemo.java
java SwitchAssignmentDemo
```

**Standard output (stdout):**

```text
standard:30
express:55
2
1
25
Unsupported shipping: OVERNIGHT
```

Explanation: `summary` uses an unassigned `final int surcharge`, yet every normally completing branch assigns it before `yield`; `default` throws an exception. `classify` shows local variable `offset` inside `case 8` assigned by both `if/else` branches before being read. `statementVersion` illustrates that `fee` outside a switch statement is still definitely assigned after the switch. The values are respectively `10 * 3 + 0 = 30`, `10 * 3 + 25 = 55`, `offset = 2`, `offset = 1`, and `fee = 25`.

## 7. Common errors and how to fix them

| Symptom | Cause | Fix |
|---|---|---|
| `variable x might not have been initialized` at `yield x;` | Some path inside the branch does not assign `x` | Assign in every `if/else` branch, or initialize at declaration |
| Same error when reading a variable **after** switch | A branch can complete normally without assigning the variable | Assign on every continuing path, or refactor to `var value = switch (...) { ... };` |
| `variable x might already have been assigned` for `final` | A path assigns the `final` variable twice | Guarantee exactly one assignment per path; avoid repeated assignment |
| `cannot find symbol` for temporary variable | Variable declared inside one branch block and used out of scope | Use only within the block, or pass the value out via `yield` |
| `switch expression does not cover all possible input values` | Missing selector coverage | Add `default` as needed; `enum` can enumerate all constants |
| Expression branch fails to produce a value | A path reaches the end of the block without `yield` or `throw` | Supply a value or throw on every path in the block |

### Example error not directly caused by DA, though often confused with it

```java
int result = switch (mode) {
    case "A" -> {
        int temp = 10;
        // temp exists, but yield is missing: the switch expression has no result.
    }
    default -> 20;
};
```

The fact that `temp` has been assigned **does not replace** the requirement to produce a value for the switch expression. `yield temp;` is needed at the end of the block. Conversely, having `yield` **does not guarantee** that every variable read inside the `yield` expression is definitely assigned.

## 8. Notes on correctness and design

- **Distinguish compilation from runtime testing.** The compiler proves DA over syntactic control-flow paths; passing a test dataset does not prove every variable is assigned. Use tests in addition to verify computed values and exceptions.
- **Return type and DA are independent questions.** `yield` must produce a value compatible with the type context; every variable read in that expression must still be DA.
- **Do not rely on "impossible" runtime data to ignore other paths.** If a state is invalid, `throw` an appropriate domain exception. Do not assign dummy `0` or `null` just to pass DA if it hides bugs.
- **`throw` terminates the current path.** When a branch throws before assigning a variable, code that runs only after normal completion of the switch is not reached on that path. Still verify whether remaining paths could read an uninitialized variable.
- **`null` is a separate rule from DA.** In Java 14/JDK 17 switch syntax, a `null` reference selector typically causes `NullPointerException`; `default` does not automatically "catch null." On JDK 21+, `case null` can be handled explicitly where supported, or check `null` before `switch` as shown in the example.
- **Extended `enum` and exhaustiveness.** If all enum constants are covered, a switch expression may omit `default`; adding a constant and recompiling forces reviewing the new branch. Separately compiled code must also be checked for compatibility when an enum changes.
- **Variables do not have to live outside the switch.** When a branch produces multiple coupled values, consider returning an immutable object or record via `yield` instead of assigning multiple outer variables; this reduces coupling across paths.
- **Avoid side-effect assignments that are hard to follow.** An inline assignment such as `case X -> (outer = value)` may compile, yet an explicit block `{ outer = value; yield result; }` is far easier to read.

## 9. Self-check checklist

1. Where is the local variable **read**? Could any `if/else`, `case`, or early `yield` path reach that read without assigning it?
2. Is every blank `final` variable assigned **exactly once** on every path reaching a read?
3. Does the `switch` expression cover all selectors, and does every valid branch return a value (`-> expression`/`yield`) or throw an exception?
4. Do branch values match the target type? Do not confuse a type error with a DA error.
5. Is any variable declared **inside** a branch block used outside its scope?
6. Is any variable read after a switch statement assigned on all normally completing paths?
7. Are there tests for normal branches, conditional branches, `default`/`throw`, `null` inputs (if in the input domain), and boundary values?

## Official documentation

- Oracle, *Switch Expressions* (Java 14): https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html
- Oracle Dev.java, *Branching with Switch Expressions*: https://dev.java/learn/branching-with-switch-expressions/
- Java Language Specification, Chapter 16 *Definite Assignment* (including rules for switch expressions): https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html
- Java Language Specification, Chapter 15 on switch expressions: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28