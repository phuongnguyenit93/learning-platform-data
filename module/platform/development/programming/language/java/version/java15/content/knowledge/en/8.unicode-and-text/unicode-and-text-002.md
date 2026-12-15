# Character, UnicodeScript, and Unicode Data by JDK (Java 15+)

## 1. Goal: Java Identifies Unicode Using JDK Data

`java.lang.Character` is Java's standard API for classifying letters, digits, marks, names, and properties of a Unicode code point. The nested enum `Character.UnicodeScript` indicates which **Unicode Script property** a code point carries, such as `LATIN`, `CYRILLIC`, `HAN`, `COMMON`, or `INHERITED`.

**The results of some APIs depend on the running JDK version.** Each JDK bundles a version of the Unicode Character Database (UCD). When Unicode adds code points or updates properties, results such as `Character.isDefined`, `getType`, `isLetter`, and `UnicodeScript.of` can change between JDKs. Thus, "Java 15" is the Java version, **not Unicode 15**: Java 15 uses Unicode **13.0**.

To apply this accurately:

1. Understand that **`char` (a UTF-16 unit) differs from an `int` code point**.
2. Use `Character.UnicodeScript` to read the **Script** property of each code point; do not guess a language from a single character.
3. Distinguish between `UnicodeScript`, `UnicodeBlock`, `Character.getType`, and `Character.isDefined`.
4. Check the Unicode version in the `Character` documentation of the **exact JDK** running your application.
5. When processing real-world Unicode text, account for combining marks, normalization, multiple code points forming one visible character, and updated Unicode data.

The APIs below remain relevant in modern Java; examples use features supported from Java 15 onward.

## 2. `char` Is a UTF-16 Unit; Code Points Are Typically Represented as `int`

A Unicode **code point** is written as `U+XXXX`, with a numeric value in `U+0000`–`U+10FFFF`. Java `String` uses UTF-16 code units:

- A code point in the **Basic Multilingual Plane** (BMP, less than or equal to `U+FFFF` and not a surrogate) takes one 16-bit code unit.
- A **supplementary** code point (greater than `U+FFFF`) takes two code units: a high surrogate and a low surrogate.
- A **grapheme cluster** that the human eye perceives as "one character" may still contain multiple code points, such as `e` + combining acute accent or a multi-part emoji.

Consequently, `String.length()` returns the **number of UTF-16 code units**, not the number of code points or visible characters.

Example with the Deseret letter `U+10400`:

```java
String deseret = new String(Character.toChars(0x10400));

System.out.println(deseret.length()); // 2
System.out.println(
        deseret.codePointCount(0, deseret.length())
); // 1
System.out.println(
        Character.isLetter(deseret.charAt(0))
); // false: only a high surrogate
System.out.println(
        Character.isLetter(deseret.codePointAt(0))
); // true: code point U+10400
```

For general Unicode processing, **prefer `Character` methods that accept `int`**, such as `isLetter(int)`, `isDigit(int)`, and `getType(int)`. Overloads taking only `char` cannot handle a supplementary code point in a single call.

### 2.1. Iterating Properly Over Each Code Point

`String.codePoints()` creates an `IntStream` of code points:

```java
String text = "A" + new String(Character.toChars(0x10400));

text.codePoints().forEach(cp ->
        System.out.printf("U+%04X%n", cp)
);
```

Output:

```text
U+0041
U+10400
```

When you need the offset inside the `String`:

```java
for (int offset = 0; offset < text.length();) {
    int cp = text.codePointAt(offset);
    System.out.printf("offset=%d cp=U+%04X%n", offset, cp);
    offset += Character.charCount(cp);
}
```

`offset` is measured in **UTF-16** units; `Character.charCount(cp)` increments by 1 for BMP and 2 for supplementary code points. You can also use `String.offsetByCodePoints` to convert positions.

**Note on malformed data:** A Java `String` can contain an **unpaired** surrogate when UTF-16 data is invalid. `codePoints()` preserves unpaired surrogate units as `int` values and does not guarantee that every element is a Unicode scalar value. When a data source must be valid, check encoding/surrogates and define an error-handling policy.

### 2.2. `isValidCodePoint` Does Not Mean "Defined"

`Character.isValidCodePoint(cp)` only checks the numeric range accepted by the `Character` API. It does not guarantee that Unicode has assigned a character to that code point, nor does it **exclude the surrogate range**:

```java
System.out.println(Character.isValidCodePoint(0x0378)); // true
System.out.println(Character.isDefined(0x0378));        // false
System.out.println(Character.isValidCodePoint(0xD800)); // true
System.out.println(Character.isValidCodePoint(0x110000)); // false
```

`U+0378` is within the valid numeric range but has not been assigned a Unicode character. `U+D800` is a surrogate code point within the numeric range but is **not a standalone Unicode scalar value**; exclude `U+D800`–`U+DFFF` if scalar values are required.

## 3. Commonly Used `Character` APIs

| API | What is it used for? | What must be understood correctly |
| --- | --- | --- |
| `Character.isLetter(int)` | Checks if a code point is a Unicode letter. | Some letters have no uppercase/lowercase; combining marks are usually not letters. |
| `Character.isAlphabetic(int)` | Checks the Alphabetic property. | Not identical to `isLetter`; includes additional related Unicode properties. |
| `Character.isDigit(int)` | Checks for a Unicode decimal digit. | Not limited to ASCII digits `0`–`9`. |
| `Character.getType(int)` | Reads the Unicode General Category. | For example `UPPERCASE_LETTER`, `NON_SPACING_MARK`, `OTHER_SYMBOL`, or `UNASSIGNED`. |
| `Character.isDefined(int)` | Checks if assigned/defined in the JDK's Unicode data. | Does not prove a font can render the character. |
| `Character.getName(int)` | Gets the Unicode name of the code point. | May be `null` if no name is defined. |
| `Character.UnicodeScript.of(int)` | Gets the Script property. | Includes `COMMON`, `INHERITED`, `UNKNOWN`. |
| `Character.UnicodeBlock.of(int)` | Gets the Unicode code block. | A block differs from a script; a point inside a block is not guaranteed to be assigned. |
| `Character.isJavaIdentifierStart/Part(int)` | Checks validity in a Java identifier position. | Different from account username rules or security policies. |
| `Character.isUnicodeIdentifierStart/Part(int)` | Checks against Java's Unicode Identifier profile. | Not a filter against visually similar characters. |

**Example:** The letter `A` has `isLetter == true` and script `LATIN`; the letter `Ж` has `isLetter == true` and script `CYRILLIC`; the digit `5` has `isDigit == true` yet script `COMMON`. Script is just **one property among many**.

## 4. `Character.UnicodeScript` and Three Special Values

Use `Character.UnicodeScript.of(int codePoint)` to get the Script property of **one** code point:

```java
System.out.println(
        Character.UnicodeScript.of('A')
); // LATIN

System.out.println(
        Character.UnicodeScript.of('Ж')
); // CYRILLIC

System.out.println(
        Character.UnicodeScript.of('中')
); // HAN
```

Not every code point belongs to a specific writing system:

- **`COMMON`:** common for digits, punctuation, various symbols, and shared emoji; for example `'5'` or `U+1F642`.
- **`INHERITED`:** combining marks whose script property depends on context; for example `U+0301` (COMBINING ACUTE ACCENT).
- **`UNKNOWN`:** no specific Script assigned; common for unassigned code points, such as `U+0378`.

In `"e\u0301"`, `e` has script `LATIN` while the combining acute accent has script `INHERITED`. This does not mean a Vietnamese word with combining marks belongs to "two languages".

### 4.1. `forName`, Aliases, and `valueOf`

`UnicodeScript` is an enum. You can obtain constants by Unicode name/alias or by enum constant name:

```java
System.out.println(
        Character.UnicodeScript.forName("Latn")
); // LATIN

System.out.println(
        Character.UnicodeScript.forName("latin")
); // LATIN

System.out.println(
        Character.UnicodeScript.valueOf("LATIN")
); // LATIN
```

`forName("Latn")` accepts Unicode Script name aliases; `valueOf("LATIN")` requires the **exact** enum constant name. `valueOf("Latn")` does not resolve aliases and will throw `IllegalArgumentException`.

`UnicodeScript.forName` can also throw `IllegalArgumentException` if the name is absent from the runtime's Unicode data, and `NullPointerException` when passed `null`. When reading user-supplied script names, handle these errors and do not assume every new script exists in every JDK.

`UnicodeScript.of` throws `IllegalArgumentException` for values outside the Unicode range, such as `0x110000`. You can use `Character.isValidCodePoint` to validate the input range beforehand.

### 4.2. `UnicodeScript` Is Not `UnicodeBlock`

`UnicodeBlock` tells you which **code point range** a code point sits in; `UnicodeScript` describes the **writing system property**. The two classifications are not interchangeable:

```java
int cp = 0x0378; // unassigned Unicode code point

System.out.println(Character.UnicodeBlock.of(cp));  // GREEK
System.out.println(Character.UnicodeScript.of(cp)); // UNKNOWN
System.out.println(Character.isDefined(cp));        // false
```

`U+0378` lies inside the `GREEK` block, but Unicode has not assigned a character to it, so its Script is `UNKNOWN`. Thus, **being in a block does not mean a character is defined or has the corresponding script**.

Nor is a `HAN` code point enough to tell whether text is Chinese or Japanese: multiple languages share certain scripts. `Script` is a code point property; if you need language detection, use context-aware methods.

## 5. Complete Java Program and Verified Output

Save the following content in **`UnicodeScriptDemo.java`**:

```java
import java.text.Normalizer;

public class UnicodeScriptDemo {
    private static void show(String label, int cp) {
        System.out.printf("%s U+%04X script=%s letter=%b defined=%b%n",
                label, cp,
                Character.UnicodeScript.of(cp),
                Character.isLetter(cp), Character.isDefined(cp));
    }

    public static void main(String[] args) {
        String deseret = new String(Character.toChars(0x10400));
        System.out.println("units=" + deseret.length());
        System.out.println("codePoints=" +
                deseret.codePointCount(0, deseret.length()));
        System.out.println("charLetter=" +
                Character.isLetter(deseret.charAt(0)));
        System.out.println("pointLetter=" +
                Character.isLetter(deseret.codePointAt(0)));

        show("Latin", 'A');
        show("Cyrillic", 'Ж');
        show("Han", '中');
        show("Digit", '5');
        show("Combining", 0x0301);
        show("Deseret", 0x10400);
        show("Unassigned", 0x0378);

        System.out.println("alias=" +
                Character.UnicodeScript.forName("Latn"));
        System.out.println("block=" +
                Character.UnicodeBlock.of(0x0378));
        System.out.println("typeUnassigned=" +
                (Character.getType(0x0378) == Character.UNASSIGNED));
        System.out.println("emoji=" +
                Character.UnicodeScript.of(0x1F642));

        String decomposed = "e\u0301";
        String composed = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);

        System.out.println("decomposedPoints=" +
                decomposed.codePointCount(0, decomposed.length()));
        System.out.println("composedPoints=" +
                composed.codePointCount(0, composed.length()));
        System.out.println("equalBeforeNfc=" +
                decomposed.equals(composed));
        System.out.println("sameAfterNfc=" +
                Normalizer.normalize(decomposed, Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(
                                composed, Normalizer.Form.NFC)));
    }
}
```

Compile and run with JDK 17+ (the code uses only APIs available since Java 15):

```bash
javac -encoding UTF-8 UnicodeScriptDemo.java
java UnicodeScriptDemo
```

Output verified with `javac` and `java` on **JDK 24**:

```text
units=2
codePoints=1
charLetter=false
pointLetter=true
Latin U+0041 script=LATIN letter=true defined=true
Cyrillic U+0416 script=CYRILLIC letter=true defined=true
Han U+4E2D script=HAN letter=true defined=true
Digit U+0035 script=COMMON letter=false defined=true
Combining U+0301 script=INHERITED letter=false defined=true
Deseret U+10400 script=DESERET letter=true defined=true
Unassigned U+0378 script=UNKNOWN letter=false defined=false
alias=LATIN
block=GREEK
typeUnassigned=true
emoji=COMMON
decomposedPoints=2
composedPoints=1
equalBeforeNfc=false
sameAfterNfc=true
```

Meaning of the results:

1. **`units=2`, `codePoints=1`:** One supplementary Deseret character takes two UTF-16 code units.
2. **`charLetter=false`, `pointLetter=true`:** Inspecting only the high surrogate via `charAt(0)` misclassifies it; `codePointAt(0)` returns the full code point.
3. **`Digit ... COMMON`:** The Script property is distinct from whether a character is a digit.
4. **`Combining ... INHERITED`:** A combining mark depends on context and must not be assumed to have the Latin script.
5. **`Unassigned ... UNKNOWN` and `block=GREEK`:** A block is just a code range and does not guarantee an assigned character.
6. **`decomposedPoints=2` and `composedPoints=1`:** NFC normalization can change the number of code points in a string considered Unicode-equivalent.
7. **`sameAfterNfc=true`:** After normalizing both strings under the same rule, `equals` can confirm they match. `equals` does not normalize automatically.

## 6. How Does Unicode Data Change Between JDKs?

`Character` methods rely on the Unicode data of the **Java runtime**. Below are milestones documented in official specifications:

| Java / JDK | `Character` Unicode version | Notes |
| --- | --- | --- |
| Java 15 | **13.0** | Baseline of the Java 15 module. |
| Java 17 | **13.0** | Same Unicode Character data level as Java 15. |
| Java 21 | **15.0** | Recognizes code points newer than Unicode 13. |
| Java 24 and 25 | **16.0** | Uses the Unicode 16 UCD. |
| Java 26 and 27 | **17.0** | Uses the Unicode 17 UCD. |

These are **published** milestones to explain compatibility, not a rule for guessing the Unicode version of future JDKs. Check the *Unicode Conformance* section in the `Character` JavaDoc of your deployed version for exact details.

When a JDK updates its Unicode database, results can change accordingly:

- `Character.isDefined(cp)` can change from `false` to `true` for a newly assigned code point.
- `Character.getType(cp)`, `isLetter(cp)`, and `isAlphabetic(cp)` may return new properties.
- `UnicodeScript.of(cp)` may return a specific script instead of `UNKNOWN`.
- `UnicodeScript` enum constants and aliases recognized by `forName` may grow as Unicode adds scripts.
- Other APIs using Unicode data, such as normalization or regex Unicode properties, should also be checked in **each API's** documentation.

### 6.1. Example of a Code Point Added by Unicode After Java 15

`U+1FAE0`, named **MELTING FACE**, was added in **Unicode 14.0**, after Unicode 13.0 supported by Java 15.

```java
int cp = 0x1FAE0;

System.out.println("JDK=" + Runtime.version().feature());
System.out.println("defined=" + Character.isDefined(cp));
System.out.println("script=" + Character.UnicodeScript.of(cp));
```

On **JDK 15** (Unicode 13): `defined=false` and `script=UNKNOWN`. On **JDK 24** (Unicode 16): `defined=true` and `script=COMMON`. The difference comes from **updated data**, not a bug in `Character`.

Do not confuse `isDefined(cp) == true` with "the machine has a font to display the glyph". `Character` works strictly with the runtime's Unicode character data; drawing text depends on fonts and the rendering environment.

### 6.2. Ensuring Consistent Results in Projects

If your application stores character classification decisions, filters user input, or enforces strict name validation:

1. **Pin the JDK version** across environments requiring compatibility and log runtime metadata when traceability is needed.
2. Test supplementary code points, combining marks, new scripts, unassigned code points, and mixed-script text **on the exact target JDK**.
3. Do not hard-code a list of scripts and assume it covers every future Unicode release.
4. When business rules require the **exact same Unicode version regardless of JDK**, manage a pinned Unicode dataset/library separately and test for consistency.
5. After upgrading the runtime, re-run critical Unicode data tests.

`Runtime.version().feature()` reports the feature version of the Java runtime; there is no standard public API on `Character` named `getUnicodeVersion()` to directly return the Unicode version. Consult the JavaDoc of the running JDK.

## 7. Application: Summarizing Scripts Present in a String

You can combine `UnicodeScript.of` with `codePoints()` to list the **specific** scripts in a string while skipping `COMMON`, `INHERITED`, and `UNKNOWN` when only concrete scripts are needed.

Standalone example **`ScriptSummary.java`**:

```java
import java.util.EnumSet;
import java.util.Set;

public class ScriptSummary {
    static Set<Character.UnicodeScript> specificScripts(String text) {
        EnumSet<Character.UnicodeScript> result =
                EnumSet.noneOf(Character.UnicodeScript.class);

        text.codePoints()
                .mapToObj(Character.UnicodeScript::of)
                .filter(script ->
                        script != Character.UnicodeScript.COMMON
                        && script != Character.UnicodeScript.INHERITED
                        && script != Character.UnicodeScript.UNKNOWN)
                .forEach(result::add);

        return result;
    }

    public static void main(String[] args) {
        System.out.println(specificScripts("Java 15!"));
        System.out.println(specificScripts("AЖ"));
        System.out.println(specificScripts("123!?"));
    }
}
```

Output in enum declaration order:

```text
[LATIN]
[LATIN, CYRILLIC]
[]
```

**Limitations to understand clearly:**

- This summarizes **the Script property per code point**, not a language detector.
- `COMMON` / `INHERITED` can carry context-dependent meaning. Unicode also defines the **Script_Extensions** property for characters used across multiple writing systems; `UnicodeScript.of` does not replace Script_Extensions analysis.
- A set containing multiple scripts **is not automatically anomalous data**: mixed-script text can be completely valid.
- Preventing identifier spoofing with look-alike characters (*confusables*) requires a dedicated Unicode security policy, such as one based on **UTS #39** and product requirements. A `UnicodeScript.of` check alone is not enough to determine whether a name is safe.

## 8. Vietnamese Diacritics, Normalization, and Multiple Code Points

An accented letter can be written as a **precomposed code point** or as a **base character + combining marks**:

```java
import java.text.Normalizer;

String precomposed = "\u00E9"; // U+00E9: e with acute accent
String decomposed = "e\u0301"; // e + U+0301

System.out.println(precomposed.equals(decomposed)); // false
System.out.println(
        Normalizer.normalize(precomposed, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(
                        decomposed, Normalizer.Form.NFC))
); // true
```

The initial result is `false` because `String.equals` compares sequences of UTF-16 units and the two strings have different code point counts. `Normalizer.Form.NFC` brings both values to a normalized form suitable for the canonical comparison in this example.

When classifying `"e\u0301"`:

- `e` has `UnicodeScript.LATIN` and is a letter.
- The mark `U+0301` has `UnicodeScript.INHERITED`, typically with category `NON_SPACING_MARK`.
- Filtering letters solely with `Character.isLetter` and stripping all combining marks could strip accents from Vietnamese data even though the user entered valid text.

NFC does **not** solve language detection, locale-sensitive case conversion, or confusable prevention on its own. Define a clear normalization policy for each business case; do not silently mutate data when verbatim preservation is required.

For **whole-string** case conversion, `String.toUpperCase(Locale)` / `toLowerCase(Locale)` are usually more appropriate than `Character.toUpperCase(int)` / `toLowerCase(int)` because they handle locale, context, and one-to-many character mappings. Avoid using simple code-point-by-code-point conversion tables across all languages.

## 9. Common Mistakes

| Scenario | Why is it wrong? | How to avoid it |
| --- | --- | --- |
| Using `Character.isLetter(text.charAt(i))` for all Unicode | `charAt` may return only half of a surrogate pair. | Iterate `codePoints()` or use `codePointAt`, calling the `int` overload. |
| Using `String.length()` as visible character count | Counts UTF-16 units, ignoring grapheme clusters. | Use `codePointCount` for code points; a grapheme algorithm for visible clusters. |
| Assuming `isValidCodePoint` proves a Unicode character exists | Only checks numeric range; includes unassigned code points and surrogates. | Distinguish `isDefined`, Unicode scalar values, and numeric range. |
| Using `UnicodeBlock` as `UnicodeScript` | A block is a code range; a script is a writing system property. | Pick the exact property type you need. |
| Treating `COMMON` or `INHERITED` as Latin | These values have specific meanings and often depend on context. | Preserve the property and process at string/cluster level when needed. |
| Treating a script as a language | One script can be used by many languages. | Use a language identification tool when the task truly requires it. |
| Calling `UnicodeScript.valueOf("Latn")` | `valueOf` requires the exact enum constant name. | Use `UnicodeScript.forName("Latn")` for Unicode aliases. |
| Assuming all JDKs share the same Script enum and `isDefined` | Unicode data changes across releases. | Pin the JDK, check Unicode Conformance, and test after upgrades. |
| Using `isDefined` to conclude a glyph/font exists | The API does not inspect fonts. | Verify the rendering environment separately. |
| Treating a mixed-script check as enough to secure usernames | Confusables, Script_Extensions, common characters, and combining marks exist. | Apply a tested Unicode security policy. |

## 10. Self-Check

**1. Why is `Character.isLetter(deseret.charAt(0))` `false` while `Character.isLetter(deseret.codePointAt(0))` is `true`?**

Because `charAt(0)` reads only the high surrogate of `U+10400`; `codePointAt(0)` reads the complete UTF-16 pair.

**2. Why is `UnicodeBlock.of(0x0378)` `GREEK` while `UnicodeScript.of(0x0378)` is `UNKNOWN`?**

Because `U+0378` sits in the Greek block but has not been assigned a character by Unicode. A block identifies a code region, whereas a script is a property assigned to a character.

**3. Does `UnicodeScript.INHERITED` on the acute accent mean `"e\u0301"` is not Latin text?**

No. That is the property of the **combining mark**; you need to consider the base character, normalization, and context.

**4. Why does `Character.isDefined(0x1FAE0)` differ between JDK 15 and JDK 24?**

Because Unicode 14.0 added this code point, whereas JDK 15 uses Unicode 13.0 and JDK 24 uses Unicode 16.0.

**5. When do you use `forName("Latn")` instead of `valueOf("LATIN")`?**

Use `forName` when accepting a Unicode script name/alias; use `valueOf` when you have the exact enum constant name.

## Key Takeaways

- **`char` is a 16-bit UTF-16 code unit; `int` can hold a full Unicode code point.** Do not overlook surrogate pairs.
- **`UnicodeScript` differs from `UnicodeBlock`, `getType`, and `isDefined`.** Know exactly which property you are querying.
- **`COMMON`, `INHERITED`, and `UNKNOWN` are all meaningful results**, not API errors.
- **`Character`'s Unicode data depends on the JDK version.** Java 15 supports Unicode 13, while newer JDKs ship updated standards.
- **Script is not language; normalization, graphemes, and identifier security are distinct problems**, each requiring its own rules.

### Still-Applicable References

- [Oracle Java 15 – Character](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/Character.html) — Java 15's Unicode 13 data, UTF-16, and the Character API.
- [Oracle Java 27 – Character](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html) — Unicode Conformance and Character data in newer JDKs.
- [Oracle Java 27 – Character.UnicodeScript](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.UnicodeScript.html) — Script, `of`, `forName`, and enum values.
- [Oracle Java 27 – Character.UnicodeBlock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.UnicodeBlock.html) — Unicode block definitions.
- [Oracle Java – Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html) — NFC and Unicode normalization forms.
- [Unicode Standard Annex #24 – Script](https://www.unicode.org/reports/tr24/) — Script and Script_Extensions.
- [Unicode Technical Standard #39](https://www.unicode.org/reports/tr39/) — Dedicated Unicode security mechanisms.
