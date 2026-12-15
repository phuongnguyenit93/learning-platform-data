# Handling `null` and Unrecognized Data When Using `switch` with `String` in Java

## 1. Lesson objectives

When using `switch` to process commands, states, or message types as `String`, incoming data may be valid, `null`, empty, whitespace-only, or hold a value outside the supported list. A program must **distinguish those cases** before deciding an action. Accidentally running a default command or throwing an unexpected `NullPointerException` are both signs of unclear input handling.

After this lesson, you will know how to:

- Distinguish `null`, the empty string `""`, blank strings, the literal string `"null"`, and unrecognized strings.
- Understand accurately how `switch` matches `String` and the roles of `case` and `default`.
- Choose between two ways to handle `null`: checking at the input boundary or using `case null` from **Java 21**.
- Decide when to normalize case and whitespace and when to match verbatim.
- Return meaningful results for invalid data rather than accidentally executing another action.

**Version scope:** `switch` has accepted `String` since **Java 7** and remains useful in modern Java; `case null` syntax became a standard feature in **Java 21** (JEP 441). The runnable example below uses a **JDK supporting `--release 21`**; no legacy Java 7, outdated libraries, or preview mode are needed.

## 2. Classifying data before branching

Imagine a program receiving a text command: `"start"`, `"stop"`, or `"status"`. The following inputs have different meanings:

| Input | Possible Meaning | Suggested Handling in Example |
| --- | --- | --- |
| `"start"` | Valid command | `START` |
| `"stop"` | Valid command | `STOP` |
| `"status"` | Valid command | `STATUS` |
| `null` | No string object; e.g., input field is absent | `MISSING` |
| `""` | String exists but contains zero characters | `EMPTY` |
| `"   "` | String exists but contains only whitespace | `EMPTY` if policy allows trimming whitespace |
| `"pause"` | Data is present, but command is not yet supported | `UNKNOWN` |
| `"START"` | Differs in case from `"start"` | Valid only if rules allow normalization |
| `"null"` | Four letters `n`, `u`, `l`, `l` | A normal string; not the `null` value |

Those are the **example's input-handling rules**, not automatic rules established by `switch`. Real applications may further distinguish "field not sent", "sent `null`", and "sent empty string" at the request validation layer; this information can be lost if everything has already been collapsed into a single `String` variable.

Note: `null` is not an empty string. A `String` object can contain zero characters, whereas a `null` reference points to no object at all. Do not call `raw.strip()`, `raw.isEmpty()`, or other methods before handling `raw == null`.

## 3. How does `switch` with `String` actually match?

For a valid string, `case` matches **string content**, case-sensitively. Two distinct `String` objects with identical content are still routed to the same branch; this does not depend on whether the strings are interned.

~~~java
String command = new String("start");

switch (command) {
    case "start" -> System.out.println("Received START");
    default -> System.out.println("Unsupported command");
}
~~~

The snippet above only illustrates the mechanism and can be placed inside a method; it is not a standalone program file. The output when running the snippet is `Received START`. `switch` does not strip whitespace automatically, does not turn `"START"` into `"start"`, and does not automatically recognize aliases like `"run"`.

String `case` labels must be **compile-time constants** (`"start"` or a `static final String` initialized with a valid constant expression). You cannot place a runtime-varying `String` variable after `case`. If configuration values or the command list can change at runtime, mapping with a `Map` or a dedicated processor may be more suitable.

`default` is for **values that match none of the `case` labels**, such as `"pause"`. The easiest mistake to make: `default` **does not catch `null` automatically**. Without a valid `case null` branch, a `switch` on a `null` reference throws `NullPointerException` before selecting `default`.

The arrow syntax `case "start" -> ...` prevents each branch from accidentally falling through into the next branch; when returning a result is needed, a `switch` **expression** fits very well. With selector type `String`, a `switch` expression must have a branch covering unrecognized values, usually `default`.

## 4. Two current approaches for handling `null`

### Option A: check `null` before `switch`

This is clear and works even when the target Java level lacks `case null`:

~~~java
static String classify(String command) {
    if (command == null) {
        return "MISSING";
    }
    return switch (command) {
        case "start" -> "START";
        case "stop" -> "STOP";
        case "status" -> "STATUS";
        default -> "UNKNOWN";
    };
}
~~~

This is an **illustrative method** and must be placed inside a suitable Java class to run. After the `null` check, the program guarantees a non-null selector. It intentionally matches verbatim: `"START"`, `" status "`, `""`, and `"pause"` all enter `default`. If you need to distinguish empty strings from unsupported commands, check for empty strings before `switch`.

### Option B: declare `case null` directly (Java 21 and later)

~~~java
static String classifyExact(String command) {
    return switch (command) {
        case null -> "MISSING";
        case "start" -> "START";
        case "stop" -> "STOP";
        case "status" -> "STATUS";
        default -> "UNKNOWN";
    };
}
~~~

This illustrative method compiles with `javac --release 21` and **does not need `--enable-preview`**. When the selector is `null`, `case null` runs. When the string differs from all valid commands, `default` runs. Those are two branches with distinct purposes.

**Version boundary:** Having `switch` on `String` since Java 7 **does not mean** having `case null` since Java 7. If a project targets a language level earlier than Java 21, use an external `null` check as in Option A. Do not copy `case null` into code compiled with `--release 17` expecting that syntax to be supported as a standard Java 17 feature.

## 5. Complete example: controlled normalization, distinguishing invalid inputs

The following example illustrates **two different processing policies**. `normalizeAndRoute` accepts surrounding whitespace and case differences per the lesson's rules. `exactRoute` keeps content intact to prove that `switch` inherently distinguishes each string precisely.

Create the file `src/main/java/demo/StringCommandExample.java` in the example directory:

~~~java
package demo;

import java.util.Locale;

public final class StringCommandExample {
    private StringCommandExample() {
    }

    enum Decision {
        START, STOP, STATUS, MISSING, EMPTY, UNKNOWN
    }

    static Decision normalizeAndRoute(String raw) {
        if (raw == null) {
            return Decision.MISSING;
        }
        String command = raw.strip().toLowerCase(Locale.ROOT);
        if (command.isEmpty()) {
            return Decision.EMPTY;
        }
        return switch (command) {
            case "start" -> Decision.START;
            case "stop" -> Decision.STOP;
            case "status" -> Decision.STATUS;
            default -> Decision.UNKNOWN;
        };
    }

    static Decision exactRoute(String raw) {
        return switch (raw) {
            case null -> Decision.MISSING;
            case "start" -> Decision.START;
            case "stop" -> Decision.STOP;
            case "status" -> Decision.STATUS;
            default -> Decision.UNKNOWN;
        };
    }

    public static void main(String[] args) {
        String[] requests = {null, "start", " STATUS ", "stop", "pause", "", "null"};
        for (String request : requests) {
            String display = request == null ? "<null>" : "\"" + request + "\"";
            System.out.println(display + " => " + normalizeAndRoute(request));
        }
        System.out.println("exact null => " + exactRoute(null));
        System.out.println("exact STATUS => " + exactRoute("STATUS"));
        System.out.println("exact start => " + exactRoute("start"));
    }
}
~~~

From the directory containing `src/`, run using a JDK whose compiler supports Java 21:

~~~sh
javac --release 21 -encoding UTF-8 -d out src/main/java/demo/StringCommandExample.java
java -cp out demo.StringCommandExample
~~~

Exact stdout output:

~~~text
<null> => MISSING
"start" => START
" STATUS " => STATUS
"stop" => STOP
"pause" => UNKNOWN
"" => EMPTY
"null" => UNKNOWN
exact null => MISSING
exact STATUS => UNKNOWN
exact start => START
~~~

**Step-by-step analysis:**

1. `normalizeAndRoute(null)` returns `MISSING` right at the start. No methods are called on `null`.
2. `raw.strip()` (an API available since Java 11) removes leading/trailing whitespace characters per Java's definition; `toLowerCase(Locale.ROOT)` converts case using a neutral locale for internal command data. Thus `" STATUS "` becomes `"status"` and is accepted.
3. After normalization, `isEmpty()` distinguishes blank strings from strings outside the allowed list: `""` becomes `EMPTY`, while `"pause"` becomes `UNKNOWN`.
4. The `switch` expression returns a `Decision` constant directly; `default` performs no action, only returning `UNKNOWN`.
5. In `exactRoute`, `case null` guards a null selector; `"STATUS"` does not equal `"status"`, so the result is `UNKNOWN`.
6. `"null"` consists of four characters, completely distinct from the `null` reference. This lesson does not treat a special text string as a missing-data signal.

**Note:** `Decision` here is an illustrative result type so the program runs standalone. In larger applications, you can use a dedicated parsing result type (such as a success result carrying `Command` or an error with a specific code) so allowed commands are not mixed with input errors.

## 6. When to normalize, when to preserve verbatim?

### 6.1. Normalize when the input interface explicitly allows it

For free-form user commands, you may accept `" START "` as `"start"` for convenience. When doing so, document explicit **input rules**: whether leading/trailing whitespace is stripped, whether matching is case-sensitive, and whether aliases are accepted.

- Use `strip()` if removing Java-recognized whitespace characters at both ends is acceptable; `strip()` does not remove every invisible character under all Unicode definitions.
- Use `toLowerCase(Locale.ROOT)` for technical tokens independent of UI language; avoid letting server locale rules alter matching behavior.
- Do not automatically delete **internal** whitespace or alter characters unless specified by the protocol. `"st art"` is not `"start"`.
- If overly long inputs must be blocked, enforce an appropriate length limit before expensive normalization or parsing work.

### 6.2. Do not normalize unconditionally

For access codes, keys, security tokens, signatures, case-sensitive identifiers, configuration values with strict syntax, or protocol data fields, a `strip()` or `toLowerCase(...)` call can **change meaning**. Keep the text intact and match according to the system specification.

If the application must accept multiple spellings, build an explicit mapping table and test each form; never implicitly assume that two visually similar forms are always Unicode-equivalent or business-equivalent.

## 7. Policy for unrecognized data

`default` only indicates that no `case` matched; **what action** to take upon encountering an unrecognized command is a design decision.

| Context | Appropriate Response | Reason |
| --- | --- | --- |
| Required input that is `null` | Report missing-data error | Helps distinguish missing data from invalid values |
| Empty or blank string | Report blank-input error per interface rules | Sender can fix specifically |
| Unknown value, such as `"pause"` | Return `UNKNOWN` / validation error, log safely | Avoids picking an unrelated command |
| Optional field with a clearly specified default | Apply default **only** where permitted | Does not silently turn an invalid value into a valid one |
| Command affecting permissions, data mutation, or sensitive work | Reject unrecognized commands | Does not open behavior outside the allowlist |

In HTTP APIs, the validation layer can map missing or invalid inputs to client error responses (typically the `4xx` range per API contract), while the dispatcher works only with validated commands. Never let `default` invoke an "allow" branch, create resources, or run an arbitrary command.

If logging is needed, record an **error classification code** or controlled value; do not dump sensitive raw input directly into logs just for debugging. For a fixed command list, `enum` is often appropriate after parsing so business logic does not have to keep matching arbitrary strings.

## 8. Common pitfalls and fixes

| Error | What Happens | Fix |
| --- | --- | --- |
| Thinking `default` catches every case, including `null` | Can throw `NullPointerException` when selector is null | Check `null` beforehand or use `case null` on Java 21+ |
| Calling `raw.strip()` before `raw == null` | Throws `NullPointerException` right at normalization | Check reference before invoking methods |
| Writing `case "start"` and expecting `"START"` to match | Does not match due to case sensitivity | Define case-sensitivity policy; normalize if permitted |
| Merging `null`, `""`, and unknown values into one default | Cannot report accurate errors, hard to troubleshoot | Distinguish `MISSING`, `EMPTY`, and `UNKNOWN` |
| Letting `default` run a privileged action by default | Unknown input can trigger dangerous side effects | Return an error or reject; execute only recognized commands |
| Copying `case null` into `--release 17` | Syntax is not yet a standard Java 17 feature | Choose `--release 21` or check `null` externally |
| Normalizing every incoming String | Can alter case-sensitive tokens/identifiers | Normalize only when the input spec allows it |
| Using `==` to compare two `String` values manually | Compares references, not content | Use `equals`/`Objects.equals` for manual comparisons; `switch` on `String` already matches content |
| Omitting `default` from a `String` `switch` expression | Fails to cover all possible values | Add `default` and define unrecognized-input error clearly |

For manual comparison alternatives, `"start".equals(raw)` is a `null`-safe way to compare content; `raw.equals("start")` is unsafe if `raw` can be null. This is useful for just one or two values; when there are many commands, `switch` is clearer if the case list is fixed.

## 9. Self-practice and comprehension check

**Exercise 1.** What does `exactRoute` in the example return for `null`, `"start"`, `"START"`, and `"pause"`?

**Answer:** `MISSING`, `START`, `UNKNOWN`, `UNKNOWN` respectively. `case null` handles missing data; `default` handles non-null strings that do not match.

**Exercise 2.** What does `normalizeAndRoute` return for `"  stop  "`, `"   "`, and `"unknown"`?

**Answer:** `STOP`, `EMPTY`, `UNKNOWN`. This result depends on the normalization rules declared in the method.

**Exercise 3.** Why does having only `default -> "UNKNOWN"` not guarantee safety for a `null` selector?

**Answer:** `default` is for values matching no `case` label. If the selector is null and there is no branch for null, `switch` throws `NullPointerException`.

**Exercise 4.** A protocol defines `"Start"` and `"start"` as two distinct codes. Should you call `toLowerCase(Locale.ROOT)` before `switch`?

**Answer:** No; doing so loses the distinction defined by the protocol. Keep the data intact and write exact branches.

**Exercise 5.** A program plans to run `START` in the `default` branch so users "do not have to remember commands". What is the risk?

**Answer:** Any typo, unknown string, or corrupted input could accidentally trigger `START`. Apply a default value only when explicitly permitted by the input contract; unrecognized commands should be rejected or report an error.

## 10. Implementation checklist

- [ ] Determine whether `null` means "absent" and whether empty strings must be distinguished.
- [ ] Ensure `null` is handled before calling string methods or use `case null` at an appropriate Java level.
- [ ] Provide `default` for out-of-list data without silently turning invalid input into a side-effecting action.
- [ ] Define whitespace, casing, and alias policies before normalizing; do not alter data when the spec requires verbatim matching.
- [ ] Return meaningful results and keep business execution after recognition/validation.
- [ ] Test at least: `null`, `""`, blank string, valid values, different case, unrecognized values, and the literal string `"null"`.
- [ ] Pick the target Java level and compile for real; verify actual stdout rather than only predicting.

**Official documentation:** [Java SE 21 Language Specification — `switch` statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11), [`switch` expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28), and [JEP 441 — Pattern Matching for `switch`](https://openjdk.org/jeps/441). These documents confirm `case null` starting in Java 21, while the lesson's examples use APIs and syntax supported today.