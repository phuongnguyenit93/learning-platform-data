# Normalizing Input Strings Before Branching with `switch` on `String`

## 1. The problem: one command, many ways to write it

Suppose an application receives a command from keyboard input, command-line arguments, or an HTTP request. Users might send:

```text
"start"
"START"
" Start "
"  start  "
"run"
```

If business rules allow case insensitivity, trimming leading/trailing whitespace, and accepting `run` as an alias for `start`, those values need to enter **the same processing branch**. However, switching on a `String` does not perform any normalization step automatically.

Since Java 7, `String` can be used as the selector expression of a `switch`. This mechanism **remains valid in modern Java**. Matching a `case` label is based on string content with case sensitivity; in comparison semantics it corresponds to `String.equals`, not object address comparison with `==`.

```java
String command = " START ";

switch (command) {
    case "start":
        System.out.println("Start");
        break;
    default:
        System.out.println("Unrecognized");
}
```

Here the program prints `Unrecognized` because `" START "` differs from `"start"`. **Normalizing input strings before branching** means turning raw input into a matching key according to *defined rules*, and only then passing that key into `switch`.

The learning goals of this lesson are knowing **what to normalize**, **where to place the normalization step**, **how to handle `null` and Unicode**, and **how to avoid turning invalid input into a different command**. Normalization is not synonymous with arbitrarily stripping out arbitrary differences.

## 2. Normalization pipeline according to the input contract

For a case-insensitive control command set, a sensible pipeline in modern Java is:

```text
Input value
     |
     v
Check null / size bounds
     |
     v
Strip leading/trailing whitespace (strip)
     |
     v
Stable case conversion (Locale.ROOT)
     |
     v
Normalize Unicode to NFC if needed
     |
     v
Check empty string / valid format
     |
     v
switch on normalized key
     |
     +--> valid branch / documented alias
     |
     +--> default: unsupported value
```

Not every system needs all steps. Define the **input rules first**, for example: "accept `START`, `Start`, or ` start ` as `start`; disallow internal whitespace; do not strip Vietnamese diacritics automatically". Then implement exactly that rule.

For simple ASCII commands like `start` and `stop`, the three key operations are usually checking `null`, calling `strip()`, and calling `toLowerCase(Locale.ROOT)`. If the key set contains accented Unicode letters, normalizing to Unicode `NFC` avoids cases where visually identical strings are stored as different code sequences.

**Always distinguish** raw data (`raw input`) from the matching key (`normalized key`). You can keep the raw data for display or error diagnostics; only use the normalized key for branching per contract.

## 3. Handling `null` before passing a `String` into `switch`

In classic `switch` syntax accepting `String`, if the selector expression is `null`, Java throws `NullPointerException`. Method calls such as `raw.strip()` will also throw if `raw == null`.

```java
// raw may be null
if (raw == null) {
    return "MISSING";
}
String key = raw.strip().toLowerCase(java.util.Locale.ROOT);

switch (key) {
    case "start":
        return "START";
    default:
        return "UNKNOWN";
}
```

The snippet above only illustrates the **body of a method returning `String`**, not a standalone runnable program. It enforces a clear policy: `null` means missing input. If business rules require reporting an error instead of returning a status, you can throw `IllegalArgumentException` or return an error object per the API contract.

Avoid using `String.valueOf(raw)` as an unconditional "null fix": when `raw == null`, that method produces the literal string `"null"`, which could accidentally be treated as a real command. Likewise, do not automatically turn `null` into an empty string if the system needs to distinguish **missing field** from **present but blank field**.

## 4. `strip()`, `trim()`, and whitespace: choosing by requirements

Two common methods for handling leading/trailing whitespace are:

- `String.strip()` (Java 11+): removes leading/trailing characters recognized by `Character.isWhitespace`. Suitable for most Unicode text inputs in modern Java.
- `String.trim()`: removes leading/trailing characters with code point at most U+0020, such as ASCII spaces and many control characters. `trim()` is still supported, but is **not equivalent** to handling all Unicode whitespace.

Example:

```java
String raw = "  START  ";
String stripped = raw.strip(); // "START"
String trimmed = raw.trim();   // "START"
```

Both methods return a **new string**; `String` is immutable, so `raw` is not modified. Therefore, you must assign the result:

```java
String raw = "  START  ";
raw.strip();                     // Does not modify variable raw
String key = raw.strip();        // key is now "START"
```

**Important limitation:** `strip()` does not mean "remove every character that renders like a space". Certain non-breaking spaces (e.g. U+00A0), special spaces, and invisible characters are not necessarily recognized by `Character.isWhitespace`. If a protocol input permits only ASCII characters, the right approach may be to **reject other characters** instead of trying to strip everything out.

In particular, `strip()` does not remove whitespace **in the middle** of a command:

```java
"st art".strip() // remains "st art"
```

Do not apply `replace(" ", "")` by default, because two distinct commands might get merged into one. Similarly, only collapse multiple internal spaces into a single space if **the input grammar allows** those spellings to be equivalent.

On Java 7, `strip()` did not exist; `trim()` can still be used in code that must compile with an older JDK. In Java 17+ today, base your decision on **input data characteristics**, rather than picking `trim()` purely out of historical examples.

## 5. Stable case conversion with `Locale.ROOT`

`switch` distinguishes `"start"` from `"START"`. If the command set is defined as **case-insensitive**, you can normalize to lowercase:

```java
import java.util.Locale;

// Inside a method:
String key = raw.strip().toLowerCase(Locale.ROOT);
```

`Locale.ROOT` is a neutral locale, suitable for **control keys, protocol identifiers, and machine commands** that require consistent behavior across servers. Calling `toLowerCase()` with no arguments uses the environment's default locale; casing rules can vary by language. For example, Turkish has special rules for `I` and `i`, causing command matching to vary across machines.

Conversely, if you are processing **natural-language words of a specific language**, you may need the locale corresponding to that language. `Locale.ROOT` is not a "convert all Unicode into a single case-insensitive form" operation in every context; case mapping and full *Unicode case folding* are distinct concepts.

Furthermore, **not every string should be made case-insensitive**. Access codes, passwords, tokens, case-sensitive IDs, signatures, and certain resource names must be preserved verbatim or verified under dedicated rules. Normalizing control commands does not authorize normalizing those values.

To keep branches easy to understand, write `case` labels in the **same canonical form**:

```java
String key = raw.strip().toLowerCase(Locale.ROOT);

switch (key) {
    case "start":           // Correct: label in lowercase
        return "START";
    case "stop":
        return "STOP";
    default:
        return "UNKNOWN";
}
```

`case "START":` after converting `key` to lowercase will generally never match. A `case` label must be a valid compile-time constant expression of type `String`; you cannot arbitrarily write `case someVariable:` or `case "START".toLowerCase(Locale.ROOT):`.

## 6. Unicode: visually identical strings may not share the same characters

In Unicode, an accented letter can be represented by multiple code sequences. For example, the character `é` can be:

- A single code point: `U+00E9`.
- The letter `e` (`U+0065`) followed by the combining acute accent `U+0301`.

The two forms can look nearly identical, yet `String.equals` can return `false`. If the command set actually includes accented characters, you can normalize to canonical form `NFC` before branching:

```java
import java.text.Normalizer;
import java.util.Locale;

// Inside a method, after checking raw != null:
String key = Normalizer.normalize(
        raw.strip().toLowerCase(Locale.ROOT),
        Normalizer.Form.NFC
);
```

**NFC** merges canonically equivalent Unicode representations into one canonical form whenever possible. This lets the label `case "café":` match input written as `"cafe\u0301"` after normalization. This example does not require removing accents.

Do not blindly apply `NFKC` (compatibility normalization) or strip all accents. `NFKC` can also turn compatibility characters such as certain fullwidth letters or presentation symbols into other forms; that can be helpful in some products, yet can also erase meaningful distinctions. Stripping accents turns `"má"` and `"ma"` into the same key, which Vietnamese business logic may not want.

NFC **does not guarantee** that strings that look alike to the human eye will be treated as the same key; for example, homoglyphs across different scripts can still differ. If you only accept a fixed ASCII command set, consider **restricting input syntax** and matching against an allowed command list rather than trying to handle all Unicode edge cases.

## 7. Complete example: normalize once, branch once

The following Java 17+ program demonstrates a concrete policy:

1. `null` returns status `MISSING`, without causing an error in `switch`.
2. Recognized leading/trailing whitespace is removed using `strip()`.
3. Lowercased with `Locale.ROOT` so different machines remain consistent.
4. Unicode normalized to `NFC` so the command `café` accepts both equivalent encodings.
5. Empty string after normalization returns `EMPTY`.
6. Commands `start` or `run` enter the start branch; `stop` or `quit` enter the stop branch.
7. Other strings, including `"st art"` with internal whitespace, go to `default`.

Create the file **`InputNormalizationDemo.java`**:

```java
import java.text.Normalizer;
import java.util.Locale;

public class InputNormalizationDemo {

    public static String route(String raw) {
        if (raw == null) {
            return "MISSING";
        }

        String key = Normalizer.normalize(
                raw.strip().toLowerCase(Locale.ROOT),
                Normalizer.Form.NFC
        );

        if (key.isEmpty()) {
            return "EMPTY";
        }

        switch (key) {
            case "start":
            case "run":
                return "START";

            case "stop":
            case "quit":
                return "STOP";

            case "café":
                return "CAFE";

            default:
                return "UNKNOWN";
        }
    }

    public static void main(String[] args) {
        System.out.println(route("  START  "));
        System.out.println(route("Run"));
        System.out.println(route(" STOP "));
        System.out.println(route(" CAFE\u0301 "));
        System.out.println(route("st art"));
        System.out.println(route(""));
        System.out.println(route(" \t "));
        System.out.println(route(null));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 InputNormalizationDemo.java
java InputNormalizationDemo
```

Exact output:

```text
START
START
STOP
CAFE
UNKNOWN
EMPTY
EMPTY
MISSING
```

In the fourth case, `"CAFE\u0301"` contains the letter `E` and a combining acute accent. After `toLowerCase(Locale.ROOT)` and `Normalizer.Form.NFC`, it matches the `"café"` label. The program uses classic `switch` with `case` branches and `return`, so **no `break` is needed**: each branch returns a result immediately and exits the method, without falling through into the next branch.

This uses `switch` with `String` available since Java 7, combined with normalization APIs that remain appropriate in modern Java. `strip()` appeared in Java 11; therefore **this complete program runs on Java 17+, and does not compile verbatim under JDK 7**.

## 8. Normalization, validation, and branching are three distinct responsibilities

Normalization only resolves **differences permitted to be treated as equivalent**. It does not replace input validation or permission checks:

- **Normalization:** `" START "` becomes `"start"` if trimming whitespace and ignoring case are allowed.
- **Validation:** only allow keys in the set `start`, `run`, `stop`, `quit`, `café`; length, allowed characters, and format can be checked prior to processing.
- **Branching:** `switch` selects behavior based on the validated key.
- **Authorization if applicable:** the system must separately verify whether the user is permitted to execute that action; matching a `case` does not grant execution permission.

In particular, **do not automatically replace unrecognized characters with an empty string** to "salvage" an input value. Doing so can turn two distinct commands into the same key. If input has internal spaces not permitted by the contract, returning `UNKNOWN` or a validation error is more accurate.

For untrusted data that could be very long, bound the size before more expensive operations such as case conversion, Unicode normalization, or regular expressions. Limits should reflect protocol and product characteristics; never assume every command may be arbitrarily long. Log errors at an appropriate level and avoid exposing sensitive data in logs.

For commands configured with aliases, you can build **an alias-to-canonical-command mapping** before `switch`. When the command count is small and fixed, consecutive `case` labels as shown are easy to understand. When rules are dynamic or there are many aliases, an intermediate `Map<String, Command>` or `enum` may be easier to maintain; still apply the same normalization policy to lookup keys.

## 9. Common errors and fixes

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| `"START"` misses `case "start"` | `switch` is case-sensitive | If allowed by contract, use `toLowerCase(Locale.ROOT)` |
| `" start "` falls into `default` | Leading/trailing whitespace differs from label | Use `strip()` before `switch` |
| Calling `raw.strip()` when `raw == null` | `null` reference | Handle `null` before any operations |
| Whitespace-only string enters unknown branch | Value not checked after `strip()` | Use `key.isEmpty()` or check `EMPTY` explicitly |
| `"café"` does not match visually identical string | Unicode has composed/decomposed forms | Use `Normalizer.Form.NFC` if contract requires it |
| Input behaves differently across machines | Using `toLowerCase()` dependent on default locale | Choose `Locale.ROOT` for technical keys |
| Calling `strip()` while `switch` still uses `raw` | `String` is immutable; result was not saved | Assign to `key` and `switch (key)` |
| Adding many `case` labels after normalization with duplicate meaning | Many branches hard to manage, duplicate labels fail compilation | Normalize once, organize aliases toward shared behavior |
| Stripping all accents/whitespace without a requirement | Two differently meant values collapse into one | Perform only transformations recognized by the contract |
| Using `==` to check strings outside `switch` | `==` compares references | Use `equals` or convert to a key then `switch` |
| Believing `strip()` removes every invisible character | Some characters are not in `Character.isWhitespace` | Validate accepted characters against the input spec |
| Normalizing passwords, tokens, or case-sensitive IDs | Alters data with authentication significance | Keep separate rules; preserve verbatim or match exactly |

**Priority:** do not start with the "most aggressive cleanup", but rather by listing valid inputs, allowed variants, and responses for invalid inputs. That ensures the normalization step supports `switch` without silently altering data meaning.

## 10. Exercises and answers

**Exercise 1.** An application treats `" YES "` and `"yes"` as equivalent. Write an expression producing a stable key before `switch` on Java 17+, assuming `raw` has already been checked non-`null`.

**Exercise 2.** Using `InputNormalizationDemo` above, predict the output of `route(" St Art ")`, `route("start now")`, and `route(null)`.

**Exercise 3.** Pass `"café"` (precomposed character) and `"cafe\u0301"` (`e` + combining acute accent) into `String.equals` before normalizing. Are they guaranteed to be equal? What approach makes them match if the contract considers them equivalent?

**Exercise 4.** Why should you not lowercase `"apiKeyAbC"` just to compare against `"apikeyabc"`? Why should `"s t a r t"` not automatically become `"start"`?

**Answers:**

1. `String key = raw.strip().toLowerCase(Locale.ROOT);`, with `import java.util.Locale;`. If the format has Unicode requiring canonical equivalence, add `Normalizer.normalize(key, Normalizer.Form.NFC)`.
2. `" St Art "` → `START`. `"start now"` → `UNKNOWN` because internal whitespace is not removed. `null` → `MISSING` before calling any method on the string.
3. Not guaranteed: the two strings can differ in their code-unit sequences. Normalize both to `Normalizer.Form.NFC` before comparing or branching if that matches the contract.
4. API keys can be case-sensitive; changing case can cause incorrect authentication. Spaces between letters may be a typo or differently meant data; deleting them automatically creates an equivalence rule the system has not authorized.

**Takeaway:** The reliable workflow is **define input contract → handle `null` → normalize only as permitted → validate → `switch` on canonical key → handle `default` explicitly**. Java 7 already supported `switch` with `String`; modern Java still uses that mechanism and adds APIs like `strip()` to express the normalization step more clearly.