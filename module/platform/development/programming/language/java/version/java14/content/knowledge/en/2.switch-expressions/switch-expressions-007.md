# Checking Exhaustiveness When Using Enums in Switch Expressions

## 1. What Is Exhaustiveness?

When the selector argument of a `switch` has an `enum` type, its valid value domain is defined by its enum constants. **Checking exhaustiveness** means ensuring that every enum constant has a handling branch, either directly, inside a `case` group, or via `default`.

For a **switch expression** (value-returning syntax standardized since Java 14), the compiler requires the branches to cover all possibilities. If you map an enum to a result while omitting an enum constant and without `default`, the code **will not compile**. This catches missing logic at build time, which is especially valuable when new states are added to the enum later.

For example, an enum `OrderStatus` has `NEW`, `PAID`, `SHIPPING`, `DELIVERED`, and `CANCELED`. A switch expression with branches for all five values is considered exhaustive. Multiple constants can share a single `case`; each constant does not require its own separate branch.

Two things must be distinguished:

- **Compile-time exhaustiveness:** `javac` checks the constants of the *enum type known at compile time* against the `case` labels.
- **Runtime data handling:** `null` inputs, strings not yet parsed into an enum, or an enum library changing while dependent code has not been recompiled are separate concerns. Exhaustiveness checking does not automatically solve them.

## 2. Complete Example Runnable on Java 17+

Create the file `EnumSwitchExhaustiveness.java` with the following content:

~~~java
public class EnumSwitchExhaustiveness {
    enum OrderStatus {
        NEW, PAID, SHIPPING, DELIVERED, CANCELED
    }

    static String label(OrderStatus status) {
        return switch (status) {
            case NEW -> "Newly created";
            case PAID -> "Paid";
            case SHIPPING -> "Shipping";
            case DELIVERED -> "Delivered";
            case CANCELED -> "Canceled";
        };
    }

    static boolean canCancel(OrderStatus status) {
        return switch (status) {
            case NEW, PAID -> true;
            case SHIPPING, DELIVERED, CANCELED -> false;
        };
    }

    public static void main(String[] args) {
        for (OrderStatus status : OrderStatus.values()) {
            System.out.println(
                status + " -> " + label(status)
                    + "; canCancel=" + canCancel(status)
            );
        }
    }
}
~~~

Compile and run (save the file as UTF-8):

~~~bash
javac -encoding UTF-8 EnumSwitchExhaustiveness.java
java EnumSwitchExhaustiveness
~~~

Output:

~~~text
NEW -> Newly created; canCancel=true
PAID -> Paid; canCancel=true
SHIPPING -> Shipping; canCancel=false
DELIVERED -> Delivered; canCancel=false
CANCELED -> Canceled; canCancel=false
~~~

**Analysis:**

1. `label` returns a `String` directly from `switch`; each `case ... ->` returns the corresponding value without needing a temporary variable or `break`.
2. `canCancel` groups `NEW` and `PAID` into one branch, and groups the remaining three states into another. Together, the two groups still cover the **entire** enum.
3. No `default` is needed because all existing enum constants are listed. For an exhaustive enum switch expression, the compiler still generates internal handling for an unexpected unmatched case at runtime; that is not a business branch for new states.
4. The `values()` loop demonstrates the output for each state. It serves as supplementary testing; `javac` itself enforces exhaustiveness for the expression.

## 3. What Happens When an Enum Constant Is Missing?

Consider the following **intentionally non-compiling** program, saved as `MissingCase.java`:

~~~java
public class MissingCase {
    enum Status { NEW, PAID, CANCELED }

    static String label(Status status) {
        return switch (status) {
            case NEW -> "New";
            case PAID -> "Paid";
            // Missing CANCELED and no default.
        };
    }
}
~~~

Running `javac MissingCase.java` produces a compile error because the `switch expression` does not cover all possible values of `Status`. The exact error wording varies across JDK versions; the key point is that the failure occurs **before the program runs**.

There are two ways to make the expression valid:

- **List the missing constant:** add `case CANCELED -> "Canceled";`. This preserves the benefit of having the compiler remind you to update the code whenever the enum grows.
- **Add `default`:** for example `default -> "Other";`. This makes the switch exhaustive even without listing specific constants, but it also means the compiler **will not force you to handle individually** any enum constant added in the future.

For enums representing a closed set of business states (payment, orders, access permissions, etc.), you should **list all cases and generally omit `default`** if each state requires explicit consideration. Use `default` when business rules genuinely define a shared behavior for all remaining cases, while accepting that the compiler will not flag new constants absorbed by that branch.

## 4. Adding an Enum Constant: How the Compiler Assists Maintenance

Suppose `RETURNED` is added later:

~~~java
enum OrderStatus {
    NEW, PAID, SHIPPING, DELIVERED, CANCELED, RETURNED
}
~~~

When **recompiling** the program from section 2, both `label` and `canCancel` are missing `RETURNED`, so `javac` reports errors at those switch expressions. The developer is forced to decide: how should the returned state be displayed, and can such an order be canceled? This is the primary advantage of not adding `default` mechanically.

However, this guarantee only holds when **code using the enum is recompiled**. If a library adds an enum constant and an application continues running with classes compiled against the older version, the compiler never gets a chance to re-check. Upon encountering a new constant unrecognized by the old switch, evaluating the expression can throw a runtime error/exception (`MatchException` under modern switch semantics from Java 21 onward; bytecode generated by older compilers may throw `IncompatibleClassChangeError`). Never rely on this exception as a policy for handling new states.

**Best practice:** when modifying an enum shared across modules or services, update dependencies, **recompile all call sites using the enum**, run relevant tests, and define business rules for each new constant. Adding a constant to an enum is a change that can affect behavior even while remaining binary-compatible.

## 5. Distinguishing Switch Expressions from Switch Statements

Both constructs can use the arrow syntax `->`, but they differ in semantics:

| Criterion | Switch expression | Traditional switch statement on an enum |
| --- | --- | --- |
| Purpose | Compute **a value** | Perform an action |
| Exhaustiveness | **Mandatory** | May omit cases and still compile |
| Missing enum constant, no default | Compile error | May simply do nothing for the omitted value |
| `case X ->` | Returns an expression or executes a block with `yield` | Executes a statement/block without returning a value for the switch |
| `case X:` | Allowed, but must `yield` a value on normally completing branches | Uses `break` if needed to prevent fall-through |

The example below is a **switch statement** on an enum: it does not handle `CANCELED`, yet Java still allows it to compile.

~~~java
static void logStatus(OrderStatus status) {
    switch (status) {
        case NEW -> System.out.println("New");
        case PAID -> System.out.println("Paid");
        // Other states do nothing.
    }
}
~~~

The `logStatus` snippet is illustrative and assumes `OrderStatus` is declared as in section 2. In Java 21+, certain **enhanced switch statements** (such as switches using patterns) must also be exhaustive; that rule does not change the conclusion for the traditional enum switch statement in this example.

**Conclusion when choosing syntax:** if you want the compiler to enforce mapping every enum value to a result, use a **switch expression**. If you use a switch statement for side effects, evaluate the required coverage yourself and add appropriate tests.

## 6. Multi-Statement Branches: Using `yield`, `throw`, and Grouped Cases

A switch expression requires every selected path to either produce a value or terminate with an exception. An arrow branch with multiple statements must use a `{ ... }` block and `yield` to supply a value to the expression; `break` cannot substitute for `yield`.

The following example methods are placed inside a class containing the `OrderStatus` enum from section 2:

~~~java
static String actionHint(OrderStatus status) {
    return switch (status) {
        case NEW, PAID -> {
            String prefix = "Order";
            yield prefix + " can still be processed";
        }
        case SHIPPING -> "Order is shipping";
        case DELIVERED -> "Order is completed";
        case CANCELED -> throw new IllegalStateException(
            "No action available for a canceled order"
        );
    };
}
~~~

All constants remain covered: `throw` is a valid termination for a branch that intentionally does not produce a value. However, **do not use `throw` arbitrarily** just to silence the compiler; it must reflect an actual domain rule.

The `case X:` syntax with `yield` is also valid in a switch expression, though `case X ->` is easier to read and prevents accidental fall-through bugs.

## 7. `null` Is Not an Enum Constant

An enum variable is a reference type and can therefore hold `null`, yet `null` **is not in `Enum.values()`**. Covering all enum constants does not mean `null` is handled.

In Java 14–20, and in newer Java versions when no null-handling branch is present, passing `null` into `switch` throws `NullPointerException`. The Java 17–compatible approach is an explicit check before the switch:

~~~java
static String safeLabel(OrderStatus status) {
    if (status == null) {
        return "No status";
    }
    return label(status);
}
~~~

From **Java 21** onward, `case null` is an official feature (no preview needed), allowing a null branch inside the switch expression. The following example is for Java 21+ only and assumes `OrderStatus` is declared:

~~~java
static String labelOrMissing(OrderStatus status) {
    return switch (status) {
        case null -> "No status";
        case NEW -> "Newly created";
        case PAID -> "Paid";
        case SHIPPING -> "Shipping";
        case DELIVERED -> "Delivered";
        case CANCELED -> "Canceled";
    };
}
~~~

A plain `default` should not be treated as a null branch: if `null` needs handling, check it explicitly or use `case null` on a supported JDK. If `null` is invalid input under the API contract, you may choose `Objects.requireNonNull(status)` to fail fast rather than returning a misleading default label.

Similarly, when receiving strings from HTTP/JSON and calling `OrderStatus.valueOf(text)`, a string that does not match any constant throws `IllegalArgumentException` **before the switch ever executes**. Validate and parse inputs at the application boundary; an exhaustive switch does not replace that step.

## 8. Common Mistakes and Review Checklist

1. **Adding `default -> null` just to "make it compile."** This hides new states and pushes errors downstream. Add real cases or document an explicit fallback policy.
2. **Assuming grouping a few common states makes the switch exhaustive.** Every enum constant must still appear in the `case` groups if there is no `default`.
3. **Assuming every switch statement is compiler-checked like a switch expression.** A traditional switch statement on an enum can omit constants and still compile.
4. **Replacing `yield` with `break` in a switch expression.** `break` does not supply a value; use `yield` for multi-statement blocks or write an expression directly after `->`.
5. **Believing exhaustiveness handles `null` or unknown string inputs.** Handle `null` and input parsing in the proper places.
6. **Adding a constant to a library without rebuilding consuming applications.** Compile-time exhaustiveness checking cannot detect library changes when an application runs against previously compiled classes.
7. **Using `default` regardless of business policy.** Keeping every case explicit provides valuable compiler warnings whenever a closed enum is extended.

Checklist when reviewing an enum switch expression:

- Is the selector type actually the specific enum being handled?
- Is every constant in the current enum mentioned in a `case` or covered by an intentionally chosen `default` policy?
- Does every branch produce a properly typed value or an intentional `throw`?
- Is there a clear contract for `null`, input validation, and future enum additions?
- Have all modules depending on the enum been recompiled and tested after changes?

## 9. Practice Exercises

**Exercise 1.** In the section 2 example, add the `RETURNED` state. Recompile and observe every place the compiler requires updates. Decide the display label and `canCancel` rule, add the corresponding `case` branches, and re-verify the output of `values()`.

**Exercise 2.** Add `default -> false` to `canCancel` before adding `RETURNED`. Compare how easily missing business branches are detected upon recompilation. Explain why a successful build does not automatically guarantee correct business logic.

**Exercise 3.** Pass `null` to `label`, then try `safeLabel`. If using JDK 21+, try `labelOrMissing` and explain why `case null` is an issue separate from enum constant exhaustiveness.

## Official References

- [Oracle — Switch Expressions (Java 21)](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-and-statements.html): syntax, `yield`, and exhaustiveness rules.
- [Java Language Specification — Switch Blocks (Java 21)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1.1): exhaustiveness criteria and distinction from switch statements.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): feature standardized in Java 14.
- [Java Language Specification — Switch Expressions (Java 21)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28): expression evaluation, results, and unmatched runtime cases.
