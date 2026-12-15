# Regular Expressions and Grapheme Clusters

When processing Unicode text, a position that Java sees in a `String` does not necessarily correspond to a character that a user sees on the screen. An emoji can consist of two code points; an accented letter can consist of a base letter and a combining mark; a family emoji can consist of multiple emoji joined by a Zero Width Joiner character. Therefore, regexes that validate content and string-slicing algorithms must distinguish between **UTF-16 code units**, **Unicode code points**, and **extended grapheme clusters**.

Java provides two direct tools for working at the grapheme level: `\X` in `java.util.regex.Pattern` matches an extended grapheme cluster, and `\b{g}` matches a boundary between clusters. `BreakIterator.getCharacterInstance()` also provides character boundaries according to Unicode's Extended Grapheme Cluster rules. These are standard, stable APIs; they are not preview or incubator features in JDK 26.

## 1. Three Unit Levels of Unicode Text

Java represents `String` in UTF-16. Three concepts must be distinguished:

| Unit | Meaning | Common Java API |
|---|---|---|
| UTF-16 code unit | A 16-bit `char` value in the string | `String.length()`, `charAt()`, `substring()` |
| Unicode code point | A Unicode value from U+0000 to U+10FFFF | `codePointAt()`, `codePoints()`, `codePointCount()` |
| Extended grapheme cluster | A text unit close to what a user perceives as a single character | Regex `\X`, `BreakIterator.getCharacterInstance()` |

For characters in the Basic Multilingual Plane (BMP), one code point usually takes one code unit. Supplementary characters outside the BMP require a surrogate pair consisting of two code units. An extended grapheme cluster can contain one or more code points; each code point can in turn take one or two code units.

For example:

```java
String text = "A😀e\u0301";

System.out.println(text.length());
System.out.println(text.codePointCount(0, text.length()));
```

The string above has 5 UTF-16 code units: `A` takes 1, the emoji `😀` takes 2, `e` takes 1, and the combining acute accent U+0301 takes 1. It has 4 code points, yet users usually see 3 grapheme clusters: `A`, `😀`, and `é`.

`charAt(index)` returns a code unit, with no guarantee of being a complete Unicode code point. When you need to iterate code points, use `codePoints()` or `codePointAt()`; when you need to count or slice by user-perceived characters, use grapheme segmentation.

## 2. What Is a Grapheme Cluster?

Unicode Standard Annex #29 defines grapheme boundary rules. An extended grapheme cluster (EGC) is a sequence of code points treated as a single unit in many text operations, such as moving a cursor or deleting a character. Common examples include:

- **Letter and combining mark:** `e` + U+0301 COMBINING ACUTE ACCENT forms one grapheme `é`.
- **Characters outside the BMP:** emoji `😀` is one code point yet occupies two UTF-16 code units.
- **Emoji with skin tone:** `👍🏽` consists of a base emoji and an emoji modifier.
- **Emoji joined with ZWJ:** `👩‍💻` consists of multiple code points joined by U+200D ZERO WIDTH JOINER.
- **Country flag:** `🇻🇳` consists of two Regional Indicator code points grouped into one grapheme.
- **Hangul characters:** a syllable can be represented by a single code point or a sequence of combining Jamo.

A grapheme cluster is a unit close to a user-perceived character, not a guarantee of a single glyph in every font. EGC rules are also not word, sentence, grammatical segmentation, or display width measurement algorithms. A cluster can occupy one, two, or more display columns depending on content and environment.

## 3. Regex `\X`: Matching One Grapheme Cluster

In Java regex, `\X` matches a Unicode extended grapheme cluster. Because regexes are written inside Java string literals, the backslash must be doubled:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

Pattern GRAPHEME = Pattern.compile("\\X");

String text = "e\u0301👩‍💻🇻🇳👍🏽";
Matcher matcher = GRAPHEME.matcher(text);

while (matcher.find()) {
    System.out.println(matcher.group());
}
```

The matcher finds each cluster in the string sequentially. For the example above, the results are `é`, `👩‍💻`, `🇻🇳`, and `👍🏽`. Each result can contain multiple code points and multiple UTF-16 code units.

You can collect the clusters into a list:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

private static final Pattern GRAPHEME = Pattern.compile("\\X");

static List<String> graphemes(String text) {
    Matcher matcher = GRAPHEME.matcher(text);
    List<String> result = new ArrayList<>();

    while (matcher.find()) {
        result.add(matcher.group());
    }

    return List.copyOf(result);
}
```

`Pattern` is immutable and can be shared across threads. `Matcher` holds the state of a single scan, so do not share the same matcher concurrently across threads; create a new matcher for each string or operation.

### 3.1. Counting grapheme clusters

If you need an approximate count of user-perceived characters using EGC, count the number of `\X` matches:

```java
static int graphemeCount(String text) {
    Matcher matcher = GRAPHEME.matcher(text);
    int count = 0;

    while (matcher.find()) {
        count++;
    }

    return count;
}
```

Do not replace this with `text.length()` or `text.codePointCount(0, text.length())`. Those two approaches count lower-level units than graphemes. For example, `e\u0301` has two code points but is one grapheme; `👩‍💻` has three code points but is one grapheme.

### 3.2. Slicing a string by graphemes

You can use `Matcher.start()` and `Matcher.end()` to obtain offsets and then slice with `substring()`:

```java
static List<String> splitByGrapheme(String text) {
    Matcher matcher = GRAPHEME.matcher(text);
    List<String> result = new ArrayList<>();

    while (matcher.find()) {
        result.add(text.substring(matcher.start(), matcher.end()));
    }

    return List.copyOf(result);
}
```

`Matcher.start()` and `end()` return offsets in `CharSequence` index units, which for `String` means UTF-16 code unit indices. Therefore, these offsets can be used directly with `substring()`. Do not convert them into code point indices before slicing.

## 4. `\b{g}`: Finding Grapheme Cluster Boundaries

`\b{g}` is a zero-width boundary matcher: it matches at a position between two grapheme clusters or at the start/end of the string. It does not consume the content of a cluster; to capture cluster content, use `\X`.

```java
Pattern GRAPHEME_BOUNDARY = Pattern.compile("\\b{g}");
Matcher boundaries = GRAPHEME_BOUNDARY.matcher(text);

while (boundaries.find()) {
    System.out.println("Boundary at UTF-16 index " + boundaries.start());
}
```

Boundaries are useful when marking cursor positions, checking whether an offset lies between two clusters, or building text truncation operations. Because the matcher consumes no characters, `find()` advances to subsequent boundaries according to `Matcher`'s zero-length match handling.

### 4.1. Distinguishing `\b` and `\b{g}`

The two expressions serve different purposes:

| Regex | Meaning | Use for |
|---|---|---|
| `\b` | Word boundary, where a word character is adjacent to a non-word character | Finding tokens/words per regex word-character definitions |
| `\b{g}` | Extended grapheme cluster boundary | Moving/slicing by user-perceived characters |
| `\X` | Matches one extended grapheme cluster | Extracting individual clusters |

Do not use `\b` to count visible characters; do not use `\b{g}` for word segmentation. If you need word segmentation in natural text, look at `BreakIterator.getWordInstance(locale)` or an appropriate language segmenter. The default `BreakIterator` is designed for natural language text, not as a programming language tokenizer.

## 5. Using BreakIterator to Iterate User-Perceived Characters

`java.text.BreakIterator.getCharacterInstance()` returns an iterator that finds character boundaries. The Java SE 26 default implementation specification requires character boundary analysis to follow Unicode Extended Grapheme Cluster breaks in UAX #29.

```java
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

static List<String> splitWithBreakIterator(String text) {
    BreakIterator iterator = BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    List<String> result = new ArrayList<>();
    int start = iterator.first();

    for (int end = iterator.next();
         end != BreakIterator.DONE;
         start = end, end = iterator.next()) {
        result.add(text.substring(start, end));
    }

    return List.copyOf(result);
}
```

`BreakIterator` returns boundaries as character indices of `CharacterIterator`. For `String`, those offsets correspond to UTF-16 indices and can be passed directly to `substring()`. An iterator holds current position state; do not share one instance across concurrent operations. Create an iterator per operation or per thread.

### 5.1. Choosing Pattern or BreakIterator?

| Requirement | Suitable tool |
|---|---|
| Already using regex and need to extract each cluster | `Pattern.compile("\\X")` |
| Need to test EGC boundaries in regex | `Pattern.compile("\\b{g}")` |
| Iterating character boundaries via text API | `BreakIterator.getCharacterInstance(locale)` |
| Iterating words in natural text | `BreakIterator.getWordInstance(locale)` |
| Iterating code points without grapheme grouping | `String.codePoints()` |
| Tokenizing Java or programming language syntax | An appropriate lexer/parser, not word BreakIterator |

`BreakIterator.getCharacterInstance()` and `\X` are both based on EGC, but go through different APIs. If you need identical rules across multiple runtimes or services, test key Unicode strings on each deployed JDK and locale service provider.

## 6. Unicode Regex: Choosing Properties Instead of ASCII Assumptions

The regex shorthands `\d`, `\s`, and `\w` have an ASCII-compatible default mode. When processing multilingual text, understand their scope or use Unicode properties directly.

| Regex | Meaning |
|---|---|
| `\p{L}` | Any character in the Letter category |
| `\p{M}` | Combining marks: non-spacing, spacing-combining, and enclosing marks |
| `\p{Nd}` | Decimal digits |
| `\p{IsAlphabetic}` | Characters with the Unicode Alphabetic binary property |
| `\p{IsLatin}` | Characters belonging to the Latin script |
| `\p{IsWhite_Space}` | Characters with the Unicode White_Space property |

Example of finding letter sequences that may contain combining marks:

```java
Pattern lettersAndMarks = Pattern.compile("[\\p{L}\\p{M}]+");
Matcher matcher = lettersAndMarks.matcher("Tiếng Việt và e\u0301");

while (matcher.find()) {
    System.out.println(matcher.group());
}
```

`\p{L}` matches letters; `\p{M}` matches combining marks. Using only `\p{L}` can miss marks when text is in decomposed form. The pattern above only finds contiguous letter runs; it is not a complete validator for personal names, Vietnamese words, or usernames. Rules for spaces, hyphens, apostrophes, and other characters must be defined by business requirements.

### 6.1. Enabling Unicode for shorthand classes

You can enable Unicode character classes using the `Pattern.UNICODE_CHARACTER_CLASS` flag or the inline flag `(?U)`:

```java
Pattern unicodeWords = Pattern.compile("(?U)\\w+");
Pattern unicodeDigits = Pattern.compile("\\d+", Pattern.UNICODE_CHARACTER_CLASS);
```

In Unicode mode, `\d`, `\s`, `\w`, and the POSIX predefined classes use Unicode definitions instead of the narrow ASCII set. Per the Java SE 26 API, Unicode `\w` includes alphabetic characters, combining marks, digits, connector punctuation, and join controls. This flag also implicitly enables `UNICODE_CASE`.

If you need Unicode case-insensitive matching, combine `CASE_INSENSITIVE` with `UNICODE_CASE`, or use inline flags `(?iu)`:

```java
Pattern unicodeIgnoreCase = Pattern.compile(
        "java",
        Pattern.UNICODE_CASE | Pattern.CASE_INSENSITIVE);
```

If you prefer placing flags inside the regex, you can use `Pattern.compile("(?iu)java")`; you do not need to enable both at once.

Do not assume `\w` equals Java identifier rules or product username rules. For example, Java identifiers have their own conditions; when checking Java identifiers, use `Character.isJavaIdentifierStart(int)` and `Character.isJavaIdentifierPart(int)` or a parser/compiler rather than inferring from `\w`.

## 7. Unicode Normalization and Matching Accented Letters

A displayed character can have multiple canonically equivalent Unicode encodings. For instance, the letter `é` can be represented by:

- NFC: U+00E9 LATIN SMALL LETTER E WITH ACUTE.
- NFD: U+0065 LATIN SMALL LETTER E followed by U+0301 COMBINING ACUTE ACCENT.

These two strings look identical, yet `String.equals()` returns `false` because their code unit sequences differ. `\X` still treats each as a single grapheme cluster, but **does not automatically convert them into the same string** for comparison.

### 7.1. Normalizing before searching

`java.text.Normalizer` supports NFC, NFD, NFKC, and NFKD. For general text data, NFC is usually the right choice to normalize to composed form:

```java
import java.text.Normalizer;

static String canonicalSearchKey(String text) {
    return Normalizer.normalize(text, Normalizer.Form.NFC);
}

String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
System.out.println(canonicalSearchKey(composed)
        .equals(canonicalSearchKey(decomposed))); // true
```

If data is stored, searched, or compared across multiple layers, standardize normalization at the ingestion boundary and apply the same rule on the query side. Do not normalize only one side and expect results to always match.

NFKC/NFKD perform compatibility decomposition, which can make many compatibility characters become the same form. Use them only when business rules intend compatibility forms to be treated as equivalent; do not replace NFC with NFKC by default because it can alter text meaning or formatting.

### 7.2. Pattern.CANON_EQ

`Pattern.CANON_EQ` allows a regex to match strings that have canonically equivalent decompositions:

```java
Pattern canonical = Pattern.compile("\u00E9", Pattern.CANON_EQ);
boolean matches = canonical.matcher("e\u0301").matches();
```

This flag has no inline flag. JDK documentation warns that `CANON_EQ` can incur a performance cost and moderate memory exhaustion risk if the input contains excessive combining marks. For applications searching or comparing user-supplied data, normalizing both sides with `Normalizer` usually gives clearer policy control. Enable `CANON_EQ` only when you truly need the regex itself to handle canonical equivalence and have validated input limits.

## 8. Regex in Java Source: Two Levels of Escaping

Because regexes are written as `String`s, you must handle both Java syntax and regex syntax:

| Desired regex | Java string literal |
|---|---|
| `\X` | `"\\X"` |
| `\b{g}` | `"\\b{g}"` |
| `\p{L}` | `"\\p{L}"` |
| `\d+` | `"\\d+"` |
| `\s+` | `"\\s+"` |

When reading a regex from a config file or database, the input string is already regex text and does not need doubled `\` as in Java source. Always check where the pattern is defined to avoid double-escaping or missing an escape.

If a search string comes from a user and must be treated as literal text, use `Pattern.quote()` instead of concatenating it directly into a regex:

```java
String userText = "price (special) + tax";
Pattern literal = Pattern.compile(Pattern.quote(userText));
boolean found = literal.matcher(document).find();
```

If replacement data contains `$` or `\`, use `Matcher.quoteReplacement()` when passing it to `replaceAll()` or `appendReplacement()`:

```java
String safeReplacement = Matcher.quoteReplacement(userReplacement);
String result = literal.matcher(document).replaceAll(safeReplacement);
```

This prevents literal data from being interpreted as regex metacharacters or back-references.

## 9. Unicode Regex for Text Searching and Validation

A combined example: find words consisting of letters and combining marks, then count the number of graphemes in each word. This rule is only an illustration of a contiguous letter run; it does not replace a language-specific word segmenter:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

private static final Pattern LETTER_RUN =
        Pattern.compile("[\\p{L}\\p{M}]+");
private static final Pattern GRAPHEME = Pattern.compile("\\X");

static void inspectWords(String text) {
    Matcher words = LETTER_RUN.matcher(text);

    while (words.find()) {
        String word = words.group();
        Matcher clusters = GRAPHEME.matcher(word);
        int count = 0;

        while (clusters.find()) {
            count++;
        }

        System.out.printf("%s: %d graphemes%n", word, count);
    }
}
```

Here the first regex selects runs of letters and marks; the second regex counts EGCs inside each run. The two steps solve two distinct problems: classifying code points by property and segmenting into clusters.

## 10. Testing Graphemes with Combining Marks and Emoji

Do not test ASCII text alone. Your test suite needs Unicode forms that may consist of multiple code points or multiple code units:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class GraphemeTest {
    @Test
    void countsExtendedGraphemeClusters() {
        String text = "e\u0301👩‍💻🇻🇳👍🏽";

        assertEquals(4, graphemes(text).size());
    }

    @Test
    void keepsCombiningSequenceTogether() {
        String text = "e\u0301";

        assertEquals(List.of(text), graphemes(text));
    }

    @Test
    void keepsEmojiZwjSequenceTogether() {
        String text = "👩‍💻";

        assertEquals(List.of(text), graphemes(text));
    }

    @Test
    void keepsRegionalIndicatorPairTogether() {
        String text = "🇻🇳";

        assertEquals(List.of(text), graphemes(text));
    }
}
```

`graphemes()` is the helper defined in the section using `Pattern.compile("\\X")`. The tests above check combining marks, ZWJ sequences, Regional Indicator pairs, and overall cluster counts. Add tests for emoji modifiers, Hangul Jamo, strings with multiple combining marks, empty strings, and supplementary characters according to your product's actual dataset.

If you need to verify compatibility between `Pattern` and `BreakIterator`, run the same test suite against both implementations. If a custom `BreakIteratorProvider` is installed, verify which provider is actually selected.

## 11. Regex Limitations and Security Considerations

`java.util.regex.Pattern` uses a backtracking NFA engine. A pattern that has many ways to partition the same input—especially with nested quantifiers, ambiguous alternations, or back-references—can take excessive time when input nearly matches yet ultimately fails. This is the Regular Expression Denial of Service (ReDoS) class of bugs. Some JDKs include optimizations to reduce the cost of certain classic patterns, but this is not a bounded runtime guarantee for every regex.

Example of a dangerous pattern:

```java
Pattern risky = Pattern.compile("^(a+)+$");
```

This pattern illustrates nested repetition with many ways to partition input in backtracking engines; the actual impact depends on the pattern, JDK, and runtime optimizations. Do not use nested repetition or complex back-references on untrusted data without analyzing complexity and testing adversarial near-miss inputs.

Practical guidelines:

- Limit input length before passing it to a regex.
- Avoid nested quantifiers and branches that can consume the same input slice in multiple ways.
- Use character classes or simple pattern structures where it is clear what is being repeated.
- Never concatenate user-entered regex directly into internal patterns; use `Pattern.quote()` if literal matching is intended.
- Compile patterns once and reuse them; create a new `Matcher` per input.
- Test both valid inputs and long near-miss failing inputs.
- If allowing users to supply arbitrary regexes, consider a complexity-bounded engine or separate sandbox; `java.util.regex` provides no direct timeout parameter for a single match. Do not rely on `Thread.interrupt()` as a guaranteed timeout for a running match.

`CANON_EQ` carries a specific memory exhaustion warning when input contains excessive combining marks. For untrusted data, bound input length and combining mark counts, or normalize input before matching according to application policy.

## 12. Unicode Version and Compatibility on JDK 26

Java SE 26 is based on Unicode Standard 17.0 for character information in `Character`. The Unicode categories, scripts, and binary properties supported by `Pattern` are based on `Character`'s Unicode version. Thus, newly added Unicode characters may be classified differently across JDK 24, JDK 26, and later releases.

`\X`, `\b{g}`, and `BreakIterator.getCharacterInstance()` are current APIs; they are not Java 26 preview features. Grapheme cluster matching in `Pattern` has been available since JDK 9, so it should not be described as a brand-new feature appearing only in JDK 26. What to check on JDK 26 is the Unicode 17.0 data and segmentation behavior under the runtime's supported Unicode version.

When upgrading the JDK, update tests with new code points, new emoji sequences, and combining mark sequences found in production data. Do not assume grapheme boundaries remain invariant across every Unicode version: UAX #29 may add rules as Unicode evolves.

## 13. Checklist for Choosing the Right API

- [ ] Need to count UTF-16 units? Use `String.length()`.
- [ ] Need to iterate code points? Use `String.codePoints()` or `codePointAt()`.
- [ ] Need to count/slice user-perceived characters? Use `\X` or `BreakIterator.getCharacterInstance()`.
- [ ] Need to check a grapheme boundary? Use `\b{g}`, not `\b`.
- [ ] Need natural-language word segmentation? Use `BreakIterator.getWordInstance(locale)` or a language-specific tokenizer.
- [ ] Need to match letters and combining marks? Look at `\p{L}` and `\p{M}`.
- [ ] Need Unicode semantics for `\d`, `\s`, `\w`? Enable `UNICODE_CHARACTER_CLASS` or `(?U)`.
- [ ] Need to compare canonically equivalent strings? Normalize with `Normalizer` before comparing; use `CANON_EQ` only after evaluating cost.
- [ ] Need to search user-supplied strings literally? Use `Pattern.quote()`.
- [ ] Regex processing untrusted input? Bound input and avoid ReDoS-prone constructs.
- [ ] Upgrading the JDK? Re-check the Unicode version and test graphemes on the target runtime.

## References

- [Java SE 26 API: Pattern](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html)
- [Java SE 26 API: Matcher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Matcher.html)
- [Java SE 26 API: BreakIterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/BreakIterator.html)
- [Java SE 26 API: Character – Unicode 17.0](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html)
- [Java SE 26 API: Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html)
- [Unicode Standard Annex #29: Unicode Text Segmentation](https://www.unicode.org/reports/tr29/)
- [Unicode Standard Annex #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/)
- [OWASP: Regular Expression Denial of Service (ReDoS)](https://owasp.org/www-community/attacks/Regular_expression_Denial_of_Service_-_ReDoS)
