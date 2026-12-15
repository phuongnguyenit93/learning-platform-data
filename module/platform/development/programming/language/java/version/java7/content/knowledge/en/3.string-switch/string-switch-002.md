# String Constant `case` Labels and the `default` Branch in `switch(String)`

## Objectives

Since Java 7, a `switch` can accept an expression of type `String`. This style remains valid and useful in modern Java versions when a program branches on **strings with fixed values**: commands, states, formats, processing methods, or message types.

The two most important rules:

1. A `case` label for `String` must be a **compile-time constant expression**. You cannot write a label that depends on a value known only at runtime.
2. The `default` branch handles **values that do not match any `case` label**. It does not automatically replace `null` handling, and in the traditional `case:` syntax, it can also execute via **fall-through** from an earlier branch if `break` is omitted.

This lesson focuses on the language contract that remains in effect; standalone examples run on **Java 17+**. Differences in Java 21+ are labeled with their specific version to avoid confusing current features with syntax available since Java 7.

## 1. How does `switch` match strings?

The familiar structure:

~~~java
switch (command) {
    case "SAVE":
        // handle SAVE command
        break;
    case "READ":
        // handle READ command
        break;
    default:
        // string other than SAVE and READ
}
~~~

This is an **illustrative snippet**, assuming the variable `command` is already declared with type `String`. At runtime:

- Java evaluates the selector expression `command` and looks for a `case` label with a matching string value.
- `String` values are matched by **content**, equivalent to `String.equals`, not by reference identity like `==`.
- Matching is **case-sensitive**: `"SAVE"` differs from `"save"` and `"Save"`. Spaces are also data: `"SAVE "` is not equal to `"SAVE"`.
- If no label matches, Java enters `default` if present. In a traditional `switch statement` without `default`, an unmatched value finishes the statement without executing any branch.
- With a `null` selector, a `switch` without a `case null` label throws `NullPointerException`; `default` alone **does not catch `null`**. The `case null` label is a language capability from **Java 21**, explained in section 6.

For example, `new String("SAVE")` still matches `case "SAVE"` because the content is equal, even though creating a new object may yield a different reference. This rule is stated directly in [JLS §14.11.1.2 — Determining the Matching Label](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11.1.2).

**Distinguishing selector and case label:** the selector is allowed to be a variable whose value changes at runtime; conversely, every **case constant** must be known at compile time. Confusing these two roles is the main cause of the "constant string expression required" error.

## 2. What is a valid string `case` label?

According to [JLS §15.29 — Constant Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.29), a string `case` label can be written using a **string literal**, **constant string concatenation**, or a **constant variable** of type `String`.

| Example after `case` | Valid? | Explanation |
| --- | --- | --- |
| `"START"` | Yes | Literal with value known at compile time |
| `"ST" + "ART"` | Yes | Two constant operands, evaluated to `"START"` at compile time |
| `START` with `static final String START = "START";` | Yes | `String` constant variable, initialized with a constant expression |
| `PREFIX + "ART"` with `static final String PREFIX = "ST";` | Yes | Both parts are constant expressions |
| `LOCAL` with `final String LOCAL = "START";` | Yes | A `final` local variable with a constant initializer also qualifies |
| `input` with `String input = readInput();` | No | Value is only known at runtime |
| `dynamic` with `final String dynamic = System.getenv("ACTION");` | No | `final` only prevents reassignment; a method call does not become a compile-time constant |
| `new String("START")` | No | Object construction with `new` is not a constant expression |
| `"START".toLowerCase()` | No | A method invocation is not a constant expression |
| `null` | Different rule | `case null` is a special label supported from Java 21, not a `String` constant |

`static` is **not required** to be a constant variable: what matters is having type `String` or a primitive type, being `final`, and being initialized with a **constant expression**. For class fields, `static final String` initialized with a literal is usually the clearest choice.

Example of code that **does not compile**, solely to identify errors:

~~~java
String input = "START";
final String runtimeValue = System.getenv("ACTION");

switch (input) {
    case input:          // ERROR: input is not a compile-time constant
        break;
    case runtimeValue:   // ERROR: final, but initializer is a method call
        break;
    case new String("START"): // ERROR: new is not a constant expression
        break;
}
~~~

The lines above are not a runnable program; these are **compile-time** errors. To compare against a runtime-varying value, use `if/else`, `equals`, or an appropriate data structure. You cannot "fix" a non-constant label by adding `final` to a dynamically initialized variable.

### 2.1. Constants with different names but the same value still cause duplicate labels

Suppose you have:

~~~java
static final String START = "START";
static final String PREFIX = "ST";

// Invalid if both appear in the same switch block:
case START:            // value "START"
case PREFIX + "ART":   // also "START" => duplicate case label
~~~

This **illustrates error-inducing labels**, not a standalone program. Both expressions are valid individually, but **the same `switch` cannot have two case constants with the same value**. The compiler checks the constant value after string concatenation, not merely whether variable names differ.

**Code review check:** inspect labels built from constant variables or literal concatenation as well, since `case "A"` and `case "A" + ""` also collide.

## 3. Java 17+ program: literals, constant variables, case grouping, and default

Create the file `StringCaseLabelsDemo.java`:

~~~java
public class StringCaseLabelsDemo {
    private static final String SAVE = "SAVE";
    private static final String PREFIX = "RE";
    private static final String READ = PREFIX + "AD";

    static String route(String command) {
        if (command == null) {
            return "missing";
        }

        switch (command) {
            case SAVE:
                return "write";
            case READ:
            case "SHOW":
                return "read";
            case "":
                return "empty";
            default:
                return "unknown:" + command;
        }
    }

    public static void main(String[] args) {
        System.out.println(route(new String("SAVE")));
        System.out.println(route("READ"));
        System.out.println(route("SHOW"));
        System.out.println(route("save"));
        System.out.println(route(""));
        System.out.println(route(null));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 StringCaseLabelsDemo.java
java StringCaseLabelsDemo
~~~

Output:

~~~text
write
read
read
unknown:save
empty
missing
~~~

Line-by-line explanation:

1. `new String("SAVE")` matches constant `SAVE` by **content** → `write`.
2. `READ = PREFIX + "AD"` is a compile-time constant with value `"READ"` → `read`.
3. Two labels `case READ:` and `case "SHOW":` are placed consecutively, sharing one group of statements → `read`.
4. `"save"` does not equal `"SAVE"` due to case sensitivity → `default` returns `unknown:save`.
5. The empty string `""` is a **non-null** value, so you can write `case ""` → `empty`.
6. The guard `if (command == null)` handles `null` **before** entering `switch` → `missing`.

Each branch has a `return` so the method exits immediately, **no `break` needed**. This is a good way to avoid fall-through when the job of `switch` is to choose **one** return value. A `switch statement` using `case:` and statements without `return`/`throw`/`break` must still be checked for fall-through separately.

## 4. Understanding the `default` branch accurately

`default` is the **default label for when no `case` label matches**. It can be used to return an explicit status, handle invalid data, or intentionally throw an exception.

Example of handling an unsupported command:

~~~java
default:
    throw new IllegalArgumentException("Unsupported command: " + command);
~~~

This is a **snippet inside a switch**; the exception is an application decision, **not** an exception that `default` throws automatically.

Distinctions to keep in mind:

- **Optional in a classic `switch statement`:** if `default` is omitted and no case matches, no branch executes. However, for inputs outside your control, `default` prevents unintended "silent no-ops".
- **At most one `default`** per switch block. Duplicate `default` labels are a compile-time error.
- **Should be placed last:** in a switch with only string constant labels, Java may still allow other positions, but placing it last improves readability and reduces errors from execution falling through into the next branch. When using pattern/null labels in newer versions, label ordering constraints also apply.
- **Not an `else if` branch evaluated in order:** Java selects the label corresponding to the selector. Putting `default` before or after constants does not change matching semantics; **code order still matters** when using `:` syntax with fall-through.
- **Does not handle `null` automatically:** if the selector is `null` and the switch lacks `case null`, Java throws `NullPointerException` before entering `default`.
- **Does not replace input validation:** empty strings, extra spaces, different casing, and out-of-domain data still require an explicit application policy.

### 4.1. Fall-through: why can `default` run even when a `case` matched?

In colon-grouped `case:` syntax, if the first branch executes without hitting `break`, `return`, or `throw`, control flow **can continue into the statements of the next group**, including the `default` group. This is *fall-through*.

Create `DefaultFallthroughDemo.java`:

~~~java
public class DefaultFallthroughDemo {
    static void withoutBreak(String value) {
        switch (value) {
            case "OPEN":
                System.out.println("open");
            default:
                System.out.println("fallback");
        }
    }

    static void withBreak(String value) {
        switch (value) {
            case "OPEN":
                System.out.println("open");
                break;
            default:
                System.out.println("fallback");
        }
    }

    public static void main(String[] args) {
        System.out.println("withoutBreak:");
        withoutBreak("OPEN");

        System.out.println("withBreak:");
        withBreak("OPEN");
        withBreak("OTHER");
    }
}
~~~

~~~bash
javac --release 17 DefaultFallthroughDemo.java
java DefaultFallthroughDemo
~~~

~~~text
withoutBreak:
open
fallback
withBreak:
open
fallback
~~~

In `withoutBreak("OPEN")`, `"OPEN"` **matched `case`**, yet it still printed `fallback` because `break` was missing. This does **not** mean `default` matched `"OPEN"`. It was merely **fallen through into**. `withBreak("OPEN")` only prints `open`; the final `fallback` line comes from `withBreak("OTHER")`, where no constant label matched.

**Practical rule:** With colon syntax, each independent processing branch should normally end with `break`, `return`, or `throw`. You can intentionally place multiple consecutive labels to share logic, such as `case "READ": case "SHOW":`. Distinguish **multiple labels sharing a group** from **accidentally falling into another execution group**.

## 5. Current `switch expression` syntax: clearer constant labels and default

On Java 17+, you can use `switch expression` syntax with `->` branches. Expressions and this rule syntax were standardized in **Java 14**, and that entire syntax should not be back-attributed to Java 7.

Create the file `StringSwitchExpressionDemo.java`:

~~~java
public class StringSwitchExpressionDemo {
    static String route(String command) {
        if (command == null) {
            return "missing";
        }

        return switch (command) {
            case "CREATE", "SAVE" -> "write";
            case "READ", "SHOW" -> "read";
            default -> "unknown";
        };
    }

    public static void main(String[] args) {
        System.out.println(route("SAVE"));
        System.out.println(route("SHOW"));
        System.out.println(route("DELETE"));
        System.out.println(route(null));
    }
}
~~~

~~~bash
javac --release 17 StringSwitchExpressionDemo.java
java StringSwitchExpressionDemo
~~~

~~~text
write
read
unknown
missing
~~~

Comparison:

| Syntax | How multiple labels are handled | Fall-through between branches? | `default` |
| --- | --- | --- | --- |
| `switch statement` with `case "A":` | Placed consecutively `case "A": case "B":` | **Possible**, if exit point is missing | Usually recommended for unrecognized inputs |
| `switch expression` with `case "A", "B" ->` | Comma-separated constant list | **No**; each rule is independent | Must ensure **exhaustiveness**; with `String` and only a few listed constants, `default` is required |
| `switch statement` with `case ... ->` | Can group multiple constants | **No** | Optional depending on needs for a regular switch statement |

For a `switch expression` over an arbitrary `String` domain, listing only `"CREATE"` and `"READ"` cannot cover all strings. `default` supplies a result for everything else so the expression always has a branch for valid inputs. Note that `default` in the example still **does not catch `null`** in Java 17; the guard at the top of the method handles that case.

The `->` syntax is useful when each case performs a single action or returns a single result. It avoids the fall-through bug of colon syntax. For cases requiring multiple statements in a `switch expression`, use a block and `yield` to return the branch value (in current syntax), without confusing `yield` with `break`.

## 6. `null` and `default` across Java levels

This is a practical difference to distinguish when reading Javadoc or reviewing multi-version codebases.

**Java 17 / traditional style:**

~~~java
if (command == null) {
    return "missing";
}
return switch (command) {
    case "START" -> "start";
    default -> "other";
};
~~~

The snippet above sits **inside a method returning `String`**. The guard handles null before the switch; it applies to Java 17 and newer versions.

**Java 21+** allows the special `case null` label in switches on reference types. The following is a **complete method to place inside a class**, requiring Java 21+ to compile:

~~~java
static String classify(String command) {
    return switch (command) {
        case null -> "missing";
        case "START" -> "start";
        default -> "other";
    };
}
~~~

- `case null` matches an actual `null` reference; completely different from `case "null"`, which only matches **the string containing the four characters n-u-l-l**.
- If there is only `default` and **no `case null`**, a `null` selector still leads to `NullPointerException` (for standard reference switches).
- Java 21+ also supports the combined label `case null, default` when you want to merge them, though rules combining null with other labels are restricted. Do not assume `null` can be added to any arbitrary string-constant `case` list.
- Choose syntax based on your application's **minimum Java version**. If you must support Java 17, a separate `null` guard as in the earlier examples is clear, compatible, and does not depend on 21+ syntax.

Sources: [Pattern Matching for switch — Null case Labels (Java 25)](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-switch.html) and [JLS §14.11](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html).

## 7. Application scenarios

### 7.1. Command router with a finite string set

A service receiving `"CREATE"`, `"READ"`, and `"DELETE"` can use `switch(String)` when input is controlled. Write labels as literals/compile-time constants, ensuring `default` has intentional behavior for unsupported commands. If input can be null, choose an explicit null policy.

For public interfaces, an unknown command should usually lead to a **meaningful input error** or an "unsupported" result rather than silently passing through. If business rules want case insensitivity or whitespace trimming, normalize input before `switch` per a specific contract; Java **does not do this automatically**. When normalizing case under language-independent rules, an application might consider `toUpperCase(Locale.ROOT)`, but only when folding case is genuinely permitted. Do not apply implicit normalization to case-sensitive identifiers or data requiring exact comparison.

### 7.2. Choosing structures by data characteristics

- **Few fixed string labels, clear branches:** `switch(String)` is a valid, readable choice.
- **Multiple aliases sharing handling:** group labels in one `case:` block or one `case "A", "B" ->` rule, depending on JDK level.
- **Labels only known at runtime** (from config/database): cannot be declared as `case`. Consider `Map<String, Handler>` or a runtime lookup strategy.
- **Finite, stable domain state set:** consider `enum` for stronger type safety. However, APIs receiving text input still need mapping/validation beforehand.
- **Invalid input is an error:** `default` can throw `IllegalArgumentException` or return a structured result per the application contract. Never assume every unknown command should simply be ignored.

## 8. Mistakes to avoid when writing and reviewing

| Misconception | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| `case variable:` works as long as `variable` has type `String` | Labels require a **compile-time constant expression** | Use literals or a `final String` initialized with a constant expression |
| `final String x = read(); case x:` is valid | `final` does not turn a method call into a constant | Use `if/else` or `Map` lookup when values are runtime |
| Two cases with different variable names do not collide | The compiler evaluates the **computed constant value** | Check for duplicates after literal/constant concatenation |
| `switch` uses `==` so `new String("X")` will not match | Strings are compared by content via `String.equals` | Do not rely on interning/object identity |
| `default` will handle `null` too | Without `case null`, `null` causes an NPE | Null guard or Java 21+ `case null` |
| Missing `break` only skips later code | `case:` syntax can **fall-through** | `break`/`return`/`throw` or switch to `->` |
| `default` running means no case matched | With fall-through, `default` can run after a matched case | Trace control flow from the selected label |
| Label `case "save"` matches `"SAVE"` | String matching is case-sensitive | Normalize intentionally or write separate labels |
| Having `default` makes a Java 17 switch expression null-safe | `default` does not catch null | Guard against null before entering the switch |
| `case null` syntax has existed since Java 7 | Supported starting in Java 21 | Specify `--release` and minimum JDK explicitly |

## 9. Self-check questions

**Question 1.** Are two labels `case "A" + "B":` and `case "AB":` valid in the same switch?  
**Answer:** No. Both evaluate to the string constant `"AB"`, creating a duplicate case label at compile time.

**Question 2.** Can `final String MODE = System.getProperty("mode");` be used as `case MODE:`?  
**Answer:** No. The variable is final, but its initializer is a method call, whose value is known only at runtime.

**Question 3.** Does `switch (new String("OK"))` match `case "OK":`?  
**Answer:** Yes. `String` is matched by content rather than by reference.

**Question 4.** In `case "OPEN": print("open"); default: print("fallback");`, can the selector `"OPEN"` print both?  
**Answer:** Yes, if there is no `break`/`return`/`throw` after the `"OPEN"` branch. That is fall-through, not `default` matching `"OPEN"`.

**Question 5.** Does `default` handle `null` in Java 17?  
**Answer:** No. Use a null guard; `case null` is syntax from Java 21+.

**Question 6.** Is a `switch expression` with only `case "YES" -> true;` and no `default` valid for an arbitrary `String` selector?  
**Answer:** No. Switch expressions must be exhaustive; one constant does not cover every string. Add `default` or redesign the branch set appropriately.

## Official Documentation

- [Oracle — Strings in switch Statements, Java SE 7](https://docs.oracle.com/javase/7/docs/technotes/guides/language/strings-switch.html): evidence of the **origin** of using `String` as a selector.
- [Java SE 25 JLS §14.11 — switch Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11): current contract on `case` labels, `default`, duplicate labels, and branch selection.
- [JLS §15.29 — Constant Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.29): which expressions qualify as string constants in `case` labels.
- [JLS §15.28 — switch Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28): exhaustiveness and how expressions return results.
- [Java SE 25 — Pattern Matching for switch, Null case Labels](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-switch.html): current rules for `case null` and the Java 21 support boundary.

**Takeaway when writing code today:** string `case` labels must be **compile-time constants**; `default` handles **unmatched values**, does not automatically catch `null`, and does not prevent fall-through in colon syntax. Choose the `switch` style and null-handling approach suited to the **lowest Java version your project supports**.