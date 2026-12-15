# Regex with Unicode Properties and Grapheme Clusters in Java 15

> **Goal:** Write and understand regular expressions (*regular expressions*) using **Unicode properties** and **grapheme clusters** in Java; distinguish between UTF-16 code units, Unicode code points, and user-perceived characters; properly use `\p{...}`, `\P{...}`, `\X`, `\b{g}`, and `Pattern.UNICODE_CHARACTER_CLASS`; and handle decomposed Vietnamese diacritics, emoji, cluster boundaries, and Unicode normalization. This lesson covers only mechanisms that **still apply in modern Java**, illustrated with runnable **Java 17+** code and no preview features.

## 1. Java 15 Context: Regex Must Be Unicode-Aware

Java has long supported Unicode processing, and `java.util.regex.Pattern` is the official API still used in Java 15 as well as modern JDKs. `\X` and `\b{g}`, `\p{...}` property expressions, and Unicode flags **do not require preview**. These are everyday text-processing capabilities rather than features exclusive to the Java 15 release.

Why do ASCII-style regexes like `[A-Za-z]+` easily fail?

- Names like **`Hà`**, **`Đức`**, and **`TiếngViệt`** contain letters outside `A-Z`/`a-z`.
- A character appearing as **é** can be stored as one code point `U+00E9` or as **`e` + combining acute accent `U+0301`**.
- The emoji **🇻🇳** consists of two Unicode code points (regional indicators) yet typically renders as **one grapheme cluster**.
- The family emoji **👩‍👩‍👧‍👦** is a sequence of multiple code points joined by zero-width joiners; slicing mid-sequence can produce unintended representations.

**Guidance:** Use regex to analyze and match Unicode structure; use `Normalizer` to handle canonical equivalence; and use `\X` when you need to split or slice along grapheme boundaries. Do not collapse these tasks into a single assumption that "one Java `char` = one human-visible character".

## 2. Three Counting Units to Distinguish

| Unit | Representative API | What is it counting? | Example |
| --- | --- | --- | --- |
| **UTF-16 code unit** | `String.length()`, `substring` indices, `Matcher.start()/end()` | 16-bit `char` units in a Java string | `"🇻🇳".length() == 4` |
| **Unicode code point** | `String.codePointCount(...)`, `String.codePoints()` | One Unicode code point; characters outside the BMP typically take two code units | Flag `🇻🇳` has 2 code points |
| **Extended grapheme cluster** | Regex `\X` | Character cluster per Unicode segmentation rules, close to "user-visible character" | Flag `🇻🇳` is typically 1 cluster |

Example with a combining acute accent:

~~~java
String composed = "\u00E9";   // é: one code point
String decomposed = "e\u0301"; // e + combining acute accent

System.out.println(composed.length());   // 1
System.out.println(decomposed.length()); // 2
~~~

Two strings **can look identical yet `String.equals()` returns `false`** because their code point sequences differ. `\X` treats the entire combining sequence `e\u0301` as one grapheme cluster. **Counting code points is also insufficient for counting graphemes**: flags, combining marks, and ZWJ-joined emoji can pack multiple code points into one cluster.

**Conceptual limit:** A grapheme cluster is a boundary **determined algorithmically by Unicode**, not a guarantee of equaling one display cell, one glyph, one byte, or one column width unit. Fonts, renderers, languages, and Unicode versions still affect the user experience.

## 3. Unicode Properties: `\p{...}` and `\P{...}`

`java.util.regex.Pattern` supports Unicode property categories. In regex syntax, `\p{prop}` matches a code point having property `prop`, while `\P{prop}` matches a code point **not** having that property.

| Regex | Meaning | Common use case |
| --- | --- | --- |
| `\p{L}` | Unicode general category **Letter**: all letter kinds | Filtering letter-class characters |
| `\p{Lu}`, `\p{Ll}` | Uppercase and lowercase letters by general category | Analyzing letter case forms |
| `\p{M}` | **Mark**: combining marks, spacing/non-spacing marks | Allowing diacritics in decomposed form |
| `\p{Nd}` | Decimal digits across scripts | Matching Unicode digits where business rules allow |
| `\p{N}` | **Number** group broader than `Nd` | When accepting all numeric categories |
| `\p{IsAlphabetic}` | Unicode binary property **Alphabetic** | Distinct from querying general category `L` alone |
| `\p{sc=Greek}` | Characters whose **script** is Greek | Identifying writing system |
| `\p{InGreek}` | Code points within the Greek **Unicode block** | Checking membership in a code range |
| `\P{L}` | A code point not in the Letter category | Finding punctuation/non-letters (may also match combining marks) |

In **Java source code**, the regex backslash must be escaped a second time:

~~~java
java.util.regex.Pattern letters =
        java.util.regex.Pattern.compile("\\p{L}+");

System.out.println(letters.matcher("Hà").matches()); // true
~~~

The Java string `"\\p{L}+"` evaluates at runtime to the regex `\p{L}+`. Writing `"\p{L}+"` directly in a regular string literal is an **invalid Java escape**. Confusing these two escaping layers is a common cause of compilation errors.

**Important note:** `\p{L}` matches **a single code point in the Letter category**. It does not automatically attach combining marks to letters, does not guarantee valid personal names, and does not prevent visually confusable characters.

## 4. Letter and Mark: Why Letter Regexes Can Fail on Decomposed Vietnamese

Consider:

~~~java
String composed = "\u00E9";   // é
String decomposed = "e\u0301"; // e + combining acute accent

System.out.println(
        java.util.regex.Pattern.matches("\\p{L}+", composed));   // true
System.out.println(
        java.util.regex.Pattern.matches("\\p{L}+", decomposed)); // false
System.out.println(
        java.util.regex.Pattern.matches("\\p{L}\\p{M}*", decomposed)); // true
~~~

In decomposed form, `e` belongs to category `L`, while the acute accent `U+0301` belongs to category `M`. Consequently, the pattern `\p{L}+` **does not match the entire** `e\u0301` string under `matches()`.

If business data allows letters with combining marks, a simpler pattern is:

~~~java
String oneOrMoreLettersWithMarks = "(?:\\p{L}\\p{M}*)+";
~~~

This describes one or more Unicode letters, each optionally followed by any number of combining marks. This is **an example of regex structure**, not a universal personal-name validator for all languages; some scripts require specific rules for mark ordering, hyphens, joiners, syllable segmentation, or allowed characters. Do not assume every sequence of `\p{L}`/`\p{M}` is linguistically valid text.

**Why is `\X` still needed?** The pattern `\p{L}\p{M}*` considers only letters and marks, whereas a grapheme cluster can involve **regional indicators, emoji modifiers, ZWJ, and other components** that cannot be fully expressed as "a letter and some marks".

## 5. Script vs. Block: Two Different Questions

Unicode organizes characters in multiple ways. When using `\p{...}`, be sure whether you are asking about the **script property** or **block membership**:

- **Script:** classifies the writing system a character belongs to, such as Greek, Latin, or Han. Written `\p{sc=Greek}` or `\p{IsGreek}`.
- **Block:** a named **contiguous range of code points** in Unicode, such as Greek or Greek Extended. Written `\p{InGreek}` or `\p{InGreekExtended}`.
- **General category:** character type such as `L`, `M`, `Nd`, `Lu`; orthogonal to script or block.
- **Binary property:** boolean property such as `IsAlphabetic`; not mechanically identical to category `L`.

A code point in the Greek script **does not necessarily reside in the Greek block**. For example, `U+1F00`, Greek small letter alpha with psili, resides in the **Greek Extended** block:

~~~java
String greekExtended = "\u1F00";

System.out.println(java.util.regex.Pattern.matches(
        "\\p{sc=Greek}", greekExtended));       // true
System.out.println(java.util.regex.Pattern.matches(
        "\\p{InGreek}", greekExtended));        // false
System.out.println(java.util.regex.Pattern.matches(
        "\\p{InGreekExtended}", greekExtended)); // true
~~~

**Choose script when the question concerns a writing system**, and choose block when checking a specific Unicode code range. A block is not an exhaustive list of a language's characters; a single script can span multiple blocks, and belonging to a block does not prove a character is a valid word or token.

For multilingual input, do not use a fixed script to validate names or content unless the product genuinely requires that restriction. Also recognize that regex alone does not handle *mixed-script* text or visually confusable Unicode characters.

## 6. `UNICODE_CHARACTER_CLASS`: Effect on `\w`, `\d`, `\s`

Many developers expect `\w` to always mean "all letters in the world". In Java, these predefined character classes default to ASCII-compatible ranges:

- `\w` defaults to ASCII letters, digits, and underscore.
- `\d` defaults to `[0-9]`.
- `\s` defaults to common ASCII whitespace such as space, tab, and newline.

Enable `Pattern.UNICODE_CHARACTER_CLASS` (inline flag `(?U)`) so they operate according to Unicode classification:

~~~java
import java.util.regex.Pattern;

String name = "Hà_Nội";

boolean asciiWords = Pattern.compile("\\w+")
        .matcher(name).matches(); // false

boolean unicodeWords = Pattern.compile(
        "\\w+", Pattern.UNICODE_CHARACTER_CLASS)
        .matcher(name).matches(); // true

boolean unicodeSpace = Pattern.compile(
        "\\s+", Pattern.UNICODE_CHARACTER_CLASS)
        .matcher("\u00A0").matches(); // true: NO-BREAK SPACE
~~~

This example illustrates **character matching scope**, not a complete personal-name validation regex. Unicode `\w` may accept character groups beyond ordinary letters as defined by the flag; design an explicit business whitelist if only specific character types are allowed.

**Do not confuse the flags:**

- `UNICODE_CHARACTER_CLASS` or `(?U)` expands **predefined** and **POSIX character classes**, and implies `UNICODE_CASE`.
- `UNICODE_CASE` or `(?u)` governs **Unicode-aware case folding**; it is **not equivalent** to enabling `UNICODE_CHARACTER_CLASS`.
- `CASE_INSENSITIVE` or `(?i)` requests case-insensitive matching. When matching Unicode case-insensitively, consider combining `CASE_INSENSITIVE | UNICODE_CASE` and testing with real target languages.

Unicode flags **do not perform NFC/NFD normalization**, do not count graphemes, and do not replace input validation policies.

## 7. Grapheme Clusters: `\X` Matches One Extended Grapheme Cluster

Java `Pattern` supports:

- **`\X`:** matches **one Unicode extended grapheme cluster**, per the Unicode grapheme segmentation algorithm.
- **`\b{g}`:** matches a **grapheme boundary**; this is a **zero-width assertion** that consumes no characters.
- **`\b`:** a word boundary under regex semantics, **not** a grapheme boundary; do not use it in place of `\b{g}`.

To count graphemes:

~~~java
import java.util.regex.Pattern;

Pattern grapheme = Pattern.compile("\\X");
String text = "e\u0301"; // e + combining acute accent

long clusters = grapheme.matcher(text).results().count();
System.out.println(clusters); // 1
~~~

Because `\X` matches **clusters** rather than individual code points, it can be used to extract logical units for display truncation:

~~~java
List<String> parts = grapheme.matcher("A" + "e\u0301" + "🇻🇳")
        .results()
        .map(java.util.regex.MatchResult::group)
        .toList();
~~~

The `parts` snippet is **illustrative code inside a method** (requiring `import java.util.List` if used as shown); it produces three elements: `"A"`, `"e\u0301"`, and `"🇻🇳"`. The next section provides a complete program with imports and verified stdout.

The `\b{g}` boundary is used to locate **valid break positions** without capturing the cluster itself. For `"e\u0301"`, there are boundaries at UTF-16 offsets `0` and `2`, and no boundary between `e` and the combining mark.

**Limits:** `\X` models an **extended grapheme cluster**; it does not determine terminal column width, rendered font glyph count, table cell count, or linguistic word boundaries. Do not use `\X` in place of dedicated APIs for line breaking, collation, word segmentation, or normalization.

## 8. Complete Example: Unicode Properties, Graphemes, and Normalization

Create the UTF-8 source file **UnicodeRegexDemo.java**. The program uses features stable on **Java 17+**:

~~~java
import java.text.Normalizer;
import java.util.List;
import java.util.regex.MatchResult;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class UnicodeRegexDemo {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");

    private static long clusters(String text) {
        return GRAPHEME.matcher(text).results().count();
    }

    public static void main(String[] args) {
        String composed = "\u00E9";
        String decomposed = "e\u0301";
        String flag = "\uD83C\uDDFB\uD83C\uDDF3"; // Vietnam flag
        String family = "👩‍👩‍👧‍👦";

        System.out.println("sameText=" + composed.equals(decomposed));
        System.out.println("sameNFC=" + composed.equals(
                Normalizer.normalize(decomposed, Normalizer.Form.NFC)));
        System.out.println("decomposedUtf16=" + decomposed.length());
        System.out.println("decomposedCodePoints="
                + decomposed.codePointCount(0, decomposed.length()));
        System.out.println("decomposedClusters=" + clusters(decomposed));
        System.out.println("flagUtf16=" + flag.length());
        System.out.println("flagCodePoints="
                + flag.codePointCount(0, flag.length()));
        System.out.println("flagClusters=" + clusters(flag));
        System.out.println("familyCodePoints="
                + family.codePointCount(0, family.length()));
        System.out.println("familyClusters=" + clusters(family));

        Pattern letters = Pattern.compile("\\p{L}+");
        Pattern letterAndMarks = Pattern.compile("\\p{L}\\p{M}*");
        System.out.println("letterDecomposed="
                + letters.matcher(decomposed).matches());
        System.out.println("letterMarksDecomposed="
                + letterAndMarks.matcher(decomposed).matches());

        String greekExtended = "\u1F00"; // alpha with psili
        System.out.println("greekScript="
                + Pattern.matches("\\p{sc=Greek}", greekExtended));
        System.out.println("greekBlock="
                + Pattern.matches("\\p{InGreek}", greekExtended));
        System.out.println("greekExtendedBlock="
                + Pattern.matches("\\p{InGreekExtended}", greekExtended));

        String name = "Hà_Nội";
        System.out.println("wordDefault="
                + Pattern.compile("\\w+").matcher(name).matches());
        System.out.println("wordUnicode="
                + Pattern.compile("\\w+", Pattern.UNICODE_CHARACTER_CLASS)
                        .matcher(name).matches());
        System.out.println("alphaUnicode="
                + Pattern.matches("\\p{IsAlphabetic}+", "TiếngViệt"));

        List<String> parts = GRAPHEME.matcher("A" + decomposed + flag)
                .results().map(MatchResult::group).toList();
        System.out.println("segments=" + parts.size());
        System.out.println("segmentsText=" + String.join("|", parts));
        System.out.println("graphemeBoundaries="
                + Pattern.compile("\\b{g}")
                        .matcher(decomposed).results().count());

        System.out.println("unicodeSpace="
                + Pattern.compile("\\s+", Pattern.UNICODE_CHARACTER_CLASS)
                        .matcher("\u00A0").matches());
        System.out.println("defaultSpace="
                + Pattern.compile("\\s+").matcher("\u00A0").matches());
    }
}
~~~

Compile/run:

~~~bash
javac --release 17 -encoding UTF-8 UnicodeRegexDemo.java
java UnicodeRegexDemo
~~~

**Verified stdout:**

~~~text
sameText=false
sameNFC=true
decomposedUtf16=2
decomposedCodePoints=2
decomposedClusters=1
flagUtf16=4
flagCodePoints=2
flagClusters=1
familyCodePoints=7
familyClusters=1
letterDecomposed=false
letterMarksDecomposed=true
greekScript=true
greekBlock=false
greekExtendedBlock=true
wordDefault=false
wordUnicode=true
alphaUnicode=true
segments=3
segmentsText=A|é|🇻🇳
graphemeBoundaries=2
unicodeSpace=true
defaultSpace=false
~~~

**Explanation of key results:**

1. `composed.equals(decomposed) == false`: identical visual appearance does not imply identical UTF-16/code point sequences. After normalizing `decomposed` to NFC, the two values are equal.
2. `decomposedUtf16=2` and `decomposedCodePoints=2`, yet `decomposedClusters=1`: the combining acute accent is grouped with `e`.
3. The flag `🇻🇳` has 4 UTF-16 code units, 2 code points, and 1 grapheme cluster. The family emoji sequence has 7 code points yet only 1 cluster in the tested JDK environment.
4. `\p{L}+` does not match the whole decomposed form because the acute mark belongs to `M`; `\p{L}\p{M}*` does match.
5. `\p{sc=Greek}` matches U+1F00, whereas `\p{InGreek}` does not because the character lies in the Greek Extended block.
6. `\w+` does not match all of `Hà_Nội` by default; enabling `UNICODE_CHARACTER_CLASS` does. Extended `\s` matches NO-BREAK SPACE U+00A0.
7. `\X` splits `A`, `e + combining acute`, and `🇻🇳` into 3 clusters. `\b{g}` finds two boundaries for the single cluster `e + combining acute` (start and end).

**UI check:** The string `segmentsText` contains `e` and an actual **combining acute accent**; if fonts or platforms render it differently, rely on Unicode code points/`equals` in tests to verify content.

## 9. Safe Slicing by Grapheme Count: Avoiding Split Marks or Emoji

A common real-world bug is truncating input or creating previews with:

~~~java
String preview = input.substring(0, maxCharacters);
~~~

`substring` uses **UTF-16 code unit indices**. This can slice inside a **surrogate pair**, between a letter and a combining mark, or inside an emoji cluster. Even using `codePoints()` to slice by code points can still split a grapheme cluster into multiple parts.

Second complete example — file **GraphemePrefixDemo.java**:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class GraphemePrefixDemo {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");

    static String firstClusters(String value, int limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be nonnegative");
        }
        Matcher m = GRAPHEME.matcher(value);
        int end = 0;
        for (int i = 0; i < limit && m.find(); i++) {
            end = m.end();
        }
        return value.substring(0, end);
    }

    public static void main(String[] args) {
        String text = "A" + "e\u0301" + "🇻🇳";
        String two = firstClusters(text, 2);
        System.out.println("prefix=" + two);
        System.out.println("prefixLength=" + two.length());
        System.out.println("prefixCodePoints="
                + two.codePointCount(0, two.length()));
        System.out.println("zero=" + firstClusters(text, 0).isEmpty());
        System.out.println("all=" + firstClusters(text, 20).equals(text));
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 GraphemePrefixDemo.java
java GraphemePrefixDemo
~~~

Output:

~~~text
prefix=Aé
prefixLength=3
prefixCodePoints=3
zero=true
all=true
~~~

**Mechanism:** `Matcher.find()` matches each `\X` sequentially. `Matcher.end()` returns the **UTF-16 index immediately after the cluster**. This index is safe for `String.substring(0, end)` because the boundary was located on a grapheme basis. When `limit=0`, the result is empty; when `limit` exceeds the number of clusters in the string, the entire string is returned.

**Optimization:** If you only need a prefix of `n` clusters, a `Matcher.find()` loop like this avoids allocating a `List` of every cluster. If you need *all* clusters for further processing, `matcher.results().map(MatchResult::group).toList()` is convenient, though it allocates a list sized to the match count; evaluate against real workload characteristics.

**Clear contract:** `limit` here is the **number of extended grapheme clusters**, not a limit in bytes, code points, display width, UI cells, or characters counted by database-specific rules. Never call it a "10-character limit" unless the product defines what "character" means.

## 10. Normalization Is Not Grapheme Segmentation

Modern Java provides `java.text.Normalizer` for Unicode normalization:

~~~java
import java.text.Normalizer;

String composed = "\u00E9";
String decomposed = "e\u0301";

String normalized = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);

System.out.println(composed.equals(normalized)); // true
~~~

- **NFC:** canonical decomposition followed by canonical composition where possible; useful when systems want to store/compare text in a consistent Unicode form.
- **NFD:** canonical decomposition; useful when processing combining marks deliberately.
- **NFKC/NFKD:** compatibility normalization that can alter distinctions meaningful to business logic; do not apply wholesale without a data policy.

**Two independent tasks:**

- `Normalizer.normalize` addresses the fact that **multiple code point sequences can be canonically equivalent**.
- Regex `\X` addresses **finding extended grapheme cluster boundaries**.

Thus, `"é"` and `"e\u0301"` can both be **one grapheme cluster** yet **not equal under `equals`**. Conversely, NFC normalization does not collapse a multi-emoji sequence into a single code point. For Unicode search, you typically need to define both **how data is normalized** and **how it is segmented/matched**.

Java `Pattern` also offers the `CANON_EQ` flag for canonical equivalence in regex, but it carries substantial overhead and can increase memory risk; when a problem simply requires matching two strings under a unified canonical form, **deliberately** normalizing data with `Normalizer` is usually easier to control and test.

**Avoid confusion:** NFC does not mean "accent removal", "lowercasing", "Unicode anti-spoofing", or "normalizing everything that looks alike".

## 11. `matches()`, `find()`, and Match Positions on Unicode

The same `Pattern` can behave very differently depending on how it is invoked:

~~~java
Pattern letters = Pattern.compile("\\p{L}+");
String input = "Code: Hà Nội";

boolean entire = letters.matcher(input).matches(); // false
boolean contains = letters.matcher(input).find();   // true
~~~

- **`matches()`** requires the regex to match the **entire input region**.
- **`find()`** searches for **a matching subsequence**.
- **`Matcher.results()`** returns a stream of consecutive matches.
- **`Matcher.start()`/`end()`** return **UTF-16 code unit indices**, not grapheme indices.

For input validation, `matches()` or properly anchored `^...$` avoids accepting an entire string just because **a small slice is valid**. Note that anchors and line-mode flags have their own rules: prefer `matches()` when the exact requirement is "the entire input is valid".

When reporting error positions in a UI, do not treat `start()/end()` as "the nth human-visible character position". Java indices are UTF-16-based; convert to grapheme indices if the UI counts user-visible clusters.

**Performance:** `Pattern.compile(...)` builds a reusable regex pattern; for fixed regexes called repeatedly, declare a `private static final Pattern ...` to avoid recompiling. `Pattern.matches(regex, input)` is a concise API for infrequent calls, not optimal inside tight loops.

## 12. Practical Applications: Validation, Search, and Text Input Experience

### 12.1. Personal Names and Multilingual Data

`[A-Za-z]+` misses accented letters and many scripts. `\p{L}`, `\p{M}`, and Script properties cover Unicode broadly. Still, **no short regex correctly validates personal names across every country**. Names can contain spaces, hyphens, apostrophes, combining characters, and language-specific rules.

For name inputs, define practical policies (length limits, forbidden control characters, accepted scripts, whether to trim or NFC-normalize) rather than rejecting everything outside Latin ASCII.

### 12.2. Accented vs. Accent-Insensitive Search

Normalizing to NFC before storing or comparing eliminates differences between composed and decomposed forms. **Accent-insensitive search** is a different requirement: it needs explicit rules for decomposition, handling combining marks, and handling letters that **cannot** be transformed by simple mark removal. Avoid mechanically stripping all `\p{M}` across all languages, as it can erase essential distinctions.

When linguistic classification, locale-aware comparison, filtering, or sorting is needed, consider linguistic APIs such as `Collator` or Unicode-aware search engines rather than relying solely on regex.

### 12.3. Preview Truncation, SMS, Input Fields, and Emoji

If a UI promises "at most 20 user-visible characters", consider counting extended grapheme clusters with `\X` and aligning UI handling accordingly. However, API byte limits, database UTF-16/code point limits, and payload size limits still require separate checks. A single grapheme cluster can contain many code points and many UTF-8 bytes.

### 12.4. Mixed-Script Strings and Confusable Characters

Regex `\p{L}+` can accept mixed Latin, Cyrillic, and Greek letters within a single identifier. That is valid by Unicode category yet may be inappropriate for usernames, domains, or sensitive identifiers. For data exposed to homograph spoofing risks, add *confusable/mixed-script* detection policies per Unicode Security standards; **property regexes alone do not guarantee safety**.

## 13. Common Pitfalls

1. **Writing `"\p{L}"` in Java source.** Invalid because backslashes must be escaped at the Java string level. Correct: `"\\p{L}"`.
2. **Using `[A-Za-z]` to match all letters.** Fails for accented letters, Greek, Cyrillic, Han, and other scripts.
3. **Assuming `\p{L}+` always matches decomposed accented letters.** Combining marks can belong to `\p{M}`, causing `matches()` to fail.
4. **Confusing `Script` and `Block`.** U+1F00 has the Greek script yet belongs to the Greek Extended block.
5. **Using default `\w` thinking it supports all Unicode.** Java keeps `\w` ASCII-scoped by default; enable `UNICODE_CHARACTER_CLASS` when needed.
6. **Using `(?u)` instead of `(?U)` without knowing the difference.** `(?u)` controls case folding, whereas `(?U)` enables Unicode character classes.
7. **Using `String.length()` or `codePoints().count()` to count graphemes.** They count different units; combining marks, flags, and ZWJ emoji are clear counterexamples.
8. **Calling `substring` at an arbitrary index expecting emoji not to break.** Indices are UTF-16 code units; find valid boundaries first.
9. **Confusing `\b` with `\b{g}`.** One is a word boundary; the other is a grapheme boundary.
10. **Believing `\X` validates a "valid character" for any domain.** It performs segmentation; it does not enforce domain validation, filter control characters, or stop spoofing.
11. **Applying `Normalizer.NFKC` to all text without a policy.** Compatibility normalization can erase distinctions meaningful to users.
12. **Forgetting the Unicode/JDK version during testing.** Unicode properties and segmentation rules can change with the JDK's Unicode version; run regression tests on JDK upgrades.
13. **Using `find()` when the entire input must be valid.** `find()` can match a tiny substring; `matches()` checks the whole input.
14. **Equating UI width with `\X` cluster count.** Grapheme clusters do not tell you pixel width, terminal columns, or rendered glyph count.

## 14. Tool Selection Checklist

| Practical question | Tool to consider | What still needs verification |
| --- | --- | --- |
| "Is this code point a Unicode letter?" | `\p{L}` or `Character.isLetter` | Do combining marks `\p{M}` need to be allowed? |
| "Does it belong to the Greek script?" | `\p{sc=Greek}` | Are there business rules restricting mixed scripts? |
| "Which Unicode block does it sit in?" | `\p{InGreek}` / `\p{InGreekExtended}` | Does the block cover all of the target script? |
| "Should `\w`/`\d`/`\s` match Unicode?" | `Pattern.UNICODE_CHARACTER_CLASS` | Does it include unexpected Unicode characters? |
| "I want one character cluster for preview truncation." | `\X`; use `Matcher.end()` | What unit do the UI/DB/API limits enforce? |
| "I need cluster boundary positions." | `\b{g}` | Are the returned indices UTF-16 or grapheme indices? |
| "Should two visually identical strings be equal?" | `Normalizer.normalize(..., NFC)` per policy | Does canonical equivalence fit the data? |
| "Regex must match the entire input." | `Matcher.matches()` | Are valid characters and domain lengths defined? |

## 15. Practice Exercises and Passing Criteria

**Exercise 1 — Three ways to count.** Compute `length()`, `codePointCount()`, and `\X` match count for `"e\u0301"` and `"🇻🇳"`. **Pass** when you obtain `2/2/1` and `4/2/1` respectively and explain how UTF-16, code points, and graphemes differ.

**Exercise 2 — Letters and marks.** Use `\p{L}+` and `\p{L}\p{M}*` to test `"e\u0301"` with `matches()`. **Pass** when you report `false` and `true`, then explain why `M` is required in decomposed form.

**Exercise 3 — Script/Block.** Test U+1F00 with `\p{sc=Greek}`, `\p{InGreek}`, and `\p{InGreekExtended}`. **Pass** when you obtain `true/false/true` and explain both property types.

**Exercise 4 — Enabling Unicode mode.** Match `"Hà_Nội"` with `\w+` before and after enabling `UNICODE_CHARACTER_CLASS`; then test U+00A0 with `\s+`. **Pass** when you explain the `false/true` and `false/true` outcomes by flag, and note that Unicode mode does not imply domain validity.

**Exercise 5 — Grapheme-safe preview.** Implement `firstClusters(String, int)` based on `Pattern.compile("\\X")`, testing `"A" + "e\u0301" + "🇻🇳"`. **Pass** when taking the first two clusters yields `"Ae\u0301"` with UTF-16 length 3, without splitting the acute accent or surrogate pair.

**Exercise 6 — Normalization.** Compare `"\u00E9"` and `"e\u0301"` with `equals()`, then normalize the second to NFC. **Pass** when you observe `false` then `true`, and recognize that NFC does not handle case folding or homoglyphs.

**Exercise 7 — Matching and maintenance.** Write a test contrasting `find()` and `matches()` on `"Code: Hà Nội"`; verify Unicode cases when upgrading the JDK. **Pass** when you avoid treating a partial match as whole-input validity and explicitly document expectations per case.

## 16. Official References

- [Oracle Java SE 25 — Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html): syntax for `\p`, `\P`, script/block/category, `\X`, `\b{g}`, `UNICODE_CHARACTER_CLASS`, flags, and `CANON_EQ`.
- [Oracle Java SE 25 — Matcher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Matcher.html): `find()`, `matches()`, `results()`, `start()/end()` indices.
- [Oracle Java SE 25 — Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): NFC, NFD, NFKC, NFKD, and Unicode equivalence.
- [Oracle Java SE 25 — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `length()`, `codePointCount()`, `substring()`, Unicode in Java.
- [Unicode UAX #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): basis for extended grapheme cluster rules.
- [Unicode UAX #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): Unicode normalization and canonical/compatibility semantics.
- [Unicode UTS #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): background on confusables and mixed-script identifiers.

**Remember:** `\p{...}` queries **code point properties**, while `\X` finds **grapheme cluster boundaries**. `String.length()` and `Matcher.start()/end()` still use **UTF-16 code units**. When an application needs correct Unicode text handling, explicitly choose the counting unit, match boundaries, normalization policy, and test multilingual data on the actual JDK.
