# Named-Group Backreferences in Java Regex

## 1. Concept and Purpose

A **named capturing group** stores a matched substring under a readable name. A **named backreference** requires a later position in the same match to contain **the exact text that group just captured**. This feature has been available since Java 7 and continues to be supported in `java.util.regex.Pattern` in modern JDKs.

For example, the format `AB-123-AB` requires the two letter codes at the start and end to be identical. Checking both parts with the same `[A-Z]{2}` pattern only ensures *the same data shape*, whereas `\k<code>` ensures *the same actual value*.

| Syntax | Meaning | Usage Context |
| --- | --- | --- |
| `(?<code>[A-Z]{2})` | Captures exactly two uppercase ASCII letters and names the group `code` | Inside the regular expression |
| `\k<code>` | Matches the exact string captured by group `code` in the current match | Inside the regular expression |
| `matcher.group("code")` | Retrieves the string for group `code` after `find()` or `matches()` succeeds | Java API |
| `${code}` | Inserts the string for group `code` into the replacement text | Replacement string of `replaceAll`/`appendReplacement` |
| `\1` | Numbered backreference to the first capturing group | Inside the regular expression |

**Note:** `\k<code>`, `group("code")`, and `${code}` solve three different tasks: enforcing repetition during *matching*, reading the result after *matching*, and emitting the result during *replacement*.

## 2. Step-by-Step Matching Mechanism

Consider the regex (written in raw regex syntax, not yet escaped for a Java string):

```regex
(?<code>[A-Z]{2})-\d{3}-\k<code>
```

Given the input `AB-123-AB`, the regex engine performs:

1. `(?<code>[A-Z]{2})` matches `AB` and stores `code = "AB"`.
2. `-` matches the hyphen, `\d{3}` matches `123`, and `-` matches the next hyphen.
3. `\k<code>` requires the exact `AB` captured in step 1; therefore the input is valid.

`AB-123-CD` is invalid: `CD` is still two uppercase letters, but **differs from `AB`**. A backreference does not re-run `[A-Z]{2}` to accept any arbitrary value; it compares against the stored value. Each time `Matcher.find()`/`matches()` performs a new match, group values are established for that match.

## 3. Standalone Java Example: Validating Repeated Codes

Create the file **`NamedGroupBackreferenceDemo.java`**:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class NamedGroupBackreferenceDemo {
    public static void main(String[] args) {
        Pattern pattern = Pattern.compile(
                "(?<prefix>[A-Z]{2})-(?<number>\\d{3})-\\k<prefix>");

        String[] samples = {
                "AB-123-AB",
                "AB-123-CD",
                "XY-007-XY"
        };

        for (String input : samples) {
            Matcher matcher = pattern.matcher(input);
            if (matcher.matches()) {
                System.out.printf(
                        "%s -> match, prefix=%s, number=%s%n",
                        input,
                        matcher.group("prefix"),
                        matcher.group("number"));
            } else {
                System.out.printf("%s -> no match%n", input);
            }
        }
    }
}
```

Run on JDK 17 or later (the code also uses only regex APIs available since Java 7):

```bash
javac -encoding UTF-8 NamedGroupBackreferenceDemo.java
java NamedGroupBackreferenceDemo
```

Output:

```text
AB-123-AB -> match, prefix=AB, number=123
AB-123-CD -> no match
XY-007-XY -> match, prefix=XY, number=007
```

Explanation: `Matcher.matches()` requires the **entire string** to match the regex. If you want to find a matching segment inside longer text, use `Matcher.find()` and only read `group("prefix")`/`group("number")` after a match is found. `Pattern` can be compiled once and reused; each `Matcher` instance holds the state of an individual match attempt.

### Two Layers of Escaping in Java

The regex needs `\d` and `\k<prefix>`, while `\` is also the escape character in a **Java string literal**. Therefore you must write:

- Raw regex: `(?<prefix>[A-Z]{2})-\d{3}-\k<prefix>`
- Java string: `"(?<prefix>[A-Z]{2})-\\d{3}-\\k<prefix>"`

Writing `"\k<prefix>"` directly in a Java string causes a compile-time escape error; forgetting to escape is a common mistake when moving regexes from documentation into source code.

## 4. Applying with Vietnamese and Unicode

A **group name** in `(?<name>...)`/`\k<name>` must consist of ASCII letters `A–Z`/`a–z` and digits `0–9`, starting with a letter; for example `word` and `ma2` are valid, whereas `ten_nhom`, `2word`, and `từ` are invalid. The **captured content** can certainly be Unicode, including Vietnamese.

For accented words, `[\p{L}\p{M}]+` accepts both *Letter* characters and combining *Mark* characters, making it more suitable than `[A-Za-z]+`. Two Unicode encodings can look identical while having different code point sequences, such as `é` (U+00E9) and `e` + U+0301. When consistent matching is required, normalize data to the same form (typically NFC) before applying backreferences.

Create the file **`UnicodeNamedBackreferenceDemo.java`**:

```java
import java.text.Normalizer;
import java.util.regex.Pattern;

public class UnicodeNamedBackreferenceDemo {
    public static void main(String[] args) {
        String regex = "(?<word>[\\p{L}\\p{M}]+)\\s+\\k<word>";
        Pattern strict = Pattern.compile(regex);

        String same = "học học";
        String differentCase = "học Học";
        String mixedNormalization = "café cafe\u0301";

        System.out.println("same=" + strict.matcher(same).matches());
        System.out.println("caseChanged=" + strict.matcher(differentCase).matches());
        System.out.println("mixedNormalization="
                + strict.matcher(mixedNormalization).matches());

        Pattern ignoreCase = Pattern.compile(
                regex, Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);
        System.out.println("unicodeIgnoreCase="
                + ignoreCase.matcher(differentCase).matches());

        String normalized = Normalizer.normalize(
                mixedNormalization, Normalizer.Form.NFC);
        System.out.println("normalized="
                + strict.matcher(normalized).matches());
    }
}
```

Run:

```bash
javac -encoding UTF-8 UnicodeNamedBackreferenceDemo.java
java UnicodeNamedBackreferenceDemo
```

Output:

```text
same=true
caseChanged=false
mixedNormalization=false
unicodeIgnoreCase=true
normalized=true
```

**Why?** By default, comparison is case-sensitive, so `học` and `Học` differ. With `CASE_INSENSITIVE | UNICODE_CASE`, Java applies Unicode case-insensitive rules during matching. These two flags **do not automatically normalize NFC/NFD**; `Normalizer.normalize` resolves Unicode representation differences prior to comparison. If the input uses Unicode whitespace beyond ASCII, consider `Pattern.UNICODE_CHARACTER_CLASS` for how predefined classes such as `\s`, `\w`, and `\d` are interpreted.

## 5. Distinguishing Backreferences from Group Access and Replacement

The following snippet illustrates replacement (placed inside a Java method, with `import java.util.regex.Pattern;`):

```java
Pattern p = Pattern.compile("(?<code>[A-Z]{2})-(?<digits>\\d{3})");
String result = p.matcher("AB-123 XY-007")
                 .replaceAll("${digits}/${code}");
System.out.println(result); // 123/AB 007/XY
```

`${digits}` and `${code}` **only emit already-captured content into the replacement string**; they do not require any part of the input to repeat. Conversely, `\k<code>` lives inside the regex and participates in deciding whether a match succeeds. When replacing with user-supplied text, use `Matcher.quoteReplacement(text)` if `$` and `\` must be preserved literally; otherwise they may be interpreted as replacement syntax.

Named groups still have **group numbers**, so they can be read with `group(1)` or referenced with `\1` where appropriate. However, `\k<name>` is more resilient when adding or removing earlier capturing groups. Use `(?:...)` when you only need structural grouping without capturing a value, avoiding unnecessary shifts in group numbering.

## 6. Common Errors and Limitations

1. **Invalid or duplicate group names:** `(?<ten_nhom>...)`, `(?<2ten>...)`, and declaring the same name twice are invalid in Java regex. Names are case-sensitive; you must use the exact same name in `\k<name>` and `group("name")`.
2. **Referencing a non-existent group:** A regex containing `\k<missing>` with no corresponding declared group fails when compiling `Pattern` (`PatternSyntaxException`). Calling `group("missing")` after a valid match also throws `IllegalArgumentException`.
3. **Forgetting Java escaping:** The expression `\k<name>` must be written `\\k<name>` in a Java string literal; similarly `\p{L}` requires `\\p{L}`.
4. **Confusing full-string matching with substring search:** `matches()` checks the entire input; `find()` scans for subsequences. Do not call `group(...)` without a successful match (otherwise you may get `IllegalStateException`).
5. **Confusing "same pattern" with "same text":** Using `[A-Z]{2}` twice accepts `AB-CD`; using `(?<x>[A-Z]{2})-\\k<x>` accepts input only when the later part equals the earlier part (under the selected matching mode).
6. **Ignoring Unicode normalization:** Strings that look identical when rendered can have different code point sequences; normalize inputs when business rules treat them as equivalent, and choose your case policy explicitly.
7. **Using regex for complex nested structures:** Backreferences work well for checking a repeated segment or simple identifier/delimiter pairs; they do not replace a parser for XML, HTML, or recursive languages. For very large or untrusted inputs, avoid patterns with nested quantifiers that can cause excessive backtracking.

## 7. Key Takeaways and Self-Check

- `(?<name>...)` **captures and names**; `\k<name>` **enforces repeating the exact captured value**.
- In Java strings, backslashes must be escaped; for example, `"(?<id>\\d+)-\\k<id>"` accepts `"123-123"` and rejects `"123-456"`.
- For Unicode, separate **character matching rules** (`\p{L}`, `\p{M}`), **case rules** (`UNICODE_CASE`), and **character normalization** (`Normalizer`).
- Use `matcher.group("name")` when reading results and `${name}` when replacing; neither operation checks for repeated text on its own.

**Official API documentation:** [Pattern — named capturing groups, backreferences, and Unicode](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html); [Matcher — group(String), matches/find, replaceAll](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Matcher.html); [Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html).
