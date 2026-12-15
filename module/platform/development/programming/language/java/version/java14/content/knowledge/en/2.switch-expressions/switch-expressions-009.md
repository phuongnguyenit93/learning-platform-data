# Choosing `switch` Expressions Based on the Nature of the Classification

## Goal

When you need to "classify a value into a group," not every problem should be written with `switch`. This lesson helps you choose **`switch expression`** when data is partitioned into clear, discrete cases, while knowing when to use `if/else`, lookup tables, or another dispatch mechanism.

After studying this lesson, you will be able to:

- Examine **inputs, classification rules, and outputs** to decide whether to use a `switch expression`.
- Apply `switch` to `enum` types, `String` codes, integer codes, and multiple labels sharing the same result.
- Distinguish classification by **value equality** from classification by **value ranges**, **multiple dependent conditions**, or **object types**.
- Keep `switch` expressions **exhaustive**, explicitly handling invalid values and `null`.
- Write and run Java 17 examples using the `switch expression` syntax **standardized since Java 14**, without legacy preview syntax.

## 1. What Is the "Nature of the Classification"?

A classification typically has three components:

1. **Target object/key under inspection (selector):** for example, order status `OrderState`, region code `String`, response code `int`, or a score.
2. **Grouping rules:** matching against **specific discrete values** such as `NEW` or `SHIPPED`; checking **ranges** such as scores of 80 and above; or evaluating **multiple attributes** simultaneously.
3. **Result:** group name, fee amount, display label, strategy object, etc.—or an action to execute.

`switch expression` is best suited when:

- There is a **single selector** that can be matched using clear `case` labels.
- Each case produces a **result value**, such as `String` or `int`.
- The branches are **mutually exclusive**, and every valid input value has a handling branch.
- The goal is to **compute/select a result**, rather than primarily performing side-effecting actions.

Example: "Both `PACKED` and `SENT` states display the label `In transit`" is a classification by **discrete values**, fitting `switch expression` very well.

Conversely: "Orders worth 500,000 or more *and* placed by a member customer" is a classification by **range + combined conditions**. `if/else` usually expresses such rules more directly and maintainably.

## 2. Choosing the Construct Based on Data Characteristics

| Problem nature | Example | Typically suitable approach | Reason |
|---|---|---|---|
| **Closed, predefined set of values** | Order status `enum` → label | **`switch expression` on `enum`** | Finite cases; the compiler verifies exhaustiveness. |
| **Discrete constant codes** | `"HN"`, `"HCM"` → fee; code `200` → label | **`switch expression` on `String`/`int`** | Matches exact codes and returns a consistent value. |
| **Multiple codes in one group** | `PENDING` and `REVIEWING` → `"Processing"` | **Single `case` with multiple labels** | Same rule, same branch; avoids duplicating result expressions. |
| **Partitioning by range/order** | Score `>= 80`, `>= 65`, remaining | **`if/else if`** | Focus is inequality comparisons, not equality against constants. |
| **Classification from multiple factors** | Score + verification status + account type | **`if/else`, rule method, or separate strategy** | Interdependent conditions; forcing into `switch` leads to unreadable nested code. |
| **Lookup table changing with data/configuration** | Product code → label updated from data | **`Map` or configuration source** | Avoids modifying source code whenever the mapping changes. |
| **Classification by object class/type** | `String`, `Integer`, distinct domain types | **Pattern matching for `switch` (Java 21+)** or `instanceof` if targeting Java 17 | This is **type/pattern** matching, distinct from Java 14 constant `case` labels. |
| **Each branch primarily executes actions** | Sending emails, logging, calling services | **`switch statement` or behavior dispatch** | No need to fabricate a dummy value just to use `switch expression`. |

This table is a **guide for choosing expression style**, not a rigid rule that "three or more branches require `switch`." Prefer whichever construct expresses the business rule faithfully and stays clear when new cases are added.

## 3. Classification Forms Suited to `switch expression`

### 3.1. Classifying a closed-set `enum`

Suppose a system has six delivery states that map to four display groups:

~~~java
enum OrderState {
    CREATED, ACCEPTED, PACKED, SENT, DELIVERED, CANCELED
}

// Illustrative snippet: placed inside a class that has access to OrderState.
static String stateGroup(OrderState state) {
    return switch (state) {
        case CREATED, ACCEPTED -> "Preparing";
        case PACKED, SENT -> "In transit";
        case DELIVERED -> "Completed";
        case CANCELED -> "Canceled";
    };
}
~~~

Because all constants of `OrderState` are covered, this `switch expression` **needs no `default`**. This is an advantage when the `enum` models an intentional closed set: if a new constant is added to the `enum` and recompiled, the compiler enforces updating the expression's exhaustiveness.

**When should `default` be used?** For a closed `enum` where **every value carries its own distinct meaning**, it is usually better to list all constants and omit `default` so new states are not silently swallowed by a catch-all branch. If the business rules genuinely include a valid `OTHER` group, represent it with a dedicated `enum` constant or an intentionally designed `default`.

**Input condition:** `state == null` is not a valid `enum` constant; in Java 17, `switch(state)` with `null` throws `NullPointerException`. If `null` can occur, handle it before `switch` according to business policy.

### 3.2. Classifying discrete `String` or integer codes

When values come from a fixed set of codes, `switch expression` describes the mapping clearly:

~~~java
// Illustrative snippet: zone has already been verified non-null.
int fee = switch (zone) {
    case "HN", "HCM" -> 15_000;
    case "DN" -> 20_000;
    default -> throw new IllegalArgumentException("Unsupported zone: " + zone);
};
~~~

These numbers are **hypothetical policies for illustration**, not an actual rate table.

Two important design decisions:

- **Normalize the input key** once (e.g., `trim()`, `toUpperCase(Locale.ROOT)`) if business codes are case-insensitive. Do not normalize automatically when uppercase and lowercase carry different meanings.
- **Define the role of `default`**: for an unknown code, should you return a valid `"Other"` group or report invalid data? Either can be right, as long as it accurately reflects the method contract.

In Java 17, `String` can serve as a `switch` selector; for integer codes, labels like `case 200, 201 -> ...` are equally clear. Do not mistake `default` for a `null`-catching branch: a `switch` with a `null` reference selector still throws `NullPointerException` before reaching `default`.

### 3.3. Grouping multiple labels with the same result

If multiple values share the same meaning, group them into a single branch instead of duplicating the return expression:

~~~java
String label = switch (statusCode) {
    case 200, 201, 204 -> "Success";
    case 400, 422 -> "Invalid data";
    case 401, 403 -> "Unauthorized";
    default -> "Other";
};
~~~

This classifies by **exact codes**, not "every code from 200 through 299 is success." The numeric labels above are an illustrative subset; if the rule truly covers **an entire range**, see section 4.

### 3.4. Branches needing computation before producing a result: use `yield`

`case ... ->` can return an expression immediately. When a branch needs multiple statements, open a `{ ... }` block and use `yield` to return a value from the **entire `switch expression`**:

~~~java
String message = switch (code) {
    case 404 -> {
        String resourceName = "Order";
        yield resourceName + " does not exist";
    }
    case 200 -> "Success";
    default -> "Unknown code";
};
~~~

Do not use `break value` from older preview releases; the standard syntax is `yield value;`. `yield` differs from `return`: `yield` exits the **switch expression** branch with a value, whereas `return` exits the method. A block branch cannot complete normally without supplying a value via `yield`, unless that path terminates with `throw`.

## 4. When to Choose Another Approach

### 4.1. Classifying by range or order: `if/else if`

Example: grouping scores `0..100` into three tiers. The direct expression is:

~~~java
// Illustrative snippet: standalone method when placed inside a class.
static String scoreBand(int score) {
    if (score < 0 || score > 100) {
        throw new IllegalArgumentException("Score must be within 0..100");
    }
    if (score >= 80) {
        return "Excellent";
    }
    if (score >= 65) {
        return "Good";
    }
    return "Needs improvement";
}
~~~

The conditions `>= 80` and `>= 65` have priority order and are checked top to bottom. In a **Java 17 constant-label `switch`**, `case 80 -> ...` cannot be interpreted as "all scores 80 and above"; `case 80` matches **exactly 80**. Avoid manually listing 21 values just to simulate a range.

**Reasonable exception:** If a **discrete group code** has already been computed elsewhere for domain reasons (for example, `ScoreBand` is a standard system `enum`), you can `switch` on that group code. Do not invent a pointless intermediate group code merely to convert `if` into `switch`.

### 4.2. Classification combining multiple attributes: express conditions directly

Example rule depending on both verification status and risk score:

~~~java
static String riskTier(int riskScore, boolean verified) {
    if (!verified) {
        return "Verification required";
    }
    if (riskScore < 0 || riskScore > 100) {
        throw new IllegalArgumentException("Invalid risk score");
    }
    if (riskScore >= 80) {
        return "High risk";
    }
    if (riskScore >= 50) {
        return "Medium risk";
    }
    return "Low risk";
}
~~~

This snippet illustrates a hypothetical policy. Checking `verified` before or after validating the score range is an **input contract decision**; the example prioritizes the "Verification required" status. If the requirement is "invalid scores must always be rejected," move the range check earlier.

As conditions grow complex, name rules via dedicated methods, use a classification parameter object, or apply a strategy pattern. Nesting multiple `switch` blocks just to handle combinations does not automatically make code clearer.

### 4.3. Configuration-driven mappings: lookup tables

If the classification table is large and frequently changes with configuration or data, a `Map` is better than hardcoded branches:

~~~java
// Illustrative snippet: default value "Unknown" is a business choice.
Map<String, String> labels = Map.of(
        "NEW", "New",
        "DONE", "Completed"
);
String label = labels.getOrDefault(status, "Unknown");
~~~

This snippet requires `import java.util.Map;` or the fully qualified `java.util.Map`, and assumes `status` is already defined. For a closed `enum` and fixed logic, `switch expression` generally offers clearer compile-time exhaustiveness than a `Map`. If values originate from a database and vary across data versions, a lookup table avoids editing `case` syntax whenever a key is added.

### 4.4. Classification by object type: consider Java 21+

This is **a different kind of classification**: asking "which type is this object?" rather than "which constant does this code equal?" **Pattern matching for switch** became a standard feature in **Java 21** under [JEP 441](https://openjdk.org/jeps/441). Java 21+ example:

~~~java
// Java 21+, illustrative; do not copy verbatim into the Java 17 program in section 5.
static String describe(Object value) {
    return switch (value) {
        case null -> "No data";
        case String s -> "String of length " + s.length();
        case Integer n -> n >= 0 ? "Non-negative integer" : "Negative integer";
        default -> "Other type";
    };
}
~~~

In Java 17, the snippet above is **not yet standard switch syntax**; use `if / instanceof` pattern matching (standardized in Java 16) when targeting Java 17. In Java 21+, `case null` handles `null` cleanly; do not retroactively assume that capability exists in Java 14 `switch` syntax.

### 4.5. Action-only logic: a `switch statement` may fit better

If each branch mainly logs, sends notifications, or invokes services without needing a return value, a `switch statement` expresses that intent directly:

~~~java
// Illustrative snippet: action is a pre-declared String.
switch (action) {
    case "SAVE" -> System.out.println("Save");
    case "DELETE" -> System.out.println("Delete");
    default -> System.out.println("Unsupported");
}
~~~

Do not force every branch to produce a dummy string only to discard it so you can write a `switch expression`. Both `switch statement` and `switch expression` can use `->` arrow labels, but only an **expression** produces a value to assign, return, or pass into another expression.

## 5. Complete Example: Choosing the Right Tool for Three Classification Types

Create the file **`SwitchClassificationGuide.java`**:

~~~java
import java.util.Locale;

public final class SwitchClassificationGuide {

    enum OrderState {
        CREATED, ACCEPTED, PACKED, SENT, DELIVERED, CANCELED
    }

    // Closed enum set: all constants covered, no default needed.
    static String stateGroup(OrderState state) {
        if (state == null) {
            throw new IllegalArgumentException("State must not be null");
        }
        return switch (state) {
            case CREATED, ACCEPTED -> "Preparing";
            case PACKED, SENT -> "In transit";
            case DELIVERED -> "Completed";
            case CANCELED -> "Canceled";
        };
    }

    // Discrete String codes: validate + normalize once + return value.
    static int deliveryFee(String zone) {
        if (zone == null) {
            throw new IllegalArgumentException("Zone must not be null");
        }
        String normalized = zone.trim().toUpperCase(Locale.ROOT);
        return switch (normalized) {
            case "HN", "HCM" -> 15_000;
            case "DN" -> 20_000;
            default -> throw new IllegalArgumentException(
                    "Unsupported zone: " + normalized);
        };
    }

    // Continuous range: if/else expresses boundaries accurately.
    static String scoreBand(int score) {
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException("Score must be within 0..100");
        }
        if (score >= 80) {
            return "Excellent";
        }
        if (score >= 65) {
            return "Good";
        }
        return "Needs improvement";
    }

    // Integer codes: one branch uses a block with yield.
    static String responseLabel(int code) {
        return switch (code) {
            case 200, 201 -> "Success";
            case 400, 422 -> "Invalid data";
            case 404 -> {
                String explanation = "Not found";
                yield explanation;
            }
            default -> "Other";
        };
    }

    public static void main(String[] args) {
        System.out.println(stateGroup(OrderState.SENT));
        System.out.println(deliveryFee("  hcm  "));
        System.out.println(scoreBand(72));
        System.out.println(responseLabel(404));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 SwitchClassificationGuide.java
java SwitchClassificationGuide
~~~

Exact output:

~~~text
In transit
15000
Good
Not found
~~~

**Output explanation:**

1. `OrderState.SENT` belongs to the `PACKED, SENT` group, receiving the label `In transit`; `stateGroup` uses a `switch expression` on an `enum`.
2. `"  hcm  "` is trimmed via `trim()` and uppercased via `toUpperCase(Locale.ROOT)` to `"HCM"`, matching the label and returning fee `15000`.
3. Score `72` falls within `65..79`, so `if/else` returns `Good`.
4. Code `404` enters the `case` block and executes `yield` with `Not found`.

All `switch expression`, arrow label, multi-label branch, and `yield` syntax in this program has been **standard since Java 14**; running with `--release 17` requires no `--enable-preview`.

## 6. Technical Rules Affecting the Choice

### 6.1. `switch expression` must cover all cases

If `switch` produces a **value**, the compiler must verify that every valid path yields a result or throws an exception. For `String`/`int` on Java 17, `default` is normally required. For an `enum`, all constants can be listed and `default` omitted.

Ask yourself: **"If a new state/code is added tomorrow, should the system report a missing branch or silently route it to a default group?"** The answer guides your `default` design.

### 6.2. Branches must return values compatible with the required type

For example, `int fee = switch (...) { ... };` requires every returned value to be compatible with `int` or for the branch to throw an exception. Avoid mixing `String`, `int`, and unrelated objects just because they share a common supertype: a classification expression should have a **clear output contract**.

Inside a block branch, use `yield` to supply the result. Do not use `break` to return a value from a `switch expression`; `break` has different control-flow semantics.

### 6.3. An explicit policy is required for `null` and invalid codes

- In this Java 17 program, we **check for `null` before `switch`**. `default` does not automatically catch `null`.
- An unlisted value might represent a valid **`OTHER` group** or an **input error**. Decide based on the business domain; do not use a `default` returning `0`/`""` that hides invalid data.
- Java 21 has `case null` in standard pattern `switch`, but only use that syntax when your target Java level actually supports it.

### 6.4. `case` labels describe sets of values, not arbitrary predicates

`case 1, 2, 3 -> ...` expresses **three specific values**. It does not represent a condition like `1 <= x && x <= 3` as a configurable range formula. When most conditions involve inequalities, logical expressions, or multiple fields, write those conditions directly.

### 6.5. Do not confuse a `switch statement` with a `switch expression`

Compare:

~~~java
// Expression: produces a value for immediate use.
String result = switch (statusCode) {
    case 200 -> "OK";
    default -> "Other";
};

// Statement: performs an action; does not produce a value from switch.
switch (statusCode) {
    case 200 -> System.out.println("OK");
    default -> System.out.println("Other");
}
~~~

Both snippets are **illustrative code inside a method**, assuming `statusCode` has type `int`. Using the arrow `->` does not turn a `switch statement` into a `switch expression`; the **usage context** determines the construct.

## 7. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `switch` for score thresholds, ages, or prices | Listing many constants, missing gaps, and hard-to-update policies | Use `if/else if` with clear boundaries |
| Packing multiple attributes into synthetic string keys like `"VIP_HIGH_VERIFIED"` | Fragile string formatting; combinatorial explosion of cases | Write conditions directly or name dedicated rule methods |
| Unconditionally adding `default -> "Other"` to every `enum` | Can mask new states that require explicit business handling | Cover all `enum` constants and consider omitting `default` |
| Not checking `null` before `switch` on `String` in Java 17 | `NullPointerException` before entering `default` | Validate input; if on Java 21+, consider `case null` |
| Treating `yield` and `return` as interchangeable | Returns from the wrong scope or fails to compile | `yield` returns a value from `switch expression`; `return` exits the method |
| Using `switch expression` solely to invoke side-effecting services | Forces dummy values and obscures intent | Use a `switch statement` or a dispatch method |
| Writing a `case` for every data-driven code | Bloat and recompilation required whenever data changes | Use a `Map`/config when the mapping is genuinely data-driven |
| Using Java 21 `case String s` pattern syntax in Java 17 sources | Fails to compile under standard Java 17 | On Java 17, use `if / instanceof` or valid constant cases |

## 8. Quick Selection Workflow

Before writing the expression, answer in order:

1. **Does the problem need to produce a result or perform an action?** If mainly actions, consider a `switch statement`/dispatch; if a value is needed, continue.
2. **Is classification based on a single discrete key with clear constant labels?** If yes, `switch expression` is a strong candidate.
3. **Can all branches be listed exhaustively?** For a closed `enum`, list all constants; for open code sets, decide whether `default` returns a valid group or throws an error.
4. **Do the actual rules rely on ranges or multiple attributes?** If yes, consider `if/else` or encapsulated rule methods.
5. **Does the mapping table change with external data?** If yes, consider a `Map`/config.
6. **Are there `null` handling, unknown codes, or key normalization needs?** Define how they are handled before finalizing the method.
7. **What is the project's minimum Java level?** Java 14+ has standard `switch expression`; type-based pattern `switch` is standard since Java 21.

## 9. Practice Exercises and Answers

**Exercise 1.** A variable `direction` is `enum { NORTH, SOUTH, EAST, WEST }`, where each direction maps to an arrow symbol. Which construct should you choose?

**Answer:** `switch expression` on `enum`; four discrete cases, each producing a `String`. All four constants can be covered without `default`.

**Exercise 2.** Grouping temperatures: below 18 °C is cold, 18–29 °C is mild, 30 °C and above is hot. Should you list every integer in `case`?

**Answer:** No. **Ranges** are the primary rule. Use `if/else if`; also determine whether the input is an integer and how floating-point boundaries are handled.

**Exercise 3.** Action codes `"READ"`, `"WRITE"`, and `"DELETE"` map to display labels; unknown codes must fail. What should you choose?

**Answer:** `switch expression` on `String` with each branch returning a label, `default -> throw new IllegalArgumentException(...)`, and an explicit `null`-checking rule.

**Exercise 4.** A code-to-label table has 500 entries and is updated weekly by business staff outside source releases. What should you choose?

**Answer:** A data-updatable lookup table/configuration; a `switch` with hundreds of branches does not match the mutable nature of the data.

**Exercise 5.** A value may be a `String` or an `Integer`, and needs classification by **type**. The project must run on Java 17. What should you choose?

**Answer:** `if / instanceof` pattern matching (standardized in Java 16) fits Java 17. Only choose pattern matching for `switch` if the project allows Java 21 or newer.

## References

- [OpenJDK — JEP 361: Switch Expressions](https://openjdk.org/jeps/361): standardization milestone in Java 14, arrow labels, `yield`, and exhaustiveness requirements.
- [Oracle Java 14 — Switch Expressions](https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html): Java 14 syntax, multi-label branches, and exhaustiveness.
- [Oracle Java 21 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-statements.html): distinguishing expressions/statements and `case` rules.
- [OpenJDK — JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441): Java 21 official milestone for type/pattern classification.
- [Oracle Java 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): `case null`, object types, `when` guards, and exhaustiveness.

**Core takeaway:** Use a `switch expression` when classification is **mapping from a discrete key to a clear value**. When rules are primarily **ranges, combined conditions, or dynamic configuration data**, choose the construct that directly expresses those rules.
