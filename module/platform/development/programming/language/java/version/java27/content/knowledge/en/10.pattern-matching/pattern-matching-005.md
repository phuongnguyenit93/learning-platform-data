# Null Handling, Exhaustiveness, and Unreachable Branches in Java Pattern Matching

Pattern matching helps Java code test the structure or type of a value and directly use the matched components. Combined with `switch`, developers can express data variants clearly, replacing verbose manual cast blocks.

However, a `switch` statement using patterns is only correct when we understand three rules:

1. How are `null` values handled?
2. Are the branches **complete** enough to cover every case that must be considered (*exhaustiveness*)?
3. Is any branch completely covered by an earlier branch so that it can never be selected (*dominance*, often described as an unreachable branch)?

This lesson is part of the **Pattern matching** chapter in the **Java 27 and Related Knowledge** module. Examples focus on `instanceof` patterns (official since Java 16), `switch` patterns (official since Java 21), record patterns (official since Java 21), `sealed` types, and `switch` expressions. These are all standardized features that do not require enabling preview. They remain foundational knowledge when learning Java 27, without relying on preview proposals or unstable experimental features.

## 1. Three Concepts to Distinguish

| Concept | Question to Check | Common Consequence |
|---|---|---|
| **Null handling** | When the expression being tested is `null`, which branch is selected? | `NullPointerException`, `case null` branch, or `false` with `instanceof` |
| **Exhaustiveness** | Can the construct produce a result/behavior for every value in the target domain? | Compiler requires complete branches in `switch` expressions and pattern `switch` statements |
| **Dominance** | Has an earlier branch already caught all values that could reach a later branch? | Compiler reports an error because the later branch is covered |
| **Reachability** | Can a line of code be executed under control flow? | May produce an unreachable statement error, though not entirely identical to dominance |

First example:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "No data";
        case String text -> "String: " + text;
        case Integer number -> "Integer: " + number;
        default -> "Other object";
    };
}
```

Behavior:

| Input | Result |
|---|---|
| `null` | `"No data"` |
| `"Java"` | `"String: Java"` |
| `42` | `"Integer: 42"` |
| `3.5` | `"Other object"` |

`case null` handles missing references; type patterns handle matching non-`null` objects; `default` handles the rest.

## 2. Null in instanceof Pattern Matching

With `instanceof` pattern syntax:

```java
Object input = "Java";

if (input instanceof String text) {
    System.out.println(text.length());
}
```

The pattern variable `text` is declared when the type check matches, without needing a manual `(String) input` cast.

### 2.1. A null Value Never Matches an instanceof Type Pattern

```java
Object input = null;

if (input instanceof String text) {
    System.out.println(text.length());
} else {
    System.out.println("Not a non-null String");
}
```

Output:

```text
Not a non-null String
```

The expression `input instanceof String text` returns `false` when `input == null`, rather than throwing `NullPointerException`.

This is also true for traditional `instanceof String` checks: `null instanceof String` is `false`.

### 2.2. Distinguishing null from Wrong Type

If you need different error reporting for missing data versus wrong type, check explicitly:

```java
static int lengthOfString(Object input) {
    if (input == null) {
        throw new IllegalArgumentException("Missing value");
    }

    if (input instanceof String text) {
        return text.length();
    }

    throw new IllegalArgumentException("String required");
}
```

If you only write `if (input instanceof String text) ... else ...`, both `null` and non-String objects enter `else`.

### 2.3. Pattern Variable Scope and Compound Conditions

A pattern variable exists only where the compiler determines the pattern has definitely matched (*flow scoping*).

Valid:

```java
static boolean hasLongName(Object value) {
    return value instanceof String name && name.length() > 8;
}
```

`&&` evaluates the right-hand side only when the left-hand side is `true`, so `name` is defined and non-`null`.

Invalid:

```java
// Does not compile: the right-hand side of || can run when the pattern did not match.
// if (value instanceof String name || name.isEmpty()) {
//     ...
// }
```

The `||` condition must evaluate the right-hand side when the left-hand side is `false`, at which point `name` is not guaranteed to be declared in valid scope.

**Practical rule:** do not guess pattern variable scope from parentheses alone; examine the boolean evaluation flow that Java checks at compile time.

## 3. Null in Pattern switch

Unlike `instanceof`, a `switch` with a reference-type selector normally **throws `NullPointerException` when the selector is `null`**, unless an appropriate `case null` label is present.

```java
static String classify(Object value) {
    return switch (value) {
        case String text -> "String: " + text;
        case Integer number -> "Integer: " + number;
        default -> "Other";
    };
}
```

Calls:

```java
classify("hello"); // "String: hello"
classify(12);      // "Integer: 12"
classify(2.5);     // "Other"
// classify(null); // throws NullPointerException
```

Common pitfall: **`default` is not a branch for handling `null`**. It handles non-`null` values not covered by other cases, according to `switch` rules.

### 3.1. Handling null Directly with case null

```java
static String classifyNullable(Object value) {
    return switch (value) {
        case null -> "No data";
        case String text -> "String: " + text;
        case Integer number -> "Integer: " + number;
        default -> "Other";
    };
}
```

Now:

```java
System.out.println(classifyNullable(null)); // No data
```

`case null` is a label for the null value, not an ordinary type pattern. It can be placed before the remaining cases so readers immediately see the policy for missing data.

### 3.2. Null Can Be Valid Input or an API Error

Not every API should return a message string when given `null`. There are at least three appropriate policies depending on the contract:

- **Accept null:** `case null` returns a meaningful value, such as `"No status yet"`.
- **Reject null:** check `Objects.requireNonNull(value)` or let `switch` throw `NullPointerException`, if the API specifies null as invalid.
- **Represent absence with another type:** when absent data is a frequent business case, consider `Optional<T>` where appropriate or a dedicated variant in the data model.

Avoid mechanically adding `case null -> ...` just to "prevent errors": if `null` is a contract violation, returning a dummy value can hide bugs at the call site.

### 3.3. The case null, default Label

In standardized pattern `switch` syntax, a special combined label can be used:

```java
static String display(Object value) {
    return switch (value) {
        case String text -> text;
        case null, default -> "No displayable content";
    };
}
```

The combined label `case null, default` shares the same behavior for `null` and all remaining values. This is special syntax; do not assume arbitrary pairs of labels can be combined with any type pattern.

When the meaning of `null` differs from unrecognized cases, **prefer writing two separate branches**:

```java
case null -> "No data";
default -> "Unsupported data type";
```

These two lines are illustrative labels inside a `switch`; they are not a standalone Java file.

## 4. Type Patterns Do Not Match null Automatically

A type pattern, even a very broad one such as `Object`, matches only appropriate **non-null** objects.

```java
static String inspect(Object value) {
    return switch (value) {
        case null -> "NULL";
        case Object object -> "NON_NULL: " + object.getClass().getSimpleName();
    };
}
```

Here, `case Object object` covers every **non-null** value in the `Object` domain. No `default` is needed: every non-null object is covered by the second branch, while null has its own branch.

If `case null` is omitted, a `switch` with only `case Object object` can still be exhaustive over the **non-null type domain**, yet passing null throws `NullPointerException`.

### 4.1. Avoid Treating null as an Implicit Branch of default

The following code does **not** accurately express "null or another type":

```java
return switch (value) {
    case String text -> text;
    default -> "null or not a String";
};
```

The string in `default` is misleading: if `value == null`, the code normally does not enter `default` but throws an exception instead.

Fix to match the intended goal:

```java
return switch (value) {
    case null -> "No data";
    case String text -> text;
    default -> "Not a String";
};
```

## 5. What Is Exhaustiveness?

A `switch` is exhaustive when the compiler can determine that every case in the applicable selector domain has a handling branch. This determination is based on the selector expression's type and the `case` labels, not on the developer "thinking a value will never occur."

### 5.1. Switch Expressions Must Be Exhaustive

A `switch` expression must always produce a result or complete in a valid way for all considered cases. Invalid example:

```java
enum Color {
    RED, GREEN, BLUE
}

// Does not compile: omits GREEN and BLUE.
// static String nameOf(Color color) {
//     return switch (color) {
//         case RED -> "Red";
//     };
// }
```

Valid version:

```java
static String nameOf(Color color) {
    return switch (color) {
        case RED -> "Red";
        case GREEN -> "Green";
        case BLUE -> "Blue";
    };
}
```

Because all `Color` constants are listed, the compiler treats this `switch` expression as exhaustive even without `default`.

However, `nameOf(null)` still throws `NullPointerException`. **Being exhaustive over enum constants does not mean null is handled.**

### 5.2. Difference Between Classic switch Statements and Pattern switch Statements

`switch` statements that do not use patterns or null labels can still be valid even without listing every case:

```java
static void logColor(Color color) {
    switch (color) {
        case RED -> System.out.println("Red");
    }
}
```

If `color` is `GREEN`, the statement takes no action.

By contrast, a **pattern switch statement** requires exhaustiveness:

```java
// Does not compile: missing types other than String.
// static void logObject(Object obj) {
//     switch (obj) {
//         case String s -> System.out.println(s);
//     }
// }
```

Fix:

```java
static void logObject(Object obj) {
    switch (obj) {
        case String s -> System.out.println(s);
        default -> System.out.println("Not a String");
    }
}
```

Adding `default` makes the statement cover the remaining non-null values. To accept null as well, add a separate `case null`.

### 5.3. Exhaustiveness Is a Compile-Time Check

When source code is recompiled after adding an enum constant or a permitted subtype, the compiler can force updating a `switch` expression that lacks a suitable catch-all branch.

This is an advantage: places needing to handle the new variant are surfaced explicitly, rather than silently falling into a `default` branch that hides the fact that the model expanded.

However, this is **not proof that business logic is handled correctly**. A branch can exist while still returning wrong data, causing wrong side effects, or throwing unexpected exceptions.

## 6. Exhaustiveness with Sealed Interfaces

A `sealed` interface lets you list the permitted direct or indirect subtypes according to Java's rules. Once the set of type branches is defined, the compiler can consider the `switch` exhaustive without `default`.

```java
sealed interface PaymentResult
        permits PaymentSucceeded, PaymentFailed {}

record PaymentSucceeded(String transactionId)
        implements PaymentResult {}

record PaymentFailed(String reason)
        implements PaymentResult {}
```

A `switch` expression covering both types:

```java
static String message(PaymentResult result) {
    return switch (result) {
        case PaymentSucceeded ok ->
                "Paid: " + ok.transactionId();
        case PaymentFailed failed ->
                "Rejected: " + failed.reason();
    };
}
```

The compiler can conclude that every non-null `PaymentResult` value belongs to a permitted subtype and already has a matching case.

### 6.1. Separating Null Handling from Type Exhaustiveness

As with enums, `message(null)` throws `NullPointerException`. If the API accepts null, state it explicitly:

```java
static String messageNullable(PaymentResult result) {
    return switch (result) {
        case null -> "No result received yet";
        case PaymentSucceeded ok ->
                "Paid: " + ok.transactionId();
        case PaymentFailed failed ->
                "Rejected: " + failed.reason();
    };
}
```

Do not add `default` when you only need to support null: a dedicated `case null` branch preserves the benefit of exhaustiveness checking for variants when source code is updated.

### 6.2. Adding New Subtypes and the Benefit of Exhaustiveness Checking

For example, if a `PaymentPending` state is added later, the `permits` declaration must be updated and `switch` branches must handle this variant:

```java
// Sketch of model change:
// sealed interface PaymentResult
//         permits PaymentSucceeded, PaymentFailed, PaymentPending {}
//
// record PaymentPending(long expiresAtEpochSeconds)
//         implements PaymentResult {}
```

When all code is recompiled, `switch` expressions missing a branch for the new subtype can be flagged as errors. This is a helpful maintainability mechanism.

**Note on binary compatibility:** previously compiled code may run against a newer version of a class or library. If a variant appears that the older `switch` did not anticipate, a `switch` previously deemed exhaustive at compile time can encounter `MatchException` at runtime when no branch applies. Therefore, do not confuse source-level exhaustiveness checks with an absolute binary compatibility guarantee.

## 7. Exhaustiveness Does Not Mean Every Guard Is Sufficient

A pattern `case ... when condition` is called a **guarded pattern**: a branch is selected only when the type pattern matches and the guard expression returns `true`.

```java
static String label(Object value) {
    return switch (value) {
        case null -> "NULL";
        case String s when s.isBlank() -> "Blank string";
        case String s -> "String: " + s;
        default -> "Other type";
    };
}
```

Branch selection flow:

1. If `value == null`, select `case null`.
2. If it is a `String`, evaluate the guard `s.isBlank()`.
3. If the guard is true, select `"Blank string"`.
4. If the guard is false, evaluate the next `case String s` branch.
5. Other objects select `default`.

For `""` or `"   "`, the guard is true. For `"Java"`, the unguarded `case String s` branch handles it.

### 7.1. A Guarded Case Does Not Necessarily Cover All Values of a Type

The following snippet is **not exhaustive** for all `String` values:

```java
// Does not compile: a non-empty String has no branch.
// static String bad(String value) {
//     return switch (value) {
//         case String s when s.isEmpty() -> "Empty";
//     };
// }
```

The compiler is not allowed to deduce that `s.isEmpty()` is always true. A business condition can vary by input and does not replace an unguarded branch.

Correct version:

```java
static String describeText(String value) {
    return switch (value) {
        case null -> "Missing";
        case String s when s.isEmpty() -> "Empty";
        case String s -> "Has content";
    };
}
```

The trailing `case String s` covers all remaining non-null strings. The `case null` branch handles null separately.

### 7.2. Guards Run Only After the Pattern Matches

In `case String s when s.length() >= 3`, variable `s` is guaranteed to be a non-null `String` reference when the guard executes. You do not need to check `s != null` just to guard against null on the selector value itself.

However, **fields or values returned by methods can still be null**:

```java
record User(String name) {}

static String displayUser(Object value) {
    return switch (value) {
        case null -> "No user";
        case User u when u.name() != null && !u.name().isBlank() ->
                u.name();
        case User u -> "Unnamed user";
        default -> "Not a User";
    };
}
```

Here, the `User u` pattern checks the `User` object, not that `u.name()` is always non-null. The guard checks the nested data before using it.

## 8. Dominance: What Is a Covered Branch?

A `case` branch is **dominated** when every value that could match it already matches an earlier branch in the same `switch`. Java rejects this kind of unselectable branch at compile time.

Example:

```java
// Invalid: String is a CharSequence.
// static String wrong(Object value) {
//     return switch (value) {
//         case CharSequence sequence -> "Character sequence";
//         case String text -> "String"; // covered by earlier branch
//         default -> "Other";
//     };
// }
```

Every `String` implements `CharSequence`. When `case CharSequence sequence` comes first, a `String` matches right there; `case String text` never gets a chance to be selected.

Fix by putting the specific case first:

```java
static String classifyText(Object value) {
    return switch (value) {
        case null -> "Missing";
        case String text -> "String: " + text;
        case CharSequence sequence -> "CharSequence other than String";
        default -> "Other";
    };
}
```

**Reading rule:** specific to general is usually the sensible order when multiple type patterns have an inheritance relationship. Ultimately, the compiler enforces actual dominance, not just case names.

### 8.1. An Object Branch Placed Before Specific Types

```java
// Invalid:
// switch (value) {
//     case Object obj -> "Any non-null object";
//     case Integer n -> "Integer"; // dominated
// }
```

`case Object obj` applies to every non-null object. Therefore, do not place it ahead of narrower type patterns that still need separate handling.

`case Object obj` is also called an **unconditional pattern** when it covers all non-null values of the selector type. It can serve as the final branch.

### 8.2. Unconditional Pattern and default Conflict

The following statement is invalid:

```java
// Invalid: switch has both an unconditional pattern and default.
// return switch (value) {
//     case Object obj -> obj.toString();
//     default -> "Other";
// };
```

When `case Object obj` already covers every non-null object, `default` has no non-null cases left to handle. Under switch rules, an unconditional pattern and a `default` label cannot both appear in the same switch block.

If null still needs handling, use a separate `case null`:

```java
static String stringify(Object value) {
    return switch (value) {
        case null -> "null";
        case Object obj -> obj.toString();
    };
}
```

### 8.3. Two Branches for the Same Type

```java
// Invalid:
// switch (value) {
//     case String first -> "1";
//     case String second -> "2"; // dominated
//     default -> "Other";
// }
```

Two unguarded type patterns for the same type do not represent two distinct cases. Remove the duplicate branch or distinguish them with a meaningful guarded pattern.

### 8.4. Guarded Patterns and Dominance

A guard narrows a branch beyond the type match condition, so the common ordering is:

```java
static String categorizeString(Object value) {
    return switch (value) {
        case null -> "null";
        case String s when s.isBlank() -> "blank";
        case String s when s.length() > 20 -> "long";
        case String s -> "other string";
        default -> "other type";
    };
}
```

The guarded branches handle subsets of `String`, and then the unguarded `case String s` branch handles the rest.

Conversely, this order is wrong:

```java
// Invalid: unguarded branch already covers String.
// switch (value) {
//     case String s -> "String";
//     case String s when s.isBlank() -> "Blank"; // dominated
//     default -> "Other";
// }
```

An unguarded branch already accepts every `String`, so the guarded branch below can never be chosen.

**Subtle point:** the compiler does not try to solve arbitrary business logic inside guards. It applies the language's rules on which conditions count as covering, rather than acting as a general theorem prover. Do not expect the compiler to prove that two arbitrary `when` conditions are mutually opposite and therefore cover a type exhaustively.

## 9. Dominance Differs from Unreachable Statements

The two concepts are related but not identical.

### 9.1. Dominance Belongs to Case Selection

```java
// case CharSequence -> ... before case String -> ...
```

This is a coverage relationship between labels in a pattern `switch`, checked by the compiler under switch-specific rules.

### 9.2. Unreachable Statements Belong to Control Flow

```java
// Invalid: statement after return cannot execute.
// static int calculate() {
//     return 10;
//     // System.out.println("Never runs");
// }
```

Although both relate to "cannot be reached", **do not fix a dominance error by adding arbitrary code**. Fix the **order, types, or guards of the cases** so branches express genuinely distinct cases.

### 9.3. A Branch That Is Valid Even If It Never Occurs in Real Data

A branch might never occur in the current system yet still **not be dominated** under Java rules:

```java
static String fromInput(Object input) {
    return switch (input) {
        case String s -> s;
        case Integer i -> "Number: " + i;
        default -> "Other type";
    };
}
```

If the entire application currently passes only `String`, that does not cause `case Integer` to be considered dominated by the compiler. The compiler inspects the **type domain and switch rules**, not observed production data.

## 10. Record Patterns and Nested Data Handling

A record pattern tests a record value and extracts its components:

```java
record Point(int x, int y) {}

static String describePoint(Object value) {
    return switch (value) {
        case null -> "No point";
        case Point(int x, int y) -> "Point (" + x + ", " + y + ")";
        default -> "Not a Point";
    };
}
```

In `case Point(int x, int y)`, the compiler knows the `Point` object matched and can use the two components `x` and `y`. Here both components are `int`, so no nullability question arises for them.

### 10.1. Record Patterns Do Not Replace All Business Null Checks

If a record has reference fields, the record may contain `null` unless the constructor forbids it. For logic that needs a clear missing-data policy, a type pattern plus accessors can be a readable option:

```java
record Customer(String name, String email) {}

static String emailOf(Object value) {
    return switch (value) {
        case null -> "Missing customer";
        case Customer c when c.email() == null -> "Missing email";
        case Customer c -> c.email();
        default -> "Not a customer";
    };
}
```

Here `null` at the selector level (`value == null`) differs from `null` in an internal record component (`c.email() == null`). These are two distinct business conditions and should be expressed separately.

When using nested record patterns, the matching rules of each subpattern must also be considered. Do not assume "outer record is non-null" means "every nested component inside is non-null."

### 10.2. Record Patterns and Exhaustiveness of Sealed Types

You can combine a sealed hierarchy with record patterns:

```java
sealed interface Shape permits Circle, Rectangle {}

record Circle(double radius) implements Shape {}
record Rectangle(double width, double height) implements Shape {}

static double area(Shape shape) {
    return switch (shape) {
        case Circle(double radius) -> Math.PI * radius * radius;
        case Rectangle(double width, double height) -> width * height;
    };
}
```

In this example, the record components are primitives and both permitted subtypes have cases. Thus, the example clearly demonstrates record patterns extracting data while sealed types allow the compiler to verify exhaustiveness.

A type-exhaustive `switch` still does not automatically check for negative radius, `NaN`, or negative dimensions. **Data validation** belongs in constructors or the appropriate domain layer; exhaustiveness only addresses covering selection cases.

## 11. Default: When to Include It, When to Avoid It?

`default` is useful when the selector is intentionally open or has a broad type, such as `Object`:

```java
static String humanReadable(Object input) {
    return switch (input) {
        case null -> "(missing)";
        case String s -> s;
        case Number number -> number.toString();
        default -> input.getClass().getSimpleName();
    };
}
```

Here, `Object` allows many types beyond `String` and `Number`, so a fallback is reasonable.

Conversely, with a closed `enum` or `sealed` hierarchy, a broad `default` can hide the addition of new variants:

```java
enum JobState {
    QUEUED, RUNNING, FINISHED
}

// Weak support for detecting added states:
static String weakLabel(JobState state) {
    return switch (state) {
        case QUEUED -> "Queued";
        default -> "Other";
    };
}
```

When `FAILED` is added, the code can continue compiling without reminding the author to add an accurate label.

If the goal is for each state to have its own behavior, write:

```java
static String preciseLabel(JobState state) {
    return switch (state) {
        case QUEUED -> "Queued";
        case RUNNING -> "Running";
        case FINISHED -> "Finished";
    };
}
```

When the model changes and is recompiled, a missing new case becomes a compilation error.

In summary: **use default when the domain is genuinely open or a fallback is an intentional part of the contract; avoid catch-all default when you want the compiler to help catch changes in a closed set of variants.**

## 12. Complete Java Example: Null Handling, Exhaustiveness, and Guards

Save the following code as `PatternMatchingDemo.java`. The program uses a sealed interface, two records for payment outcomes, explicit null handling, guarded cases, and unguarded branches covering the full type set.

```java
sealed interface PaymentOutcome
        permits Approved, Rejected {}

record Approved(String transactionId) implements PaymentOutcome {}

record Rejected(String reason) implements PaymentOutcome {}

public class PatternMatchingDemo {

    public static String describe(PaymentOutcome outcome) {
        return switch (outcome) {
            case null -> "No payment outcome";

            case Approved approved
                    when approved.transactionId() != null
                         && !approved.transactionId().isBlank() ->
                    "Succeeded: " + approved.transactionId();

            case Approved approved ->
                    "Succeeded but transaction ID is invalid";

            case Rejected rejected
                    when rejected.reason() != null
                         && !rejected.reason().isBlank() ->
                    "Failed: " + rejected.reason();

            case Rejected rejected ->
                    "Failed: no specific reason";
        };
    }

    public static void main(String[] args) {
        PaymentOutcome[] samples = {
            new Approved("TX-1001"),
            new Approved(null),
            new Rejected("Insufficient balance"),
            new Rejected(""),
            null
        };

        for (PaymentOutcome sample : samples) {
            System.out.println(describe(sample));
        }
    }
}
```

Compile and run with a JDK that fully supports these features (Java 21 or newer):

```bash
javac PatternMatchingDemo.java
java PatternMatchingDemo
```

Output:

```text
Succeeded: TX-1001
Succeeded but transaction ID is invalid
Failed: Insufficient balance
Failed: no specific reason
No payment outcome
```

### 12.1. Why Is the Example Exhaustive?

`PaymentOutcome` is a sealed interface permitting only `Approved` and `Rejected`. Each type has an unguarded branch:

```java
case Approved approved -> ...
case Rejected rejected -> ...
```

The guarded branches come **before** the unguarded branch of the same type, so they are not dominated. Every non-null `PaymentOutcome` object is covered; null has a dedicated `case null`.

### 12.2. Try Reordering to See a Dominance Error

If you place:

```java
case Approved approved -> ...
```

before:

```java
case Approved approved when approved.transactionId() != null -> ...
```

then the guarded branch becomes dominated. The compiler will disallow that order.

### 12.3. Try Removing the General Branches to See an Exhaustiveness Error

If you keep only the guarded cases for `Approved` and `Rejected`, an outcome whose ID or constraint fails the guard would have no handling branch. The compiler does not treat arbitrary guards as covering all values of a type.

### 12.4. Try Removing case null

If you delete `case null`, the two unguarded type branches still make the pattern switch exhaustive for non-null values, but `describe(null)` will throw `NullPointerException`.

These are three independent checks to distinguish **null handling**, **exhaustiveness**, and **dominance**.

## 13. Combining Pattern Matching with External Data APIs

Data from JSON, message queues, databases, or other systems may contain missing values and unrecognized cases. Even though a Java object has a concrete type at compile time, input data at system boundaries still needs validation.

A practical workflow:

1. **Parse and validate input**: distinguish missing fields, permitted `null`, wrong types, and invalid formats.
2. **Convert into a Java model with a clear contract**: an appropriate record or sealed type.
3. **Use pattern matching** on the validated model without lumping all data errors into a vague default.
4. **Define a compatibility policy**: when variants are added to an API, decide whether consumers fail, ignore, preserve, or fall back.
5. **Write tests** covering null, new variants, and data failing guards.

Example of a simple classifier:

```java
static String classifyInput(Object input) {
    return switch (input) {
        case null -> "missing";
        case String s when s.isBlank() -> "blank";
        case String s -> "text";
        case Number n -> "number";
        default -> "unsupported";
    };
}
```

This is a classification step at a dynamic-input boundary, not an endorsement of using `Object` across all internal layers. After verification, convert to concrete domain types so the compiler can leverage the type system effectively.

## 14. Enums and Sealed Types Adding Values at Runtime

Exhaustiveness is decided at compile time using known type information. In systems with multiple library versions, older client code may encounter new enum constants or subtypes it does not yet know about.

Illustrative scenario:

```text
Time T1:
  enum Status { NEW, DONE }
  client is compiled with a switch covering NEW, DONE

Time T2:
  library adds Status.FAILED
  old client is not recompiled
```

Depending on the type change and runtime context, when a `switch` considered exhaustive at compile time has no matching case at runtime, modern Java can throw `MatchException`.

This **differs** from `NullPointerException`: NPE concerns a null selector with no `case null`; `MatchException` can arise when runtime coverage assumptions no longer hold.

How to handle:

- For applications where you control all code: recompile and update `switch` statements when extending the type domain.
- For multi-version APIs: define a compatibility strategy and run cross-version integration tests.
- Do not use `default` just to mask all version mismatches; use a fallback when the contract itself requires handling unknown variants.

## 15. Common Errors and Fixes

| Issue | Cause | Fix |
|---|---|---|
| Thinking `default` handles null | Null selector normally throws NPE if there is no `case null` | Write `case null` or reject null before switching |
| Thinking `instanceof` throws NPE on null | `instanceof` returns false for null | Separate a null branch when needed |
| Pattern variable out of scope | Type not guaranteed to match along all paths | Use `&&`, an `if` structure, or an appropriate `switch` |
| Missing branch in a switch expression | Expressions must be exhaustive | Add missing cases or a contract-appropriate fallback |
| Writing only guarded cases | Guards do not automatically cover all values of a type | Add an appropriate unguarded branch |
| `case CharSequence` before `case String` | General branch precedes specific branch | Swap their order |
| `case Object` before `case Integer` | Object already catches all non-null objects | Move specific types earlier |
| Unconditional pattern alongside `default` | Two catch-all branches conflict | Keep only one catch-all branch |
| Duplicate unguarded `case String` | Later branch is dominated | Merge or add a meaningful guard before the general branch |
| Believing exhaustiveness implies null-safety | Type exhaustiveness does not handle null automatically | Separate the null policy |
| Using broad default with sealed/enum | Masks places needing updates when variants are added | List cases explicitly if you want compiler assistance |
| Using `when` on potentially null nested data | Guard can throw NPE | Check nullable components inside the guard |
| Confusing dominance with unreachable statements | Two different kinds of checks | Fix case ordering/structure rather than arbitrary control flow |
| Relying solely on exhaustiveness for business correctness | Compiler does not verify result correctness | Add validation and unit/property tests |

## 16. Practice Exercises

### Exercise 1: Distinguishing Null and Wrong Type

Write a method `render(Object input)` following these rules:

- `null` returns `"(missing)"`.
- Empty or whitespace-only `String` returns `"(blank)"`.
- Other `String` values return the string itself.
- `Number` returns `"number:"` followed by the value.
- Other types return `"(unsupported)"`.

Use a `switch` expression with `case null`, a guarded pattern, and `default`.

### Exercise 2: Fixing Dominated Branches

Explain the error and rewrite so each data type has its own result:

```java
// Invalid code:
switch (value) {
    case Object o -> "object";
    case String s -> "string";
    case CharSequence cs -> "sequence";
    default -> "other";
}
```

Hint: put `String` before `CharSequence`, then decide whether you want `Object` **or** `default`—do not keep both when one branch is an unconditional pattern.

### Exercise 3: Exhaustive switch with enum

Define an enum `DeliveryState` with `CREATED`, `IN_TRANSIT`, `DELIVERED`. Write a `switch` expression returning labels without using `default`. Then add `RETURNED` and observe what happens when recompiling without updating the branches.

### Exercise 4: Sealed Result

Create a sealed interface `FetchResult` with three records `Found(String value)`, `Missing(String key)`, and `Failed(String reason)`. Write a method `message(FetchResult result)` handling all three types and `null`, without `default`. For `Found`, handle the case where `value` can be null using a guard and an unguarded branch.

### Exercise 5: Do Guarded Branches Cover Everything?

For type `String`, analyze these two branches:

```java
case String s when s.length() > 10 -> "long";
case String s when s.length() <= 10 -> "short";
```

Can the compiler prove that those two guards always cover every `String`? Add a branch to guarantee exhaustiveness without dominating the preceding branches.

### Exercise 6: Designing a Null Contract

For an API taking `PaymentOutcome`, propose two versions:

1. An API that never accepts null and documents the error when receiving null.
2. An API that allows null, treating it as "no result yet".

Write an appropriate `switch` for each contract and explain why adding `case null` is not always a good change.

### Exercise 7: Distinguishing Raw Input Data from Domain Types

Write a method taking `Object`, classifying `String`, `Number`, and other values with a pattern switch. Then model a business domain using a sealed interface with concrete records to eliminate the broad `default`. Compare the benefits of exhaustiveness checking.

## 17. Summary

**Null handling** answers what happens when the selector or tested expression is `null`. An `instanceof` pattern returns `false` for null; a `switch` on a reference type normally throws `NullPointerException` without `case null`. `default` does not substitute for `case null`.

**Exhaustiveness** ensures `switch` expressions and pattern switch statements have complete handling cases under compiler rules. Enums and sealed hierarchies often allow listing all variants without default, helping detect missing branches when the model changes. An exhaustive switch does not prove guards or business logic are right, nor does it mean null is handled.

**Dominance** occurs when an earlier `case` branch covers every value a later branch could accept. Ordering from specific types to general types and placing guarded cases before unguarded cases of the same type avoids many common errors. The compiler checks dominance according to language rules; it is not a solver for all business conditions.

When writing pattern matching in modern Java, define your null policy clearly, leverage exhaustiveness on closed type domains, order branches intentionally, and test both boundary cases and version compatibility.

## References

- [JEP 441 — Pattern Matching for switch (official since Java 21)](https://openjdk.org/jeps/441)
- [JEP 440 — Record Patterns (official since Java 21)](https://openjdk.org/jeps/440)
- [JEP 394 — Pattern Matching for instanceof (official since Java 16)](https://openjdk.org/jeps/394)
- [JEP 409 — Sealed Classes (official since Java 17)](https://openjdk.org/jeps/409)
- [Java Language Specification — §14.11 The switch Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11)
- [Java Language Specification — §15.28 The switch Expression](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28)
