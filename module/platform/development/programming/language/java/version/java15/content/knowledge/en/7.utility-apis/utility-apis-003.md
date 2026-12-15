# Distinguishing Empty Strings, Blank Strings, and Null in Java 15+

## Objectives

When handling inputs from forms, REST APIs, configuration files, databases, or Java objects, the three cases **`null`**, **empty string `""`**, and **whitespace-only (blank) string** usually carry different meanings. Confusing them can lead to `NullPointerException`, letting invalid data slip through, overwriting important values, or altering the semantics of an update request.

After this lesson, you will be able to:

1. Explain `null`, `isEmpty()`, and `isBlank()` accurately and distinguish their outcomes.
2. Safely check strings against `null` and classify values according to business requirements.
3. Recognize certain Unicode characters that **look like spaces but are not considered whitespace by `String.isBlank()`**.
4. Choose among `isEmpty()`, `isBlank()`, `strip()`, and `trim()` when validating or normalizing inputs.
5. Write compilable/runnable Java 15+ examples, predict stdout, and avoid common pitfalls.

All APIs presented here are actively supported in modern Java: `String.isEmpty()`, `String.isBlank()`, `String.strip()`, and `Character.isWhitespace()`. `isBlank()` and `strip()` have existed since Java 11, so they can be used directly in projects targeting Java 15 or newer; no external libraries or preview APIs are required.

## 1. Three Distinct States

| Java value | Meaning | `length()` | `isEmpty()` | `isBlank()` |
| --- | --- | ---: | --- | --- |
| `null` | Reference variable **does not point to a String object** | Cannot call | Cannot call | Cannot call |
| `""` | A String object with **0 UTF-16 code units** | 0 | `true` | `true` |
| `"   "` (3 spaces) | A String containing 3 whitespace characters | 3 | `false` | `true` |
| `"\t\n"` | A String containing tab and LF | 2 | `false` | `true` |
| `" Java "` | Contains letters, despite spaces on both ends | 6 | `false` | `false` |
| `"Java"` | Regular text content | 4 | `false` | `false` |

**`null` is not a special String of length 0.** It is the value of a reference variable when it points to no object. Therefore, `value.length()`, `value.isEmpty()`, `value.isBlank()`, or `value.strip()` all throw `NullPointerException` when `value == null`.

**An empty string is a valid String value:** `""` has length 0. Because there are no characters to check, `isBlank()` returns `true` for an empty string. Thus, the set of empty strings is a **subset** of blank strings:

- `isEmpty() == true` always implies `isBlank() == true` for any non-`null` String.
- `isBlank() == true` **does not** imply `isEmpty() == true`; `"   "` is a counterexample.
- `null` yields no boolean result from either method unless you handle `null` beforehand.

A String is considered **blank** when it is empty, or **every code point** in the string is determined to be whitespace according to `Character.isWhitespace(int)`. This is Java's API rule, which is **not synonymous** with "every character a human perceives as whitespace".

## 2. Essential Methods

### `String.isEmpty()`: No Characters at All

`value.isEmpty()` is equivalent to checking `value.length() == 0` for a **non-`null`** String. Use this method when the requirement is **zero character data**:

```java
"".isEmpty();        // true
" ".isEmpty();       // false
"\n".isEmpty();      // false
"Java".isEmpty();    // false
```

The lines above are **illustrative expressions**, not complete statements that can stand alone in a class. `isEmpty()` does not ignore spaces or control characters.

### `String.isBlank()`: No Content Characters per Java Whitespace Rules

`value.isBlank()` returns `true` if the String is empty **or** contains only code points recognized as whitespace by `Character.isWhitespace(int)`. For example:

```java
"".isBlank();        // true
"   ".isBlank();     // true
"\t\n".isBlank();    // true
" Java ".isBlank();  // false
```

This method is usually better suited than `isEmpty()` for validating required input fields, since users may type only spaces or tabs. However, it still must be called **after checking for `null`**.

### `String.strip()`: Removes Leading and Trailing Whitespace, Without Null Check

`strip()` returns a result with leading and trailing whitespace removed according to `Character.isWhitespace`. It does not modify the original String object because String is immutable. Related APIs are `stripLeading()` and `stripTrailing()`.

```java
"  Java  ".strip().equals("Java"); // true
"  ".strip().isEmpty();           // true
"".strip().isEmpty();             // true
```

For a non-`null` String, `value.isBlank()` and `value.strip().isEmpty()` give the same conclusion regarding whether the string is whitespace-only. If you only need the boolean condition, **use `isBlank()` directly** without allocating an extra stripped String.

### `String.trim()`: Differs from `strip()` in Character Scope

`trim()` removes leading and trailing characters whose UTF-16 code is **less than or equal to U+0020**. `strip()` uses `Character.isWhitespace`, so it handles **many** Unicode spaces that `trim()` does not remove, yet there are also characters in `trim()`'s range that `strip()` does not treat as whitespace (such as U+0000). Therefore, the two methods **are not completely interchangeable**.

For example: **EM SPACE U+2003** is whitespace according to `Character.isWhitespace`. For a String containing only EM SPACE:

- `isEmpty()` is `false`.
- `isBlank()` is `true`.
- `trim().isEmpty()` is `false` because `trim()` does not remove U+2003.
- `strip().isEmpty()` is `true`.

In new Java 15+ applications, choose `strip()` when you want to remove **whitespace according to Java rules**, and use `isBlank()` when you only need to know whether there is meaningful content. If a data protocol has its own rules for allowed characters, you must still validate against **that protocol's rules**.

## 3. Null-Safe Checking and Clearly Classifying Four Cases

Common pattern to check whether a String **has content**:

```java
String value = /* obtained from input */;
boolean hasText = value != null && !value.isBlank();
```

This is an **illustrative snippet**; the assignment line must be replaced with an actual value before compiling. The `&&` operator uses **short-circuit evaluation**: if `value != null` is `false`, Java **does not call** `value.isBlank()`, preventing a `NullPointerException`.

Avoid writing the reverse order:

```java
// Wrong if value can be null:
boolean wrong = !value.isBlank() && value != null;
```

If business logic needs to clearly distinguish **null**, **empty**, **blank-but-not-empty**, and **having non-whitespace characters**, classify them in order:

```java
static String classify(String value) {
    if (value == null) {
        return "NULL";
    }
    if (value.isEmpty()) {
        return "EMPTY";
    }
    if (value.isBlank()) {
        return "BLANK";
    }
    return "TEXT";
}
```

This is an **illustrative method** to be placed inside a class. The check order is critical: because `"".isBlank()` is `true`, checking `isBlank()` first would make the `EMPTY` branch unreachable.

**Do not use `==` to compare String contents.** For example, `new String("")` may be a different object from the literal `""`, even though both are empty:

```java
String text = new String("");
System.out.println(text == "");       // false: reference comparison
System.out.println(text.isEmpty());   // true: content check
System.out.println("".equals(text));  // true: value comparison
```

`"".equals(value)` is a **null-safe** emptiness check: if `value` is `null`, it returns `false`. However, it does not replace `isBlank()` when input can contain whitespace.

## 4. Complete Java 15+ Example: Six String Forms and Hard-to-See Unicode

Create the file **`EmptyBlankNullDemo.java`**:

```java
public class EmptyBlankNullDemo {
    private static String classify(String value) {
        if (value == null) {
            return "NULL";
        }
        if (value.isEmpty()) {
            return "EMPTY";
        }
        if (value.isBlank()) {
            return "BLANK";
        }
        return "TEXT";
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    private static void inspect(String name, String value) {
        if (value == null) {
            System.out.println(name
                    + " -> NULL, length=n/a, empty=n/a, blank=n/a");
            return;
        }
        System.out.println(name + " -> " + classify(value)
                + ", length=" + value.length()
                + ", empty=" + value.isEmpty()
                + ", blank=" + value.isBlank());
    }

    public static void main(String[] args) {
        String nbsp = String.valueOf((char) 0x00A0);
        String emSpace = String.valueOf((char) 0x2003);

        inspect("null", null);
        inspect("empty", "");
        inspect("spaces", "   ");
        inspect("tab+LF", "\t\n");
        inspect("text", "Java");
        inspect("NBSP", nbsp);
        inspect("EM SPACE", emSpace);

        System.out.println("hasText(null)=" + hasText(null));
        System.out.println("hasText(spaces)=" + hasText(" \t "));
        System.out.println("hasText(text)=" + hasText(" A "));
        System.out.println("trim keeps EM SPACE="
                + emSpace.trim().equals(emSpace));
        System.out.println("strip removes EM SPACE="
                + emSpace.strip().isEmpty());
    }
}
```

Use a modern JDK whose `javac` supports `--release 15` (such as JDK 21). In the directory containing the file, run:

```bash
javac --release 15 -encoding UTF-8 -d out EmptyBlankNullDemo.java
java -cp out EmptyBlankNullDemo
```

**Exact stdout:**

```text
null -> NULL, length=n/a, empty=n/a, blank=n/a
empty -> EMPTY, length=0, empty=true, blank=true
spaces -> BLANK, length=3, empty=false, blank=true
tab+LF -> BLANK, length=2, empty=false, blank=true
text -> TEXT, length=4, empty=false, blank=false
NBSP -> TEXT, length=1, empty=false, blank=false
EM SPACE -> BLANK, length=1, empty=false, blank=true
hasText(null)=false
hasText(spaces)=false
hasText(text)=true
trim keeps EM SPACE=true
strip removes EM SPACE=true
```

Explanation:

- For `null`, `inspect` returns before calling any `String` method.
- `""` has `length = 0`, and both `isEmpty` and `isBlank` are `true`.
- Three spaces and the tab + LF combination contain real characters, so `isEmpty` is `false` while `isBlank` is `true`.
- **NO-BREAK SPACE (NBSP, U+00A0)** may display as blank space, yet **`Character.isWhitespace` does not treat that character as whitespace** under the rule used by `String.isBlank()`; consequently, `NBSP` is classified as `TEXT`.
- **EM SPACE (U+2003)** is recognized by `Character.isWhitespace`; it is `BLANK`, removed by `strip()`, and preserved by `trim()`.
- `hasText` does not throw on `null` and returns `true` when the string contains at least one code point **that is not Java whitespace**.

The example intentionally constructs NBSP/EM SPACE using hex values `0x00A0` and `0x2003` to avoid embedding hard-to-see Unicode spaces directly in source code. Do not rely on terminal tab stops to infer character types; using `length()`, Unicode code points, and boolean results is far more reliable.

## 5. "Blank" Does Not Mean "Visually Appearing as Space"

According to `Character.isWhitespace(int)`, not every Unicode character with "space" in its name satisfies the condition. Common examples:

| Character | Unicode | `Character.isWhitespace` | `String.isBlank()` for a string with only this char |
| --- | --- | --- | --- |
| SPACE | U+0020 | `true` | `true` |
| HORIZONTAL TAB | U+0009 | `true` | `true` |
| LINE FEED | U+000A | `true` | `true` |
| EM SPACE | U+2003 | `true` | `true` |
| IDEOGRAPHIC SPACE | U+3000 | `true` | `true` |
| NO-BREAK SPACE | U+00A0 | `false` | `false` |
| NARROW NO-BREAK SPACE | U+202F | `false` | `false` |
| ZERO WIDTH SPACE | U+200B | `false` | `false` |

Some input fields may look completely empty yet still be classified by `isBlank()` as **having characters**. This is not a bug in `isBlank()`: the API follows a specific Unicode criterion.

**`Character.isSpaceChar` differs from `Character.isWhitespace`.** For example, NBSP is treated as a space character by `isSpaceChar`, whereas `isWhitespace` does not treat it as whitespace. `String.isBlank()` uses `isWhitespace`, not an arbitrary union of every Unicode predicate. If an application needs to reject NBSP or invisible characters as well, explicitly define the input criteria and add checks using an appropriate whitelist or Unicode rule.

**Do not blindly strip all invisible characters from every piece of data.** In multilingual text, certain formatting or non-breaking characters carry meaning; for passwords, identifiers, signature payloads, or byte-preserving data, automatic normalization can alter the value and cause errors.

## 6. Choosing the Right API for Business Requirements

| What needs to be known/guaranteed? | How to check | Meaning |
| --- | --- | --- |
| Whether the reference exists | `value == null` / `value != null` | Distinguishes **no String** from **a String** |
| Whether it has exactly 0 characters | `value != null && value.isEmpty()` | Allows `" "`, rejects `""` |
| Whether it has at least one non-Java-whitespace character | `value != null && !value.isBlank()` | Typically fits required text input fields |
| Whether it is exact empty string, null-safe | `"".equals(value)` | `true` only when the String has empty content |
| Want to remove leading/trailing Java whitespace | `value.strip()` after null check | Returns normalized String; original object unchanged |
| Only want to remove leading or trailing whitespace | `value.stripLeading()` / `value.stripTrailing()` | Preserves the rest |
| Want to clearly separate null/empty/blank/text | `if (value == null) ... else if (value.isEmpty()) ...` | Avoids merging states that may be significant |

### 6.1. Required Field: Reject Null and Blank

Example method inside a Java class:

```java
static String requireNonBlank(String fieldName, String value) {
    if (value == null) {
        throw new IllegalArgumentException(fieldName + " is missing");
    }
    if (value.isBlank()) {
        throw new IllegalArgumentException(fieldName + " is blank");
    }
    return value.strip();
}
```

This method distinguishes a "missing" message from a "whitespace-only" one. It **actively trims both ends** on return; only do this if the data contract permits it. If the system must **preserve** user content verbatim (such as secret codes or whitespace-significant data), return `value` instead of `value.strip()` after validation.

`IllegalArgumentException` is appropriate when an argument violates a method's preconditions. At HTTP or UI boundaries, translate input validation errors into structured responses with clear messages following application conventions; do not let them turn into vague server errors.

### 6.2. Optional Field: Clearly Define "No Value"

Some applications decide that `null`, `""`, and `"   "` all represent "no content". Only then normalize according to that policy:

```java
static String normalizeOptionalText(String value) {
    if (value == null) {
        return null;
    }
    String normalized = value.strip();
    return normalized.isEmpty() ? null : normalized;
}
```

Under this policy: `null` → `null`, `""` → `null`, `"   "` → `null`, `" Java "` → `"Java"`. However, NBSP is not removed by `strip()`, because it is not whitespace according to `Character.isWhitespace`. If NBSP must be blocked, an extra rule is needed.

**Do not apply the policy above if those values must be distinguished.** For instance, in an API that updates a record:

- **Omitting the field** may mean **leave unchanged**.
- **Sending `null`** may mean **clear the value**.
- **Sending `""`** may mean **set to empty string**.
- **Sending `" "`** may be data to store or an input error depending on the protocol.

This is a **protocol design example**, not an automatic rule of Java or all frameworks. Read the API contract before collapsing states.

### 6.3. Required Field That Allows Space-Only Strings

Some formatting systems, fixed-width files, passwords, or text-encoded binary data may **treat spaces as valid data**. In that case, only check `value != null && !value.isEmpty()` when the exact requirement is "must contain at least one character"; do not use `isBlank()` to reject spaces. Validation conditions must derive from data semantics, not from picking an API assumed to be "stronger".

## 7. Common Mistakes

### Mistake 1: Calling a Method Before Checking Null

```java
String value = null;
// value.isBlank(); // Throws NullPointerException if uncommented

boolean ok = value != null && !value.isBlank(); // false, safe
```

Do not use `try/catch (NullPointerException)` as a routine way to check "has content". An explicit `null` check is clearer and easier to maintain.

### Mistake 2: Assuming `isEmpty()` Rejects All Whitespace

`"   ".isEmpty()` is `false`. If a required field disallows space-only input, use `isBlank()` after handling `null`.

### Mistake 3: Assuming `isBlank()` Is Only True for One or More Spaces

`"".isBlank()` is also `true`. If a program needs to count **empty** and **non-empty blank** separately, it must check `isEmpty()` **before** `isBlank()`.

### Mistake 4: Using `trim().isEmpty()` Instead of `isBlank()` Without Considering Unicode

For U+2003, `trim().isEmpty()` is `false` while `isBlank()` is `true`. Moreover, `trim()` removes some control characters that `isBlank()` does not treat as whitespace. If business logic only needs the "blank per Java" test, `isBlank()` expresses the intent more clearly.

### Mistake 5: Using `== ""` to Compare Strings

`==` compares **references**, not content. Use `isEmpty()` when non-null, `"".equals(value)` for null-safe checks, or `Objects.equals(a, b)` when comparing two potentially null Strings.

### Mistake 6: Using `String.valueOf` or String Concatenation to "Fix" Null

For example, `"Value: " + value` when `value == null` produces the text `"Value: null"`. That is merely a **textual representation**, not proof that the variable has become a valid value. Handle null according to business rules rather than relying on the console printing the word `null`.

### Mistake 7: Normalizing Input Before Deciding Whether to Keep or Strip Spaces

`strip()` and whitespace replacement operations can lose information. For ordinary text, trimming both ends may be appropriate; for passwords, formatted data, reference numbers, or payloads requiring round-trip fidelity, it may not. Clarify the contract before altering the data.

## 8. Tests You Should Have

A good test suite for a classifier or validator typically includes:

- `null`.
- `""` (empty string).
- Single space and multiple spaces (`" "`, `"   "`).
- Whitespace control characters (`"\t"`, `"\n"`, `"\r\n"`).
- Text with leading/trailing whitespace (`" Java "`).
- Strings with recognized Unicode whitespace (`U+2003`, `U+3000`).
- Strings that look blank yet `isBlank()` returns false (`U+00A0`, `U+200B`).
- Multi-code-point strings, Vietnamese characters, combining marks, or emojis if the system enforces length limits under specific rules.

For length checks, remember `String.length()` counts **UTF-16 code units**, not graphemes or user-perceived characters. This does not affect `isEmpty()`, but it matters if a business rule caps the number of visible characters.

In validator tests, also verify whether the result preserves the input as expected, throws the right exception type/message, and separates "omitted", "sent as null", and "sent as empty string" per the API contract.

## 9. Quick Selection Rules

1. **Need to check for null:** use `value == null`.
2. **Need to check for strictly zero characters:** use `value != null && value.isEmpty()`.
3. **Need to check for text beyond Java whitespace:** use `value != null && !value.isBlank()`.
4. **Need to normalize leading/trailing whitespace:** use `strip()`, after checking for null and confirming content modification is permitted.
5. **Need to preserve distinct states:** branch in the order `null → empty → blank → text`, without converting everything to `""`.
6. **Need to control special Unicode spaces:** add rules tailored to the application's data; do not assume `isBlank()` matches every character that looks like whitespace.

## Official Documentation

- Java SE `String`: `isEmpty()`, `isBlank()`, `strip()`, `stripLeading()`, `stripTrailing()`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html
- Java SE `Character.isWhitespace(int)` and `Character.isSpaceChar(int)`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html
- Java SE `NullPointerException`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/NullPointerException.html
- Java SE `Objects.equals` and `Objects.requireNonNull`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html
- Java SE 15 `String`, for checking availability at source level Java 15: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html

The concepts above remain accurate in Java 15 and modern Java versions. In new projects, use a vendor-supported JDK/JVM, set `--release` according to the deployment target, and apply data validation policies suited to your application.
