# Distinguishing Zero Length from Whitespace-Only Content

Two input fields may both look as if they have no content yet hold different data: the first sends `""`, while the second sends `"   "`. The first string contains no data units at all; the second contains three space characters.

This distinction determines how required fields are validated, how searches are processed, and how data is stored. Choose the check based on the specific requirement rather than treating "no visible text" as a single state.

## 1. Empty, Whitespace-Only, and null

| Value | Has a String Object? | Length | Interpretation |
| --- | --- | --- | --- |
| `null` | No referenced object | Cannot call `length()` | Missing reference value |
| `""` | Yes | `0` | Empty string |
| `" "` | Yes | `1` | One space character |
| `"\t\n"` | Yes | `2` | Tab and newline |
| `" a "` | Yes | `3` | Contains a letter with spaces on both ends |

For a non-`null` `String`:

```java
value.isEmpty()
```

returns `true` strictly when `value.length() == 0`. `String.isEmpty()` has existed since Java 6 and retains this meaning in the current JDK.

Meanwhile:

```java
value.isBlank()
```

returns `true` when the string is empty or every code point in the string is whitespace according to `Character.isWhitespace`. `isBlank()` has existed since Java 11; this lesson uses a modern JDK for practice and does not claim this method is a Java 6 API.

See [String.isEmpty](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#isEmpty()) and [String.isBlank](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#isBlank()).

### Relationship Between the Two Checks

For non-`null` input:

```text
isEmpty() == true  => isBlank() == true

isBlank() == true  does not guarantee isEmpty() == true
```

`""` illustrates the first case; `" "` is a counterexample for the converse.

Java's `length()` counts UTF-16 code units. It is not the number of bytes when encoded as UTF-8 and is not always the number of user-perceived characters. For the question "is it zero?", what matters is whether the string contains any code units at all.

## 2. Why Distinguish Them When Validating Data?

Suppose a required display name field must contain content:

```java
if (name.isEmpty()) {
    throw new IllegalArgumentException("Name is required");
}
```

This snippet only rejects a string of length `0`. The input `"   "` still passes through.

If the rule is "reject empty and Java whitespace-only strings", a more appropriate check is:

```java
if (name == null || name.isBlank()) {
    throw new IllegalArgumentException("Name is required");
}
```

These snippets illustrate the validation logic when a `name` variable already exists; the complete program is below.

Do not automatically merge `null` and empty if the data contract needs to distinguish them. For instance, in an update request, "omitting the field" may mean keeping the old value, whereas sending an empty string may mean clearing the content. Decide the rule before writing utility methods.

## 3. "Whitespace" Is a Defined Set of Characters

Not every character that looks like blank space is classified the same way by Java.

| Sample | Meaning |
| --- | --- |
| `" "` | SPACE, U+0020 |
| `"\t"` | Tab, U+0009 |
| `"\n"` | Newline, U+000A |
| `"\u2003"` | EM SPACE |
| `"\u00A0"` | NO-BREAK SPACE, commonly called NBSP |
| `"\u200B"` | ZERO WIDTH SPACE |

`isBlank()` uses the `Character.isWhitespace` rule. This rule accepts EM SPACE but excludes non-breaking spaces such as NBSP. ZERO WIDTH SPACE is also not recognized as whitespace under that rule.

Consequently, a string containing only NBSP or ZERO WIDTH SPACE can still look blank while `isBlank()` returns `false`. That is why inspecting code points is necessary when diagnosing data copied from documents or UIs.

See [Character.isWhitespace(int)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html#isWhitespace(int)).

## 4. Complete Program: Observing Every Case

Create the file `EmptyVsBlank.java`:

```java
public class EmptyVsBlank {
    public static void main(String[] args) {
        show("empty", "");
        show("space", " ");
        show("tab-newline", "\t\n");
        show("em-space", "\u2003");
        show("nbsp", "\u00A0");
        show("zero-width", "\u200B");
        show("text", " a ");
        System.out.println("null-or-blank(null)=" + isNullOrBlank(null));
        System.out.println("null-or-blank(space)=" + isNullOrBlank(" "));
        System.out.println("broad-space(nbsp)=" + onlyBusinessSpaces("\u00A0"));
        System.out.println("broad-space(zero-width)=" + onlyBusinessSpaces("\u200B"));
    }

    private static void show(String label, String value) {
        System.out.println(label
                + ": length=" + value.length()
                + ", empty=" + value.isEmpty()
                + ", blank=" + value.isBlank()
                + ", trim-empty=" + value.trim().isEmpty()
                + ", strip-empty=" + value.strip().isEmpty());
    }

    private static boolean isNullOrBlank(String value) {
        return value == null || value.isBlank();
    }

    private static boolean onlyBusinessSpaces(String value) {
        return value.codePoints().allMatch(codePoint ->
                Character.isWhitespace(codePoint) || Character.isSpaceChar(codePoint));
    }
}
```

The program uses labels instead of printing invisible characters directly, so the output is not made hard to read by tabs/newlines.

### Compile and Run

Save the file as UTF-8 without BOM. Open a terminal in the directory containing the file, using JDK 17 or later with `javac` and `java` in `PATH`:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out EmptyVsBlank.java
java -cp out EmptyVsBlank
```

Verified stdout on Microsoft OpenJDK 21.0.9:

```text
empty: length=0, empty=true, blank=true, trim-empty=true, strip-empty=true
space: length=1, empty=false, blank=true, trim-empty=true, strip-empty=true
tab-newline: length=2, empty=false, blank=true, trim-empty=true, strip-empty=true
em-space: length=1, empty=false, blank=true, trim-empty=false, strip-empty=true
nbsp: length=1, empty=false, blank=false, trim-empty=false, strip-empty=false
zero-width: length=1, empty=false, blank=false, trim-empty=false, strip-empty=false
text: length=3, empty=false, blank=false, trim-empty=false, strip-empty=false
null-or-blank(null)=true
null-or-blank(space)=true
broad-space(nbsp)=true
broad-space(zero-width)=false
```

The `empty` line shows that an empty string is also considered blank. The `space` line shows that a non-empty string can still be blank. The Unicode lines show that API rules cannot be replaced by visual intuition on screen.

## 5. trim, strip, and the Blank Check

`trim()` and `strip()` are operations that produce a resulting string with characters removed from both ends. `isBlank()` is a true/false question about string content.

| Operation | Criterion |
| --- | --- |
| `trim()` | Removes characters at both ends with values not greater than U+0020 |
| `strip()` | Removes leading and trailing whitespace according to `Character.isWhitespace` |
| `isBlank()` | Checks whether the entire string is empty or all whitespace under the same Java rule |

`strip()` has also existed since Java 11. `trim()` still has its own usable contract; just do not treat it as removing every Unicode whitespace character.

In the example, EM SPACE has a value greater than U+0020, so `trim().isEmpty()` returns `false`, whereas `strip().isEmpty()` returns `true`.

NBSP is not removed by `strip()` under this rule. Changing `trim` to `strip` does not mean every character that looks like whitespace is handled. See [trim](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#trim()) and [strip](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#strip()).

### Checking Is Not Modifying Data

If you only need to know whether there is content under the Java rule, writing `isBlank()` expresses that intent directly. Only if you need to store a name with outer whitespace removed should you decide whether to use the result of `strip()`.

`String` is immutable. Calling:

```java
name.strip();
```

does not reassign the `name` variable. To use the result, you must keep it:

```java
String cleaned = name.strip();
```

Stripping whitespace must be a decision of the field's data contract. For text whose exact content must be preserved, arbitrary transformations can lose meaningful information.

## 6. Handling null Deliberately

The method in the program:

```java
return value == null || value.isBlank();
```

uses short-circuit OR. When `value == null` is already true, Java does not call `isBlank()`, thus avoiding dereferencing `null`.

The reverse order:

```java
return value.isBlank() || value == null;
```

fails to guard against `null`: the very first call triggers `NullPointerException`.

The name `isNullOrBlank` makes clear that the method **intentionally** combines two states. It does not change the meaning of `String.isBlank()`; `String`'s own method can only be invoked on an existing object.

If the requirement is "must have a value and at least one non-Java-whitespace code point", you can write:

```java
boolean hasText = value != null && !value.isBlank();
```

This is a condition based on Java's blank rule, not a certification that the text is valid for every business rule.

## 7. When Business Logic Wants to Treat NBSP as Whitespace

The `onlyBusinessSpaces` method in the program expands the accepted set:

```java
Character.isWhitespace(codePoint) || Character.isSpaceChar(codePoint)
```

`isSpaceChar` is based on Unicode separator categories, so it adds NBSP to the cases handled by this check. See [Character.isSpaceChar(int)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html#isSpaceChar(int)).

The method iterates via `codePoints()` to operate by code point. `allMatch` returns `true` for an empty string: no element violates the condition. The method does not accept `null`; the caller must handle `null` separately if the contract allows it.

More importantly, this is an **example-specific custom rule**, not a replacement definition for `String.isBlank()`. ZERO WIDTH SPACE still returns `false`, as stdout demonstrated.

If business logic needs to handle certain invisible formatting characters, specify the exact character set and reason. Do not automatically strip every "hard-to-see" character: formatting characters may participate in representing meaningful text. Blank classification and data validation are two related steps, not identical ones.

## 8. Common Mistakes

| Idiom or Reasoning | Problem |
| --- | --- |
| `value == ""` to check for empty | Compares references, does not directly check length |
| `isEmpty()` to reject an all-spaces name | Does not match the content requirement |
| Calling `isBlank()` before checking `null` | Wrong guard order |
| Treating `trim().isEmpty()` and `isBlank()` as identical for all Unicode | Different character sets |
| Concluding the API is buggy because NBSP is not blank | The API's whitespace definition is not "looks like a space" |
| Treating `!isBlank()` as a complete valid name | Other business rules apply, including character set and length |
| Calling `strip()` without using its return value | The original string and reference variable do not mutate |

## 9. Self-Check

1. Why is `"   ".isEmpty()` `false` while `"   ".isBlank()` is `true`?
2. Why is `" a "` not blank even though it contains spaces?
3. Which line in stdout proves that `trim` and `strip` do not handle the same character set?
4. Why does the business helper accept NBSP while `isBlank()` does not?
5. If an update field must distinguish `null` from `""`, should you use a function that merges both right at the start?

Choose the check according to the question: **is length zero**, **do all code points belong to the chosen whitespace set**, or **does the value satisfy business rules**. These three questions are closely related, yet each needs its own clear answer.
