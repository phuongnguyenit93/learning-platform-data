# Dispatching by String Value with `switch(String)` in Java

**Topic:** Java 7 — `switch with String`  
**Lesson:** Dispatching by String Value

In an application, we often receive a **string value** and decide the corresponding action: `"start"` to launch, `"pause"` to pause, `"stop"` to stop, or an operation name from the command line, a message, or an API request. **String dispatching** is the step of mapping an input value to **a processing branch with a clear contract**.

Since Java 7, `switch` accepts a `String` expression directly. This feature **remains supported in modern JDKs**; meanwhile, the newer `switch expression` syntax makes returning results concise and avoids fall-through bugs. This lesson uses examples that run on **JDK 17+**, distinguishes what was introduced in Java 7 from what was added later, and keeps only idioms that remain relevant.

## 1. When is string-based dispatching needed?

Consider a system with a finite set of commands:

| Input | Meaning | Dispatch Result |
| --- | --- | --- |
| `start` or `run` | Start processing | `RUNNING` |
| `pause` | Pause | `PAUSED` |
| `stop` | Terminate | `STOPPED` |
| Unsupported value | No corresponding command | Return error or `UNKNOWN` state |
| `null` / empty string | No valid command | Reject input according to contract |

The core idea is not the specific commands, but the rule: **each accepted value maps to a deterministic behavior**. The dispatching logic should be independent of side-effecting operations (writing to a database, making network calls, deleting files, etc.) so it can be tested without executing those operations.

Using `switch(String)` is appropriate for **a small, stable set of constants**: a few states, event types, CLI commands, or mode names. When conditions involve value ranges, prefixes, pattern-matching rules, regular expressions, or dynamically configured command sets, consider another tool; `switch` does not replace every kind of string check.

## 2. How does `switch(String)` work?

### 2.1. Syntax of the `switch` statement

`switch` evaluates the selector expression **once**, then looks for a `case` with a matching value. Since Java 7, that expression can be a `String`. The statement syntax remains valid on JDK 17+:

```java
switch (command) {
    case "start":
    case "run":
        result = "RUNNING";
        break;
    case "pause":
        result = "PAUSED";
        break;
    case "stop":
        result = "STOPPED";
        break;
    default:
        result = "UNKNOWN";
        break;
}
```

This is an **illustrative snippet**, assuming `command` and `result` are already declared. The two labels `"start"` and `"run"` enter the same processing block: there are no statements between them, so they represent **two aliases with the same behavior**.

**Distinguish three easily confused parts:**

- `case "start":` marks only the **entry point** of a branch; by itself, it does not force the program to exit the `switch`.
- `break;` exits the statement-form `switch`. If omitted, execution can continue into the branch below (**fall-through**), even if the value does not match the subsequent branch. Only use fall-through when intentionally grouping branches or when clearly explained.
- `default:` handles values that match no label. It is not syntactically required, but is usually needed in input dispatching to avoid returning an undefined result or using stale state.

If each branch can `return` directly from the method, `break` is unnecessary because `return` already ends the method. For logic that returns a result, this is one way to reduce the risk of forgetting `break`.

### 2.2. Matching by **value**, not by reference

Java matches the string content of `switch(String)` with semantics equivalent to `String.equals`, so two different `String` objects containing the same content still select the same branch. **You do not need and should not rely on string interning or `==` to determine the branch**.

Key points to remember:

1. Matching is **exact and case-sensitive**: `"START"` differs from `"start"`; `" start "` also differs from `"start"`.
2. A `case` label must be a **compile-time string constant** (a string literal or a valid constant expression of type `String`). You cannot write `case someVariable:` if that variable only receives its value at runtime.
3. Labels with duplicate content within the same `switch` are a compile-time error. The order in which branches are written is not a priority mechanism like the order of `if/else if` conditions.
4. `switch` on strings **does not automatically support** substring matching, prefix matching, regex, case conversion, or whitespace trimming.
5. If the selector expression is `null`, a traditional `switch(String)` throws `NullPointerException`. Check for `null` before dispatching, unless you are intentionally using null-handling syntax supported in newer Java versions.

How the compiler optimizes this may use `hashCode()` and verify with `equals()`; that is an **implementation detail**, not a contract for programmers to rely on. Two strings with the same hash must still be distinguished by content, as verified in the example in section 6.

## 3. Practical example: dispatching a command set

Create the file `CommandRouterDemo.java`:

```java
import java.util.Locale;

public class CommandRouterDemo {
    public static String dispatch(String rawCommand) {
        if (rawCommand == null) {
            return "ERROR: missing command";
        }

        String command = rawCommand.strip()
                .toLowerCase(Locale.ROOT);

        if (command.isEmpty()) {
            return "ERROR: empty command";
        }

        switch (command) {
            case "start":
            case "run":
                return "RUNNING";
            case "pause":
                return "PAUSED";
            case "stop":
                return "STOPPED";
            default:
                return "ERROR: unknown command";
        }
    }

    public static void main(String[] args) {
        System.out.println(dispatch(" RUN "));
        System.out.println(dispatch("pause"));
        System.out.println(dispatch("Stop"));
        System.out.println(dispatch("delete"));
        System.out.println(dispatch(" "));
        System.out.println(dispatch(null));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 CommandRouterDemo.java
java CommandRouterDemo
```

**Exact output:**

```text
RUNNING
PAUSED
STOPPED
ERROR: unknown command
ERROR: empty command
ERROR: missing command
```

The path of a command is defined explicitly:

1. **Missing-data check:** if `rawCommand == null`, return an error message before calling any method on the string. This preserves the contract without throwing an unexpected `NullPointerException`.
2. **Intentional normalization:** `strip()` removes leading and trailing whitespace according to Java's definition of whitespace; `toLowerCase(Locale.ROOT)` keeps machine command names independent of the server's default locale.
3. **Empty-string check after normalization:** `" "` is not considered a valid command.
4. **Dispatching:** `"start"` and `"run"` return the same result `"RUNNING"`; the three valid commands have deterministic results.
5. **Rejecting unknown values:** `"delete"` does not match, so it goes to `default`. It **does not accidentally become another command**.

**API versions:** the `switch(String)` syntax has been a feature since **Java 7**. The `String.strip()` method has existed since **Java 11**, chosen because it is usually the more appropriate way to handle whitespace on modern JDKs. If you actually have to compile with JDK 7, replace `strip()` with an API available in that version according to the input contract; this lesson intentionally prioritizes current Java environments.

An important design rule: treating `" START "` as `"start"` is an **application decision**, not an automatic feature of `switch`. For identifiers, access keys, signed values, case-sensitive control codes, or inputs requiring exact matching, do not arbitrarily strip whitespace or change case because doing so alters data semantics.

## 4. Two forms of `switch` that remain useful in modern Java

### 4.1. Statement: suitable for dispatching multiple actions

The `switch (value) { case "...": ... }` form presented above is a **statement**. If a branch performs an operation, you can organize the code as:

```java
switch (command) {
    case "start":
        startJob();
        break;
    case "stop":
        stopJob();
        break;
    default:
        reportUnknown(command);
        break;
}
```

This is **illustrative code**; the methods `startJob`, `stopJob`, and `reportUnknown` must be defined in a real application. The intent is to show that each branch performs a clear action. Place `break` to prevent falling through into the next branch.

### 4.2. `switch expression`: suitable for mapping a value to a result

Modern Java has **switch expressions** (standardized in Java 14) using `->` and returning a value. This syntax reduces boilerplate, has no implicit fall-through between arrow branches, and is often easier to inspect when simply mapping a string to a result.

Create the file `ModernSwitchDemo.java`:

```java
import java.util.Locale;

public class ModernSwitchDemo {
    static int priority(String raw) {
        if (raw == null) {
            return -1;
        }

        return switch (raw.strip().toLowerCase(Locale.ROOT)) {
            case "low" -> 1;
            case "normal", "medium" -> 2;
            case "high" -> 3;
            default -> -1;
        };
    }

    public static void main(String[] args) {
        System.out.println(priority(" LOW "));
        System.out.println(priority("medium"));
        System.out.println(priority("HIGH"));
        System.out.println(priority("urgent"));
        System.out.println(priority(null));
    }
}
```

```bash
javac -encoding UTF-8 ModernSwitchDemo.java
java ModernSwitchDemo
```

```text
1
2
3
-1
-1
```

This is **Java 17+** code, not syntax that runs on Java 7. The dispatching idea remains the same: selecting a branch by **String content**. Two labels for the same branch are separated by a comma (`case "normal", "medium"`), which is easier to read than two consecutive `case` statements.

Because this is an **expression** that must produce a value, Java checks branch exhaustiveness. With an open value set like `String`, `default` is the usual way to provide a value for unmatched cases. If a branch body is long, you can use a block `{ ... yield result; }` to return a value from the branch; do not use the old `break value` syntax in place of `yield`.

**Choosing between them:** use the traditional form when maintaining existing code or when logic directly executes several actions; prefer `switch expression` when writing new code on JDK 17+ and the task is truly mapping an input to a result. Both are supported options.

## 5. Defining a string normalization contract before dispatching

`switch` only decides the branch; **the normalization step decides which inputs are considered equivalent**. Document the policy explicitly in the API rather than scattering `trim`/`strip`/`toLowerCase` calls ad hoc.

### 5.1. Distinguishing three common policies

| Policy | Handling | Suitable Scenarios |
| --- | --- | --- |
| **Exact match** | Keep the string intact and `switch (raw)` after `null` check | Protocols, identifiers, case-sensitive command codes, or signed data. |
| **Trim boundary whitespace** | `raw.strip()` | User input where accidental extra whitespace is allowed. |
| **Case-insensitive by command convention** | `raw.strip().toLowerCase(Locale.ROOT)` | Command names/keywords with an application-defined value set. |

**No single normalization policy fits every case.** For a protocol where `"Start"` differs from `"start"`, changing case violates requirements. For user input where the system accepts both `"RUN"` and `"run"`, normalizing uniformly before `switch` avoids enumerating every variant.

### 5.2. Locale, Unicode, and text matching

- `toLowerCase()` **without a locale** relies on the runtime's default locale. For **technical commands with stable conventions**, use `toLowerCase(Locale.ROOT)` to reduce environment dependence. For natural language or proper names, case handling may require a specific locale and business rules.
- `strip()` has existed since Java 11 and relies on Java's definition of whitespace characters; it is not equivalent to removing **every Unicode character that looks like whitespace**. If input requires very specific Unicode rules, define and test the accepted character list.
- Two visually identical strings can have different Unicode encodings, such as a precomposed accented character versus a base character plus combining mark. `String.equals` and `switch(String)` **do not normalize Unicode automatically**. When business rules allow, you can normalize using `java.text.Normalizer` before comparing; however, never automatically alter identifiers or security-sensitive data.
- `equalsIgnoreCase` is useful in a single `if` condition, but `switch` has no `case-insensitive` mode. When designing an entire dispatcher, normalize once according to the chosen policy and compare labels written in the same canonical form.

**Input bounds:** if a string comes from an untrusted request, file, or message, check for null, length, allowed character set, and valid command list **before** executing actions. `default` must have a rejection or error-reporting policy and never silently pick a side-effecting operation.

## 6. Common pitfalls and how to verify them

### 6.1. Using `==` to compare strings

`==` on objects checks reference identity, not the content-equality contract. `switch(String)` selects branches by **content value**, including strings created at runtime; there is no need to force `intern()`.

### 6.2. Worrying that two strings with the same hash code will pick the wrong branch

Some strings have the same `hashCode()` but different content. Dispatching with `switch(String)` still distinguishes them accurately; the compiler guarantees **string-matching semantics**, regardless of implementation details. We can verify this directly using `"FB"` and `"Ea"`, a pair with colliding Java hash codes.

Create the file `CollisionDemo.java`:

```java
public class CollisionDemo {
    static String dispatch(String input) {
        if (input == null) {
            return "NONE";
        }

        switch (input) {
            case "FB":
                return "BRANCH_FB";
            case "Ea":
                return "BRANCH_EA";
            default:
                return "OTHER";
        }
    }

    public static void main(String[] args) {
        System.out.println("FB".hashCode() == "Ea".hashCode());
        System.out.println(dispatch(new String("FB")));
        System.out.println(dispatch(new String("Ea")));
    }
}
```

```bash
javac -encoding UTF-8 CollisionDemo.java
java CollisionDemo
```

```text
true
BRANCH_FB
BRANCH_EA
```

The program shows that hash collision **does not cause branch collision**, and `new String("FB")` still dispatches like a literal with the same content. This example only serves to verify semantics; an application does not need to explicitly construct `new String(...)` every time it processes a command.

### 6.3. Forgetting `break` or `null` handling

With a colon-style `switch` statement, a missing `break` is a very real source of bugs when branches perform different operations. Group branches only intentionally; use `return` when a method returns a result, or `->` on newer JDKs to avoid fall-through.

Check for `null` before using a traditional `switch(String)`. Java 21 supports `case null` in enhanced `switch` forms, but that syntax **is not compatible with standard Java 17**; using a `null` pre-check is portable across versions.

### 6.4. Believing `case` supports variables or dynamic conditions

The following is an **invalid idea in `switch(String)`**:

```java
// Does not compile if allowedCommand is only determined at runtime.
// case allowedCommand: ...
// case command.startsWith("start"): ...
```

This is an **illustration of invalid syntax in comments**. A `case` label for `String` must be a compile-time constant according to language rules, not the result of a dynamic check. When conditions like `startsWith` or `matches` are needed, use `if/else if` or a dedicated input parser before dispatching.

### 6.5. Letting `default` accidentally invoke a dangerous action

`default` means **no command matched**, not "an always-safe default operation". For example, an unknown command should never silently fall back to `"delete"`, `"approve"`, or elevated privileges. Represent invalid results explicitly: return an `UNKNOWN` type, `Optional.empty()`, or throw an exception appropriate to the API, letting the caller decide the response.

## 7. Designing an extensible and testable dispatcher

A well-structured dispatcher can be separated into three steps:

1. **Parse/validate:** accept the string and decide whether it is valid; apply the exact whitespace/case policy.
2. **Route:** map the valid value to a command type or action. This is where `switch` excels.
3. **Execute:** perform business actions, check permissions, and handle exceptions at the proper layer.

Example: an API receives the operation name `"download"`. The dispatcher may return the command code `DOWNLOAD`, but **download permissions must still be checked in the execution step**. Matching a `case` does not prove the caller is authorized to run that command. Do not mix authorization logic into case normalization or rely on branch labels as the sole protection mechanism.

### 7.1. Choosing `switch`, `if/else`, `enum`, or `Map`

| Tool | Use When | Watch Out For |
| --- | --- | --- |
| `switch(String)` | Constant command set, few branches, clear behavior per branch | Nulls, case sensitivity, `default`, statement fall-through |
| `switch expression` | New code on JDK 17+; mapping a string to a typed result | Must provide a value for unmatched cases |
| `if/else if` | Dynamic conditions, prefixes, value ranges, or other predicates | Condition order matters; avoid confusing overlapping expressions |
| `enum` | Fixed set of domain states/types used across multiple places in code | Parse external strings once; do not let arbitrary strings leak into domain core |
| `Map<String, Handler>` | Many independent handlers needing dynamic lookup/registration | Missing-handler handling, side effects, lifecycle, and clear authorization |

If the application has only 3–8 clear commands, `switch` is usually the easiest to understand. If the list grows to hundreds of commands and each has its own handler, you can move dispatch to a controlled registry. If logic varies by prefix or regular expression, parse first and then dispatch on the **parsed result** instead of forcing `switch` into inappropriate branches.

### 7.2. Defining consistent return values and errors

Avoid returning multiple "near-identical" strings like `"Unknown"`, `"UNKNOWN"`, and `"Invalid command"` that force callers to guess. In larger applications, consider result types like `enum CommandType`, `record DispatchResult` (Java 16+), or dedicated error types. When input is an external string, do not log full sensitive payloads in error logs; logs should reflect error categories and necessary metadata.

If a method only **classifies commands**, do not make network calls or delete data directly inside `switch`: tests for the classifier can verify outputs independently. When commands have side effects, place handlers in a later step and control error handling according to business logic.

## 8. Testing critical branches

A string dispatcher should be tested by **input equivalence classes** rather than just running happy-path cases:

| Test Case | Example Data | What Must Be Verified |
| --- | --- | --- |
| Valid branch | `"start"` | Correct result `RUNNING` |
| Alias | `"run"` | Same result as `"start"` |
| Different case if allowed | `"Stop"` | Normalized and selects the right branch |
| Boundary whitespace if allowed | `" RUN "` | Does not become `UNKNOWN` |
| Invalid | `"delete"` | Rejected without running other tasks |
| Empty/blank string | `""`, `" "` | Returns the right input error |
| `null` value | `null` | Does not throw an unexpected `NullPointerException` |
| New string with same content | `new String("stop")` | Selects the same branch as the literal |
| Different strings with colliding hash | `"FB"` and `"Ea"` | Does not select the wrong branch |
| Unicode/locale (if in contract) | Accented values or special characters | Normalized per policy, independent of machine locale |

You should test both the return value and **side effects**: unknown commands invoke no handlers, unauthorized callers are rejected even for valid command names, and data is not processed multiple times due to fall-through. Even with `switch expression`, testing the `default` branch remains necessary because developers might still define the wrong error-return policy.

## 9. Practice exercises

**Exercise 1 — Read-mode dispatcher:** write `static String mode(String raw)` accepting `"view"`, `"read"`, `"edit"` and returning `"READ_ONLY"` or `"READ_WRITE"`. Support `"view"`/`"read"` as aliases, normalize per a documented policy, and return errors for `null`, empty, and other commands. Implement with a `switch(String)` statement using `return` in each branch.

**Exercise 2 — Convert to switch expression:** rewrite Exercise 1 on JDK 17+, using `case "view", "read" ->`. Compare the number of places needing `break` and the clarity of `default`; verify identical results across the entire test suite.

**Exercise 3 — Avoid side effects:** add a fake handler (for example, a call counter) and ensure only valid commands increment the counter. Cases with `null` or unknown commands must not invoke any handler.

**Exercise 4 — Normalization policy:** write two versions: an exact-match dispatcher and one allowing `strip` and `Locale.ROOT`. Test `"RUN"`, `" run "`, and `"run"`; explain why the three strings differ under exact matching yet can become the same command under the second policy. Do not extend normalization to security keys or signed data.

**Exercise 5 — Colliding hash codes:** run `CollisionDemo` and explain why `"FB"` and `"Ea"` have the same hash yet enter two different branches. State the difference between `switch(String)` and comparison with `==`.

## 10. Takeaways

- **Java 7** enabled `switch` on `String`, a feature that remains valuable and supported today.
- `case` matches **exact String content**, is case-sensitive, and uses compile-time constant labels. It does not normalize input automatically.
- **Check `null`, empty strings, and out-of-set commands** before executing actions. Design `default` intentionally.
- When using the colon statement form, understand **fall-through** and end branches properly with `break`/`return`. On JDK 17+, `switch expression` with `->` is often suitable for value mapping.
- **Separate parse → route → execute** so the dispatcher is easy to test, easy to extend, and does not conflate valid command names with execution permissions.
- Choose `switch` when **the value set is finite and clear**; choose `if`/parsers or `Map`/`enum` when the nature of the dispatch requires other conditions or architecture.