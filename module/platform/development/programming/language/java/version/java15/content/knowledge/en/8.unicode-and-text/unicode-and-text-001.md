# Code Units, Code Points, and Grapheme Clusters in Java

> **Topic:** Unicode and text — Java 15 and later. A `String` does not have a single way to count the "number of characters". You must clearly determine whether you are counting **UTF-16 code units**, **Unicode code points**, or **extended grapheme clusters** (clusters of characters that a user typically perceives as one character). This knowledge still applies in modern Java.

## Learning Objectives

After this lesson, you can:

1. Distinguish between a `char`/UTF-16 code unit, a Unicode code point, and a grapheme cluster; understand why the three counts differ.
2. Read and iterate over code points using `codePointAt()`, `codePoints()`, `codePointCount()`, and `offsetByCodePoints()` without splitting a surrogate pair by mistake.
3. Use the `\\X` regex to recognize extended grapheme clusters and `BreakIterator` with appropriate JDK version constraints.
4. Slice strings at grapheme boundaries instead of calling `substring()` with an arbitrary number of UTF-16 code units.
5. Recognize how ZWJ-joined emoji, national flags, Vietnamese diacritics, CRLF, Unicode normalization, and text blocks affect string counting operations.
6. Choose the right unit of measurement for input limits, byte limits, and user interfaces.

## 1. Four Different Layers of a Text

A piece of text goes from bytes to visible symbols across multiple layers:

~~~text
Bytes in a charset (e.g., UTF-8)
            ↓ decode
Java String: sequence of UTF-16 code units (char)
            ↓ combine valid surrogate pairs
Unicode code points (integers U+0000..U+10FFFF)
            ↓ Unicode text segmentation / UAX #29
Extended grapheme clusters
            ↓ font, shaping, layout, rendering
Glyphs / visual image displayed on screen
~~~

**One layer does not replace another.**

- **Byte:** Storage size after encoding. A `String` can take a different number of UTF-8 bytes than UTF-16 code units.
- **UTF-16 code unit:** A 16-bit unit. `String.length()` counts these units; `charAt()` retrieves one unit.
- **Unicode code point:** The identifier value of a character in Unicode, represented as an `int`. Some code points are encoded with one `char`, while others require a pair of two `char`s.
- **Extended grapheme cluster (EGC):** A group of code points defined by Unicode as a single unit for text segmentation, serving user-facing operations such as cursor movement, selection, or slicing at character boundaries.
- **Glyph:** A font shape used for drawing. One grapheme cluster may require multiple glyphs; one glyph may also represent a combination of multiple characters. The number of grapheme clusters is **not** the number of screen cells or pixel width.

The words "character" and "length" are easily ambiguous. When designing APIs or validating data, explicitly specify "code units", "code points", "grapheme clusters", or "UTF-8 bytes".

### 1.1. Intuitive Example

Suppose you construct a string in this order:

~~~text
A           U+0041   → 1 UTF-16 code unit
🙂          U+1F642  → 2 UTF-16 code units (surrogate pair)
e           U+0065   → 1 UTF-16 code unit
◌́          U+0301   → 1 UTF-16 code unit (combining acute accent)
~~~

Combined into `A🙂é`:

| Unit | Result | Reason |
| --- | ---: | --- |
| UTF-16 code units | **5** | `1 + 2 + 1 + 1` |
| Unicode code points | **4** | `A`, emoji, `e`, combining mark |
| Extended grapheme clusters | **3** | `A`, emoji, `e` with accent |
| UTF-8 bytes | **8** | `1 + 4 + 1 + 2` |

A combining acute accent is not "empty": it is a real code point that can be displayed together with the letter `e`. Similarly, this emoji is one code point, yet it requires **two** code units in a Java `String`.

## 2. UTF-16 Code Units and Surrogate Pairs

Java `String` indexes by **UTF-16 code units**. A Java `char` stores a 16-bit integer; it cannot hold every Unicode code point on its own. For supplementary code points (outside the Basic Multilingual Plane), UTF-16 uses:

- **High surrogate** in the range `U+D800..U+DBFF`.
- **Low surrogate** in the range `U+DC00..U+DFFF`.

Two consecutive valid code units represent one supplementary code point. For example, `U+1F642` is represented by `U+D83D` and `U+DE42`.

| UTF-16 index | Code unit of `A🙂é` | Meaning |
| ---: | --- | --- |
| 0 | `U+0041` | `A` |
| 1 | `U+D83D` | High surrogate of the emoji |
| 2 | `U+DE42` | Low surrogate of the emoji |
| 3 | `U+0065` | `e` |
| 4 | `U+0301` | Combining acute accent |

### 2.1. APIs for Working with Code Points

| Java API | Returns / Accepts | Notes |
| --- | --- | --- |
| `s.length()` | Number of UTF-16 code units | Not the number of code points |
| `s.charAt(i)` | One `char` at UTF-16 index `i` | May be only half of a surrogate pair |
| `s.codePointAt(i)` | `int` code point starting at UTF-16 index `i` | May combine two `char`s; do not pass a code point index by mistake |
| `s.codePointBefore(i)` | Code point ending immediately before UTF-16 position `i` | `i` is the position after the part you want to read |
| `s.codePointCount(begin, end)` | Number of code points in the UTF-16 index range | `end` is exclusive |
| `s.codePoints()` | `IntStream` of code points | Suitable for Unicode iteration |
| `s.chars()` | `IntStream` of each UTF-16 code unit | Do not use as a substitute for `codePoints()` |
| `s.offsetByCodePoints(i, n)` | UTF-16 index after moving `n` code points | Must ensure valid indices |
| `Character.toString(cp)` | `String` for one valid code point | Useful for creating an emoji from a Unicode code |
| `StringBuilder.appendCodePoint(cp)` | Appends a code point to the builder | Avoids forcing a code point into a single `char` |

**Important note:** A `String` can contain an **unpaired surrogate**. `codePointCount()` counts each unpaired surrogate as a separate value; `codePoints()` can also return unpaired surrogate values. These methods **do not validate well-formed Unicode text**. When data must be valid according to a protocol, you must define how to handle malformed Unicode and encoding.

### Example 1 — Counting UTF-16 Code Units and Code Points

**File `Utf16CodePointDemo.java`, running on Java 17+:**

~~~java
public class Utf16CodePointDemo {
    public static void main(String[] args) {
        String s = "A" + Character.toString(0x1F642) + "e\u0301";

        System.out.println("units=" + s.length());
        System.out.println("points=" + s.codePointCount(0, s.length()));
        System.out.printf("charAt(1)=U+%04X%n", (int) s.charAt(1));
        System.out.printf("codePointAt(1)=U+%04X%n", s.codePointAt(1));
        System.out.println("afterEmoji=" + s.offsetByCodePoints(1, 1));
        System.out.println("charsStream=" + s.chars().count());
        System.out.println("codePointsStream=" + s.codePoints().count());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 Utf16CodePointDemo.java
java Utf16CodePointDemo
~~~

**Exact output:**

~~~text
units=5
points=4
charAt(1)=U+D83D
codePointAt(1)=U+1F642
afterEmoji=3
charsStream=5
codePointsStream=4
~~~

`charAt(1)` reads only the high surrogate `U+D83D`; `codePointAt(1)` reads the full emoji `U+1F642`. `offsetByCodePoints(1, 1)` returns UTF-16 index `3`, right after the emoji's two code units.

**Index trap:** `codePointAt(2)` does not mean "the second code point" — it means "the code point starting at UTF-16 index 2". In the example, index 2 points to the low surrogate. To get the `n`-th code point from the start, use `offsetByCodePoints(0, n)` to convert to the corresponding UTF-16 index.

## 3. Extended Grapheme Clusters: Closer to "Visible Characters" than Code Points

Unicode Standard Annex #29 (UAX #29) defines **extended grapheme cluster boundaries**. This is the text segmentation model suitable for most operations involving user-perceived characters.

Cases where multiple code points form **one grapheme cluster**:

1. **Combining marks:** `"e\u0301"` contains `U+0065` + `U+0301` but typically forms one cluster.
2. **Emoji with a skin tone modifier:** A base symbol + modifier can form one cluster.
3. **Emoji joined by Zero Width Joiner (`U+200D`):** For example, a four-person family emoji joined by three ZWJs is multiple code points but typically one cluster.
4. **National flags:** A flag can consist of two *regional indicator code points* yet form one grapheme cluster.
5. **CRLF:** Two code points, CR (`U+000D`) + LF (`U+000A`), form one grapheme cluster according to boundary rules, even though they are control characters and **not a visible glyph**.

That last point reminds us that a grapheme cluster is **close to a character editing unit**, not "the number of visually distinct characters" in every case. A cluster can contain control characters; rendered width depends on the font, device, shaping engine, and context.

### 3.1. Counting Grapheme Clusters with Regex `\\X`

Java `java.util.regex.Pattern` supports `\X` (one **Unicode extended grapheme cluster**) and `\b{g}` (grapheme boundary). This support has existed since Java 9 and is still used in modern Java; therefore, Java 17+ applications can use `Pattern.compile("\\X")` directly.

**Why does the backslash appear twice?** `"\\X"` is a **Java String literal** consisting of a backslash + `X`, which the regex engine then interprets as `\X`. Writing `"\X"` is not a valid Java escape.

### Example 2 — Family Emoji and National Flag

**File `GraphemeRegexDemo.java`, running on Java 17+:**

~~~java
import java.util.regex.Pattern;

public class GraphemeRegexDemo {
    private static final Pattern CLUSTER = Pattern.compile("\\X");

    public static void main(String[] args) {
        int[] familyPoints = {
            0x1F468, 0x200D, 0x1F469, 0x200D,
            0x1F467, 0x200D, 0x1F466
        };
        String family = new String(
            familyPoints, 0, familyPoints.length
        );
        String flag = new String(
            new int[] {0x1F1FA, 0x1F1F8}, 0, 2
        );

        System.out.println("family.units=" + family.length());
        System.out.println("family.points="
                + family.codePointCount(0, family.length()));
        System.out.println("family.clusters="
                + CLUSTER.matcher(family).results().count());

        System.out.println("flag.units=" + flag.length());
        System.out.println("flag.points="
                + flag.codePointCount(0, flag.length()));
        System.out.println("flag.clusters="
                + CLUSTER.matcher(flag).results().count());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 GraphemeRegexDemo.java
java GraphemeRegexDemo
~~~

**Exact output on a modern JDK (verified with Java 24):**

~~~text
family.units=11
family.points=7
family.clusters=1
flag.units=4
flag.points=2
flag.clusters=1
~~~

The family consists of four emoji code points, each taking two UTF-16 code units, plus three `U+200D` (each taking one code unit): `4 × 2 + 3 = 11` code units, **7 code points**, **1 grapheme cluster**. The flag consists of two regional indicator code points, taking **4 code units**, yet is one grapheme cluster.

**Unicode rules change across versions:** The rule set and Unicode data used by the JDK can be updated. New or rare Unicode sequences may have different boundaries across runtime versions. When a client/server app must produce the exact same result, standardize the library/Unicode version and test key characters against the chosen version.

## 4. `BreakIterator` and JDK Version Boundaries

`java.text.BreakIterator.getCharacterInstance(Locale.ROOT)` is designed to find **character boundaries**; the returned boundary indices are positions in **UTF-16 code units** so they can be used with `String.substring(start, end)`.

**Version differences:**
- Starting in **JDK 20**, the *default character BreakIterator* conforms to **Unicode Extended Grapheme Cluster boundaries** per UAX #29. For example, flag sequences and family emoji are treated as individual clusters.
- On **JDK 17 and JDKs prior to 20**, you should not rely on the default `BreakIterator` to segment **all** ZWJ/flag emoji according to modern EGC rules. It may split them into more segments due to a different historical algorithm.
- To count EGCs on **Java 17+**, the `\X` regex is a convenient choice; to use `BreakIterator` with the default EGC contract, target **JDK 20+**.

### Example 3 — Iterating Boundaries with `BreakIterator` (JDK 20+)

**File `GraphemeBreakIteratorDemo.java`:**

~~~java
import java.text.BreakIterator;
import java.util.Locale;

public class GraphemeBreakIteratorDemo {
    public static void main(String[] args) {
        int[] familyPoints = {
            0x1F468, 0x200D, 0x1F469, 0x200D,
            0x1F467, 0x200D, 0x1F466
        };
        String family = new String(
            familyPoints, 0, familyPoints.length
        );

        BreakIterator it =
            BreakIterator.getCharacterInstance(Locale.ROOT);
        it.setText(family);

        int count = 0;
        for (int start = it.first(), end = it.next();
             end != BreakIterator.DONE;
             start = end, end = it.next()) {
            count++;
            System.out.printf(
                "cluster%d UTF16=[%d,%d)%n", count, start, end
            );
        }
        System.out.println("clusters=" + count);
    }
}
~~~

Run with **JDK 20 or newer**:

~~~bash
javac -encoding UTF-8 GraphemeBreakIteratorDemo.java
java GraphemeBreakIteratorDemo
~~~

**Output on JDK 20+ with an EGC algorithm and Unicode ruleset recognizing this pattern:**

~~~text
cluster1 UTF16=[0,11)
clusters=1
~~~

The boundaries `0` and `11` are **UTF-16 indices**, not "code point indices". `BreakIterator` is useful when building editing UIs, iterating segments, or selecting characters; however, if you are processing programming language tokens or data syntax, use a dedicated parser/tokenizer.

## 5. Safe String Slicing: Code Unit, Code Point, or Grapheme?

`substring(beginIndex, endIndex)` takes **UTF-16 indices**. If an application slices at an arbitrary index, it may:

1. Slice between a high and low surrogate, creating a string containing an unpaired surrogate.
2. Not split a surrogate pair, yet split a **grapheme cluster** in half—for instance, between `e` and an acute accent, or between ZWJ-joined emoji.

Therefore, "taking the first `n` characters" must specify:
- **`n` UTF-16 units** if that is a limit defined by `String.length()` (though this can cause invalid splits).
- **`n` code points** if the system defines length in code points; use `offsetByCodePoints()` and then `substring()`.
- **`n` grapheme clusters** if it is a user-facing operation; slice only at EGC boundaries.

### 5.1. Slicing by Code Points (Does Not Guarantee Grapheme Integrity)

The snippet below is only **code inside a Java method**:

~~~java
String s = "A" + Character.toString(0x1F642) + "e\u0301";
int count = Math.min(2, s.codePointCount(0, s.length()));
int utf16End = s.offsetByCodePoints(0, count);
String prefix = s.substring(0, utf16End);

System.out.println(prefix.equals(
    "A" + Character.toString(0x1F642))); // true
~~~

This approach preserves the emoji's surrogate pair, but it can still separate `e` from its combining mark if the slice lands right between those two code points. For UI operations, choose grapheme boundaries.

### Example 4 — Getting the First Two Grapheme Clusters Using Regex `\X`

**File `SafeGraphemePrefixDemo.java`, running on Java 17+:**

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class SafeGraphemePrefixDemo {
    private static final Pattern CLUSTER = Pattern.compile("\\X");

    public static String prefix(String text, int maxClusters) {
        if (maxClusters < 0) {
            throw new IllegalArgumentException("maxClusters < 0");
        }

        Matcher matcher = CLUSTER.matcher(text);
        int end = 0;
        int count = 0;

        while (count < maxClusters && matcher.find()) {
            end = matcher.end(); // Valid UTF-16 index after the cluster
            count++;
        }
        return text.substring(0, end);
    }

    public static void main(String[] args) {
        int[] points = {
            0x1F468, 0x200D, 0x1F469, 0x200D,
            0x1F467, 0x200D, 0x1F466
        };
        String family = new String(points, 0, points.length);
        String text = "A" + family + "B";

        String firstTwo = prefix(text, 2);

        System.out.println(firstTwo.equals("A" + family));
        System.out.println("prefixUnits=" + firstTwo.length());
        System.out.println("prefixPoints="
                + firstTwo.codePointCount(0, firstTwo.length()));
        System.out.println("prefixClusters="
                + CLUSTER.matcher(firstTwo).results().count());
        System.out.println(prefix(text, 0).isEmpty());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 SafeGraphemePrefixDemo.java
java SafeGraphemePrefixDemo
~~~

**Exact output with a modern JDK:**

~~~text
true
prefixUnits=12
prefixPoints=8
prefixClusters=2
true
~~~

The first two clusters are `A` and the family emoji, so the resulting `String` is **12 UTF-16 units** (1 + 11) and **8 code points** (1 + 7) long. This slicing method uses `matcher.end()`, which is the UTF-16 index **immediately after the cluster**, avoiding cuts inside a surrogate pair or within a joined emoji sequence.

The function returns the entire string if `maxClusters` exceeds the actual number of clusters; returns an empty string if `maxClusters == 0`; and throws an error if the requested count is negative. When input can be `null`, handle it explicitly according to the method contract before calling.

## 6. Unicode Normalization Is Not Grapheme Segmentation

An accented character can be encoded in multiple ways yet look identical:

- `"\u00E9"`: precomposed `é` (one code point).
- `"e\u0301"`: `e` + combining acute accent (two code points).

The two strings differ under `String.equals()` even though they look nearly identical. They have different numbers of code units and code points, yet **share the same single grapheme cluster** under EGC segmentation.

### Example 5 — Comparing and Normalizing with NFC

**File `NormalizationGraphemeDemo.java`:**

~~~java
import java.text.Normalizer;
import java.util.regex.Pattern;

public class NormalizationGraphemeDemo {
    public static void main(String[] args) {
        String precomposed = "\u00E9";
        String decomposed = "e\u0301";
        Pattern cluster = Pattern.compile("\\X");

        System.out.println(precomposed.equals(decomposed));
        System.out.println("pre.units=" + precomposed.length());
        System.out.println("decomp.units=" + decomposed.length());
        System.out.println("pre.clusters="
                + cluster.matcher(precomposed).results().count());
        System.out.println("decomp.clusters="
                + cluster.matcher(decomposed).results().count());

        String normalized =
            Normalizer.normalize(decomposed, Normalizer.Form.NFC);
        System.out.println(normalized.equals(precomposed));
    }
}
~~~

Run with Java 17+:

~~~bash
javac -encoding UTF-8 NormalizationGraphemeDemo.java
java NormalizationGraphemeDemo
~~~

**Output:**

~~~text
false
pre.units=1
decomp.units=2
pre.clusters=1
decomp.clusters=1
true
~~~

`Normalizer.Form.NFC` is Unicode normalization using *canonical composition*. It does **not** mean stripping accents, removing whitespace, or turning every look-alike string into the same content. Normalize only if the data contract allows it, especially with signed data, data requiring byte-level matching, or identifiers that must be preserved verbatim.

If you need to compare or sort according to **language rules** (such as Vietnamese alphabetical order), that is a collation problem distinct from `equals()` and normalization; do not use `codePointCount()` or EGC as a linguistic comparator.

## 7. CRLF and Text Blocks Also Affect Counts

Grapheme clusters do not consist solely of visible characters. EGC rules treat `\r\n` as **one cluster** even though it has **two code points**, whereas standalone LFs remain separate clusters. This matters when converting newlines across operating systems or processing multi-line text.

### Example 6 — CRLF vs. Text Block

**File `LineEndingCountDemo.java`, running on Java 17+:**

~~~java
import java.util.regex.Pattern;

public class LineEndingCountDemo {
    public static void main(String[] args) {
        Pattern cluster = Pattern.compile("\\X");

        String crlf = "A\r\nB";
        System.out.printf("CRLF: units=%d points=%d clusters=%d%n",
                crlf.length(),
                crlf.codePointCount(0, crlf.length()),
                cluster.matcher(crlf).results().count());

        String block = """
            A
            B
            """;
        System.out.printf("BLOCK: equal=%s units=%d clusters=%d%n",
                block.equals("A\nB\n"),
                block.length(),
                cluster.matcher(block).results().count());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 LineEndingCountDemo.java
java LineEndingCountDemo
~~~

**Exact output:**

~~~text
CRLF: units=4 points=4 clusters=3
BLOCK: equal=true units=4 clusters=4
~~~

For `"A\r\nB"`, both CR and LF are separate code points, but the CRLF pair forms a single EGC. For the text block, placing the closing `"""` on its own line makes the content `"A\nB\n"`: two letters and two LFs, totaling **4 code units**, **4 code points**, and **4 clusters**.

**Note:** The Java compiler normalizes line terminators in text block source code to LF, strips incidental indentation, and then interprets escapes. Do not guess length from the visual indentation of the source code; test the **compiled `String` value**.

## 8. Choosing the Measurement Unit for Real-World Requirements

| Requirement | Appropriate unit | Tool in Java | Caveat |
| --- | --- | --- | --- |
| API specifies UTF-16 unit count | Code units | `length()` | May split surrogate pairs if sliced arbitrarily |
| Protocol limits UTF-8 bytes | Encoded bytes | `s.getBytes(StandardCharsets.UTF_8).length` | Do not substitute with `length()` |
| Processing code points by Unicode property | Code points | `codePoints()`, `Character` API | Watch out for unpaired surrogates |
| Truncating display name after N "user characters" | EGC | `Pattern.compile("\\X")` or `BreakIterator` JDK 20+ | Unicode rules may vary across runtimes |
| Counting actually rendered characters | Layout/font problem | UI text measurement tools | EGC count does not equal glyph/cell/pixel count |
| Comparing two strings with canonically equivalent content | Normalize then compare | `Normalizer.normalize(..., NFC)`, `equals()` | Do not normalize implicitly when verbatim preservation is required |
| Linguistic analysis, word splitting | Token/word boundaries | Word BreakIterator, NLP tokenizer | Different from EGC; language-dependent |
| Parsing code/JSON/XML syntax | Grammar tokens | Dedicated parser | Do not use grapheme segmentation to parse syntax |

### Practical Constraints to Decide On

**1. What does a 20-"character" username limit mean?** If the UI allows emoji and combining marks, defining it in terms of EGCs is usually closer to user experience than UTF-16 units. However, you still need a separate **byte or code point** limit to control resource size, since one EGC can contain many code points.

**2. Vietnamese input with combining marks:** Visually identical strings may have different code point sequences. If a system chooses NFC for stable storage or search, apply it at defined data boundaries and test legacy data.

**3. Multi-runtime applications:** A browser, Android, iOS, and different JVMs may follow different Unicode versions. If a specification requires the exact same grapheme count across every system, explicitly align on the same algorithm/Unicode data version and verify with test cases.

**4. String length does not imply display safety:** Zero-width characters, bidirectional formatting controls, ZWJ, or combining marks can make a representation look different from what users expect. Detect and handle them according to product requirements rather than blindly deleting everything "invisible".

**5. Performance:** `length()` is already stored on the string; iterating code points or segmenting EGCs requires scanning the content. When processing many strings, compile `Pattern.compile("\\X")` once and create a new `Matcher` for each string. `Matcher` is stateful and should not be shared concurrently across threads.

## 9. Common Mistakes and Fixes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Thinking `length()` is "number of visible characters" | Emoji may be counted as two | Specify EGC if that is what you intend to measure |
| Casting `codePointAt(i)` to `char` | Loses part of supplementary code points | Keep `int`, use `appendCodePoint`/`Character.toString` |
| Using `charAt` for all Unicode characters | Splits surrogate pairs | Iterate with `codePoints()` |
| Using `offsetByCodePoints` and assuming no letter can be split | Can still split between `e` and a combining mark | Slice by EGC |
| `substring(0, n)` where `n` is a code point count | `substring` takes UTF-16 indices | Convert the index, or use EGC boundaries |
| Assuming a flag emoji is a single code point | Flags typically consist of two regional indicators | Use `\X` to match the cluster |
| Using `BreakIterator` on JDK 17 as modern UAX #29 EGC | May split ZWJ/flags | Use `\X` or JDK 20+ |
| Assuming EGC equals glyph count or terminal width | Rendering depends on font/layout | Use an appropriate text measurement system |
| Confusing `"\\X"` and `"\X"` in Java | Invalid Java escape | Use `Pattern.compile("\\X")` |
| Treating `equals()` as Unicode canonical equivalence | `"e\u0301"` may differ from `"\u00E9"` | Normalize per policy before comparing |
| Counting CRLF as two EGCs | Violates UAX #29 rules | Segment by EGC |
| Overlooking the trailing LF in a text block | Off-by-one count/slice errors | Inspect the compiled value and test |

## 10. Exercises with Answers

**Exercise 1.** For a `String` containing only the emoji `U+1F642`, what are `length()`, `codePointCount(0, length())`, and the EGC count?

**Answer:** `2` UTF-16 units, `1` code point, `1` grapheme cluster.

**Exercise 2.** `"e\u0301"` has two code points. Should you slice with `substring(0, 1)` to get "one visible character"?

**Answer:** No. The result is only `e`, losing the acute accent. Slice at EGC boundaries.

**Exercise 3.** Why is `codePointCount()` not suitable as a "10 visible characters" limit in all cases?

**Answer:** One EGC can contain many code points: combining marks, ZWJ emoji, and flags. Counting code points may reject input that appears to have only a few characters.

**Exercise 4.** For `"A\r\nB"`, the number of code points is `4`. Why is the number of EGCs `3`?

**Answer:** Unicode treats adjacent CR + LF as a single cluster under boundary rule GB3. The two letters `A` and `B` form the remaining two clusters.

**Exercise 5.** When supporting Java 17 and needing to iterate a family emoji fully as an EGC, should you use the default `BreakIterator.getCharacterInstance()`?

**Answer:** You should not assume it has modern EGC behavior. Use `Pattern.compile("\\X")` or a dedicated segmenter with an explicit Unicode version; if you choose the default `BreakIterator` with EGC guarantees, use JDK 20+.

**Exercise 6.** Why can precomposed `"é"` and `"e\u0301"` be the same grapheme while `equals()` returns `false`?

**Answer:** Grapheme segmentation determines cluster boundaries; `equals()` compares the string's code units. The two code point representations differ. Only normalize to NFC when the data specification permits canonical-equivalence comparison.

## Key Takeaways

- **UTF-16 code unit (`char`):** The unit used by `String.length()` and `substring()` indices.
- **Unicode code point (`int`):** The Unicode code of a character, which may require **two** code units in UTF-16.
- **Extended grapheme cluster:** A group of code points per UAX #29, close to a user interaction unit, though **not synonymous with glyph or pixel width**.
- **Java 17+:** Use `Pattern.compile("\\X")` to iterate EGCs; use `codePoints()` to iterate code points.
- **JDK 20+:** The default `BreakIterator.getCharacterInstance()` conforms to EGC; remember that the returned boundary indices are still **UTF-16**.
- **Do not slice strings by an ambiguous `n`:** Define the unit first, then pick the matching API. Never slice inside a surrogate pair or inside a grapheme cluster.

## Current References

- [Java SE 26 — `String` API: length, codePointAt, codePointCount, codePoints, offsetByCodePoints](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html)
- [Java SE 25 — `Pattern` API: `\X` and `\b{g}`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html)
- [Java SE 24 — `BreakIterator` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/text/BreakIterator.html)
- [Oracle — JDK 20 Release Notes: Grapheme Support in BreakIterator, JDK-8291660](https://www.oracle.com/java/technologies/javase/20-relnote-issues.html)
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/)
- [Java SE 25 — `Normalizer` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
