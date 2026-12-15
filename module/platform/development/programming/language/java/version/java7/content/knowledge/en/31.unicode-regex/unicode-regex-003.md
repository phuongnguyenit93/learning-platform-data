# Java Unicode Regex: Replacing Text Using Named Groups

## 1. Objective

When you need to locate structured components in text and then **reorder or reconstruct the content**, named capturing groups let you assign names to each part instead of remembering group numbers. This technique remains widely used in modern Java. All complete programs below are compatible with **Java 17+**.

Example: transform `Nguyễn, An; Trần, Bình` into `An Nguyễn; Bình Trần` while preserving Vietnamese diacritics, semicolons, and whitespace outside the replaced regions.

Three concepts to distinguish:

- **Regex:** `(?<ho>...)` declares a capturing group named `ho`, identifying the text segment to extract.
- **Replacement:** `${ho}` inserts the content of group `ho` from **each match**; `${ten} ${ho}` swaps the order of the two groups.
- **Matcher:** `matcher.group("ho")` reads the named group's content after `find()` or `matches()` succeeds; use it when data needs programmatic processing before replacement.

A replacement operation only alters regions matched by the regex; the rest of the string is preserved. Regex validates **character patterns**, not real-world text semantics (such as authentic person names or valid calendar dates).

## 2. Standard Syntax

| Context | Syntax | Function |
|---|---|---|
| Regex | `(?<name>pattern)` | Captures a segment and names it `name` |
| Replacement string | `${name}` | Inserts the named group's value into the output |
| Java API | `matcher.group("name")` | Accesses the named group of a successful match |
| Replacement string | `$1`, `$2` | References groups by number (still supported, but harder to maintain in long patterns) |
| Regex | `\k<name>` | Backreference to a group **inside the regex**; distinct from `${name}` in replacements |

Group names in `java.util.regex.Pattern` start with an ASCII letter `A–Z`/`a–z`; subsequent characters are ASCII letters or digits. For example, `firstName` and `code2` are valid; `first_name`, `tên`, and `2code` are invalid. Do not declare duplicate names in the same regex. Named groups are also numbered like ordinary capturing groups.

**Two layers of escaping:** When placing a regex inside a Java string, `\` must be written as `\\`. For instance, the regex `\p{L}+` requires the Java string `"\\p{L}+"`. The replacement syntax `${name}` belongs to `Matcher`; it is not Java string variable interpolation.

## 3. Example: Swapping Name Components with Unicode Accents

Create the file `NamedGroupReplaceDemo.java`:

~~~java
import java.util.regex.Pattern;

public class NamedGroupReplaceDemo {
    public static void main(String[] args) {
        String input = "Nguyễn, An; Trần, Bình";

        Pattern pattern = Pattern.compile(
                "(?<ho>[\\p{L}\\p{M}]+),\\s*(?<ten>[\\p{L}\\p{M}]+)");

        String result = pattern.matcher(input)
                .replaceAll("${ten} ${ho}");

        System.out.println(result);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 NamedGroupReplaceDemo.java
java NamedGroupReplaceDemo
~~~

Exact output:

~~~text
An Nguyễn; Bình Trần
~~~

Explanation:

1. `(?<ho>[\\p{L}\\p{M}]+)` captures `Nguyễn` or `Trần`.
2. `,\\s*` matches the comma and any whitespace after the comma.
3. `(?<ten>[\\p{L}\\p{M}]+)` captures `An` or `Bình`.
4. `replaceAll("${ten} ${ho}")` builds the new text in given-name, then family-name order.
5. The `; ` delimiter and spacing between the two entries do not match the regex and are preserved.

`\p{L}` matches Unicode characters in the **Letter** category; `\p{M}` matches **Mark** (combining marks). Combining both handles accented text in both precomposed form and base-letter-plus-combining-mark form. Using `[A-Za-z]` would drop many Vietnamese letters. Do not assume `\w` under default settings always means "all Unicode letters".

**Intentional scope limit:** the example above matches exactly *one word before the comma* and *one word after the comma*. Multi-word names, hyphens, or apostrophes require a custom pattern tailored to the input format. This regex is not a general-purpose person-name parser.

## 4. Choosing the Right API

| Need | API |
|---|---|
| Replace all matching segments | `pattern.matcher(text).replaceAll(replacement)` |
| Replace only the first matching segment | `pattern.matcher(text).replaceFirst(replacement)` |
| Concise one-off usage | `text.replaceAll(regex, replacement)` |
| Read each group and replace with custom logic | `matcher.find()` + `matcher.group(name)` + `appendReplacement` |
| Only validate the entire input | `matcher.matches()` |

`String.replaceAll(regex, replacement)` also understands `${name}` because it uses Java's regex engine. When a pattern is invoked repeatedly, compile `Pattern` once and create a `Matcher` per string. By contrast, `String.replace(...)` performs **literal** replacement and does not support named groups.

Example transforming `AB-123` into `123/AB`:

~~~java
import java.util.regex.Pattern;

public class CodeReplaceDemo {
    public static void main(String[] args) {
        String input = "Mã AB-123, mã CD-456.";
        Pattern code = Pattern.compile(
                "(?<prefix>[A-Z]{2})-(?<number>[0-9]{3})");

        System.out.println(code.matcher(input)
                .replaceAll("${number}/${prefix}"));
        System.out.println(code.matcher(input)
                .replaceFirst("${number}/${prefix}"));
    }
}
~~~

Output:

~~~text
Mã 123/AB, mã 456/CD.
Mã 123/AB, mã CD-456.
~~~

The code uses `[0-9]` because the rule allows only ASCII digits. If broader Unicode digits are required, define the specification and character mode explicitly rather than inferring it from `\d`.

### Reading Named Groups Directly

~~~java
Pattern p = Pattern.compile("(?<key>[A-Z]+)=(?<value>[0-9]+)");
var m = p.matcher("A=1; BB=20");

while (m.find()) {
    System.out.println(m.group("key") + " -> " + m.group("value"));
}
~~~

This is an **illustrative snippet inside a method**, with `import java.util.regex.Pattern;`. Output:

~~~text
A -> 1
BB -> 20
~~~

Only call `group("key")` after `find()` or `matches()` returns `true`; without a match, `IllegalStateException` is thrown. If an optional group did not participate in the match, `group("name")` returns `null`; if it participated and matched an empty string, it returns `""`. A non-existent group name throws `IllegalArgumentException`.

## 5. Dynamic Replacement with Named Groups

A fixed template string like `"${ten} ${ho}"` works when you only need to reassemble captured parts. If each match needs transformation (uppercasing labels, lookup, normalizing fields), use a `find`/`group` loop together with `appendReplacement`/`appendTail`.

Create the file `DynamicNamedReplaceDemo.java`:

~~~java
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class DynamicNamedReplaceDemo {
    public static void main(String[] args) {
        String input = "tên=Nguyễn; giá=100$";
        Pattern pair = Pattern.compile(
                "(?<field>[\\p{L}\\p{M}]+)=(?<value>[^;]+)");

        Matcher matcher = pair.matcher(input);
        StringBuilder result = new StringBuilder();

        while (matcher.find()) {
            String replacement =
                    matcher.group("field").toUpperCase(Locale.ROOT)
                    + "=[" + matcher.group("value") + "]";

            matcher.appendReplacement(
                    result, Matcher.quoteReplacement(replacement));
        }
        matcher.appendTail(result);

        System.out.println(result);
    }
}
~~~

Run:

~~~bash
javac --release 17 DynamicNamedReplaceDemo.java
java DynamicNamedReplaceDemo
~~~

Output:

~~~text
TÊN=[Nguyễn]; GIÁ=[100$]
~~~

`matcher.group("field")` and `group("value")` retrieve data from the **current match**. `Locale.ROOT` keeps uppercasing independent of the host machine's default locale; if language-specific casing rules are needed, choose the appropriate locale.

**Why must you use `Matcher.quoteReplacement`?** Inside a `Matcher` replacement, `$` can introduce a group reference and `\` is used for escaping. Dynamic values such as `100$`, `Giá $5`, file paths containing `\`, or user-supplied strings must be inserted **literally**. `quoteReplacement` ensures these characters are not interpreted as replacement syntax.

`appendReplacement` appends the text before the match and the new replacement to `StringBuilder`. `appendTail` appends the remaining text after the last match; omitting this step drops trailing data. `StringBuilder` is supported in this overload on Java 17+.

Modern Java also provides `Matcher.replaceAll(Function<MatchResult,String>)` to compute replacements via a lambda. On **Java 17**, `MatchResult` has `group(int)` but does not yet have `group(String)`; therefore, the clearest example using named groups is `Matcher.group("field")` inside a loop. Even with a lambda, literal replacement values containing `$` or `\` still require `Matcher.quoteReplacement`.

## 6. Unicode: Combining Marks and Normalization

A letter such as `é` can be represented as a single precomposed character (NFC) or as `e` + combining acute accent (NFD). Consequently, two strings that look identical can have different Unicode code points. `\p{L}` captures letters; `\p{M}` captures combining marks; and `Normalizer` normalizes text according to business requirements.

Create the file `UnicodeNamedReplaceDemo.java`:

~~~java
import java.text.Normalizer;
import java.util.regex.Pattern;

public class UnicodeNamedReplaceDemo {
    public static void main(String[] args) {
        // Letter e + combining acute accent, followed by ", An".
        String input = "Cafe\u0301, An";
        String normalized = Normalizer.normalize(
                input, Normalizer.Form.NFC);

        Pattern name = Pattern.compile(
                "(?<family>[\\p{L}\\p{M}]+),\\s*(?<given>[\\p{L}\\p{M}]+)");

        System.out.println(name.matcher(normalized)
                .replaceAll("${given} ${family}"));
    }
}
~~~

Run:

~~~bash
javac --release 17 UnicodeNamedReplaceDemo.java
java UnicodeNamedReplaceDemo
~~~

Output:

~~~text
An Café
~~~

Apply NFC normalization only when appropriate for processing or storage requirements; it alters the underlying string representation. Do not arbitrarily strip accents or change letter case when the task is solely to reorder groups.

**Unicode code points vs. visible characters:** `Matcher.start()` and `end()` use indices in UTF-16 code units. An accented character with combining marks, an emoji, or a joined character sequence can span multiple code points. Do not use `end() - start()` as the count of characters visible to a user. Java 17 supports `\X` to match a *grapheme cluster* when a task requires handling user-perceived characters; however, it can also match emoji, spaces, etc., so do not blindly replace `[\p{L}\p{M}]+` in name-matching patterns.

`Pattern.UNICODE_CHARACTER_CLASS` or the `(?U)` flag expands the meaning of several shorthand character classes, such as `\w`, to Unicode definitions. For this replacement task, spelling out `\p{L}` and `\p{M}` explicitly makes the matching criteria clear to readers.

## 7. Literals, Escaping, and Mistakes to Avoid

### Regex and Replacement Are Two Different Syntax Languages

| Value you have | Goal | How to use |
|---|---|---|
| `(?<code>[A-Z]+)` | Find structure with regex | `Pattern.compile(regex)` |
| `${code}` | Insert group content in replacement | `matcher.replaceAll(replacement)` |
| `a+b?` entered by user | Search for exact literal string | `Pattern.quote(userInput)` |
| `Giá $5` entered by user | Insert verbatim as replacement | `Matcher.quoteReplacement(userText)` |

The two quoting methods are not interchangeable: `Pattern.quote` protects the **search pattern**; `Matcher.quoteReplacement` protects the **replacement string**.

Example: the snippet below goes inside a Java method, importing `java.util.regex.Matcher` and `java.util.regex.Pattern`:

~~~java
String userText = "Giá $5";
String safe = Pattern.compile("(?<item>book)")
        .matcher("book")
        .replaceAll(Matcher.quoteReplacement(userText));
System.out.println(safe); // Giá $5
~~~

If you passed `userText` directly to `replaceAll(userText)`, the `$` sign could be parsed as a group reference and corrupt the output.

| Mistake | Fix |
|---|---|
| Writing `$name` to access a named group | Use `${name}` in the replacement string. |
| Using `${name}` as a backreference inside the regex | Use `\k<name>` **inside the regex**. |
| Writing `(?<first_name>...)` or accented group names | Change to a valid name such as `firstName`. |
| Forgetting escapes in a Java string | Write `"\\p{L}"` so the regex receives `\p{L}`. |
| Calling `group(name)` before `find()` succeeds | Verify the match result before reading groups. |
| Inserting dynamic replacements containing `$` or `\` | Wrap with `Matcher.quoteReplacement`. |
| Forgetting `appendTail` | Call it after the loop to preserve trailing text. |
| Using `String.replace` for regex processing | Use `String.replaceAll` or `Matcher`. |
| Assuming a simple pattern matches all names or valid dates | Test input formats; when valid dates are required, validate values with `java.time`. |

**Performance and safety:** `Pattern` is immutable and can be shared, whereas `Matcher` is stateful and must not be shared across threads. Avoid concatenating untrusted text directly into a regex; use `Pattern.quote` when it is a literal string. Avoid regexes with nested quantifiers prone to excessive backtracking, enforce business-appropriate input size limits, and test worst-case inputs.

## 8. Implementation Checklist and Exercise

When building a replacement solution with named groups:

1. Identify the exact fields to capture, fields to keep unchanged, and delimiters.
2. Use descriptive group names (`prefix`, `number`, `given`, ...), and choose Unicode classes matching the specification.
3. Remember to escape regexes inside Java strings (`\\p{L}`, `\\s`).
4. For fixed templates, use `${name}` with `replaceAll` or `replaceFirst`.
5. For logic-driven replacements, use `find()`, `group(name)`, `appendReplacement`, `appendTail`, and `quoteReplacement`.
6. Test no-match inputs, multiple matches, optional groups, accented Vietnamese text, inputs containing `$`/`\`, and required Unicode variants.

**Exercise:** Transform `"SP-042 và DV-105"` into `"042 (SP) và 105 (DV)"`, using two named groups `type` and `id`.

Solution (code inside a method, with `import java.util.regex.Pattern;`):

~~~java
String input = "SP-042 và DV-105";
Pattern p = Pattern.compile(
        "(?<type>[A-Z]{2})-(?<id>[0-9]{3})");
String output = p.matcher(input)
        .replaceAll("${id} (${type})");
System.out.println(output); // 042 (SP) và 105 (DV)
~~~

This solution specifies that the type code consists of exactly two uppercase ASCII letters and the ID consists of exactly three ASCII digits. If real-world data differs, adjust the regex according to the specification rather than expanding it implicitly.

## 9. Official Reference Documentation

- [Pattern — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/Pattern.html): named groups, Unicode character classes, Unicode flags, and regex syntax.
- [Matcher — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/Matcher.html): `group(name)`, `replaceAll`, `replaceFirst`, `appendReplacement`, `appendTail`, and `quoteReplacement`.
- [MatchResult — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/MatchResult.html): API for reading groups from a match result.
- [Normalizer — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): normalizing Unicode representations.

The techniques in this lesson use standard Java libraries that remain actively supported, ensuring you learn skills applicable to modern development.