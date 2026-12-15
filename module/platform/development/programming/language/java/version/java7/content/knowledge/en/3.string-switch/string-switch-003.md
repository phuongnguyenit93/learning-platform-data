# `switch` with `String`: Content Comparison and Case Sensitivity

## 1. The most important thing to understand

Since Java 7, `switch` can accept an expression of type `String`. When a `String` value enters `switch`, Java looks for a `case` label whose **string content equals the input value**, following the rules of `String.equals(Object)`. This comparison is **case-sensitive**, and also considers whitespace and actual Unicode characters.

```java
String command = "START";

switch (command) {
    case "START":
        System.out.println("Start");
        break;
    case "STOP":
        System.out.println("Stop");
        break;
    default:
        System.out.println("Unknown command");
}
```

In the snippet above, the program selects `case "START"`. If `command` is `"start"` or `"Start"`, the program enters `default` because these strings **differ** from `"START"` according to `String.equals`.

This is specified Java behavior and still applies in modern Java. The traditional Java 7 `case:`/`break` syntax is also still supported; additionally, newer Java has `switch` expressions with `->`, yet the **exact String comparison rule remains the same**.

## 2. Content comparison vs. reference comparison

Java has two forms of comparison that are easily confused:

| Syntax | What Is Being Compared? | When Used with `String` |
| --- | --- | --- |
| `a == b` | Whether two references point to the **same object** | Unsuitable for checking whether two strings have the same content |
| `a.equals(b)` | Whether string contents are equal per `String.equals` | Case-sensitive |
| `a.equalsIgnoreCase(b)` | Whether string contents match when ignoring case differences per API rules | Not the default rule of `switch` |

Example:

```java
String literal = "START";
String anotherObject = new String("START");

System.out.println(literal == anotherObject);             // false
System.out.println(literal.equals(anotherObject));        // true
System.out.println(literal.equals("start"));               // false
System.out.println(literal.equalsIgnoreCase("start"));     // true
```

`new String("START")` creates a different object, so `==` with the literal usually yields `false`; `equals` still yields `true` because the characters of both strings are identical. Conversely, literals can be *interned*, so sometimes `"START" == "START"` also yields `true`. That result **does not turn `==` into a reliable way to compare content**.

`switch` with `String` follows the **semantics of `equals`**, not `==`. Therefore, `switch (new String("START"))` still matches `case "START"`.

## 3. How does `switch` distinguish case?

`String.equals` compares exact content (the sequence of UTF-16 code units); it does not automatically convert lowercase to uppercase, strip accents, or remove whitespace.

Given the label set:

```java
switch (status) {
    case "READY":
        System.out.println("Ready uppercase");
        break;
    case "ready":
        System.out.println("Ready lowercase");
        break;
    default:
        System.out.println("Other");
}
```

| `status` | Selected Branch | Why? |
| --- | --- | --- |
| `"READY"` | `case "READY"` | Exact content match |
| `"ready"` | `case "ready"` | Different string from `"READY"` |
| `"Ready"` | `default` | Matches no string |
| `"READY "` | `default` | Has a trailing space |
| `" READY"` | `default` | Has a leading space |
| `""` | `default` | Empty string has no matching label |

**Both labels `"READY"` and `"ready"` can coexist** because their values differ. However, two identical `case "READY"` labels in the same `switch` cause a **compile-time duplicate label error**.

Distinguish three ideas: **same content**, **same casing**, and **same object reference**. `switch` checks the first two through `String.equals`; which object reference it is does not change the selected branch.

## 4. String-matching mechanism and `hashCode` collisions

A Java compiler may translate `switch (String)` into code based on `String.hashCode()` combined with content comparison. That is an **implementation detail that can vary across compilers**, not a business rule of `switch`.

Two different strings can still have the same hash code:

```java
System.out.println("FB".hashCode() == "Ea".hashCode()); // true
System.out.println("FB".equals("Ea"));                  // false
```

Despite having the same `hashCode`, the program below still distinguishes the two `case` labels accurately:

```java
String key = "Ea";
switch (key) {
    case "FB":
        System.out.println("Branch FB");
        break;
    case "Ea":
        System.out.println("Branch Ea");
        break;
    default:
        System.out.println("Other");
}
```

The result is `Branch Ea`. Therefore, **do not conclude that `switch` only checks hashes**, and certainly do not build equivalent logic by comparing `hashCode()` alone.

## 5. Complete, runnable Java 17+ program

The following example uses traditional `switch` with `String` syntax to accurately illustrate the comparison mechanism that has existed since Java 7. The program handles both verbatim input and case-insensitive command acceptance.

Create the file **`StringSwitchComparisonDemo.java`**:

```java
import java.util.Locale;

public final class StringSwitchComparisonDemo {

    static String exact(String command) {
        if (command == null) {
            return "missing";
        }

        switch (command) {
            case "START":
                return "start";
            case "STOP":
                return "stop";
            case "FB":
                return "fb";
            case "Ea":
                return "ea";
            default:
                return "unknown";
        }
    }

    static String insensitive(String command) {
        if (command == null) {
            return "missing";
        }

        switch (command.toUpperCase(Locale.ROOT)) {
            case "START":
                return "start";
            case "STOP":
                return "stop";
            default:
                return "unknown";
        }
    }

    public static void main(String[] args) {
        String input = new String("START");

        System.out.println("START=" + exact("START"));
        System.out.println("start=" + exact("start"));
        System.out.println("new=" + exact(input));

        System.out.println("identity=" + (input == "START"));
        System.out.println("content=" + input.equals("START"));
        System.out.println("ignoreCase="
                + "start".equalsIgnoreCase("START"));

        System.out.println("normalized=" + insensitive("sTaRt"));
        System.out.println("trailing=" + exact("START "));
        System.out.println("null=" + exact(null));

        System.out.println("collision="
                + ("FB".hashCode() == "Ea".hashCode()));
        System.out.println("FB=" + exact("FB"));
        System.out.println("Ea=" + exact("Ea"));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac StringSwitchComparisonDemo.java
java StringSwitchComparisonDemo
```

**Exact stdout:**

```text
START=start
start=unknown
new=start
identity=false
content=true
ignoreCase=true
normalized=start
trailing=unknown
null=missing
collision=true
FB=fb
Ea=ea
```

Explanation of commonly confused points:

1. `exact("START")` finds the `"START"` label; `exact("start")` does not due to case sensitivity.
2. A string created with `new String("START")` still matches `case "START"`, even though `input == "START"` is `false`.
3. `equalsIgnoreCase` can return `true` for `"start"` and `"START"`, but `switch` **does not use this method automatically**.
4. `insensitive("sTaRt")` uppercases using `Locale.ROOT` before entering `switch`, so it accepts the command.
5. `exact("START ")` does not match because of the trailing space.
6. `exact(null)` returns `"missing"` thanks to the `null` check **before** executing `switch`.
7. The two strings `"FB"` and `"Ea"` collide on hash yet still enter two separate branches.

## 6. If you need case-**insensitive** comparison

The `case "START":` syntax is **always an exact comparison**. There is no built-in "ignore case" option for a standard `switch`. You need to determine the data requirements to choose how to handle it.

### 6.1. Checking only one or a few values: `equalsIgnoreCase`

```java
String command = "sTaRt";

if ("START".equalsIgnoreCase(command)) {
    System.out.println("Start command");
} else if ("STOP".equalsIgnoreCase(command)) {
    System.out.println("Stop command");
} else {
    System.out.println("Other command");
}
```

Putting the string literal on the receiver side of `equalsIgnoreCase` is safe if `command == null`: the method returns `false`. The same applies to `equals`: `"START".equals(command)` avoids calling a method on a `null` reference.

`equalsIgnoreCase` compares independently of `Locale`, suitable for some simple comparisons. It is **not** a text normalization pipeline for all languages, does not strip accents automatically, and does not imply that all semantically equivalent Unicode spellings are merged.

### 6.2. Multiple labels: normalize input then `switch`

For a small machine command set defined with ASCII characters like `START`/`STOP`, you can convert input to a uniform case:

```java
import java.util.Locale;

String command = "sTaRt";

if (command != null) {
    switch (command.toUpperCase(Locale.ROOT)) {
        case "START":
            System.out.println("Start command");
            break;
        case "STOP":
            System.out.println("Stop command");
            break;
        default:
            System.out.println("Other command");
    }
}
```

- `Locale.ROOT` specifies a case-conversion rule **independent of the host machine's language**, suitable for normalizing internal command codes with fixed rules.
- With input `"sTaRt"`, the normalized result is `"START"`, which then matches `case "START"`.
- **Normalize exactly once before `switch`**, avoiding duplicating multiple variants of each `case`.
- This is a good choice for **ASCII command codes specified as case-insensitive**. Do not assume all proper names, natural-language words, Unicode strings, or identifiers share the same equivalence rules.

**Avoid calling `command.toUpperCase()` without a `Locale` for cross-machine/cross-region command codes.** The no-arg method depends on the process's default locale; for example, Turkish `i` rules can produce different results. A fixed standard is needed, so use `Locale.ROOT` for machine tokens; when handling natural language, use the locale and collation rules appropriate to the task.

### 6.3. Do not automatically strip whitespace or accents

`"START "` differs from `"START"`. Only add `trim()` or `strip()` if the input specification genuinely allows ignoring whitespace. `strip()` exists on Java 11+ and classifies whitespace per Unicode; `trim()` uses an older, narrower rule. Choose the API per requirements, rather than "fixing" data silently.

With Vietnamese or Unicode strings, two visually near-identical encodings can differ in their code-unit sequence. For example, precomposed `"é"` and the sequence `"e"` + combining acute accent can render identically while `String.equals` returns `false`. If the system requires matching in canonical Unicode form, normalize **per contract** (such as `java.text.Normalizer.Form.NFC`) before comparing; `switch` itself does not do this.

Also distinguish **case-insensitivity** from **stripping Vietnamese diacritics**: these two are not the same. You should not arbitrarily fold case or strip accents for identifiers, security data, or codes requiring exact matches.

## 7. `null`, `default`, and Java version scope

In **Java 7-style `switch (String)`**, a `null` selector causes `NullPointerException` and **does not enter `default`**. Therefore:

```java
String command = null;

// switch (command) { // If run in Java 7 style without case null:
//     default: System.out.println("Unknown");
// } // throws NullPointerException

if (command == null) {
    System.out.println("Missing command");
} else {
    switch (command) {
        case "START":
            System.out.println("Start command");
            break;
        default:
            System.out.println("Other command");
    }
}
```

Starting in **Java 21**, `switch` syntax supports `case null` to handle `null` explicitly; this is a newer Java capability and **cannot be used when compiling with Java 7 or `--release 17`**. Separate example for **Java 21+**:

```java
static String classify(String value) {
    return switch (value) {
        case null -> "missing";
        case "START" -> "start";
        default -> "unknown";
    };
}
```

Regardless of which `switch` form you use, the `default` label means "matched no other label" and **does not mean "ignore case"**. Nor does it automatically repair input errors.

## 8. `case` rules and implementation confusions

### 8.1. A `case` label is a compile-time string constant

`case` accepts a **constant expression** with a `String` value; you cannot use a string determined only at runtime:

```java
static final String START = "START"; // compile-time constant

// Valid inside a method:
switch (command) {
    case START:
        System.out.println("Start");
        break;
    default:
        System.out.println("Other");
}
```

Here `START` is a `static final` constant initialized with a literal. Conversely:

```java
String dynamic = System.getenv("COMMAND");

// switch (command) {
//     case dynamic:        // wrong: dynamic is not a compile-time constant
//         break;
// }
```

You cannot write `case command.equalsIgnoreCase("START"):` to alter how `switch` compares: `case` labels need a constant compatible with the selector type, whereas `equalsIgnoreCase` returns `boolean` and depends on runtime data.

### 8.2. Legacy syntax requires proper `break` or `return` handling

```java
switch (command) {
    case "START":
        System.out.println("Start");
        break;
    case "STOP":
        System.out.println("Stop");
        break;
    default:
        System.out.println("Unknown");
}
```

In a colon-style `switch`, **omitting `break` or `return` can cause execution to continue into the next branch** (*fall-through*), even when the input value does not match the subsequent label. This behavior is not caused by faulty string comparison.

You can intentionally group two values to perform a shared operation:

```java
switch (command) {
    case "START":
    case "RUN":
        System.out.println("Start action");
        break;
    default:
        System.out.println("Other");
}
```

Only group values specified as synonyms; do not add `"start"` just to "guess" case-insensitive input, as that becomes hard to manage when there are many labels.

### 8.3. Distinguishing version boundaries from correctness

- **Java 7+:** `switch` accepts `String` and branches by `equals` content, case-sensitively. The traditional syntax remains valid today.
- **Java 14+:** `switch` expressions and the `->` arrow form are standard syntax; when comparing against `String` constants, exact content matching still applies.
- **Java 21+:** `case null` can be written under the new `switch` grammar. Always check your application's target version before using it.

This lesson focuses on the **comparison behavior of `switch` with `String`**, which applies whether you use the traditional grammar or the newer form.

## 9. Common errors and fixes

| Error or Misconception | Correct Understanding / Fix |
| --- | --- |
| `switch` uses `==` to compare `String` | Java specifies content matching, per `String.equals`. |
| `case "OK"` also accepts `"ok"` | False; normalize per input rules or use `equalsIgnoreCase` in an `if` branch. |
| Two different `String` objects cannot enter the same `case` | False; different references can still hold the same content. |
| Two strings with the same `hashCode()` enter the same `case` | False; hash collision does not make two strings `equals`. |
| `default` catches a `null` selector in Java 7 | False; a `NullPointerException` occurs if `null` was not checked. |
| `"GO"` and `"GO "` always match | False; whitespace is also a character in the string. |
| Calling `toUpperCase()` behaves identically on every machine | Not guaranteed; results can depend on the default locale. For ASCII tokens, use `Locale.ROOT`. |
| `equalsIgnoreCase` strips accents and normalizes Unicode | False; it addresses one form of case comparison, not all Unicode/language rules. |
| Using a regular `String` variable in `case` | Only compile-time string constant expressions can be `case` labels. |
| Forgetting `break` and thinking `switch` compared wrongly | False; the next branch may run due to fall-through in traditional syntax. |

## 10. Self-check questions

**Question 1.** Does `switch (new String("YES"))` match `case "YES"`?  
**Answer:** Yes. `switch` compares **content**, without requiring two references to be the same object.

**Question 2.** Does `case "ACTIVE"` match `"active"`?  
**Answer:** No. The two strings differ in casing.

**Question 3.** Why can `"FB"` and `"Ea"` still be two separate `case` labels when they share the same `hashCode`?  
**Answer:** Because string-matching semantics are `equals`; these two strings have different content.

**Question 4.** For the ASCII command set `START`/`STOP`, how do `"Start"`, `"start"`, and `"START"` enter the same branch without writing three `case` labels?  
**Answer:** Check `null` and then normalize with `command.toUpperCase(Locale.ROOT)` before `switch`.

**Question 5.** Can `default` automatically handle `null` in a Java 7-style `switch`?  
**Answer:** No. You need a `null` guard beforehand; with Java 21+, you can use `case null` when the compilation target allows it.

**Question 6.** Should you automatically lowercase usernames, passwords, or identifiers before `switch`?  
**Answer:** Only when the data contract **explicitly states** those values are case-insensitive. Strings requiring exact matching must be preserved intact.

## 11. Summary and official references

**Takeaway:** `switch (String)` **matches content like `String.equals`**, so it is **case-sensitive**; it does not use `==`, does not trim whitespace, and does not perform language normalization. If the problem requires case-insensitive matching, implement that policy **explicitly** and appropriately for the input data. Guard `null` according to your Java version, and remember `break`/`return` in traditional `switch` syntax.

Authoritative official documentation:

- [Java Language Specification, §14.11 — The `switch` Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11): rules for matching `case` labels, including `String`.
- [Java SE 17 API — `String.equals` and `String.equalsIgnoreCase`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): semantics of the comparison methods.
- [Java SE API — `Locale.ROOT`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): language-neutral locale for normalizing command codes.