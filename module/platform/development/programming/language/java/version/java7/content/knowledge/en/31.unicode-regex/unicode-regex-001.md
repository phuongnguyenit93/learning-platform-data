# Named Capturing Groups and Accessing Results by Name in Java Regex

## Objective

A **named capturing group** lets you attach a meaningful name to the part of the input that matches a regular expression. Instead of accessing results only with `matcher.group(1)`, `matcher.group(2)`, you can use a name such as `matcher.group("year")`. This makes code easier to read, especially when a regex has many groups and its structure needs changes later.

For example, `(?<prefix>[A-Z]{2})-(?<year>\d{4})` matches `HD-2026` and captures `prefix = "HD"`, `year = "2026"`. Named groups have been supported since Java 7 and **are still used in modern Java versions**. This lesson uses self-contained Java 17+ programs, including Unicode examples suited to the Unicode Regex context.

## 1. Syntax and Related APIs

| Syntax / Call | Role |
| --- | --- |
| `(?<code>[A-Z]{2})` | Names a capturing group `code` that matches two uppercase letters. |
| `matcher.group("code")` | Reads the text captured by group `code` in the most recent successful match. |
| `matcher.start("code")` | Start index of the group (inclusive). |
| `matcher.end("code")` | End index of the group (exclusive). |
| `\k<code>` | Backreference to the content of group `code` directly **inside the regex**. |
| `${code}` | Inserts the result of group `code` into the **replacement string** of `Matcher.replaceAll` or `replaceFirst`. |
| `(?:...)` | Groups a subexpression without creating a new capturing group. |

Full structure: `(?<groupName>subRegex)`. A group name starts with an ASCII letter `A-Z` or `a-z`, and subsequent characters may only be ASCII letters or digits `0-9`. Names like `userId` and `year2` are valid; `2year`, `user_id`, and `tên` are invalid. Two groups with the same name cannot be declared in the same `Pattern`. This is a **rule for group names**, not a restriction on the content a group is allowed to match: a group named `name` can still capture Unicode letters.

Named groups are still **numbered** in the order of the opening parentheses of capturing groups. `group(0)` or `group()` is the entire matched region; `group(1)` is the first capturing group. `(?:...)` does not participate in numbering. Once a group is named, prefer reading by name for maintainability.

Version note: named groups and `group(String)` have existed since **Java 7**, while `start(String)` and `end(String)` were added in **Java 8**. All of them remain supported.

### Double Escaping When Writing Regex in a Java String

Both Java string literals and regex use backslashes. Therefore:

| Regex to run | Written in Java source |
| --- | --- |
| `\d{4}` | `"\\d{4}"` |
| `\k<word>` | `"\\k<word>"` |
| `\p{L}+` | `"\\p{L}+"` |

Writing `"\d"` in Java will not compile because `\d` is not a valid Java string escape.

## 2. Finding Multiple Matches and Reading by Name

Save as **`NamedGroupsDemo.java`**:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class NamedGroupsDemo {
    public static void main(String[] args) {
        String input = "HD-2026; AB-2048";
        Pattern pattern = Pattern.compile(
                "(?<prefix>[A-Z]{2})-(?<year>\\d{4})");
        Matcher matcher = pattern.matcher(input);

        while (matcher.find()) {
            System.out.printf(
                    "%s | %s | %s | [%d, %d)%n",
                    matcher.group(),
                    matcher.group("prefix"),
                    matcher.group("year"),
                    matcher.start("prefix"),
                    matcher.end("prefix"));
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 NamedGroupsDemo.java
java NamedGroupsDemo
~~~

Exact output:

~~~text
HD-2026 | HD | 2026 | [0, 2)
AB-2048 | AB | 2048 | [9, 11)
~~~

**Explanation:**

1. `Pattern.compile` creates a compiled regex, and `pattern.matcher(input)` creates a `Matcher` bound to the input string.
2. Each time `find()` succeeds, the `Matcher` points to the next matching **subsequence**. Here there are two matches: `HD-2026` and `AB-2048`.
3. `group()` is the entire matched subsequence; `group("prefix")` returns `HD` or `AB`; `group("year")` returns `2026` or `2048`.
4. The interval `[start, end)` includes the start index and excludes the end index. Therefore `AB` is at `[9, 11)`.

**Choosing the right matching method:** `find()` searches for a matching subsequence; `matches()` requires the **entire** string to match; `lookingAt()` requires a match starting at the beginning of the string but not necessarily reaching the end. After a failed match operation, you must not read groups as if a match had succeeded.

## 3. Optional Groups: `null` vs. `""`

When a group `(?<name>...)` lies inside an optional part and **did not participate** in the match, `group("name")` returns `null`, while `start("name")` and `end("name")` return `-1`. If the group actually participated but **matched an empty string**, `group("name")` returns `""` and both indices are equal. Do not conflate these two cases.

Save as **`OptionalGroupDemo.java`**:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class OptionalGroupDemo {
    public static void main(String[] args) {
        Pattern pattern = Pattern.compile(
                "(?<key>[A-Z]+)(?:=(?<value>.*))?");

        for (String input : new String[] {
                "MODE", "LEVEL=", "COLOR=blue" }) {
            Matcher matcher = pattern.matcher(input);
            if (matcher.matches()) {
                String value = matcher.group("value");
                System.out.println(input + " -> "
                        + (value == null ? "(missing)" : "[" + value + "]"));
            }
        }
    }
}
~~~

Run `javac -encoding UTF-8 OptionalGroupDemo.java` then `java OptionalGroupDemo`:

~~~text
MODE -> (missing)
LEVEL= -> []
COLOR=blue -> [blue]
~~~

The subexpression `(?:=(?<value>.*))?` allows the entire `=...` part to be absent. Using `?:` prevents the outer wrapper from becoming a new capturing group. If you want to disallow empty values, consider changing `.*` to `.+` and clearly specifying which inputs are valid.

## 4. Named Backreferences and Named Replacement

In a **regex**, the syntax `\k<word>` requires the later part to match the exact text previously captured by group `word`. In a **replacement string**, the syntax `${year}` inserts the content of group `year` into the result string. These two syntaxes serve different purposes.

Save as **`NamedGroupReuseDemo.java`**:

~~~java
import java.util.regex.Pattern;

public class NamedGroupReuseDemo {
    public static void main(String[] args) {
        Pattern repeated = Pattern.compile(
                "(?<word>[A-Za-z]+)\\s+\\k<word>",
                Pattern.CASE_INSENSITIVE);

        System.out.println(repeated.matcher("Java JAVA").matches());
        System.out.println(repeated.matcher("Java Kotlin").matches());

        Pattern dates = Pattern.compile(
                "(?<year>\\d{4})-(?<month>\\d{2})-(?<day>\\d{2})");
        String result = dates.matcher("2026-11-05")
                .replaceAll("${day}/${month}/${year}");
        System.out.println(result);
    }
}
~~~

Run `javac -encoding UTF-8 NamedGroupReuseDemo.java` then `java NamedGroupReuseDemo`:

~~~text
true
false
05/11/2026
~~~

`Pattern.CASE_INSENSITIVE` is appropriate for the example using `[A-Za-z]`. When performing case-insensitive matching on Unicode letters, consider adding `Pattern.UNICODE_CASE` and testing with real target-language text.

**Note on replacement:** `$` and backslash characters have special meaning in replacement strings. If a replacement value comes from user input and must be interpreted **literally**, use `Matcher.quoteReplacement(value)`. If you want to substitute by a group's content, use `${name}` properly.

## 5. Combining Named Groups with Unicode

Group names only use ASCII characters, but group content can be accented Vietnamese text. `\p{L}` matches Unicode letters; `\p{M}` matches *combining marks*. Combining them as `[\p{L}\p{M}]+` matches precomposed characters as well as base letters with combining marks.

Save as **`UnicodeNamedGroupDemo.java`**:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class UnicodeNamedGroupDemo {
    public static void main(String[] args) {
        String input = "Tên: Nguyễn";
        Pattern pattern = Pattern.compile(
                "Tên: (?<name>[\\p{L}\\p{M}]+)");
        Matcher matcher = pattern.matcher(input);

        if (matcher.matches()) {
            System.out.println(matcher.group("name"));
        }
    }
}
~~~

Run in a terminal that supports UTF-8:

~~~bash
javac -encoding UTF-8 UnicodeNamedGroupDemo.java
java UnicodeNamedGroupDemo
~~~

Output:

~~~text
Nguyễn
~~~

Some shorthands such as `\w` and `\b` have behavior that depends on Unicode flags. When processing multilingual data, consider `Pattern.UNICODE_CHARACTER_CLASS` or the `(?U)` flag, test accented data, and consider Unicode normalization if comparison is needed. These flags **do not change the rules for naming groups**.

`start(name)` and `end(name)` use **UTF-16 code unit** indices in Java `String`, not visible character counts. Characters outside the BMP use two code units; strings with combining marks can consist of multiple code points.

## 6. Error Behavior and Pitfalls to Avoid

| Situation | Behavior / How to handle |
| --- | --- |
| Calling `group("x")` before a successful match | `IllegalStateException`; check `find()` / `matches()` first. |
| Accessing a group name not present in the pattern | `IllegalArgumentException`; use the exact declared name. |
| Using an invalid group name (e.g., `user_id`, `tên`) or duplicate name | `PatternSyntaxException` at compile time; choose a valid, unique ASCII name. |
| Optional group did not participate | `group(name) == null`, `start(name) == -1`, `end(name) == -1`. |
| Group participated but matched empty text | `group(name).equals("")` and `start(name) == end(name)`. |
| Writing `"\d"` in Java | Invalid Java string syntax; must write `"\\d"`. |
| Using `\k<name>` in replacement or `${name}` in regex | Wrong context; distinguish backreferences from group insertion in replacements. |
| Using `find()` to validate the format of an entire string | May accept trailing/leading extraneous data; use `matches()` when validating the whole string. |

Do not copy regex syntax mechanically between languages. For instance, Java uses `(?<name>...)`, not Python's `(?P<name>...)`.

Regex checks only **text patterns**, not **data semantics**. A date pattern `(?<year>\d{4})-(?<month>\d{2})-(?<day>\d{2})` can match `2026-99-99` even though that date does not exist. When valid calendar dates are required, use the `java.time` API—such as `LocalDate` / `DateTimeFormatter`—after extraction.

## 7. Safe and Maintainable Practices

- Name groups after what the data represents (`userId`, `year`, `month`) so readers understand their purpose; use `(?:...)` for parts that only need grouping without capturing results.
- Compile and reuse `Pattern` when the same regex runs repeatedly. `Pattern` is immutable and can be shared; `Matcher` holds state, so create a new one per operation or thread.
- Use `find()` for extracting segments from text; use `matches()` when the entire string must conform to the structure.
- If you need to embed **literal** input text into a pattern, use `Pattern.quote(text)`. For literal replacements, use `Matcher.quoteReplacement(text)`. Avoid overly complex regexes on untrusted input due to high backtracking risk.
- Test edge cases: no match, multiple matches, missing optional groups, empty groups, invalid group names, strings with Unicode accents, and strings with extra text at either end.

## 8. Self-Check Exercises

1. Given `(?<country>[A-Z]{2})-(?<number>\d{3})` and `VN-123`, determine the results of `group()`, `group("country")`, and `group("number")`.
2. Given `"Mã: VN-123; mã: US-456"`, use `find()` and the two group names to read each code in sequence.
3. Add an optional `suffix` group; create one input where the group does not participate and another where it participates and matches an empty string. Distinguish `null` from `""`.
4. Add a capturing group before `country`, then compare the stability of reading `group(1)` versus `group("country")`.
5. Use `(?<word>[\p{L}\p{M}]+)` to extract an accented Vietnamese word; explain why the name `word` is valid while `từ` is invalid.

**Quick answer to Exercise 1:** `group() = "VN-123"`, `group("country") = "VN"`, `group("number") = "123"`.

## 9. Official Documentation

- [Java SE 26: Pattern — named capturing groups, backreferences, Unicode](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html)
- [Java SE 25: Matcher — group(String), start(String), end(String), replaceAll](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Matcher.html)

All syntax, APIs, and guidelines in this lesson remain applicable to modern Java and do not rely on deprecated mechanisms.
