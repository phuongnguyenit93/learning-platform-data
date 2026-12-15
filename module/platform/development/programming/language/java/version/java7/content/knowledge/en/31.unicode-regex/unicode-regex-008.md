# Testing Multilingual Inputs and Malformed Regex Patterns in Java

**Topic:** Unicode Regex · **Lesson:** Testing multilingual inputs and invalid patterns. The examples use Java 17+ and current APIs from `java.util.regex`, `java.text.Normalizer`, and `java.lang.String`.

A system accepting multilingual input can encounter two **distinct** classes of failures:

1. **Input violates policy**: the regex compiles cleanly, but the content contains disallowed characters, length, whitespace, or Unicode sequences. In this case `Matcher.matches()` returns `false`.
2. **Malformed regex syntax**: `Pattern.compile(regex)` throws `PatternSyntaxException` **before** checking any input. A syntactically valid regex can still violate business requirements or run too slowly.

To test thoroughly, build two separate test suites: **input test cases** and **pattern-compilation test cases**, then add performance and safety tests for untrusted data.

## 1. Define the Input Policy Before Writing Tests

No single regex "supports all languages" for every field. For each field, decide:

| Decision | Questions to Answer |
|---|---|
| Character scope | Accept all Unicode letters (`\p{L}`) or only an allowed set of scripts? Permit combining marks (`\p{M}`), digits (`\p{Nd}`), punctuation, emoji? |
| Normalization | Compare in NFC or preserve exact Unicode code points? Is transforming input before storage/search allowed? |
| Whitespace | Allow only U+0020, or also tabs, newlines, NBSP? Allow single or multiple spaces? |
| Length | Limit by UTF-16 code units, Unicode code points, or visible grapheme clusters? |
| Full match | Must the **entire string** match, or only a substring within text? |
| Casing | Is matching case-insensitive? Do language/locale rules matter? |
| Errors and resources | What error should be returned if a user/config-supplied regex is invalid? Are input size and execution time bounded? |

**Illustrative policy for the hands-on section:** a *simple display name* consists of 1–40 Unicode code points after NFC normalization; each word starts with a Unicode letter followed by letters or combining marks; words are separated by exactly one ASCII space; digits, emoji, control characters, punctuation, and leading/trailing spaces are rejected. This is a **concrete policy for testing**, not a universal standard for personal names. Real names may need hyphens, apostrophes, script-specific joiners, and product-specific rules.

Regex for that policy:

```regex
\p{L}[\p{L}\p{M}]*(?: \p{L}[\p{L}\p{M}]*)*
```

In a Java string literal, backslashes must be doubled to `\\`, e.g., `"\\p{L}"`. `\p{L}` matches letters across Unicode scripts and `\p{M}` matches combining marks; the space in the pattern above is **exactly one U+0020**, not `\s`. Unicode character classes describe structure only; they **do not guarantee** spelling or validity of all names across all languages.

## 2. Unicode Characteristics to Include in Your Test Suite

### 2.1. NFC, NFD, and Combining Marks

Two visually identical strings can use different code sequences: `"Hà"` contains precomposed `à` (NFC), whereas `"Ha\u0300"` has `a` followed by combining grave accent U+0300 (NFD). Direct string comparison or regex on unnormalized strings can behave unexpectedly. When the data contract permits, normalize input with `Normalizer.normalize(input, Normalizer.Form.NFC)` **before** regex validation, comparison, indexing, or storage, and apply it consistently across stages.

NFC preserves canonical equivalence; **NFKC can merge compatibility characters** and alter identifying meaning, so do not switch to NFKC automatically. Never normalize passwords, signatures, tokens, immutable identifiers, or data governed by a raw byte-comparison contract.

### 2.2. Unicode Classes, Digits, and Regex Flags

- `\p{L}` is the letter category; `\p{M}` is combining marks; `\p{Nd}` is Unicode decimal digits. These classes express intent more clearly than `[A-Za-z]` for multilingual data.
- By default in Java `Pattern`, shorthand classes such as `\d`, `\w`, and `\s` are ASCII-scoped. `Pattern.UNICODE_CHARACTER_CLASS` (or `(?U)`) switches them to Unicode rules; therefore test **both with and without the flag**. For example, `[0-9]+` accepts only ASCII digits, while `\p{Nd}+` also accepts Arabic-Indic digits `١٢٣`.
- `Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE` enables Unicode-aware case matching. It **does not replace** locale-specific case transformations, natural-language collation, or Unicode normalization.
- `Pattern.CANON_EQ` supports canonical equivalence matching at a performance cost; when an NFC contract applies, it is usually clearer to normalize the input once and test normalized data.
- For full-input validation, use `matcher.matches()`; `find()` only requires **one matching subsequence**. For example, `find()` finds `Alice` inside `Alice🙂` even though the whole string is invalid.

### 2.3. UTF-16, Code Points, and Grapheme Clusters

`String.length()` returns the number of **UTF-16 code units**, not "visible characters". `codePointCount(0, s.length())` counts Unicode code points. For example, the emoji sequence `👩‍💻` has **5** UTF-16 code units, **3** code points (woman + zero-width joiner + laptop), yet typically renders as **one** grapheme cluster. Java `Pattern` supports `\X` to match a single Unicode extended grapheme cluster.

When setting limits, choose the unit to match the goal: bytes or code units for processing/memory limits, code points for logical data limits, and grapheme clusters for user-visible length. Do not slice strings with `substring` at arbitrary UTF-16 offsets, as that can split a surrogate pair; use code-point APIs when needed and test supplementary characters outside the BMP.

### 2.4. Mixed Scripts and Invisible Characters

`\p{L}` matches both Latin "a" and Cyrillic "а" (distinct code points that look alike). **NFC does not detect confusables/homographs**. For usernames, domain labels, or sensitive identifiers, apply script policies, confusable detection per Unicode UTS #39, and dedicated tests; do not arbitrarily ban mixed scripts for real personal names. Also test `U+200D` (zero-width joiner), `U+202E` (bidi override), `U+00A0` (non-breaking space), control characters, and newlines according to field policy.

## 3. Input Test Matrix: Positive, Negative, and Boundary Cases

The expectations in this table **apply only to the illustrative name policy from Section 1**. In tests, write or construct exact code points explicitly; two visually identical strings can differ in underlying codes.

| Category | Input | Expected | What to Verify |
|---|---|---|---|
| Basic | `Alice`, `A` | Valid | Single word, lower length boundary |
| Vietnamese NFC | `Đặng Thị Hà` | Valid | Precomposed accented letters |
| Vietnamese NFD | `Ha` + U+0300 | Valid after NFC | Detached grave mark remains canonically equivalent |
| Cyrillic | `Мария` | Valid | Not restricted to ASCII |
| Arabic | `فاطمة` | Valid | Non-Latin script |
| Han | `李雷` | Valid | Han characters without spaces |
| Devanagari | `हिन्दी` | Valid | Combining marks within script |
| Empty or null | `""`, `null` | Invalid | Does not throw unexpected exceptions |
| Leading mark | U+0301 + `A` | Invalid | Combining mark cannot start a word |
| Whitespace | `An  Bình`, ` Alice` | Invalid | Do not auto-trim if contract requires exact input |
| Disallowed chars | `A9`, `A🙂` | Invalid | Policy rejects digits and emoji |
| Invisible chars | `A` + U+200D + `B`; `A` + U+202E + `B` | Invalid | ZWJ, bidi control |
| Newline | `A\nB` | Invalid | Do not confuse `find()` with `matches()` |
| Too long | 41 repetitions of `A` | Invalid | Upper boundary in code points |

Beyond the table, also test: a string of **exactly 40 code points**, a supplementary code point outside the BMP, unusual repeated combining marks, `\r\n`/`\u2028`, NBSP, lone surrogates in Java strings, ZWJ emoji sequences, mixed scripts, and UTF-8 decoded data. **Malformed UTF-8 byte sequences fail during decoding**, not regex parsing; configure a strict decoder if corrupted bytes must be rejected.

## 4. Testing Invalid Regexes and Dynamic Patterns

Syntax errors must be caught immediately when calling `Pattern.compile(...)`. Guaranteed invalid examples:

| Expression | Error Type |
|---|---|
| `[` | Unclosed character class |
| `(` | Unclosed group |
| `*abc` | Quantifier missing a preceding expression |
| `\p{NoSuchProperty}` | Unsupported Unicode property name |

Catch **specifically** `PatternSyntaxException`; `getPattern()`, `getDescription()`, and `getIndex()` are useful for diagnostics. `getIndex()` may be `-1` if the position is unknown. Do not assert exact `getMessage()` text or exact indices for every error, as message details can vary across JDKs. `Pattern.compile(null)` is a null-argument failure (not the same class of error as malformed regex syntax).

There are two cases for external input:

1. **User-supplied text for literal search:** use `Pattern.quote(userText)` so `.`, `+`, `[`, or `(?i)` are not treated as regex syntax. When inserting text into a `replaceAll` replacement string, use `Matcher.quoteReplacement(replacementText)` so `$` and `\` stay literal.
2. **Intentional regexes supplied by admins/config:** validate and compile up front; restrict length, allowed features, and resource usage. A regex that **compiles successfully can still be dangerous**: patterns with nested quantifiers on adversarial input can trigger massive backtracking. Do not run unbounded adversarial loads on production threads; set appropriate execution budgets or isolation, and prefer linear patterns or dedicated parsers where appropriate. `Matcher` does not provide a built-in timeout API.

## 5. Standalone Java 17+ Program: 34 Checks

Create the UTF-8 file `UnicodeRegexInputTest.java`. The program uses explicit assertion checks (independent of the `-ea` flag), so it runs with just the JDK without external test libraries. `Pattern` is reused; each check creates a new `Matcher`.

```java
import java.text.Normalizer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.regex.PatternSyntaxException;

public class UnicodeRegexInputTest {
    private static final Pattern NAME = Pattern.compile(
        "\\p{L}[\\p{L}\\p{M}]*(?: \\p{L}[\\p{L}\\p{M}]*)*"
    );
    private static int checks = 0;

    private static boolean validName(String raw) {
        if (raw == null) return false;
        String s = Normalizer.normalize(raw, Normalizer.Form.NFC);
        int length = s.codePointCount(0, s.length());
        return length >= 1 && length <= 40 && NAME.matcher(s).matches();
    }

    private static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
        checks++;
    }

    private static void name(String label, String input, boolean expected) {
        check(validName(input) == expected, "name: " + label);
    }

    private static void malformed(String regex) {
        try {
            Pattern.compile(regex);
            throw new AssertionError("Expected PatternSyntaxException: " + regex);
        } catch (PatternSyntaxException ex) {
            check(regex.equals(ex.getPattern()), "error pattern differs");
        }
    }

    public static void main(String[] args) {
        name("ASCII", "Alice", true);
        name("Vietnamese", "Đặng Thị Hà", true);
        name("NFD Vietnamese", "Ha\u0300", true);
        name("Cyrillic", "Мария", true);
        name("Arabic", "فاطمة", true);
        name("Han", "李雷", true);
        name("Devanagari", "हिन्दी", true);
        name("one letter", "A", true);
        name("empty", "", false);
        name("null", null, false);
        name("leading mark", "\u0301A", false);
        name("double space", "An  Bình", false);
        name("digit", "A9", false);
        name("emoji", "A🙂", false);
        name("join control", "A\u200DB", false);
        name("line break", "A\nB", false);
        name("bidi control", "A\u202EB", false);
        name("over 40 code points", "A".repeat(41), false);

        check(Normalizer.normalize("Ha\u0300", Normalizer.Form.NFC).equals("Hà"),
              "NFC canonical equivalence");

        malformed("[");
        malformed("(");
        malformed("*abc");
        malformed("\\p{NoSuchProperty}");

        Pattern literal = Pattern.compile(Pattern.quote("a+b"));
        check(literal.matcher("a+b").matches(), "literal regex metacharacters");
        check(!literal.matcher("aaab").matches(), "literal pattern must not be regex");
        String replaced = Pattern.compile("x").matcher("x")
            .replaceAll(Matcher.quoteReplacement("$1\\"));
        check(replaced.equals("$1\\"), "literal replacement text");

        check(Pattern.compile("\\p{Nd}+").matcher("١٢٣").matches(),
              "Unicode decimal digits");
        check(!Pattern.compile("[0-9]+").matcher("١٢٣").matches(),
              "ASCII-only digits");
        check(!Pattern.compile("\\d+").matcher("١٢٣").matches(),
              "default shorthand d is ASCII");
        check(Pattern.compile("\\d+", Pattern.UNICODE_CHARACTER_CLASS)
              .matcher("١٢٣").matches(), "Unicode d with UCC");
        check(Pattern.compile("école",
              Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE)
              .matcher("ÉCOLE").matches(), "Unicode case folding");

        String emoji = "👩‍💻";
        check(emoji.length() == 5, "UTF-16 length");
        check(emoji.codePointCount(0, emoji.length()) == 3, "code points");
        check(Pattern.compile("\\X").matcher(emoji).matches(),
              "extended grapheme cluster");

        System.out.println("PASS: " + checks + " checks");
    }
}
```

Compile and run (on JDK 17 or later):

```bash
javac --release 17 -encoding UTF-8 UnicodeRegexInputTest.java
java UnicodeRegexInputTest
```

Standard output when all checks pass:

```text
PASS: 34 checks
```

If any check fails, the program throws `AssertionError` with the failing case label. This example **intentionally** accepts only names without apostrophes or hyphens, limits length to 40 code points, and performs no multilingual spelling analysis. Whenever the policy changes, update both the matcher **and** the test expectations.

## 6. Practical Testing Workflow in Projects

1. **Create a data contract table** for each field: allowed Unicode points, normalization, length, spaces, locale rules, security sensitivity; separate person names, account usernames, and identifiers.
2. **Build a multi-script corpus**: NFC/NFD data, accented letters, non-Latin scripts, multi-script digits, emoji, combining marks, invisible characters, newlines, and empty inputs. Record explicit expectations; avoid ASCII-only examples.
3. **Check boundaries**: 0, 1, max, and max+1 code points; the same word in NFC/NFD; non-BMP characters; leading/trailing whitespace; runs of combining marks. For search regexes, verify `matches()` vs. `find()` as required.
4. **Test compile errors** independently of data errors. Maintain a list of invalid patterns and ensure configuration errors are reported at the right boundary without crashing request threads.
5. **Test literal injection** using inputs containing `[](){}.*+?$^\`. Use `Pattern.quote` / `Matcher.quoteReplacement` whenever users provide **literal text** instead of expressions.
6. **Test resource usage with clear limits**: cap string/regex lengths, run timeout tests in an isolated process-killable environment, and avoid generating pathological backtracking patterns in routine tests. Do not treat successful compilation as proof of safety.
7. **Integrate into CI and re-verify on JDK upgrades**: pin fixtures using explicit code points (`U+...`), use parameterized or fixed-seed generative tests, and re-check character classifications that may shift across JDK Unicode table versions.

For byte-level inputs, test the decoding layer separately (invalid UTF-8 bytes, truncated multi-byte sequences); for data stores, test both pre-storage normalization and subsequent querying. Regex **does not** replace semantic validation such as email addresses, national phone numbers, internationalized domain names, or security identifiers.

## 7. Common Mistakes to Catch in Code Reviews

- Writing `[A-Za-z]+` or default `\w+` and assuming Vietnamese, Arabic, and Devanagari are handled properly.
- Testing only precomposed letters while skipping NFD strings; or using NFKC without a requirement for compatibility equivalence.
- Treating `String.length()` as visible character count, slicing inside a surrogate pair, or assuming `\X` and one code point are always equivalent.
- Using `find()` to validate inputs that must match in full; using `\d` without specifying ASCII vs. Unicode.
- Testing only malformed regex syntax without testing syntactically valid regexes that have the wrong scope or unbounded cost.
- Concatenating user-entered text directly into patterns or replacements; treating every `PatternSyntaxException` as an end-user input error.
- Enforcing a single-script rule or banning all joiners for **every** person name, even when international product data requires complex scripts.
- Writing assertions against exact `PatternSyntaxException.getMessage()` text, coupling tests to formatting details rather than behavior.

## 8. Lesson Completion Checklist

- [ ] Positive and negative cases exist for at least Vietnamese (NFC/NFD), extended Latin, Cyrillic, Arabic/Han, and a script using combining marks.
- [ ] Boundary cases cover code point length, supplementary characters outside the BMP, emoji sequences, whitespace, and invisible characters.
- [ ] Tests verify `matches()` vs. `find()`, ASCII vs. Unicode `\d`, case-matching flags, and normalization steps.
- [ ] Independent tests verify invalid regex compilation and `PatternSyntaxException` handling.
- [ ] Literal data is properly escaped; dynamic regexes have explicit resource and scope policies.
- [ ] Examples compile on the target JDK, stdout matches, and CI tracks JDK/Unicode version updates.

**Current API and Unicode documentation:** [Java Pattern](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/Pattern.html), [Java PatternSyntaxException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/PatternSyntaxException.html), [Java Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html), [Unicode UAX #15 — Normalization](https://www.unicode.org/reports/tr15/), [Unicode UAX #29 — Text Segmentation](https://www.unicode.org/reports/tr29/), [Unicode UTS #39 — Security Mechanisms](https://www.unicode.org/reports/tr39/).