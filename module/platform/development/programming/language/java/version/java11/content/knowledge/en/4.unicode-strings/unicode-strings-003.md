# Distinguishing Empty Strings, Blank Strings, and `null` in Java 11+

## 1. Why distinguish the three states?

When receiving a `String` value from a form, API, configuration file, or database, three situations that appear to have "no content" actually carry different meanings:

- **`null`:** the reference variable **points to no `String` object**. No `String` methods can be called on this value.
- **Empty string:** there is a valid `String` object, but it **contains no characters**: `""`.
- **Blank string:** there is a `String` object and it **contains only characters Java considers whitespace**, **or** the string is completely empty. This concept is expressed by `String.isBlank()` starting in **Java 11**.

The easiest point to confuse: **an empty string is also a blank string**, whereas `null` **is not a string** so you cannot check it with `null.isBlank()`. A string with whitespace like `"   "` is blank but **not** empty.

In Java, `String.isBlank()` remains a current API; this Java 11 syntax continues to work on modern JDKs. In this lesson, “blank” always means **according to Java's `Character.isWhitespace(int)` standard**, not "every character that looks like whitespace".

## 2. The three core checks

### 2.1. Checking for `null`

```java
String value = null;
boolean absent = (value == null); // true
```

`null` is a special reference value; it is **not** a `String` object, has no length, and has no methods. Therefore:

```java
String value = null;
// value.isEmpty(); // Runtime error: NullPointerException
// value.isBlank(); // Runtime error: NullPointerException
```

Therefore, you must check `value == null` or ensure the value is non-`null` before calling string methods. Conversely, the four-character string `"null"` is **ordinary text**, not synonymous with a `null` reference.

### 2.2. Checking for an empty string with `isEmpty()`

`String.isEmpty()` returns `true` if and only if the string length is 0:

```java
"".isEmpty();       // true
" ".isEmpty();      // false: contains one space
"\t\n".isEmpty();   // false: contains tab and newline characters
"Java".isEmpty();   // false
```

`isEmpty()` does not strip whitespace before checking. This fits requirements that distinguish "no characters sent" from "some whitespace characters sent".

### 2.3. Checking for a blank string with `isBlank()`

Since **Java 11**, `String.isBlank()` returns `true` if the string is **empty or all of its Unicode code points satisfy `Character.isWhitespace(int)`**:

```java
"".isBlank();          // true
"   ".isBlank();       // true
"\t\n".isBlank();      // true
"\u2003".isBlank();    // true: EM SPACE (U+2003)
" Java ".isBlank();    // false: contains letters
```

`isBlank()` does not remove whitespace or modify the string content; it only returns a `boolean`. If you need to clean leading/trailing whitespace, see section 5.

**Logical relationship:**

```text
empty => blank
blank does not necessarily => empty
null differs from both empty and blank because null is not a String
```

To detect a string that is **blank but not empty**, you can use `!value.isEmpty() && value.isBlank()` **after ensuring `value != null`**.

## 3. Comparison table of common values

The table below assumes a variable `String s` holds the corresponding value. `N/A` means **methods cannot be called on `null`**.

| Value of `s` | `s == null` | `s.isEmpty()` | `s.isBlank()` | Meaning |
| --- | --- | --- | --- | --- |
| `null` | `true` | N/A | N/A | No `String` object |
| `""` | `false` | `true` | `true` | Empty and also blank |
| `" "` | `false` | `false` | `true` | One regular space U+0020 |
| `" \t "` | `false` | `false` | `true` | Spaces/tabs only |
| `"\u2003"` | `false` | `false` | `true` | EM SPACE U+2003 is Java whitespace |
| `"\u00A0"` | `false` | `false` | `false` | NO-BREAK SPACE U+00A0 is not considered whitespace by `isBlank()` |
| `"\u200B"` | `false` | `false` | `false` | ZERO WIDTH SPACE U+200B is not considered whitespace by `isBlank()` |
| `" Java "` | `false` | `false` | `false` | Contains non-whitespace letters |
| `"null"` | `false` | `false` | `false` | String consisting of the letters n-u-l-l |

The `\uXXXX` notation in the sample values is Java's Unicode escape syntax, allowing representation of characters that are hard to see on screen.

**Important warning for Unicode:** `isBlank() == false` only means "there is at least one code point not recognized by `Character.isWhitespace`"; it **does not guarantee the string contains visible text**. For example, NO-BREAK SPACE (NBSP), FIGURE SPACE (U+2007), NARROW NO-BREAK SPACE (U+202F), and ZERO WIDTH SPACE (U+200B) may make a reader think the string is empty while still yielding `isBlank() == false`.

## 4. Runnable Java 11 example and exact output

Create the file **`StringStateDemo.java`**:

```java
public class StringStateDemo {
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
        return "NOT_BLANK";
    }

    static void show(String label, String value) {
        String empty = value == null ? "N/A" : Boolean.toString(value.isEmpty());
        String blank = value == null ? "N/A" : Boolean.toString(value.isBlank());
        System.out.println(label + ": " + classify(value)
                + " | isEmpty=" + empty + " | isBlank=" + blank);
    }

    public static void main(String[] args) {
        show("null-reference", null);
        show("empty", "");
        show("space-and-tab", " \t ");
        show("em-space", "\u2003");
        show("non-breaking-space", "\u00A0");
        show("zero-width-space", "\u200B");
        show("text", " Java ");
        show("literal-null", "null");

        String padded = "\u2003Java\u2003";
        System.out.println("trim removes EM SPACE: " + padded.trim().equals("Java"));
        System.out.println("strip removes EM SPACE: " + padded.strip().equals("Java"));
        System.out.println("NBSP isWhitespace: " + Character.isWhitespace(0x00A0));
        System.out.println("NBSP isSpaceChar: " + Character.isSpaceChar(0x00A0));
    }
}
```

Compile with JDK 11 or newer; the `--release 11` option verifies that the code uses no APIs or syntax beyond Java 11 when using a newer JDK:

```bash
javac --release 11 -encoding UTF-8 StringStateDemo.java
java StringStateDemo
```

**Exact output:**

```text
null-reference: NULL | isEmpty=N/A | isBlank=N/A
empty: EMPTY | isEmpty=true | isBlank=true
space-and-tab: BLANK | isEmpty=false | isBlank=true
em-space: BLANK | isEmpty=false | isBlank=true
non-breaking-space: NOT_BLANK | isEmpty=false | isBlank=false
zero-width-space: NOT_BLANK | isEmpty=false | isBlank=false
text: NOT_BLANK | isEmpty=false | isBlank=false
literal-null: NOT_BLANK | isEmpty=false | isBlank=false
trim removes EM SPACE: false
strip removes EM SPACE: true
NBSP isWhitespace: false
NBSP isSpaceChar: true
```

**How to read the output:**

1. The `classify` function checks `null` **first** to avoid `NullPointerException`.
2. It checks `isEmpty` **before** `isBlank` so that the `EMPTY` label is not merged into `BLANK`, since an empty string also satisfies `isBlank()`.
3. `" \t "` and `"\u2003"` are not empty but are blank. Conversely, neither `"\u00A0"` nor `"\u200B"` satisfies `isBlank()`.
4. `trim()` and `strip()` have different whitespace definitions; with EM SPACE at both ends, `strip()` removes it while `trim()` does not.
5. `Character.isSpaceChar(0x00A0)` returns `true` while `Character.isWhitespace(0x00A0)` returns `false`, because the two methods check **two different criteria**.

## 5. `strip()`, `trim()`, and the limits of the whitespace concept

In the context of Java 11+, related operations have different purposes:

| Method | Purpose | Rule |
| --- | --- | --- |
| `isEmpty()` | Checks for length 0 | Does not remove characters |
| `isBlank()` | Checks if empty or containing only Java whitespace | Based on `Character.isWhitespace` |
| `strip()` | Removes whitespace **at the beginning and end** | Based on `Character.isWhitespace`, since Java 11 |
| `stripLeading()` / `stripTrailing()` | Removes only at the beginning / end | Since Java 11 |
| `trim()` | Removes leading/trailing characters with code `<= U+0020` per `trim`'s rule | Differs from `strip`'s Unicode criteria |

Example:

```java
String name = "\u2003Java\u2003";
boolean a = name.trim().equals("Java");  // false
boolean b = name.strip().equals("Java"); // true
```

`trim()` is **not deprecated** and still has valid use cases when intentionally processing characters under its rule. However, to detect strings containing only whitespace as defined by `isBlank()`, use `isBlank()` directly rather than assuming `trim().isEmpty()` is always equivalent.

Special note on **NO-BREAK SPACE U+00A0**: both `isBlank()` and `strip()` rely on `Character.isWhitespace`, which excludes several non-breaking spaces. Therefore:

```java
String nbsp = "\u00A0";
boolean blank = nbsp.isBlank();           // false
boolean emptyAfterStrip = nbsp.strip().isEmpty(); // false
```

If data needs to treat NBSP, U+2007, U+202F, or U+200B as non-content characters, you must **define a dedicated validation/normalization rule** for that data source. Do not deduce from a character being "hard to see" that `isBlank()` must be `true`.

### Unicode code points and `String.length()`

Java `String` uses a **UTF-16** representation. `length()` counts **UTF-16 code units**, not visible characters or grapheme clusters. This does not change the rules: `isEmpty()` is only true when the string has **0 code units**; `isBlank()` cares about code points satisfying Java's whitespace rule.

With multilingual data, do not use `length() > 0` as proof that the user entered visible content; the string may contain whitespace, non-printing characters, or formatting characters.

## 6. Writing null-safe check conditions

### 6.1. Treating `null` and blank as "no data entered"

If the business rule treats `null`, `""`, and whitespace-only strings as the same missing-input group:

```java
static boolean isMissing(String value) {
    return value == null || value.isBlank();
}

static boolean hasText(String value) {
    return value != null && !value.isBlank();
}
```

The `||` and `&&` operators in Java **short-circuit**: when `value == null` is true, `value.isBlank()` is not executed; when `value != null` is false, `!value.isBlank()` is not executed. Therefore, the two methods do not throw `NullPointerException` on `null`.

**Wrong order:**

```java
// Wrong if value can be null:
// return value.isBlank() || value == null;
```

This null-safe combination can be used for display labels that require text, provided the domain accepts Java's definition of whitespace.

### 6.2. Truly distinguishing all three states

When an API contract specifies `null` = field omitted, `""` = explicitly cleared, and `"   "` = invalid data, **do not collapse all three into one value**:

```java
static String decide(String input) {
    if (input == null) {
        return "NOT_PROVIDED";
    }
    if (input.isEmpty()) {
        return "EXPLICITLY_EMPTY";
    }
    if (input.isBlank()) {
        return "WHITESPACE_ONLY";
    }
    return "HAS_NON_WHITESPACE";
}
```

This is an example of a **business-rule choice**, not default semantics of JSON/HTTP/databases. When building a real API, rely on each field's contract to decide whether `null`, empty, and blank may be merged.

### 6.3. Normalizing before storing or displaying

If the field's requirements allow removing whitespace at both ends:

```java
static String normalizeLabel(String input) {
    if (input == null) {
        return null;
    }
    return input.strip();
}
```

With input `"  Java  "`, the result is `"Java"`. With input `"   "`, the result is `""`. However, with input `"\u00A0"`, the result is still non-empty because `strip` does not remove NBSP. Depending on the contract, `null` may be turned into a data error, kept as-is, or replaced with a default value — there is no single approach right for every application.

Do not automatically apply `strip()` to every kind of information (such as passwords or data where whitespace is meaningful), because removing characters can alter the original value.

## 7. Confusions to avoid

| Misconception | What is true in Java |
| --- | --- |
| “`null` is also an empty string” | `null` is not a `String` object; `""` is a valid string |
| “`"".isBlank()` is false” | Result is **true**: the empty character set satisfies the API's "whitespace-only" condition |
| “`isEmpty()` checks for whitespace” | `isEmpty()` only checks `length() == 0` |
| “`isBlank()` will not throw `NullPointerException`” | Still throws when called on a `null` reference |
| “`"null"` is `null`” | That is a string containing four letters |
| “All Unicode spaces are recognized as blank by `isBlank()`” | Some code points such as U+00A0, U+2007, U+202F do not satisfy `Character.isWhitespace` |
| “`strip()` removes all invisible characters” | `strip()` removes only Java whitespace at the start/end; it does not remove NBSP or zero-width space |
| “`trim().isEmpty()` is always the same as `isBlank()`” | Different because whitespace criteria differ |
| “`isBlank() == false` means the data has visible letters” | It may contain only NBSP or zero-width characters |

## 8. Quick application checklist

1. **Can it be `null`?** Check `value == null` before calling any `String` method.
2. **Need to know if there are exactly 0 characters?** Use `value.isEmpty()` after checking null.
3. **Need to know if the string is empty or all Java whitespace?** Use `value.isBlank()` (Java 11+).
4. **Need to distinguish all three?** Check in order: `null` → `isEmpty()` → `isBlank()` → remaining case.
5. **Need to remove leading/trailing whitespace?** Consider `strip()`, while explicitly deciding how to handle NBSP and formatting characters depending on the data.
6. **Does the check result affect storage/validation?** Document clearly in the contract whether `null`, empty, and blank are equivalent.

## 9. Self-check

**Question 1:** What do `"".isBlank()` and `"".isEmpty()` return?  
**Answer:** Both return `true`.

**Question 2:** What do `" \t ".isEmpty()` and `" \t ".isBlank()` return?  
**Answer:** `false` and `true`, respectively.

**Question 3:** With `String input = null;`, is the expression `input == null || input.isBlank()` safe?  
**Answer:** Yes; Java short-circuits so `isBlank` is not called when `input` is `null`.

**Question 4:** What does `"\u00A0".isBlank()` return?  
**Answer:** `false`; NO-BREAK SPACE U+00A0 is not considered whitespace by `Character.isWhitespace`.

## 10. Takeaways

- `null`: **no string object**.
- `isEmpty()`: **exactly 0 characters**, does not automatically strip whitespace.
- `isBlank()`: **empty or containing only Java whitespace**, supported since Java 11 and still applicable today.
- `isEmpty() == true` implies `isBlank() == true` for a non-`null` `String`, but the converse is false.
- Do not confuse Java's whitespace concept with every Unicode character that looks empty; values like NBSP or zero-width space must be handled according to a specific data policy.

**Official documentation:** [Java String API — isEmpty, isBlank, strip](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html); [Java Character API — isWhitespace, isSpaceChar](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html).