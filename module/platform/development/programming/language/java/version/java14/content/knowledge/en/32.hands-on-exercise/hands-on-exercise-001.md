# Hands-On Practice: Building a Value-Returning Classifier with Switch Expressions in Java

## 1. Problem Statement and Expected Result

Suppose a system receives customer support tickets. Each ticket has an **event type** such as a service outage, security alert, payment error, usage question, or feature request. The system needs to **classify** each type into a routing target (the responsible team) and an expected response deadline.

We want to write a function with a clear interface:

~~~text
Input event type
          |
          v
Classification with switch expression
          |
          v
A single result: responsible team + response deadline
~~~

Example:

| Ticket type | Responsible team | Response target (minutes) |
| --- | --- | ---: |
| SERVICE_OUTAGE | incident | 15 |
| SECURITY_ALERT | security | 10 |
| PAYMENT_ERROR | billing | 60 |
| USAGE_QUESTION | support | 240 |
| FEATURE_REQUEST | product | 1440 |

**The time values in this table are hypothetical rules for this hands-on exercise, not an actual product SLA commitment.**

Instead of writing many `if/else` statements or a `switch` statement that assigns the same variable across multiple branches, we use a **`switch expression`**: an expression that selects a branch and **returns a value** whose type is checked at compile time.

This feature has been **standardized since Java 14** under **JEP 361** and remains supported in modern JDKs. This document uses examples that run on **Java 17+**; one example uses `record`, which has been stable since Java 16. The core `switch expression` syntax does not require enabling preview features.

## 2. Clearly Seeing the Difference Between a Switch Expression and a Switch Statement

Both use the `switch` keyword, but they serve **different roles**.

### Switch statement: executes statements

~~~java
String category;
switch (code) {
    case 1 -> category = "urgent";
    case 2 -> category = "normal";
    default -> category = "other";
}
~~~

This is an illustrative snippet placed inside a method that has a `code` variable. It is a **statement**: the program executes one of the assignments to `category`. Using the arrow `->` does not automatically make a switch an expression.

### Switch expression: directly produces a value

~~~java
String category = switch (code) {
    case 1 -> "urgent";
    case 2 -> "normal";
    default -> "other";
};
~~~

Key indicators:

- The entire `switch (...) { ... }` construct is on **the right-hand side of an assignment**, so it is an **expression**.
- Each branch produces a **value** whose type is compatible with `String`.
- The **`;` after the closing brace** terminates the declaration/assignment statement containing the expression.
- There is no need to create a temporary variable or assign that variable in every case.
- The compiler checks the **exhaustiveness** of the switch expression.

A switch statement is still completely valid in modern Java; it is not a deprecated API. Choose a statement when the primary goal is to **perform an action**, and an expression when the goal is to **compute a result**.

A pure classification (same input, same output) is usually easier to read and test when expressed as a switch expression.

## 3. Syntax to Remember Before Practicing

The most common pattern:

~~~java
Result value = switch (selector) {
    case A -> resultA;
    case B, C -> resultBC;
    default -> resultOther;
};
~~~

Where:

- `selector` is the value being evaluated, such as `int`, `String`, or `enum` in Java 17.
- Each `case` label selects a branch.
- `case B, C` allows **multiple labels to share a single result**.
- `-> expression` returns the value of that expression.
- `default` handles values that do not match any label, when appropriate.
- Every normal execution path of a switch expression must **produce a result value**; a branch may terminate abruptly with `throw`.

### Branches requiring multiple statements: use `yield`

If you need to compute, normalize, or perform valid logging before producing a result, use a **block**:

~~~java
int answer = switch (code) {
    case 1 -> {
        int baseline = 15;
        int safetyMargin = 5;
        yield baseline + safetyMargin;
    }
    default -> 60;
};
~~~

**`yield` produces a value out of the switch expression.** It is **not the same as**:

- `break`: exits a loop or switch statement; it does not provide a value for a switch expression.
- `return`: exits the enclosing method; **it cannot be used to return out of a switch expression as in the `yield` example**.
- `continue`: advances a loop iteration; it is not a way to supply a result to an expression.

For short branches, prefer `case X -> expression;`. For branches requiring multiple statements, use `case X -> { ... yield value; }`. Do not add unnecessary blocks just to make every branch look identical.

### You can throw an exception directly inside a branch

~~~java
int minutes = switch (code) {
    case 1 -> 10;
    case 2 -> 30;
    default -> throw new IllegalArgumentException("Unknown code: " + code);
};
~~~

A `throw` branch is valid because it **does not complete normally**, so it does not need to produce a dummy value. This approach is useful when invalid input data should be rejected rather than silently classified as "other".

## 4. Designing the Classification Contract Before Writing Code

For a classifier to be reliable, you should define:

1. **Input domain:** a set of ticket types defined by an `enum`, strings from an API/JSON, or numeric codes?
2. **Output domain:** a `String`, `enum`, a number of minutes, or an object grouping multiple attributes?
3. **Which branches are equivalent:** which input types are grouped together and why?
4. **Invalid inputs:** for an unknown string, should it return a valid UNKNOWN state or throw an exception?
5. **`null`:** is it accepted or must it be rejected? If rejected, the error must be clear.
6. **Completeness:** when adding a new `enum` value, do you want the compiler to force updating the classifier?
7. **Side effects:** do you need to update a database or send emails inside a branch, or should the classification function remain pure and handle side effects externally?
8. **Testing:** can you write tests for **all branches**, boundary inputs, and invalid data?

In this exercise, the result consists of **two attributes**, so a `record Route` is a concise value type with accessors `team()` and `targetMinutes()`. `record` has been stable since Java 16; the example is compiled with `--release 17`. If a project targets only Java 14, you can replace the record with a regular class or return an `enum`/`String`; the `switch expression` syntax still applies.

## 5. Java 17+ Example 1: Classifying Tickets with an Enum and Returning a Record

Create a file named **`TicketRoutingDemo.java`**:

~~~java
import java.util.Objects;

public class TicketRoutingDemo {
    enum TicketType {
        SERVICE_OUTAGE, SECURITY_ALERT, PAYMENT_ERROR,
        USAGE_QUESTION, FEATURE_REQUEST
    }

    record Route(String team, int targetMinutes) {}

    static Route classify(TicketType type) {
        Objects.requireNonNull(type, "type");
        return switch (type) {
            case SERVICE_OUTAGE -> new Route("incident", 15);
            case SECURITY_ALERT -> {
                String team = "security";
                int targetMinutes = 10;
                yield new Route(team, targetMinutes);
            }
            case PAYMENT_ERROR -> new Route("billing", 60);
            case USAGE_QUESTION -> new Route("support", 240);
            case FEATURE_REQUEST -> new Route("product", 1440);
        };
    }

    static void assertRoute(TicketType type, String team, int minutes) {
        Route route = classify(type);
        if (!route.team().equals(team) || route.targetMinutes() != minutes) {
            throw new AssertionError(type + " => " + route);
        }
    }

    public static void main(String[] args) {
        assertRoute(TicketType.SERVICE_OUTAGE, "incident", 15);
        assertRoute(TicketType.SECURITY_ALERT, "security", 10);
        assertRoute(TicketType.PAYMENT_ERROR, "billing", 60);
        assertRoute(TicketType.USAGE_QUESTION, "support", 240);
        assertRoute(TicketType.FEATURE_REQUEST, "product", 1440);
        System.out.println("allEnumCasesVerified=" + TicketType.values().length);
        System.out.println("outage=" + classify(TicketType.SERVICE_OUTAGE));
        System.out.println("security=" + classify(TicketType.SECURITY_ALERT));
        System.out.println("feedback=" + classify(TicketType.FEATURE_REQUEST));

        boolean nullRejected = false;
        try {
            classify(null);
        } catch (NullPointerException expected) {
            nullRejected = "type".equals(expected.getMessage());
        }
        System.out.println("nullRejected=" + nullRejected);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 TicketRoutingDemo.java
java TicketRoutingDemo
~~~

**Stdout verified on a modern JDK targeting Java 17:**

~~~text
allEnumCasesVerified=5
outage=Route[team=incident, targetMinutes=15]
security=Route[team=security, targetMinutes=10]
feedback=Route[team=product, targetMinutes=1440]
nullRejected=true
~~~

### Part-by-Part Breakdown

**1. Enum input**

`TicketType` has only the five described values. Using an `enum` instead of arbitrary strings prevents business logic from accidentally passing `"security-alert"`, `"SECURITY"`, and `"alert"` as three inconsistent types. If input comes from HTTP/JSON, **parse/validate it at the boundary layer** and then pass the validated enum into the classification function.

**2. Record output**

`Route(team, targetMinutes)` is an immutable value at the level of its `String` and `int` components. The record automatically generates appropriate accessors, `equals`, `hashCode`, and `toString`. The output has multiple attributes, yet it is still **a single value** returned by the switch expression. Do not interpret "a switch returns a single value" as "it must return only a primitive or String".

**3. Returning the result directly**

`return switch (type) { ... };` is valid because switch is an **expression** appearing in the position after `return`. We do not need to declare an external `Route route;` variable and assign it in each branch.

**4. Branch with a block and `yield`**

In `SECURITY_ALERT`, the code computes `team` and `targetMinutes` inside a block and then runs `yield new Route(...)`. Those local variables are scoped to the block. `yield` returns the **record** to the switch expression, and the outer `return` returns the record from the `classify` method.

**5. An enum does not need `default` if all constants are covered**

Because all five constants of `TicketType` are listed, the switch expression is **exhaustive**. Omitting `default` is an intentional design choice so that the compiler warns you if a new constant is added later without adding its classification branch.

**6. Explicit `null` check**

`Objects.requireNonNull(type, "type")` rejects null before the switch with a `NullPointerException` and a targeted message. The unit check in `main` confirms that the null case is rejected; this exercise does not rely on the JVM-generated error string for a null switch.

**7. Checking results with active assertions**

`assertRoute` throws `AssertionError` when the result does not match. This is **different from Java's `assert` statement**, which can be disabled unless `-ea` is enabled. Using an active check method ensures the demo produces clear verification on every run.

**8. No `fall-through` between arrow branches**

After selecting `SERVICE_OUTAGE`, the program returns a `Route("incident",15)`; it does not fall through to the `SECURITY_ALERT` branch. This is a major benefit when writing classifiers: there is no need to add `break;` after each `->` branch.

## 6. Why Is Enum Exhaustiveness Checking So Useful?

Suppose someone adds:

~~~java
enum TicketType {
    SERVICE_OUTAGE, SECURITY_ALERT, PAYMENT_ERROR,
    USAGE_QUESTION, FEATURE_REQUEST, DATA_LOSS
}
~~~

However, the `classify` method **does not yet have a `DATA_LOSS` branch** and has no `default`.

When recompiling the corresponding source, `javac` will reject the non-exhaustive switch expression. The missing branch is caught **before deployment**, instead of silently returning an incorrect default route.

In practice, you must ask: when a new enum constant is added, what behavior do you want?

- If each constant requires its own rule, **list every case and do not place a `default` that masks missing ones**.
- If policy genuinely has a valid default outcome for multiple values, `default -> ...` is correct from a business standpoint; however, understand that the compiler will not remind you to update branches when adding enum constants.
- When an enum comes from a separate library that is updated independently, you also need to **recompile dependent modules and run integration tests**; runtime bytecode integrity cannot rely solely on compile-time exhaustiveness of an un-rebuilt module.
- Exceptions thrown when a runtime enum differs from the compile-time enum can vary by JDK version and switch form; do not write tests that depend tightly on exact error message wording.

**Lesson:** exhaustiveness is a valuable contract, especially for finite domain states. However, it **does not** replace version management, unit tests, or input data validation.

## 7. Pure Java 14 Example: Switch Expression Without Records

To separate the core feature from the newer `record` feature, the following example uses **only switch expression syntax that has been stable since Java 14**:

~~~java
public class Java14SwitchValueDemo {
    static String className(int code) {
        return switch (code) {
            case 0 -> "NONE";
            case 1, 2 -> "NORMAL";
            case 3 -> "IMPORTANT";
            default -> throw new IllegalArgumentException("Unknown: " + code);
        };
    }

    public static void main(String[] args) {
        System.out.println(className(0));
        System.out.println(className(2));
        System.out.println(className(3));
    }
}
~~~

Filename: **`Java14SwitchValueDemo.java`**. On a JDK that supports cross-compilation for Java 14:

~~~bash
javac --release 14 -encoding UTF-8 Java14SwitchValueDemo.java
java Java14SwitchValueDemo
~~~

Expected output:

~~~text
NONE
NORMAL
IMPORTANT
~~~

This is a **stable Java 14 syntax example**, with no records, text blocks, or pattern matching from newer versions. The command can run on a newer JDK supporting `--release 14`, but should only be executed if the exact JDK and toolchain support it; the actual tests above were run with `--release 17`. Treat these as two separate goals: **compiling source for Java 14 compatibility** and **running the product on the target runtime**.

One useful detail: `case 1, 2 -> "NORMAL";` shows multiple input values sharing the same result while still having no fall-through.

## 8. String Inputs: Clarifying Normalization and Error Policy

In many systems, raw data arrives as codes from HTTP, a database, or a message queue, such as:

~~~text
sev0
 SEV1
OUTAGE
info
SEV9
~~~

In this case, you can use a **String switch expression**, but you should not assume:

- `"sev0"` automatically equals `"SEV0"`: String switch is **case-sensitive**.
- Inputs with whitespace are automatically trimmed: there is no implicit normalization behavior.
- Any unknown code should be placed in the "lowest" tier: that can hide invalid data.
- `null` automatically enters the `default` branch in Java 17: this is **false**.
- A `case` branch can use an arbitrary comparison like `case code.startsWith("SEV")`: in standard Java 17 String switch expressions, case labels are **string constants**, not arbitrary boolean conditions.

The design should follow two steps:

1. **Validate and normalize** input data once, e.g., `Objects.requireNonNull(rawCode)`, `strip()`, `toUpperCase(Locale.ROOT)`.
2. **Classify** the normalized code with a switch expression.

Using `Locale.ROOT` instead of the default locale makes machine/event code rules consistent across environments. It is not a natural-language internationalization solution: if you are classifying proper nouns or user-language text, define a separate data specification.

## 9. Java 17+ Example 2: String Switch, Grouped Labels, Yield, and Explicit Errors

Create **`CodeClassificationDemo.java`**:

~~~java
import java.util.Locale;
import java.util.Objects;

public class CodeClassificationDemo {
    static int responseMinutes(String rawCode) {
        Objects.requireNonNull(rawCode, "rawCode");
        String code = rawCode.strip().toUpperCase(Locale.ROOT);
        return switch (code) {
            case "SEV0", "OUTAGE" -> 5;
            case "SEV1" -> {
                int baseline = 15;
                int safetyMargin = 5;
                yield baseline + safetyMargin;
            }
            case "SEV2" -> 60;
            case "SEV3", "INFO" -> 240;
            default -> throw new IllegalArgumentException(
                    "Unsupported code: " + rawCode);
        };
    }

    static String grade(int score) {
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException("score out of range");
        }
        int band = score / 10;
        return switch (band) {
            case 10, 9 -> "A";
            case 8, 7 -> "B";
            case 6, 5 -> "C";
            default -> "D";
        };
    }

    public static void main(String[] args) {
        System.out.println("sev0=" + responseMinutes(" sev0 "));
        System.out.println("outage=" + responseMinutes("OUTAGE"));
        System.out.println("sev1=" + responseMinutes("sev1"));
        System.out.println("sev2=" + responseMinutes("SEV2"));
        System.out.println("info=" + responseMinutes("info"));

        boolean unknownRejected = false;
        try {
            responseMinutes("SEV9");
        } catch (IllegalArgumentException expected) {
            unknownRejected = true;
        }
        System.out.println("unknownRejected=" + unknownRejected);

        int[] boundaries = {0, 49, 50, 69, 70, 89, 90, 100};
        for (int score : boundaries) {
            System.out.println("grade" + score + "=" + grade(score));
        }

        boolean invalidScoreRejected = false;
        try {
            grade(101);
        } catch (IllegalArgumentException expected) {
            invalidScoreRejected = true;
        }
        System.out.println("invalidScoreRejected=" + invalidScoreRejected);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 CodeClassificationDemo.java
java CodeClassificationDemo
~~~

**Verified stdout:**

~~~text
sev0=5
outage=5
sev1=20
sev2=60
info=240
unknownRejected=true
grade0=D
grade49=D
grade50=C
grade69=C
grade70=B
grade89=B
grade90=A
grade100=A
invalidScoreRejected=true
~~~

### Analyzing the Practical Meaning

**Grouping string constants in one case:** `case "SEV0", "OUTAGE" -> 5;` represents two valid codes sharing the illustrative 5-minute SLA. There is no need for two `if/else` blocks or duplicate return statements.

**Using yield when computation is needed:** `case "SEV1" -> { ... yield baseline + safetyMargin; }` computes 15 + 5 = 20. The block still **produces an `int` value** for the entire switch expression.

**Handling unknown codes:** `default -> throw new IllegalArgumentException(...)` rejects `SEV9`. Apply this policy only if unknown codes must truly fail; for product requirements expecting "OTHER", you can return an `UNKNOWN` enum instead of an exception. The key is making an **intentional decision**.

**Normalizing before switching:** `" sev0 "` is passed through `strip()` and `toUpperCase(Locale.ROOT)` to become `"SEV0"`, matching the same group as `"OUTAGE"`. This behavior does not depend on the server's default locale.

**Classifying scores by range:** A Java 17 switch on `int` does not natively support labels like `case 70..89`. Instead, the code validates the range [0,100] and maps `score / 10` into **discrete bands**. Each integer band is handled by the switch.

**Boundary testing:** scores 49/50, 69/70, and 89/90 verify the boundaries between groups; 0 and 100 verify both ends of the domain. `grade(101)` is rejected **before computing the band**, preventing out-of-range values from being misclassified.

**Do not assume decimals also divide by 10 like `int`:** `score` is of type `int`, so `/10` is integer division. If requirements demand classifying fractional scores or ranges with uneven boundaries, use `if/else`, a band-lookup function, or a rule table instead of forcing it into a switch.

## 10. Data Boundaries and Exceptions: Handling Null Properly by Java Version

### Java 14–17 with classic switch expressions

For `switch` on `String` or `enum`:

~~~java
String value = null;
String result = switch (value) {
    case "A" -> "alpha";
    default -> "other";
};
~~~

This is an **illustrative runtime error snippet** in Java 17, not a way to handle null. **`default` does not catch null** in this classic switch form. A null selector throws a **`NullPointerException`** before a regular default branch can be selected.

Therefore, define an explicit contract:

~~~java
Objects.requireNonNull(value, "value");
String result = switch (value) {
    case "A" -> "alpha";
    default -> "other";
};
~~~

Or, if null has a valid meaning, handle it **before the switch**:

~~~java
String result = value == null
        ? "missing"
        : switch (value) {
            case "A" -> "alpha";
            default -> "other";
        };
~~~

Both snippets are **illustrative code inside a method** with `Objects` imported if needed. Do not catch `NullPointerException` around an entire classification call and return "other", because doing so can mask programming bugs occurring **inside** the branches.

### Java 21+ adds new extensions, but you must use the right language level

Since **Java 21**, **pattern matching for switch** (JEP 441) has been standardized, allowing a `case null` label in appropriate contexts. Example Java 21+ snippet:

~~~java
String answer = switch (value) {
    case null -> "missing";
    case "A" -> "alpha";
    default -> "other";
};
~~~

**This example is for Java 21 and later**; do not copy it into a file compiled with `--release 17` and conclude that Java 17 switch expressions are broken. To compile for Java 17 without preview flags, keep the external null-checking approach shown above.

When migrating to newer Java versions, not all null behaviors vanish automatically: if a switch lacks an appropriate null-handling label, passing null can still cause a `NullPointerException`. Do not treat `default` as a catch-all for null unless the language version specification allows it.

## 11. Exhaustiveness: Meaning, Limits, and Two Ways to Prove It

**Exhaustive** means that for every input value required by the language rules, the switch expression has a branch that yields a result or throws an exception. The compiler verifies this at **compile time**.

### With `int`, `String`: `default` is typically required

~~~java
String label = switch (number) {
    case 1 -> "one";
    case 2 -> "two";
    default -> "other";
};
~~~

Because `int` has many values beyond 1 and 2, the `default` branch makes the switch expression exhaustive.

### With `enum`: all constants can be covered without `default`

~~~java
enum Flag { ON, OFF }

static int number(Flag flag) {
    return switch (flag) {
        case ON -> 1;
        case OFF -> 0;
    };
}
~~~

If `UNKNOWN` is added to the enum later and **this source is recompiled**, the compiler can require adding the new branch. This is a tool that helps manage domain model evolution.

### Not every result needs a literal value

A branch can `throw`:

~~~java
int result = switch (number) {
    case 0 -> 0;
    default -> throw new IllegalStateException("Unsupported number");
};
~~~

The switch remains exhaustive in terms of control flow because every value other than 0 is handled by an exception rather than silently ignored.

### When a switch is exhaustive at compile time but data changes at runtime

If an enum or library is upgraded independently so that a new value appears **while the client containing the switch has not been rebuilt**, compile-time coverage does not guarantee no runtime error will occur. Different JDK versions may throw different exceptions in such rare cases. Release engineering should check **dependency versions**, run integration tests, and rebuild appropriately.

## 12. Three Intentional Compilation Errors: Learning the Exact Rules

To distinguish switch expression design errors from runtime data errors, try these **intentionally invalid** snippets.

### Error A: switch does not cover the entire `int` domain

~~~java
class IncompleteSwitch {
    static int classify(int n) {
        return switch (n) {
            case 1 -> 10;
        };
    }
}
~~~

There are no branches for `int` values other than 1. With `javac --release 17`, this source **fails to compile** because the expression is not exhaustive.

On the tested JDK, the compiler reports:

~~~text
error: the switch expression does not cover all possible input values
~~~

Fix: add `default -> ...` or redesign the selector domain (such as a finite enum) and cover all values.

### Error B: using `return` inside a block branch

~~~java
class InvalidYield {
    static int classify(int n) {
        return switch (n) {
            case 1 -> { return 10; }
            default -> 20;
        };
    }
}
~~~

This is also **intentionally invalid code**. The tested Java 17 compiler reports:

~~~text
error: attempt to return out of a switch expression
~~~

Fix:

~~~java
case 1 -> {
    yield 10;
}
~~~

Here, `yield` returns a value to the **switch expression**, whereas the outer `return` is how the method returns its result. The two operations are not equivalent.

### Error C: `case null` at language level 17

~~~java
class NullCaseVersion {
    static String classify(String s) {
        return switch (s) {
            case null -> "missing";
            default -> "known";
        };
    }
}
~~~

With `--release 17` and **no preview enabled**, this is rejected because the `case null` label is not stable syntax in Java 17. The test machine reports:

~~~text
error: null in switch cases is not supported in -source 17
~~~

Fix for Java 17 projects: check null outside the switch. If the project already uses Java 21+, `case null` syntax is supported under JEP 441.

**Scope of results:** all three negative tests were run on a modern JDK with `javac --release 17`; they failed as expected. Exact error messages may differ across vendors, versions, and locales, so CI should check the **exit code** and error category rather than hardcoding verbatim stderr text as an absolute contract.

## 13. Result Type Rules: All Branches Must Be Compatible

A switch expression has a **type** determined by the compiler. When placed in an assignment or return context, the target type helps validate the result.

Valid:

~~~java
String label = switch (code) {
    case 0 -> "none";
    case 1 -> "one";
    default -> "many";
};
~~~

Also valid when returning a domain type:

~~~java
Route route = switch (type) {
    case SERVICE_OUTAGE -> new Route("incident", 15);
    case SECURITY_ALERT -> new Route("security", 10);
    default -> new Route("support", 240);
};
~~~

Both snippets are **illustrations inside a scope where `code`, `type`, and `Route` are declared**, not standalone Java files.

What to avoid: branch A returning `String` and branch B returning `int` when you expect a `String` result. The compiler cannot convert every result into a String merely because every type has a `toString()` method. Choose **one clear output type** (such as an `enum` or record) and maintain the same contract across all branches.

With `var result = switch (...)`, the compiler infers a common type from the branches according to language rules (potentially using boxing or least upper bound). Do not overuse `var` if the branches have diverse types that make the inferred type hard to read; declaring an explicit domain type helps API consumers and reviewers understand the contract.

If a branch has `throw`, it does not need a result value to satisfy type compatibility because that branch does not complete normally.

## 14. No Fall-Through with Arrow Branches, Yet Both Syntax Forms Must Be Understood

In Java 14+, a switch expression can use:

1. **Switch rules** with `case L -> ...`, generally recommended for classification.
2. **Switch-labeled statement groups** with `case L: ...` and `yield`, which can fall through following the traditional colon-form rules.

Example of valid colon syntax:

~~~java
int minutes = switch (code) {
    case 1:
        yield 5;
    case 2:
        yield 30;
    default:
        yield 60;
};
~~~

This form is still **valid**, not removed syntax. However, for simple classifiers, the arrow form is usually easier to read and reduces the risk of unintended fall-through.

Do not **mix** colon label groups and arrow switch rules within **the same switch block**. The compiler will reject invalid mixed styles. One file may contain **different switches** using the two styles, but each individual switch block must follow its corresponding grammar.

Also remember: `yield` is **not a replacement for `break` in a regular switch statement** to simulate returning a variable. It is syntax specifically for producing a value from a switch expression. In a switch statement, a valid `return` can exit the method or `break` can exit the statement, depending on the design.

## 15. A Maintainable Classifier Development Workflow

### Step 1 — List inputs and expected outputs

Before writing code, build a mapping table like in Section 1. Each row describes **one business rule**; do not add "experimental" constants to an enum without defining their expected results.

### Step 2 — Choose the input type

If the value set is managed in code, use an `enum`. If the input is a string from an external system, validate + normalize at the boundary and **convert to a domain enum** when appropriate.

### Step 3 — Choose the output type

If it is a single label, return `String` or an enum. If there are multiple attributes, return an appropriate immutable object such as a `record` (Java 16+) or a class with final fields. Do not introduce side effects just to pass results out through global variables.

### Step 4 — Write the switch expression

Use `return switch (...) { ... };` in a method that computes the result. For each case, prefer `-> expression`. If multiple statements are needed, use a block + `yield`.

### Step 5 — Decide on `default`

For fully covered enums, usually **omit `default`** if you want the compiler to enforce updates when new values are added. For wide-domain `String`/`int` inputs, choose a business-meaningful default or throw an explicit error.

### Step 6 — Validate null and out-of-domain inputs

Do not let null or invalid codes silently become normal results if the domain forbids them. For numeric ranges, validate bounds before computing the bucket.

### Step 7 — Test all branches

Use checks that assert expected values. For enums, you can add a test iterating over `values()` and verifying every constant has a valid path.

### Step 8 — Add tests for domain evolution

Temporarily add an enum value on a development branch to see if the compiler catches the missing branch. You do not necessarily commit a test that intentionally breaks the build; you can keep it as a separate negative test.

### Step 9 — Separate classification from execution

The classifier function should **compute the route**, while another layer handles sending notifications, updating the database, or scheduling. This keeps classifier tests fast and free of external dependencies.

### Step 10 — Lock down the contract

Document the semantics of each ticket type, the invalid/null policy, how enum additions are handled, and the target JDK compatibility. Do not rely on the exception message of a specific implementation as a test contract.

## 16. Designing Tests That Are Better Than Inspecting Stdout

The two programs in Sections 5 and 9 used active checks. In a real project, they can be organized into unit tests following a structure like this:

| Test group | Input | Expected |
| --- | --- | --- |
| Route enum | SERVICE_OUTAGE | incident, 15 |
| Route enum | SECURITY_ALERT | security, 10 |
| Route enum | PAYMENT_ERROR | billing, 60 |
| Route enum | USAGE_QUESTION | support, 240 |
| Route enum | FEATURE_REQUEST | product, 1440 |
| Null contract | null | NullPointerException or documented domain error |
| Normalize | `" sev0 "` | 5 minutes |
| Group labels | `"OUTAGE"` | 5 minutes |
| Yield branch | `"sev1"` | 20 minutes |
| Unknown string | `"SEV9"` | IllegalArgumentException |
| Grade lower bound | 0 | D |
| Grade boundary | 49 / 50 | D / C |
| Grade boundary | 69 / 70 | C / B |
| Grade boundary | 89 / 90 | B / A |
| Grade upper bound | 100 | A |
| Invalid score | -1 / 101 | IllegalArgumentException |

**Note:** this table is only a **test case matrix**, not a JUnit API run in this article. The two runnable Java files already contain active assertions proving the essential branches.

### When using JUnit Jupiter

Example test methods you can write in an appropriate test class:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class RoutingTests {
    @Test
    void routesOutage() {
        var route = TicketRoutingDemo.classify(
                TicketRoutingDemo.TicketType.SERVICE_OUTAGE);
        assertEquals("incident", route.team());
        assertEquals(15, route.targetMinutes());
    }

    @Test
    void rejectsNullTicket() {
        assertThrows(NullPointerException.class,
                () -> TicketRoutingDemo.classify(null));
    }
}
~~~

**This is illustrative code using JUnit Jupiter**, not a JDK-only runnable example. The project needs the **JUnit Jupiter dependency**, a configured test runner, and `TicketRoutingDemo` kept in a package/visibility accessible to tests. In this article's `TicketRoutingDemo`, the class and demo components reside in the default package; in a real project, use clear packages, separate production/test sources, and design an appropriate public API.

**Do not test by matching every character of the JVM's `NullPointerException` message.** In this example we explicitly call `Objects.requireNonNull(type,"type")`; what matters for the contract test is the **exception type** and, if required by business logic, a structured error code/type.

### Testing side effects

A pure classifier should not send emails or modify the database when only a `Route` is needed. If branches have side effects, tests must record the **execution count**, preventing bugs where a branch is invoked multiple times or an exception leaves an action partially executed. A simple approach is to separate:

~~~text
type -> classify(type) -> Route
                          |
                          v
                   process(Route)
~~~

When `classify` only returns a value, unit tests can focus on the mapping correctness; integration tests handle `process` independently.

## 17. Common Mistakes and How to Fix Them

**Mistake 1 — Forgetting that a switch expression must be exhaustive.**  
For `int`/`String`, `default` is usually required. For `enum`, you can list every constant. Let the compiler check rather than assuming.

**Mistake 2 — Calling a switch with arrows an expression even when the result is unused.**  
Not necessarily. `switch (...) { case X -> doSomething(); }` can be a statement; an expression must appear in a context that consumes a value.

**Mistake 3 — Using `return` inside a block when `yield` is needed.**  
Invalid in a switch expression. Use `yield result;` to pass the value out of the switch, and `return switch(...) ...;` in the enclosing method.

**Mistake 4 — Thinking `->` branches need `break;`.**  
Unnecessary. Arrow rules do not fall through to the next case.

**Mistake 5 — Using `case 70..89` in a Java 17 `int` switch.**  
Not valid range syntax in Java 17. Validate and map to bands, or use `if/else` when boundaries are irregular.

**Mistake 6 — Assuming `default` catches null in a classic switch.**  
False in Java 17; a null selector throws NPE. Handle null before the switch, or use appropriate Java 21+ null syntax when the target language version supports it.

**Mistake 7 — Confusing Java 14 features with preview/Java 21 features.**  
Switch expressions are stable in Java 14, whereas `case null` in switch with pattern matching is stable in Java 21. Do not copy code from another language level and treat it all as Java 14.

**Mistake 8 — Passing unnormalized string codes directly into cases.**  
String switches are case-sensitive. Normalize input according to the contract if callers may send codes in multiple formats.

**Mistake 9 — Swallowing all unknown codes into a "low priority" branch.**  
This can cause real incidents to be misrouted. For domains that reject unknown codes, use `default -> throw ...`.

**Mistake 10 — Adding `default` to an enum switch out of habit.**  
If requirements demand handling every enum constant explicitly, `default` can hide compiler warnings when constants are added. Decide on `default` based on the contract.

**Mistake 11 — Branches returning incompatible types.**  
Choose one clear output type. Do not mix `int`, `String`, and objects hoping the compiler will turn them into `String` via `toString()`.

**Mistake 12 — Letting the result depend on an outer variable mutated in each case.**  
It is a possible style, but makes the classifier harder to test. Returning the value directly is usually clearer.

**Mistake 13 — Placing `yield` outside a switch expression.**  
`yield` has a specific grammatical role; using it outside an allowed context causes a compile error.

**Mistake 14 — Using `break value;` as modern standard syntax.**  
In modern Java, producing a value from a switch expression uses **`yield value;`**. Do not copy old preview syntax using break-with-value.

**Mistake 15 — Switching on arbitrary selector types in Java 17.**  
Not every type can be switched on in Java 17. Pattern switch syntax expanding selector types became stable in Java 21. For Java 17, examples focus on `int`, `String`, and `enum`.

**Mistake 16 — Failing to test numeric range boundaries.**  
If using `score / 10`, test 49/50, 69/70, 89/90, and out-of-range values, not just 75 and 95.

**Mistake 17 — Assuming `assert` always runs in production.**  
Java assertions can be disabled by default. Use a unit-test framework or throw `AssertionError` explicitly in demos when verification is required.

**Mistake 18 — Inferring that omitting `default` always prevents all runtime errors.**  
The compiler verifies the source currently being compiled. If an enum/dependency version changes independently, compatibility testing at deployment time is still required.

**Mistake 19 — Hardcoding business policy in demos without documenting it.**  
The SLAs here are illustrative. In production code, rules may need configuration, versioning, auditing, and tests aligned with product workflows.

**Mistake 20 — Comparing a record's `toString()` string as a long-term contract.**  
`Route.toString()` is useful for observing demos, but business APIs should inspect `team()` and `targetMinutes()`, avoiding coupling external contracts to debug display formatting.

## 18. Extension Exercises in Increasing Order of Difficulty

### Exercise A — Add an enum state

Add `DATA_LOSS` to `TicketType`. Without adding a case immediately, recompile and observe what the compiler reports. Then decide on `Route("incident", 5)` or an appropriate realistic policy, add the case, and test it.

**Point to prove:** the compiler helps find missing cases and tests confirm the new mapping.

### Exercise B — Group equivalent types

Add `DOCUMENTATION_QUESTION` and give it the same `Route` as `USAGE_QUESTION`. Use a single label:

~~~java
case USAGE_QUESTION, DOCUMENTATION_QUESTION ->
        new Route("support", 240);
~~~

This is an **illustrative snippet** requiring that the enum already declares the new constant. Group them only if both cases genuinely share the same policy.

### Exercise C — Classify HTTP status codes

Design a function:

~~~text
200–299 -> SUCCESS
400–499 -> CLIENT_ERROR
500–599 -> SERVER_ERROR
others  -> OTHER
~~~

Implement it using `if/else` or by normalizing into a status family and then using a switch expression. Do not write `case 200..299` as if Java 17 has range patterns.

### Exercise D — Return an object with multiple attributes

Add a boolean `notifyOnCall` attribute to `Route`. Update all constructor calls and tests. Does a switch expression have to return three separate values?

*Hint:* still return **a single object** containing three attributes; a single output type keeps the design clean.

### Exercise E — Classify null according to the target language level

Keep Java 17 and handle null before the String switch. Then, if you have a Java 21+ environment, try a version using `case null`. Ensure the null test enforces the same business contract.

### Exercise F — Remove the `default` branch for String

Intentionally delete `default` from `responseMinutes(String)` and compile. How does the compiler react? Why is the String value domain too large to enumerate every label?

### Exercise G — Design boundary tests

Add tests for `grade(-1)`, `grade(101)`, `grade(49)`, `grade(50)`, `grade(69)`, and `grade(70)`. Try altering the band division rule to verify whether the tests catch the regression.

### Exercise H — Separate business logic from side effects

Instead of having `classify` both compute the route and send notifications, design the service:

~~~text
Ticket -> Route = classifier.classify(ticket.type)
       -> DeliveryService.dispatch(Route, Ticket)
~~~

Write unit tests for the classifier and a mock/fake service for dispatch. When SLAs change, routing tests require no network connection.

## 19. Checklist for Completing a Switch Expression Classifier

- [ ] Accurately define the input domain, output type, and expected mapping.
- [ ] Choose the right Java target release; switch expressions are stable since Java 14.
- [ ] If using `record`, source requires Java 16+; the two main demos target Java 17.
- [ ] Distinguish expressions from statements; do not rely solely on the `->` arrow.
- [ ] Use `case X -> expression;` for short branches.
- [ ] Use a block + `yield` when multiple statements are needed before producing a result.
- [ ] Do not use `return` instead of `yield` inside a block branch.
- [ ] If an enum is exhaustively listed, consider omitting `default` so the compiler helps detect new values.
- [ ] If `String`/`int` can have out-of-domain values, provide a sensible default or throw an error.
- [ ] Validate null according to the release; Java 17 does not have stable `case null`.
- [ ] Normalize String codes before classification if the domain requires it.
- [ ] If classifying by numeric ranges, validate the domain and test the boundaries.
- [ ] Every case produces a result type compatible with the target type.
- [ ] Separate side effects from the route-computing function whenever possible.
- [ ] Compile with the appropriate `javac --release` and run on a supported runtime.
- [ ] Test every enum case, every group, invalid/null errors, and domain changes.
- [ ] Do not rely on exact exception message strings as a contract.
- [ ] Consult the Java Language Specification and JEPs when adopting newer features.

## 20. Self-Check Questions

**Question 1.** Since which Java version have switch expressions been stable?  
**Answer:** Java 14, under JEP 361.

**Question 2.** Is `switch (...) { case A -> ... }` automatically an expression?  
**Answer:** No; you must check whether the switch is being used to **produce a value** or only to execute statements.

**Question 3.** What value does `case 1 -> { int x = 2; yield x * 3; }` produce?  
**Answer:** 6.

**Question 4.** Why can't `return value;` be used instead of `yield value;` inside a switch expression block?  
**Answer:** `return` cannot be used to return out of a switch expression; `yield` is the syntax that supplies a value to that expression.

**Question 5.** What does `case "A", "B" -> 10;` mean?  
**Answer:** Both codes A and B produce the result 10, with no fall-through.

**Question 6.** If an enum has three constants and all are listed in cases, is `default` needed?  
**Answer:** Not required; the compiler verifies exhaustiveness.

**Question 7.** What happens if a new enum constant is added, a switch expression without `default` is not updated, and the code is recompiled?  
**Answer:** The compiler detects that the switch expression is not exhaustive.

**Question 8.** Can you use a String switch with null in Java 17 and have `default` return "other"?  
**Answer:** No; a classic switch on null throws `NullPointerException`. Check null before the switch.

**Question 9.** In which Java version did `case null` become stable syntax in the context of pattern matching for switch?  
**Answer:** Java 21.

**Question 10.** Is `default -> throw new IllegalArgumentException(...)` valid in a switch expression returning `int`?  
**Answer:** Yes. The `throw` branch does not complete normally, so it does not have to produce an `int` value.

**Question 11.** Why must `grade(101)` be rejected before running the switch on `band`?  
**Answer:** It is outside the domain [0,100]; if you simply divide by 10 and switch, it could be misclassified as a valid grade.

**Question 12.** What is the difference between `Route route = switch(...)` and `return switch(...)`?  
**Answer:** Both use a value-returning switch expression; one stores the value in a variable, while the other returns it directly from the method.

**Question 13.** Should you use a "normal" default for unknown incident codes in a system that requires valid data?  
**Answer:** Not necessarily; it can mask bad data. When invalid codes must be rejected, use an exception or a structured error result.

**Question 14.** Why can't `case 70..89` be used to classify grades in Java 17?  
**Answer:** Java 17 switch expressions do not have that range case syntax; use buckets, `if/else`, or a rule table.

**Question 15.** Do record values like `Route("incident", 15)` make a switch expression return two values?  
**Answer:** No. It returns a single `Route` object containing two components.

**Question 16.** Why should side effects be avoided inside a classifier?  
**Answer:** To keep classification easy to test, avoid repeating side effects on retries, and separate decisions from actions.

## Official Java Documentation

- **OpenJDK JEP 361 — Switch Expressions:** switch expressions standardized in Java 14, `->` arrows, `yield`, and exhaustiveness requirements: https://openjdk.org/jeps/361
- **Oracle Java SE 17 — JLS §15.28 Switch Expressions:** switch expression type rules, switch rules, `yield`, expression results, and exhaustiveness checks: https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28
- **Oracle Java SE 17 — JLS §14.11 Switch Statements:** distinguishing switch statements from expressions and `case` label forms: https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.11
- **dev.java — Branching with Switch Expressions:** modern examples of switch expressions, colon labels, exhaustiveness, and null handling: https://dev.java/learn/branching-with-switch-expressions/
- **OpenJDK JEP 441 — Pattern Matching for switch:** evolution through Java 21, including `case null` handling: https://openjdk.org/jeps/441
- **Oracle JDK 21 — Java Language Changes:** confirms pattern matching for switch is stable in Java 21, distinguished from Java 17 preview: https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html
- **OpenJDK JEP 395 — Records:** records standardized since Java 16; used in the Java 17 example to return structured results: https://openjdk.org/jeps/395
- **Oracle Java SE 17 — `Objects.requireNonNull`:** explicit null input validation: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html
- **Oracle Java SE 17 — `String.strip()`:** removing leading/trailing whitespace before classification: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html
- **Oracle Java SE 17 — `Locale.ROOT`:** locale-independent code normalization: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html