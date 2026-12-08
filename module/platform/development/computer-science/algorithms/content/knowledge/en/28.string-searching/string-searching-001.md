# Strings, Patterns, Alphabets, and Matching Units

## 1. String Matching Begins with the Specification

**String matching** is often briefly described as: finding all occurrences of a **pattern P** in a **text T**. However, for a solution to be truly correct, we must agree on:

- **What sequence of elements is T?** Byte data, Java chars, Unicode code points, grapheme clusters, or tokens?
- **What sequence of elements is P?** Does it use the same representation and equality relation as T?
- **The alphabet Σ** is the set of allowed elements.
- **In what unit are lengths and indices** measured?
- **Can a match** start or end in the middle of a UTF-16 character or inside a grapheme?
- Should **overlapping** matches be returned?
- At which positions does an empty pattern match?
- Is matching **case-sensitive**, **Unicode-normalized**, or does it treat visually similar characters as equal?

This is not merely a variable-naming issue. A result that is correct under **UTF-16 offsets** can be wrong under **code-point offsets**. When text contains emoji, passing a code-point index into String.substring by mistake can split a surrogate pair in half. Under Unicode normalization, offsets on the normalized text do not necessarily point to the same positions in the original text.

This lesson builds precise definitions for strings, patterns, and matching units; distinguishes bytes / UTF-16 / code points / graphemes / tokens; and then implements naive and KMP algorithms independently in Java 17, with all example outputs having consistent indices.

## 2. A String Is a Sequence of Symbols over an Alphabet

In the formal model, an **alphabet** is the set of allowed symbols, denoted Σ. A string is a **finite sequence** of symbols from Σ; the set of all finite strings of symbols is \(\Sigma^\ast\).

Let the text be:

\[
T=(t_0,t_1,\ldots,t_{n-1})
\]

and the pattern be:

\[
P=(p_0,p_1,\ldots,p_{m-1}).
\]

An exact occurrence of P at position i means:

\[
0\le i\le n-m,
\qquad t_{i+j}=p_j \quad \forall\,0\le j<m.
\]

Here **n, m, i, j are all measured in the same type of symbol**. If the elements are bytes, m is the number of bytes in the pattern; if the elements are Unicode code points, m is the number of code points; if the elements are tokens, m is the number of tokens.

**Σ does not have to be A–Z or natural-language letters.** Valid examples include:

| Choice of Σ | A symbol represents | Application |
|---|---|---|
| {0,1} | A bit | Bit-pattern searching |
| 0..255 | A byte | Searching in binary files |
| UTF-16 code units | A 16-bit Java char | APIs based on String/charAt |
| Unicode scalar values | A valid code point outside the surrogate range | Searching over Unicode codes |
| Grapheme clusters | A displayable character cluster | Matching by user-perceived characters |
| Tokens from a tokenizer | A word / vocabulary ID | Token-sequence search in NLP |

Some algorithms (such as state-transition tables or last-character tables) use memory proportional to the size of Σ. If Σ is large, consider a HashMap or symbol-ID compression. **KMP does not allocate a table indexed by \(|\Sigma|\)**: it only uses equality comparison and an array of length m.

### Strings, Patterns, and Equality

“Equality” can mean:
- **Exact**: identical symbol codes at every position.
- **Case-insensitive**: under a specific case-folding policy.
- **Canonical equivalence**: Unicode NFC/NFD normalization before comparison.
- **Grapheme equality**: comparing display clusters after segmentation under the same rules.
- **Token equality**: comparing token IDs produced by a tokenizer.

The naive/KMP algorithms in this lesson use **exact equality** after converting both Strings to the **same unit type**. We do not automatically normalize or change case inside the matcher, because those transformations can alter lengths and coordinates.

## 3. Position Conventions, Overlaps, and Empty Patterns

### 3.1. Start Positions Are 0-Based Integers

The result is the **list of all starting indices** of the pattern, sorted in ascending order. For example:

~~~text
Text:       b a n a n a
Index:      0 1 2 3 4 5
Pattern:      a n a
Pattern:          a n a
Starts:     [1, 3]
~~~

In "banana", the pattern "ana" has two occurrences at **1 and 3**, sharing the character at position 3. These are **overlapping matches**, which are completely valid for the find-all-positions problem.

For T="aaaa" and P="aa", the answer is **[0,1,2]**, not [0,2]. If an application only wants non-overlapping matches, it must declare a selection policy; that is a different output problem.

### 3.2. Pattern Longer Than Text

If m>n, no starting index is valid, so return **[]**. T="ab", P="abc" is an example.

### 3.3. Empty Pattern

This lesson adopts the convention that **an empty pattern occurs at every symbol boundary**. If T has n units, return:

\[
[0,1,\ldots,n],
\]

containing **n+1** positions. Therefore:
- T="abc", P="" → [0,1,2,3].
- T="", P="" → [0].
- T="", P="a" → [].

An API may choose to disallow empty patterns or return only the first position, but that must be a documented decision. Never let different functions in the same system have conflicting empty-pattern semantics without explicitly stating so.

Crucially: the same Unicode text may have **n in UTF-16 different from n in code points**; the list of boundaries for an empty pattern differs accordingly.

### 3.4. Case-Sensitive Matching

For T="Javajava", P="java", exact matching returns [4]; the uppercase J at the start does not equal lowercase j. Do not call toLowerCase automatically when the problem specifies exact matching.

## 4. How Many “Characters” Does a String Have?

In Unicode text, we must distinguish **UTF-8 bytes**, **UTF-16 code units**, **Unicode code points**, and **extended grapheme clusters**.

### 4.1. UTF-8 Bytes

UTF-8 encodes Unicode into a variable-length sequence of bytes:
- Standard ASCII: one byte.
- Many accented characters: multiple bytes.
- Non-BMP emoji such as 😀: four bytes.

Bytes are appropriate when we want positions in a **file or byte stream**. A byte offset is not an index into a Java String. An arbitrary byte pattern might match a slice inside a character's byte encoding; if you need to highlight Unicode text, you must ensure results align with valid encoding boundaries.

### 4.2. Java UTF-16 Code Units

Java String.length() counts **UTF-16 code units**, not code points or graphemes. A Java char represents a 16-bit code unit. Code points outside the BMP usually require **two code units**, consisting of a high surrogate and a low surrogate.

Example T="A😀B😀":

~~~text
UTF-16 index:       0     1           2       3     4           5
Code unit:          A   high(😀)    low(😀)    B    high(😀)    low(😀)
Code-point index:   0     1                    2     3
~~~

Result:
- String.length() = **6**.
- The text has **4 code points**.
- Pattern 😀 starts at **[1,4] in UTF-16**.

String.indexOf and String.substring in Java use **UTF-16 coordinates**; Java regex Matcher.start() is also an offset in a Java String. Never treat a code-point index as if it were a UTF-16 offset.

### 4.3. Unicode Code Points

A **Unicode code point** is a numeric position in the Unicode codespace. A Unicode scalar value **excludes the surrogate range U+D800..U+DFFF**.

In Java, String.codePoints().toArray() returns an int sequence: valid surrogate pairs are combined into a single code point. For "A😀B😀", the array has **4** elements; pattern 😀 starts at **[1,3] in code points**.

Note: a Java String can contain **unpaired surrogates**. In that case codePoints() can still return that surrogate value as a separate int, even though it is **not a valid Unicode scalar value**. If a system requires valid Unicode text, it must check for well-formed UTF-16 or apply a replacement/rejection policy for encoding errors.

### 4.4. Grapheme Clusters

A **grapheme cluster** is a sequence of code points treated as one displayable character unit according to segmentation rules. A cluster can consist of multiple code points:
- "é" can be U+00E9 (one code point) or U+0065 + U+0301 (letter e plus combining mark).
- Emoji with skin tone modifiers consist of distinct code points yet form one cluster.
- Family emoji can use multiple characters joined by **ZWJ**.
- A flag can be formed by two **regional indicators**.

Therefore **code points are not synonymous with graphemes**, and graphemes do not necessarily equal the number of chars.

If a task requires matching by **extended grapheme clusters**, both text and pattern must be segmented using the same Unicode Standard Annex #29 rules (and chosen data version), and then searched over the cluster sequence. Java 17 provides BreakIterator.getCharacterInstance, but you should not assume every JDK 17 build satisfies all current grapheme rules, especially for ZWJ emoji sequences. For strict or cross-platform requirements, verify the rule set or use a suitable Unicode library such as ICU4J.

### 4.5. Tokens

An NLP search task may treat a **token** as the unit: a word, vocabulary ID, punctuation mark, or subword piece. A tokenizer with explicit rules is required; splitting only on spaces is not suitable for every language. If output must point back to the original text, each token needs to carry its **original span** (byte or UTF-16).

## 5. One Pattern, Three Coordinate Systems

For T="A😀B😀" and P="😀":

| Coordinate System | Length of T | Length of P | Start Positions of P |
|---|---:|---:|---|
| UTF-8 bytes | 10 | 4 | [1,6] |
| Java UTF-16 code units | 6 | 2 | [1,4] |
| Unicode code points | 4 | 1 | [1,3] |
| Grapheme clusters in this example | 4 | 1 | [1,3] |

The two standalone emoji here are each one grapheme; **that is not a general conclusion for all combined emoji**.

To explain the byte positions:
- 'A' takes 1 byte.
- The first emoji takes 4 bytes, starting at offset 1.
- 'B' takes 1 byte, located after 1+4=5 bytes.
- The second emoji starts at offset 6.
- Total 10 bytes.

To explain the UTF-16 positions:
- 'A' uses one code unit at index 0.
- The first emoji uses indices 1,2.
- 'B' is at index 3.
- The second emoji uses indices 4,5.

To explain code points:
- 'A' is at 0, first emoji at 1, 'B' at 2, second emoji at 3.

### Matching Half an Emoji in UTF-16

If the pattern contains only the **low surrogate** of emoji 😀, matching by UTF-16 char finds occurrences at code-unit indices **[2,5]** of the text. However, an isolated low-surrogate pattern is **not a valid Unicode scalar value**; matching over the code-point sequence of text containing valid emoji returns **[]**.

This is an intentional example showing the difference between **matching over char units** and **matching over valid Unicode characters**. You should not take a UTF-16 match lying inside a surrogate pair and pass it to a UI as a character boundary.

## 6. Unicode Normalization and Equality

### 6.1. Canonical Equivalence: NFC/NFD

There are two common ways to encode the accented letter é:

~~~text
Composed:   U+00E9       (é)
Decomposed: U+0065 U+0301 (e + combining mark)
~~~

These two sequences **are not equal when comparing code points element-by-element**. If an application requires treating them as canonically equivalent, you can apply Normalizer.normalize to **both text and pattern** before searching:

~~~java
String normalizedText =
        Normalizer.normalize(text, Normalizer.Form.NFC);
String normalizedPattern =
        Normalizer.normalize(pattern, Normalizer.Form.NFC);
~~~

With text "café" using precomposed é and pattern "e" + combining mark:
- Direct code-point search: **[]**.
- After normalizing both to NFC: **[3]**.

NFC and NFD are **canonical** normalization forms. NFKC/NFKD also apply **compatibility** normalization, which can merge distinctions that matter to an application; do not choose NFKC automatically when the problem only calls for canonical equivalence.

### 6.2. Post-Normalization Offsets Belong to the New Text

Normalization can change the number of code points or UTF-16 code units. For example, two "e"+"mark" groups can turn into two precomposed "é" characters; the second group starts at code-point index **2** in the decomposed version but at index **1** in the NFC version.

Therefore, **match offsets after normalization do not automatically point to the original text**. If you need to highlight matches in the original document, you must construct and preserve a position mapping or provenance through the transformation step.

### 6.3. Case-Insensitive Is Not Simply Lowercasing Everything

Case-insensitive search requires a clear policy:
- ASCII-only case-insensitive differs from full Unicode case folding.
- Case rules can be **locale**-dependent.
- A case conversion can change the **number of code points**.
- Lowercasing only the text without transforming the pattern accordingly is wrong.

toLowerCase(Locale.ROOT) is useful in some situations, but **do not claim it is full Unicode case folding**, nor does it preserve original text offsets automatically.

Characters that look alike but belong to different scripts (homoglyphs) are not automatically equal under Unicode exact matching; that is a separate security/normalization problem.

## 7. Naive Algorithm over the Chosen Unit Sequence

The direct algorithm tries every starting position i and compares elements one by one:

~~~text
naiveAll(T, P):
    n = number of symbols in T
    m = number of symbols in P

    if m == 0:
        return [0, 1, ..., n]

    positions = []
    for i = 0 .. n-m:
        equal = true
        for j = 0 .. m-1:
            if T[i+j] != P[j]:
                equal = false
                break
        if equal:
            positions.add(i)

    return positions
~~~

If m>n, the outer loop does not run and returns [].

**Worst-case time:** O(nm) symbol comparisons, with n,m measured in the **same unit**. **Auxiliary space:** O(1) excluding the result list if T,P are already arrays; plus O(n+m) if converting Strings to code-point arrays is needed.

Naive is very useful as an **independent oracle** for testing a faster algorithm. For short texts and short patterns, it is easy to verify all overlapping matches and edge cases.

## 8. KMP: Prefixes, Suffixes, and Handling Overlaps

**KMP (Knuth–Morris–Pratt)** solves exact string matching by storing the pattern's **LPS (longest proper prefix also suffix)** array.

For P and index k, lps[k] is the length of the longest proper prefix of P[0..k] that is also a suffix of that segment.

Example:

~~~text
P:    a b a b a c a
LPS:  0 0 1 2 3 0 1
~~~

### 8.1. Building LPS

~~~text
buildLps(P):
    lps[0] = 0
    len = 0

    for i = 1 .. m-1:
        while len > 0 and P[i] != P[len]:
            len = lps[len-1]
        if P[i] == P[len]:
            len++
        lps[i] = len

    return lps
~~~

After a mismatch, the fallback len=lps[len−1] retains the longest candidate that can still be a matching prefix. It avoids re-comparing from scratch symbols we already know are equal.

### 8.2. Scanning the Text

~~~text
kmpAll(T, P):
    if P is empty:
        return [0 .. length(T)]

    lps = buildLps(P)
    j = 0
    matches = []

    for i = 0 .. length(T)-1:
        while j > 0 and T[i] != P[j]:
            j = lps[j-1]

        if T[i] == P[j]:
            j++

        if j == length(P):
            matches.add(i - length(P) + 1)
            j = lps[j-1]

    return matches
~~~

The crucial point is that **after matching the whole pattern, j=lps[m−1]**, rather than resetting j=0. Because of this, KMP finds all overlapping occurrences: "aa" in "aaaa" yields [0,1,2].

### 8.3. Why Is KMP Correct?

Invariant: j is the length of the longest pattern prefix currently matching a suffix of the scanned text, with j<m after any full match has been reported.

- If the new symbol equals P[j], increment j by one.
- On a mismatch, any prefix choice longer than lps[j−1] cannot match because the previously matched segment is fixed. The fallback preserves the viable candidate without missing any match.
- When j=m, the m consecutive symbols just scanned equal P; the exact starting index is i−m+1.
- After reporting, falling back to lps[m−1] preserves the information needed for overlapping matches.

KMP uses **symbol equality**, regardless of whether symbols are ASCII, UTF-16 chars, code points, or tokens.

### 8.4. Cost and Conceptual Boundaries

Building LPS takes **O(m)**; scanning the text takes **O(n)**; total **O(n+m)** symbol comparisons and **O(m)** LPS memory, plus result storage.

The counts n,m must be measured in the **same unit that KMP receives**. Converting text and pattern from Java Strings to int[] symbols requires additional conversion time/memory. Converting code-point offsets back to bytes/UTF-16 afterward is a separate step, outside KMP's core proof.

## 9. Java String: Converting Between Coordinate Systems

### 9.1. When the Caller Needs UTF-16 Offsets

Extract text and pattern into ints representing each charAt(i). KMP on these arrays returns UTF-16 indices in the same coordinate system used by String.substring.

Note that char-level matching can match in the middle of a surrogate pair if the pattern is malformed. In applications requiring valid Unicode characters, validate or use code-point matching.

### 9.2. When the Caller Needs Code-Point Offsets

Split the String with codePoints().toArray(); KMP on the two int arrays returns code-point indices. A non-BMP emoji occupies exactly one element.

**Code points are not graphemes**, so this does not solve matching by user-perceived characters when combining marks / emoji modifiers / ZWJ are present.

### 9.3. From Code Points to UTF-16 Offsets

For a code-point index k, you can call:

~~~java
int utf16Offset = text.offsetByCodePoints(0, k);
~~~

If many results must be converted, repeating the scan from the start of the text many times can be costly. A better approach is to precompute a **mapCpToUtf16** array: each entry map[k] is the UTF-16 offset of the boundary before code point k. Build the map in one O(n) pass, then look up each result in O(1).

For "A😀B😀", mapCpToUtf16=[0,1,3,4,6], so code-point starts [1,3] convert to UTF-16 starts [1,4].

### 9.4. From Code Points to UTF-8 Bytes

Similarly, you can precompute mapCpToUtf8 from the byte length of each code point under UTF-8 encoding.

For "A😀B😀", mapCpToUtf8=[0,1,5,6,10], so code-point starts [1,3] become byte starts [1,6].

**There is no general formula** like “UTF-16 index ×2 = byte offset” or “code-point index ×4 = byte offset”. Both UTF-16 and UTF-8 use a variable number of units per symbol.

If the text contains unpaired surrogates, an encoder may replace invalid characters according to its own policy. To return consistent byte offsets for **valid Unicode**, the sample code below checks well-formed UTF-16 before computing the byte map.

## 10. Java 17 Program: Same KMP, UTF-16 and Code Points

Save as **StringMatchingUnitsDemo.java**. The code uses:
- MatchUnit.UTF16 and MatchUnit.CODE_POINT.
- A shared KMP over int[] arrays.
- Empty patterns matching at every boundary.
- All overlapping matches.
- Two maps: code point→UTF-16 and code point→UTF-8.
- Unpaired-surrogate checks before converting to UTF-8.
- Unicode normalization example applied only when the caller explicitly requests it.

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class StringMatchingUnitsDemo {
    private StringMatchingUnitsDemo() {
    }

    public enum MatchUnit {
        UTF16,
        CODE_POINT
    }

    private static int[] symbols(String s, MatchUnit unit) {
        if (unit == MatchUnit.CODE_POINT) {
            return s.codePoints().toArray();
        }

        int[] result = new int[s.length()];
        for (int i = 0; i < s.length(); i++) {
            result[i] = s.charAt(i);
        }
        return result;
    }

    private static int[] buildLps(int[] p) {
        int[] lps = new int[p.length];
        int len = 0;

        for (int i = 1; i < p.length; i++) {
            while (len > 0 && p[i] != p[len]) {
                len = lps[len - 1];
            }
            if (p[i] == p[len]) {
                len++;
            }
            lps[i] = len;
        }
        return lps;
    }

    private static List<Integer> kmp(int[] text, int[] pattern) {
        int n = text.length;
        int m = pattern.length;
        List<Integer> found = new ArrayList<>();

        if (m == 0) {
            for (int boundary = 0; boundary <= n; boundary++) {
                found.add(boundary);
            }
            return List.copyOf(found);
        }

        int[] lps = buildLps(pattern);
        int j = 0;

        for (int i = 0; i < n; i++) {
            while (j > 0 && text[i] != pattern[j]) {
                j = lps[j - 1];
            }

            if (text[i] == pattern[j]) {
                j++;
            }

            if (j == m) {
                found.add(i - m + 1);
                j = lps[m - 1]; // preserve overlapping matches
            }
        }
        return List.copyOf(found);
    }

    public static List<Integer> findAll(
            String text, String pattern, MatchUnit unit) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");
        Objects.requireNonNull(unit, "unit");
        return kmp(symbols(text, unit), symbols(pattern, unit));
    }

    private static int[] codePointBoundariesUtf16(String text) {
        int count = text.codePointCount(0, text.length());
        int[] result = new int[count + 1];
        int utf16 = 0;

        for (int i = 0; i < count; i++) {
            result[i] = utf16;
            int codePoint = text.codePointAt(utf16);
            utf16 += Character.charCount(codePoint);
        }
        result[count] = utf16;
        return result;
    }

    public static List<Integer> codePointMatchesAsUtf16(
            String text, String pattern) {
        List<Integer> matches =
                findAll(text, pattern, MatchUnit.CODE_POINT);
        int[] map = codePointBoundariesUtf16(text);
        List<Integer> result = new ArrayList<>();
        for (int index : matches) {
            result.add(map[index]);
        }
        return List.copyOf(result);
    }

    private static void requireWellFormedUtf16(String text) {
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (Character.isHighSurrogate(c)) {
                if (i + 1 == text.length()
                        || !Character.isLowSurrogate(
                                text.charAt(i + 1))) {
                    throw new IllegalArgumentException(
                            "Unpaired high surrogate");
                }
                i++;
            } else if (Character.isLowSurrogate(c)) {
                throw new IllegalArgumentException(
                        "Unpaired low surrogate");
            }
        }
    }

    private static int[] codePointBoundariesUtf8(String text) {
        requireWellFormedUtf16(text);
        int[] utf16 = codePointBoundariesUtf16(text);
        int[] result = new int[utf16.length];

        for (int i = 0; i < utf16.length - 1; i++) {
            String point = text.substring(utf16[i], utf16[i + 1]);
            int bytes = point.getBytes(StandardCharsets.UTF_8).length;
            result[i + 1] = Math.addExact(result[i], bytes);
        }
        return result;
    }

    public static List<Integer> codePointMatchesAsUtf8Bytes(
            String text, String pattern) {
        requireWellFormedUtf16(text);
        requireWellFormedUtf16(pattern);
        List<Integer> matches =
                findAll(text, pattern, MatchUnit.CODE_POINT);
        int[] map = codePointBoundariesUtf8(text);
        List<Integer> result = new ArrayList<>();
        for (int index : matches) {
            result.add(map[index]);
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        System.out.println("Banana UTF16: "
                + findAll("banana", "ana", MatchUnit.UTF16));
        System.out.println("Banana code points: "
                + findAll("banana", "ana", MatchUnit.CODE_POINT));
        System.out.println("Overlap: "
                + findAll("aaaa", "aa", MatchUnit.CODE_POINT));

        String emoji = "\uD83D\uDE00";
        String text = "A" + emoji + "B" + emoji;

        System.out.println("Lengths UTF16/code points/UTF8: "
                + text.length() + "/"
                + text.codePointCount(0, text.length()) + "/"
                + text.getBytes(StandardCharsets.UTF_8).length);

        System.out.println("Emoji UTF16: "
                + findAll(text, emoji, MatchUnit.UTF16));
        System.out.println("Emoji code points: "
                + findAll(text, emoji, MatchUnit.CODE_POINT));
        System.out.println("Emoji CP as UTF16: "
                + codePointMatchesAsUtf16(text, emoji));
        System.out.println("Emoji CP as UTF8 bytes: "
                + codePointMatchesAsUtf8Bytes(text, emoji));

        System.out.println("Empty UTF16: "
                + findAll(text, "", MatchUnit.UTF16));
        System.out.println("Empty code points: "
                + findAll(text, "", MatchUnit.CODE_POINT));

        String lowSurrogate = String.valueOf('\uDE00');
        System.out.println("Low surrogate UTF16: "
                + findAll(text, lowSurrogate, MatchUnit.UTF16));
        System.out.println("Low surrogate code points: "
                + findAll(text, lowSurrogate, MatchUnit.CODE_POINT));

        try {
            codePointMatchesAsUtf8Bytes(text, lowSurrogate);
            System.out.println("Malformed pattern rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Malformed pattern rejected: true");
        }

        String composed = "caf\u00E9";
        String decomposedPattern = "e\u0301";

        System.out.println("Before NFC: "
                + findAll(composed, decomposedPattern,
                        MatchUnit.CODE_POINT));

        String normalizedText = Normalizer.normalize(
                composed, Normalizer.Form.NFC);
        String normalizedPattern = Normalizer.normalize(
                decomposedPattern, Normalizer.Form.NFC);

        System.out.println("After NFC: "
                + findAll(normalizedText, normalizedPattern,
                        MatchUnit.CODE_POINT));

        System.out.println("Case sensitive: "
                + findAll("Javajava", "java", MatchUnit.CODE_POINT));
        System.out.println("Both empty: "
                + findAll("", "", MatchUnit.CODE_POINT));
        System.out.println("Longer pattern: "
                + findAll("ab", "abc", MatchUnit.CODE_POINT));
    }
}
~~~

### 10.1. Compiling and Running

With **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 StringMatchingUnitsDemo.java
java StringMatchingUnitsDemo
~~~

**Expected stdout:**

~~~text
Banana UTF16: [1, 3]
Banana code points: [1, 3]
Overlap: [0, 1, 2]
Lengths UTF16/code points/UTF8: 6/4/10
Emoji UTF16: [1, 4]
Emoji code points: [1, 3]
Emoji CP as UTF16: [1, 4]
Emoji CP as UTF8 bytes: [1, 6]
Empty UTF16: [0, 1, 2, 3, 4, 5, 6]
Empty code points: [0, 1, 2, 3, 4]
Low surrogate UTF16: [2, 5]
Low surrogate code points: []
Malformed pattern rejected: true
Before NFC: []
After NFC: [3]
Case sensitive: [4]
Both empty: [0]
Longer pattern: []
~~~

### 10.2. Meaning of the Methods

**symbols:** two ways to convert a Java String into an int[] symbol sequence. UTF16 stores each charAt; CODE_POINT uses codePoints(). All lengths n,m in KMP come from these two arrays, without mixing lengths from other representations.

**buildLps:** each lps[i] is the length of the longest proper prefix that is also a suffix of the prefix ending at i. It only compares integer equality and works independently of alphabet size.

**kmp:** an empty pattern returns all boundaries; a non-empty pattern keeps the prefix state after each match to find overlaps. Results are always in the **units of the input arrays**.

**codePointBoundariesUtf16:** builds a table mapping code-point boundaries to UTF-16 boundaries. For "A😀B😀" the map is [0,1,3,4,6]; matches [1,3] convert to [1,4].

**codePointBoundariesUtf8:** validates input, extracts each code point, and sums its actual UTF-8 encoded byte length. For "A😀B😀", the byte map is [0,1,5,6,10], so the two emoji positions are [1,6]. Using short String slices keeps the code clear; for huge files, a streaming decoder/encoder can track original offsets directly inside the pipeline.

**requireWellFormedUtf16:** a high surrogate must be immediately followed by a low surrogate; a low surrogate cannot stand alone. Raw UTF16 search methods still allow malformed sequences under code-unit semantics, whereas the strict UTF-8 offset methods reject them.

**Low surrogate example:** the pattern is an isolated low surrogate, not a complete Unicode emoji. It matches two code units [2,5], but matches no code point of valid text. This is intentional to make the contract clear.

**Normalizer:** lives outside KMP. The caller normalizes only when equivalence is explicitly required; post-NFC offsets belong to normalizedText, **not by default to the original text**.

### 10.3. Result Type Names Should State the Unit

An API returning plain List<Integer> is easy to misinterpret. In this program:
- findAll(..., UTF16) → **UTF-16 offsets**.
- findAll(..., CODE_POINT) → **code-point offsets**.
- codePointMatchesAsUtf16 → matches on code points but returns **UTF-16 offsets**.
- codePointMatchesAsUtf8Bytes → matches on code points but returns **UTF-8 byte offsets**.

When designing a larger library, you can define distinct records such as Utf16Offset, CodePointOffset, ByteOffset, so the type system prevents using an integer in the wrong coordinate system.

## 11. Practical Complexity

With n,m as the number of elements **in the chosen sequence**:
- Build LPS: O(m).
- KMP scan: O(n).
- Total: O(n+m) comparisons.
- LPS auxiliary space: O(m), plus O(k) for k results.

**The Java program here** converts both text and pattern to int[], spending an extra O(n+m) time/memory. That is the difference between KMP's core complexity and a concrete implementation pipeline.

The cp→UTF-16 table has O(n) boundaries, built across each code point. The cp→UTF-8 table adds the cost of encoding single-code-point slices and O(n) space. On malformed data, the code throws an error instead of silently returning offsets based on replacement characters.

A streaming solution can avoid holding the entire text in an array; however, if all matches must be returned, the result list itself can require O(k) space, with k≤n+1.

**Do not call KMP O(n+m) in bytes** if n,m in the proof are code points; always name the unit whenever stating performance.

## 12. Matching by Graphemes or Tokens Requires Separate Preprocessing

Generic KMP can run on sequences of **any symbol**. If the target is graphemes:
1. Choose a specific rule set and Unicode version.
2. Segment both text and pattern into extended grapheme clusters.
3. Define equality between clusters: exact or post-normalization.
4. Map each cluster to an ID or use token comparison.
5. Run naive/KMP on the cluster sequence.
6. Store the original span of each cluster to map results back to String or byte-stream positions.

If the target is tokens:
1. Run the same tokenizer/preprocessing policy on text and pattern.
2. Keep the original offset for each token.
3. Run KMP over token IDs.
4. Return **token indices** or mapped source spans.

Never confuse a “code point” with a “grapheme” or a “token”. A sequence that is very long in code points may be much shorter in graphemes; a sentence that is long in chars may be shorter in tokens.

## 13. Testing Both Semantics and Offsets

There are two complementary test categories:

**Algorithm testing:** compare KMP against naive running on the **same symbol sequence**. Both must return the exact same match list, including overlaps, empty patterns, and patterns longer than text. Do not expect UTF16 and code-point lists to be identical, as they use different units.

**Offset-conversion testing:** for any valid code-point index k:
- mapUtf16[0]=0, mapUtf16[codePointCount]=String.length().
- mapUtf16[k] lies on a code-point boundary, never inside a surrogate pair.
- mapUtf8[0]=0, mapUtf8[codePointCount]=total UTF-8 bytes.
- Both maps are strictly increasing across real symbols.
- If a pattern of length m code points matches at k, the original UTF-16 slice is [mapUtf16[k],mapUtf16[k+m]) with respect to **the exact text being matched**.

### Essential Test Cases

| Test | Expected Result / Condition |
|---|---|
| T="banana", P="ana" | [1,3] |
| T="aaaa", P="aa" | [0,1,2] |
| T="", P="" | [0] |
| T="ab", P="abc" | [] |
| Text "A😀B😀", pattern 😀 | UTF16 [1,4], code point [1,3] |
| Same emoji match in bytes | UTF-8 [1,6] |
| Isolated low surrogate pattern | UTF16 [2,5], code point [] |
| Text "café", P=e+mark | Direct [], after NFC [3] |
| T="Javajava", P="java" | [4] if case-sensitive |
| Pattern with repeating prefix/suffix | LPS fallback still finds all |
| Result after normalize | Interpreted on the transformed text |

You can generate random Strings from a test symbol pool containing 'a','b','c','é', combining mark U+0301, emoji U+1F600, and ZWJ U+200D, and then compare **KMP against brute-force naive** on both UTF-16 sequences and code-point sequences. This catches unit-mismatch bugs that ASCII-only tests miss.

When dealing with more complex Unicode matching, add official test suites from the chosen Unicode version/rule set, especially for grapheme segmentation and locale/case folding.

## 14. Common Mistakes

1. **Failing to define text T, pattern P, and alphabet Σ**, leaving the symbol unit ambiguous.
2. **Using byte length as code-point count** or vice versa.
3. **Calling String.length() the Unicode code-point count**, which is wrong when non-BMP emoji are present.
4. **Assuming a Java char is always a displayable character**, which fails with surrogates and combining marks.
5. **Assuming one code point is always one grapheme**, which fails with ZWJ emoji or combining marks.
6. **Passing a code-point index into String.substring**, slicing at the wrong UTF-16 offset.
7. **Multiplying a code-point index by 2 or 4 to convert units**, invalid for variable-length encodings.
8. **Failing to check for unpaired surrogates**, letting a UTF-8 encoder silently substitute invalid data.
9. **Allowing a char-level match on a low surrogate and treating it as a complete Unicode match**.
10. **Ignoring empty patterns**, causing loop errors or wrong boundary counts.
11. **Not returning overlaps**, missing "ana" at 3 or "aa" at 1.
12. **Setting j=0 after a full match in KMP**, losing overlaps.
13. **Missing the lps fallback on mismatch in KMP**, causing wrong answers or higher cost.
14. **Computing LPS as a prefix equal to the whole slice**, violating the proper-prefix definition.
15. **Normalizing only one side** or normalizing with two different forms.
16. **Returning post-normalization offsets as original source offsets**, without preserving a position map.
17. **Using locale-independent lower-case and claiming it is full Unicode case folding**.
18. **Treating visually similar characters as identical code points**, ignoring homoglyphs.
19. **Using regex for literal patterns without quoting special characters**, letting '.' or '*' change meaning.
20. **Using BreakIterator without checking the rule set/Unicode version**, then claiming all emoji are split per the latest extended grapheme rules.
21. **Splitting on spaces as a universal tokenizer for all languages**, producing wrong word boundaries.
22. **Comparing code-point KMP against a UTF-16 oracle and requiring equal indices**, creating false failures.
23. **Unnecessarily allocating tables for the entire Unicode space** when KMP only needs LPS.
24. **Ignoring offset-map cost** when converting large numbers of matches to another coordinate system.
25. **Failing to test empty text, pattern longer than text, and all-repeated-symbol patterns**.
26. **Confusing first occurrence with all occurrences**, altering the API contract.
27. **Not documenting output offset units for callers**, causing a valid integer to be used in the wrong coordinate system.
28. **Assuming case-insensitive means ASCII lower-case only**, despite complex Unicode casing rules.
29. **Confusing UTF-8 byte offsets with UTF-16 offsets because both are ints**, even though their meanings differ completely.
30. **Failing to preserve provenance after tokenizing/normalizing**, making accurate highlighting in the original text impossible.

## 15. Self-Check Questions

**Question 1.** What are T and P in the string-searching problem?

**Answer:** Two sequences of symbols over the chosen alphabet Σ; P occurs at i if consecutive symbols T[i..i+m) exactly equal P.

**Question 2.** Must the alphabet be A–Z?

**Answer:** No. Bytes, bits, UTF-16, code points, grapheme clusters, or tokens can all be used.

**Question 3.** Why does "ana" in "banana" have two results?

**Answer:** Because the two matches at 1 and 3 overlap, and the specification reports all matches.

**Question 4.** How many matches does an empty pattern have?

**Answer:** By this lesson's convention, n+1 at every boundary of n symbols.

**Question 5.** What does Java String.length() count?

**Answer:** The number of UTF-16 code units, not code points or graphemes.

**Question 6.** How many units are in the text "A😀B😀"?

**Answer:** 6 UTF-16 code units, 4 code points, 10 UTF-8 bytes.

**Question 7.** Why are the two emoji at UTF-16 positions [1,4] but code-point positions [1,3]?

**Answer:** Each non-BMP emoji uses two code units but only one code point.

**Question 8.** Is an isolated low surrogate a Unicode scalar value?

**Answer:** No. Raw UTF-16 matching can find it as an individual char, but it is not a valid Unicode character.

**Question 9.** How does a grapheme differ from a code point?

**Answer:** One grapheme can consist of multiple code points, such as e+combining mark or ZWJ-joined emoji.

**Question 10.** Why don't the two encodings of é exact-match?

**Answer:** Their code-point sequences differ. Both T and P can be normalized to NFC/NFD if canonical equivalence is desired.

**Question 11.** Do post-NFC offsets necessarily point accurately into the original text?

**Answer:** No. Normalization can change length; you must maintain a mapping or return offsets belonging to the normalized text.

**Question 12.** What does KMP use LPS for?

**Answer:** Reusing a pattern prefix that can still match a suffix of the scanned text, avoiding restarting comparisons from scratch after a mismatch.

**Question 13.** Why does KMP set j=lps[m−1] after a match?

**Answer:** To continue finding overlapping matches.

**Question 14.** What is KMP's complexity?

**Answer:** O(n+m) symbol comparisons, O(m) LPS memory; n,m must be measured in the same symbol unit.

**Question 15.** How do you convert from code-point index k to a UTF-16 offset?

**Answer:** Use offsetByCodePoints(0,k) or a prebuilt map from code-point boundaries to UTF-16 boundaries.

**Question 16.** How do regex and literal patterns differ?

**Answer:** Regex has metacharacters; KMP treats the pattern as a sequence of literal symbols. To match a literal using regex, use Pattern.quote.

**Takeaway:** **Text, pattern, and alphabet must use the same matching unit**. Never conflate UTF-8 bytes, Java UTF-16 chars, Unicode code points, grapheme clusters, and tokens. KMP finds exact matches in O(n+m) over the chosen symbol sequence; **normalization, case folding, grapheme segmentation, and offset conversion** are separate steps that must be explicitly specified per application requirements.
