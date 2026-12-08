# Unicode Normalization and Choosing Character vs. Code-Unit Matching

**String searching** is not merely finding an identical sequence of characters. With Unicode data, before matching we must decide: **which unit counts as one element**, in **what sense** two strings are considered “equal”, and **on which string** result indices are measured. One text can be 6 UTF-16 code units, 4 Unicode code points, and 4 grapheme clusters long; two visually identical strings can have different bytes or Unicode codes; and normalization can shrink or lengthen a string, causing post-normalization offsets to **no longer point to valid positions in the original string**.

This lesson belongs to **String Searching** in Computer Science Algorithms. It focuses on **Unicode normalization and choosing character vs. code-unit matching**: UTF-8 bytes, UTF-16 code units, Unicode code points, extended grapheme clusters, exact vs. canonically equivalent matching, NFC/NFD/NFKC/NFKD, boundaries and overlaps, handling emoji and accented characters, standalone Java 17+ code, testing, and offset-preservation caveats.

## 1. The Problem: One “Character” Can Be Counted in Four Ways

Take the text `"A🙂B🙂"`. A reader sees four symbols/characters: `A`, `🙂`, `B`, `🙂`. Yet in Java:

- `text.length() = 6`: Java `String` counts **UTF-16 code units**.
- `text.codePointCount(0, text.length()) = 4`: counts **code points** of a valid Unicode string.
- Segmenting into extended grapheme clusters yields **4 clusters**.
- Encoded in UTF-8, byte length is **10**: `A` takes 1 byte, each emoji takes 4 bytes, `B` takes 1 byte. Byte count depends on encoding.

Although 4 code points and 4 graphemes happen to match in this example, **they are not the same unit**. For instance, `"e\u0301"` (letter `e` plus combining acute accent) has **2 code points** yet typically **1 grapheme cluster**; `"👩‍💻"` uses multiple code points joined with zero-width joiner (ZWJ) and normally renders as **one emoji/cluster**.

| Concept | Unit | In Java 17 | When Appropriate |
| --- | --- | --- | --- |
| **Byte** | One byte of UTF-8, UTF-16LE, etc. | `getBytes(charset)` | Protocols, files, byte offsets, searching directly in encoded bytes |
| **UTF-16 code unit** | 16-bit `char` | `length()`, `charAt()`, `indexOf()` | `String` APIs, Java `substring` indices, UTF-16 offset contracts |
| **Unicode code point** | One valid Unicode scalar value | `codePoints()`, `codePointAt()`, `offsetByCodePoints()` | Character-code processing, algorithms taking code points as elements |
| **Extended grapheme cluster** | Code-point sequence perceived as one display character | `Pattern.compile("\\X")` | Avoiding splitting combining marks, skin tones, ZWJ emoji, visible glyphs |

**Takeaway:** “Character” in business requirements usually implies *user-perceived character*, which Java `char` **is not**. Never use `String.length()` as the visible character count, and never rely on code points to prevent splitting multi-code-point emoji.

### Why Do Byte Offsets Differ from `String` Offsets?

Java strings are normally accessed through UTF-16 APIs. If UTF-8 text arrives from a file or network, an emoji can occupy **4 bytes**, **2 UTF-16 code units**, and **1 code point**. If search results must report byte offsets in the file, map offsets during decoding or search directly in the byte sequence respecting encoding rules. Never take a `charAt` index and label it a “byte offset.”

## 2. UTF-16: Code Units and Surrogate Pairs

UTF-16 encodes code points inside the Basic Multilingual Plane (BMP) as a single 16-bit code unit, while code points outside the BMP require a **surrogate pair**: one `high surrogate` and one `low surrogate`.

For `"A🙂B🙂"` (0-based UTF-16 indices):

~~~text
UTF-16 index:    0     1       2       3     4       5
                 A    high    low       B   high    low
Code point:      A       🙂            B       🙂
~~~

- `text.charAt(1)` returns the **first half** surrogate of the first emoji; it is not the complete emoji.
- `text.codePointAt(1)` returns the emoji's code point when called at a valid high surrogate.
- `text.indexOf("🙂")` returns **1**. Continuing further, the second emoji sits at **4**.
- The code-point indices of the two emoji are **1** and **3**.
- Their grapheme indices in this example are also **1** and **3**.

**Classic bug:** slicing with `substring(0,2)` leaves a high surrogate without its low surrogate, producing **invalid UTF-16** for many Unicode consumers. For untrusted input, define an explicit policy for unpaired surrogates: **reject**, replace with a replacement character, or treat as raw code units. This lesson and demo choose to **reject unpaired surrogates**.

### Empty-Pattern Boundaries in UTF-16

In this lesson, an empty pattern matches at **every boundary between units of the chosen system**, including between a high and low surrogate under UTF-16 counting. For example `"A🙂"` has length 3, so its UTF-16 empty-pattern boundaries are `[0,1,2,3]`; index **2** lies inside the emoji's surrogate pair. This is a mathematical convention for **zero-length patterns**, **not** advice to place a text cursor inside an emoji.

Under code points or graphemes, an empty pattern matches only at code-point or grapheme boundaries respectively; it **never** yields offsets inside a surrogate pair. If business logic disallows empty patterns, reject them upfront rather than using this convention.

## 3. Code Points: Exact Unicode Codes, Not Yet Visible Characters

A **Unicode code point** is a numeric Unicode identifier, such as `é` (`U+00E9`), combining acute accent (`U+0301`), or emoji `🙂` (`U+1F642`). A code point can take **one or two UTF-16 code units**.

In Java:

~~~java
String s = "A🙂B🙂";
int units = s.length();                       // 6
int points = s.codePointCount(0, s.length()); // 4
int[] cp = s.codePoints().toArray();          // 4 elements
int secondEmojiUtf16 = s.offsetByCodePoints(0, 3); // 4
~~~

The snippet above is **illustrative only**; the standalone runnable Java program in Section 11 implements and verifies everything end-to-end.

Code-point matching converts two valid strings into integer sequences of Unicode codes and searches for the pattern sequence in the text sequence. **Both the order and count of code points** must match at any reported location.

Crucially: in `"e\u0301"`, pattern `"e"` **matches by code point** at index 0, even though it is only part of the grapheme `é`. When searching/slicing must never split **inside a visible character**, code-point matching alone is insufficient.

### Preserving UTF-16 Offsets When Using Code Points

Given a code-point index `i`, if a downstream API expects a Java `substring` index, compute the UTF-16 boundary via:

`s.offsetByCodePoints(0, i)`.

When converting many positions, precompute an array of **UTF-16 offsets for all code-point boundaries** once rather than scanning from the beginning for every result. The demo reports each hit as `i@u`, where `i` is the **code-point ordinal** and `u` is the **UTF-16 offset in the original string**.

When opting for code-point matching, validate against unpaired surrogates first. `String.codePoints()` yields integer values for lone surrogates, yet those values are **not valid Unicode scalar values**. The demo enforces strict validation so the model stays well-defined.

## 4. Grapheme Clusters: Visible Characters Can Span Multiple Code Points

Unicode defines **extended grapheme clusters** to approximate the units users expect when selecting, deleting, or moving a cursor by “character.” Examples:

- `"e\u0301"`: letter `e` + combining acute accent → normally **one grapheme**.
- `"👍🏽"`: thumbs-up emoji + skin-tone modifier → normally **one grapheme**.
- `"👩‍💻"`: woman + zero-width joiner + laptop → normally **one grapheme**.
- `"🇻🇳"`: two regional indicators → normally **one flag grapheme**.

A short code sequence can form a valid code point without being a complete grapheme. For example, in `"👩‍💻!"`:

- Pattern `"👩"` **matches** at UTF-16 offset 0 under code-unit matching.
- It also **matches** at code-point index 0 under code-point matching.
- It **does not match as a whole grapheme cluster**, because the text's first grapheme is the entire `"👩‍💻"`.

That illustrates the **semantic** difference: code-level substring matching can be right for raw data processing, while producing surprising results when users expect **whole-emoji** matching.

### Grapheme Segmentation in Java 17

Java Regex supports `\\X` to match one **extended grapheme cluster**:

~~~java
Pattern p = Pattern.compile("\\X");
Matcher m = p.matcher(text);
while (m.find()) {
    String cluster = m.group();
    int startUtf16 = m.start();
    int endUtf16 = m.end();
}
~~~

This is an **illustrative snippet** requiring `import java.util.regex.Pattern` and `Matcher`, or use the full program in Section 11. Note that `Matcher.start()` and `end()` still return **UTF-16 offsets**, even while segmenting graphemes.

**Note:** Unicode grapheme rules approximate user-perceived characters, yet cannot reflect every script/display/font/locale convention. Segmentation rules and Unicode tables can also change across JDK releases. Whenever cross-system consistency is critical, verify the Unicode version and data tables, not just the method name.

## 5. Visual Equivalence vs. Unicode Code Equivalence

Two strings can look virtually identical while having different code-point sequences:

~~~text
String A:  "é"        U+00E9
String B:  "e\u0301"  U+0065 U+0301
~~~

In Java, `"é".equals("e\u0301")` is **false**, because `String.equals` compares code units without normalizing Unicode. Yet these two strings are **canonically equivalent** in Unicode; after NFC normalization they become identical sequences.

This explains why a Vietnamese or accented European text search can report **“not found”** even when both words look identical to a user: one string uses precomposed characters while the other uses base letters plus combining marks.

### Normalization Is Not Accent Stripping

Unicode normalization like NFC/NFD **does not remove diacritics**. For instance `"é"` under NFD becomes `"e\u0301"`, still **retaining its accent** as a combining mark. “Accent-insensitive” search is a separate requirement needing explicit rules (such as deciding whether/how to strip combining marks). Stripping accents can alter names, identifiers, and linguistic meaning.

### Normalization Does Not Automatically Make Search Case-Insensitive

NFC/NFD/NFKC/NFKD are **not** full Unicode case folding. `"A"` and `"a"` remain distinct under NFC. Case-insensitive matching requires specifying case folding, locale policies, transformations that expand/shrink character counts, and offset mapping. Do not just call `toLowerCase()` and assume every Unicode edge case is solved.

## 6. Four Unicode Normalization Forms

Java provides `java.text.Normalizer` with `Normalizer.Form` values:

| Form | Name | Meaning | Conceptual Example |
| --- | --- | --- | --- |
| **NFD** | Canonical Decomposition | Decomposes by canonical equivalence | `é → e + combining acute` |
| **NFC** | Canonical Decomposition + Composition | Decomposes then canonically recomposes where valid | `e + combining acute → é` |
| **NFKD** | Compatibility Decomposition | Also decomposes compatibility variants | `① → 1`, presentation forms decomposed |
| **NFKC** | Compatibility Decomposition + Composition | Compatibility decomposition followed by composition | `① → 1`, can merge stylistic distinctions |

**NFC/NFD** bring **canonically equivalent** strings into a consistent form. **NFKC/NFKD** apply broader **compatibility transformations**, merging symbols that users or systems may actually want to keep distinct. Examples:

- `Normalizer.normalize("①", NFKC)` yields `"1"`.
- `Normalizer.normalize("ﬃ", NFKC)` yields `"ffi"`.
- `"①"` and `"1"` are **not** equal under NFC, yet **become** equal under NFKC.

**Do not blindly use NFKC** for legal identifiers, passwords, product codes, specialized notation, or text where compatibility distinctions matter. For security or authentication, follow the specific standard for that domain rather than inventing normalization rules.

### Java 17

~~~java
import java.text.Normalizer;

String input = "e\u0301";
String nfc = Normalizer.normalize(input, Normalizer.Form.NFC);
String nfd = Normalizer.normalize("é", Normalizer.Form.NFD);
boolean normalized = Normalizer.isNormalized(
        nfc, Normalizer.Form.NFC);
~~~

Normalization is a **string transformation**. It can alter Unicode representation and lengths in code units or code points, and even shift match boundaries under compatibility forms. Always **normalize both text and pattern with the same policy** when post-normalization equivalence is wanted; normalizing only one side is insufficient.

## 7. Offset Trap: Positions on Normalized Text Are Not Original Positions

A short example:

~~~text
original   = "e\u0301X"
NFC        = "éX"

original.indexOf("X") = 2 (original UTF-16 offset)
NFC.indexOf("X")      = 1 (normalized UTF-16 offset)
~~~

The original string contains `e`, combining acute, `X` = **3 code units**. The NFC string contains `é`, `X` = **2 code units**.

Searching the normalized copy and returning `1` as an offset into the **original** text places the highlight on the **combining mark** instead of `'X'`. That is a data-alignment bug, not a matching-algorithm bug.

Principles:

1. **Know the required index unit:** byte, UTF-16 code unit, code point, or grapheme.
2. **Know the target string coordinate space:** original or transformed.
3. If returning offsets on the **normalized text**, label them explicitly as normalized offsets.
4. If the API requires offsets **in the original text**, maintain a **provably accurate position mapping** through the transformation or choose a matching unit that preserves original boundaries.
5. Whenever a transformation can **merge, split, or reorder** elements, no constant-offset formula works across all positions.

### How the Demo Preserves Original Offsets

The Java program in Section 11 provides one concrete mode:

- Segment **original text** and **original pattern** into grapheme clusters.
- Normalize **each cluster individually** using NFC or NFKC (if requested).
- Match the **transformed cluster lists** token by token.
- On a match, return the **original UTF-16 start offset of the cluster** recorded during segmentation.

This works cleanly when **a match is defined as a sequence of whole grapheme clusters**, each compared under NFC. However, state its limitation explicitly:

> **Matching normalized grapheme tokens individually is not identical to arbitrary substring matching after normalizing the entire string.**

For instance, `"ﬃ"` is **1 grapheme**; under NFKC it becomes `"ffi"`, yet if each grapheme stays **one token**, it remains a single token with value `"ffi"`. Pattern `"ffi"` consists of **3 grapheme tokens**, so **token-sequence** search returns no match even though **whole-string NFKC** matches both sides. This is an explicit semantic choice, not a bug in the normalizer.

To support **full-string NFKC substring matching** while preserving original offsets in general, you need full **position/span provenance** through normalization, including when one cluster expands into multiple characters. You cannot just run `String.indexOf` on the normalized text and return its index as an original offset.

## 8. Match by Code Unit, Code Point, or Grapheme?

Choose based on **the specification and how callers consume results**, not by whichever term sounds newest.

| Need | Unit to Consider | Why |
| --- | --- | --- |
| Substring matching per Java `String` contract, feeding `substring` | **UTF-16 code unit** | Aligns directly with `charAt`/`indexOf` |
| Comparing Unicode code sequences regardless of 1- vs. 2-unit encoding | **Code point** | Avoids splitting a supplementary code point |
| Matching complete “user-visible characters” | **Grapheme cluster** | Avoids partial matches on combining marks, skin tones, ZWJ emoji |
| Ignoring canonical accent encoding differences | **Chosen unit + NFC/NFD** | Adds canonical equivalence |
| Ignoring compatibility glyph variants | **NFKC/NFKD per policy** | Merges compatibility variants (check semantics first) |
| Byte offsets inside UTF-8 files | **Bytes under fixed encoding** | UTF-16 offsets are not byte offsets |
| Complex multi-script rendering order | **Unicode segmentation/locale-aware rules** | Display positions involve more than code-unit length |

**No single mode fits every task.** In a text editor, users usually expect whole-grapheme matching. In a syntax parser, code-point matching may suffice. In a Java API taking `String` offsets, UTF-16 is natural. In a byte-stream inspector, preserve exact encoding and byte offsets.

### Case Folding, Locale, and Collation Are Distinct Concepts

- **Normalization:** standardizes Unicode canonical/compatibility encoding.
- **Case-insensitive matching:** equates uppercase/lowercase counterparts, often requiring Unicode case folding.
- **Collation:** language-specific comparison/sorting rules that may treat distinct strings as equivalent at a chosen strength level.
- **Accent-insensitive matching:** policy ignoring diacritic differences; not simply NFC.

A system may combine several of these, provided it **defines transformation order** and tests offsets carefully. Never assume `String.equalsIgnoreCase`, `toLowerCase(Locale.ROOT)`, `Normalizer`, and `Collator` yield identical matches.

## 9. Boundaries, Overlapping Positions, and Empty Patterns

For **matching over a chosen unit** (UTF-16 code unit, code point, or grapheme token), define:

- Text consists of `n` elements in that unit.
- Pattern consists of `m` elements in the same unit.
- For `m>0`, valid start indices are `0..n−m`.
- If `m>n`, no match exists.
- If `m=0`, this lesson returns all boundaries `0..n`.
- When finding **all** occurrences, advance start position by **1 element** at each step, even after a match, to preserve overlaps.

For `"aaaa"` and pattern `"aa"`, the result in all three unit systems is `[0,1,2]`, not `[0,2]`. With multi-code-point emoji, advancing **one grapheme token** rather than one code point preserves whole-grapheme semantics.

For results formatted `i@u` in the demo:
- `i`: start index measured in code points or grapheme tokens of the **original text**.
- `u`: original **UTF-16 offset** at the start of element `i`.

For example `[1@1,3@4]` denotes matches at code-point/grapheme indices 1 and 3, corresponding to Java `String` offsets 1 and 4. Never mix the two coordinate systems in an API.

## 10. Cost and Correctness of the Chosen Matching Mode

Once text and pattern are converted into element sequences in the chosen unit, direct matching tries each start position and compares elements sequentially.

For `n` text elements and `m` pattern elements (`1≤m≤n`), there are `n−m+1` candidate positions. If element comparison takes O(1), direct matching has upper bound:

`O(m(n−m+1))`, commonly simplified to `O(nm)`.

However, **element comparison cost varies**:

- Comparing two UTF-16 `char`s is a simple O(1) primitive operation.
- Comparing two decoded code-point `int`s is also O(1).
- Comparing two **grapheme tokens as strings** can cost O(token length), plus segmentation and normalization overhead. Do not state a token-grapheme implementation is O(nm) in code units while ignoring string-comparison and normalization costs.

The demo program allocates **lists and arrays for boundaries** because all matches are returned. With `n` elements and `k` hits, space is at least O(n) for tokenized elements (when pre-tokenizing) plus O(k) for results. `String.codePoints().toArray()` likewise uses O(n) integers.

### Proof of Correctness for Token-Based Search

At each position `s`, the inner loop compares `textToken[s+j]` against `patternToken[j]` for increasing `j` from `0`. On mismatch, `s` cannot hold the pattern token sequence. When all `m` tokens match, `s` is a valid match. Because the outer loop inspects **every `s` from `0` to `n−m`**, no match is missed; because emission requires all `m` tokens to match, no false match is emitted.

This theorem holds for **any well-defined token sequence**. When per-token normalization is enabled, equality in the proof means equality **after the token transformation**. That defines the exact problem solved, rather than promising every intuitive human notion of “looks similar” will match.

### Is Grapheme Matching Always Necessary?

Not necessarily. When searching substrings under Java's `String` contract to pass indices to `substring`, exact UTF-16 matching may suffice. When results highlight **user-perceived characters**, grapheme boundaries and offset mapping are required; code points alone can still split a cluster. When requirements are ambiguous, pick and document an explicit API contract rather than switching units silently.

## 11. Standalone Java 17+: Three Matching Modes and Per-Grapheme Normalization

The program below implements **exactly three all-match modes**:

1. **UTF-16 code-unit exact:** compares `charAt`, returning UTF-16 offsets.
2. **Code-point exact:** converts to `int[]`, compares code points, and retains mappings to original UTF-16 offsets.
3. **Extended grapheme cluster:** segments with `Pattern.compile("\\X")`, compares either **raw tokens** or **tokens after NFC/NFKC**, returning both grapheme ordinal and original UTF-16 offset.

The program intentionally **does not** mash normalization, case folding, and accent stripping into a vague “fuzzy match.” Each variant has an explicit contract.

Unpaired surrogates are checked (demonstrated with `String.valueOf((char) 0xD800)`) and rejected before segmentation. Valid inputs may include BMP and well-formed supplementary emoji surrogate pairs.

Create **`UnicodeMatchingDemo.java`** encoded in UTF-8.

~~~java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class UnicodeMatchingDemo {
    private static final Pattern GRAPHEME =
            Pattern.compile("\\X");

    // index: ordinal of code point/grapheme in ORIGINAL text.
    // utf16: original Java String offset at that boundary.
    record Hit(int index, int utf16) {
        @Override
        public String toString() {
            return index + "@" + utf16;
        }
    }

    record Segments(List<String> tokens, int[] starts) {}

    private static void validate(String text) {
        Objects.requireNonNull(text, "text");
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (Character.isHighSurrogate(c)) {
                if (i + 1 >= text.length()
                        || !Character.isLowSurrogate(
                                text.charAt(i + 1))) {
                    throw new IllegalArgumentException(
                            "Unpaired high surrogate");
                }
                i++; // Skip the matching low surrogate.
            } else if (Character.isLowSurrogate(c)) {
                throw new IllegalArgumentException(
                        "Unpaired low surrogate");
            }
        }
    }

    static List<Integer> utf16Matches(
            String text, String pattern) {
        validate(text);
        validate(pattern);

        List<Integer> hits = new ArrayList<>();
        int n = text.length(), m = pattern.length();
        for (int start = 0; start <= n - m; start++) {
            int j = 0;
            while (j < m
                    && text.charAt(start + j) == pattern.charAt(j)) {
                j++;
            }
            if (j == m) {
                hits.add(start);
            }
        }
        return List.copyOf(hits);
    }

    private static int[] boundariesOfCodePoints(int[] cps) {
        int[] boundary = new int[cps.length + 1];
        int offset = 0;
        for (int i = 0; i < cps.length; i++) {
            boundary[i] = offset;
            offset += Character.charCount(cps[i]);
        }
        boundary[cps.length] = offset;
        return boundary;
    }

    static List<Hit> codePointMatches(
            String text, String pattern) {
        validate(text);
        validate(pattern);
        int[] a = text.codePoints().toArray();
        int[] b = pattern.codePoints().toArray();
        int[] boundary = boundariesOfCodePoints(a);

        List<Hit> hits = new ArrayList<>();
        for (int start = 0; start <= a.length - b.length; start++) {
            int j = 0;
            while (j < b.length && a[start + j] == b[j]) {
                j++;
            }
            if (j == b.length) {
                hits.add(new Hit(start, boundary[start]));
            }
        }
        return List.copyOf(hits);
    }

    static Segments splitGraphemes(String text) {
        validate(text);
        Matcher matcher = GRAPHEME.matcher(text);
        List<String> tokens = new ArrayList<>();
        List<Integer> offsets = new ArrayList<>();

        while (matcher.find()) {
            tokens.add(matcher.group());
            offsets.add(matcher.start());
        }
        offsets.add(text.length()); // End boundary, incl. empty.
        int[] starts = offsets.stream()
                .mapToInt(Integer::intValue).toArray();
        return new Segments(List.copyOf(tokens), starts);
    }

    private static String transform(
            String token, Normalizer.Form form) {
        return form == null ? token :
                Normalizer.normalize(token, form);
    }

    static List<Hit> graphemeMatches(
            String text, String pattern, Normalizer.Form form) {
        Segments a = splitGraphemes(text);
        Segments b = splitGraphemes(pattern);

        List<String> ta = new ArrayList<>();
        List<String> tb = new ArrayList<>();
        for (String token : a.tokens()) {
            ta.add(transform(token, form));
        }
        for (String token : b.tokens()) {
            tb.add(transform(token, form));
        }

        List<Hit> hits = new ArrayList<>();
        for (int start = 0;
                start <= ta.size() - tb.size(); start++) {
            int j = 0;
            while (j < tb.size()
                    && ta.get(start + j).equals(tb.get(j))) {
                j++;
            }
            if (j == tb.size()) {
                hits.add(new Hit(start, a.starts()[start]));
            }
        }
        return List.copyOf(hits);
    }

    // Independent reference: Java indexOf, advance by ONE UTF-16
    // code unit to preserve overlapping substring matches.
    private static List<Integer> referenceUtf16(
            String text, String pattern) {
        List<Integer> hits = new ArrayList<>();
        if (pattern.isEmpty()) {
            for (int i = 0; i <= text.length(); i++) {
                hits.add(i);
            }
            return hits;
        }
        int searchFrom = 0;
        while (searchFrom <= text.length() - pattern.length()) {
            int found = text.indexOf(pattern, searchFrom);
            if (found < 0) break;
            hits.add(found);
            searchFrom = found + 1;
        }
        return hits;
    }

    // Separate reference for code-point positions:
    // UTF-16 spans by offsetByCodePoints, String.equals.
    private static List<Hit> referenceCodePoints(
            String text, String pattern) {
        int n = text.codePointCount(0, text.length());
        int m = pattern.codePointCount(0, pattern.length());
        List<Hit> hits = new ArrayList<>();

        for (int start = 0; start <= n - m; start++) {
            int from = text.offsetByCodePoints(0, start);
            int to = text.offsetByCodePoints(from, m);
            if (text.substring(from, to).equals(pattern)) {
                hits.add(new Hit(start, from));
            }
        }
        return hits;
    }

    // Independent matching mechanism using List.subList.equals.
    private static List<Hit> referenceGraphemes(
            String text, String pattern, Normalizer.Form form) {
        Segments a = splitGraphemes(text);
        Segments b = splitGraphemes(pattern);
        List<String> ta = new ArrayList<>();
        List<String> tb = new ArrayList<>();
        for (String token : a.tokens())
            ta.add(transform(token, form));
        for (String token : b.tokens())
            tb.add(transform(token, form));

        List<Hit> hits = new ArrayList<>();
        for (int start = 0;
                start <= ta.size() - tb.size(); start++) {
            if (ta.subList(start, start + tb.size()).equals(tb)) {
                hits.add(new Hit(start, a.starts()[start]));
            }
        }
        return hits;
    }

    static void check(String text, String pattern) {
        if (!utf16Matches(text, pattern).equals(
                referenceUtf16(text, pattern))) {
            throw new AssertionError("UTF-16 mismatch");
        }
        if (!codePointMatches(text, pattern).equals(
                referenceCodePoints(text, pattern))) {
            throw new AssertionError("Code-point mismatch");
        }
        for (Normalizer.Form form : new Normalizer.Form[]{
                null, Normalizer.Form.NFC,
                Normalizer.Form.NFD, Normalizer.Form.NFKC}) {
            if (!graphemeMatches(text, pattern, form).equals(
                    referenceGraphemes(text, pattern, form))) {
                throw new AssertionError("Grapheme mismatch");
            }
        }
    }

    private static String randomText(Random random, int count) {
        String[] atoms = {
            "a", "b", "é", "e\u0301",
            "🙂", "👩‍💻", "👍🏽", "①", " "
        };
        StringBuilder result = new StringBuilder();
        for (int i = 0; i < count; i++) {
            result.append(atoms[random.nextInt(atoms.length)]);
        }
        return result.toString();
    }

    static void randomCheck() {
        Random random = new Random(2026L);
        for (int test = 0; test < 300; test++) {
            String text = randomText(random, random.nextInt(9));
            String pattern = randomText(random, random.nextInt(5));
            check(text, pattern);
        }
        System.out.println("randomCheck=PASS (300 pairs)");
    }

    public static void main(String[] args) {
        String emoji = "A🙂B🙂";
        System.out.println("emoji utf16="
                + utf16Matches(emoji, "🙂")
                + " cp=" + codePointMatches(emoji, "🙂")
                + " grapheme=" + graphemeMatches(
                        emoji, "🙂", null));

        String canonical = "cafe\u0301 café";
        System.out.println("canonical utf16="
                + utf16Matches(canonical, "café")
                + " cp=" + codePointMatches(canonical, "café")
                + " graphemeExact=" + graphemeMatches(
                        canonical, "café", null)
                + " graphemeNFC=" + graphemeMatches(
                        canonical, "café", Normalizer.Form.NFC));

        System.out.println("combining utf16="
                + utf16Matches("e\u0301", "e")
                + " cp=" + codePointMatches("e\u0301", "e")
                + " grapheme=" + graphemeMatches(
                        "e\u0301", "e", null));

        System.out.println("zwj utf16="
                + utf16Matches("👩‍💻!", "👩")
                + " cp=" + codePointMatches("👩‍💻!", "👩")
                + " grapheme=" + graphemeMatches(
                        "👩‍💻!", "👩", null));

        System.out.println("skinTone grapheme="
                + graphemeMatches("👍🏽", "👍", null));
        System.out.println("flag grapheme="
                + graphemeMatches("🇻🇳", "🇻", null));

        System.out.println("compatibility circledNFC="
                + graphemeMatches(
                        "①", "1", Normalizer.Form.NFC)
                + " circledNFKC=" + graphemeMatches(
                        "①", "1", Normalizer.Form.NFKC));

        boolean wholeNfkcEqual = Normalizer.normalize(
                "ﬃ", Normalizer.Form.NFKC).equals(
                Normalizer.normalize("ffi", Normalizer.Form.NFKC));
        System.out.println("ligature globalNFKCEqual="
                + wholeNfkcEqual + " tokenNFKC="
                + graphemeMatches(
                        "ﬃ", "ffi", Normalizer.Form.NFKC));

        System.out.println("empty utf16="
                + utf16Matches("A🙂", "")
                + " cp=" + codePointMatches("A🙂", "")
                + " grapheme=" + graphemeMatches(
                        "A🙂", "", null));

        System.out.println("lengths utf16=" + emoji.length()
                + " codePoints=" + emoji.codePointCount(
                        0, emoji.length())
                + " graphemes="
                + splitGraphemes(emoji).tokens().size());

        String original = "e\u0301X";
        String normalized = Normalizer.normalize(
                original, Normalizer.Form.NFC);
        System.out.println("offsetShift original="
                + original.indexOf("X") + " normalized="
                + normalized.indexOf("X"));

        String a = "e\u0301", b = "é";
        System.out.println("canonicalRawEqual=" + a.equals(b)
                + " canonicalNFCEqual=" + Normalizer.normalize(
                        a, Normalizer.Form.NFC).equals(
                        Normalizer.normalize(
                                b, Normalizer.Form.NFC)));

        boolean rejected = false;
        try {
            codePointMatches(
                    "abc", String.valueOf((char) 0xD800));
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError(
                    "Expected orphan surrogate rejection");
        }
        System.out.println("orphanSurrogate=rejected");

        check("A🙂B🙂", "🙂");
        check("cafe\u0301 café", "café");
        check("e\u0301", "e");
        check("👩‍💻!", "👩");
        check("👍🏽", "👍");
        check("🇻🇳", "🇻");
        check("①", "1");
        check("ﬃ", "ffi");
        check("A🙂", "");
        randomCheck();
    }
}
~~~

### Compile and Run

Use **JDK 17 or later**, saving the source file in UTF-8:

~~~bash
javac -encoding UTF-8 UnicodeMatchingDemo.java
java UnicodeMatchingDemo
~~~

**Expected output** (`i@u` means code-point/grapheme index `i` and original UTF-16 offset `u`):

~~~text
emoji utf16=[1, 4] cp=[1@1, 3@4] grapheme=[1@1, 3@4]
canonical utf16=[6] cp=[6@6] graphemeExact=[5@6] graphemeNFC=[0@0, 5@6]
combining utf16=[0] cp=[0@0] grapheme=[]
zwj utf16=[0] cp=[0@0] grapheme=[]
skinTone grapheme=[]
flag grapheme=[]
compatibility circledNFC=[] circledNFKC=[0@0]
ligature globalNFKCEqual=true tokenNFKC=[]
empty utf16=[0, 1, 2, 3] cp=[0@0, 1@1, 2@3] grapheme=[0@0, 1@1, 2@3]
lengths utf16=6 codePoints=4 graphemes=4
offsetShift original=2 normalized=1
canonicalRawEqual=false canonicalNFCEqual=true
orphanSurrogate=rejected
randomCheck=PASS (300 pairs)
~~~

### Reading Each Example

**emoji:** the two `🙂` emoji sit at UTF-16 offsets `1` and `4`. Code-point/grapheme indices are `1` and `3`; `1@1,3@4` preserves both coordinate systems together.

**canonical:** text contains `"cafe\u0301"`, space, `"café"`. Exact UTF-16 and code-point matching find only the precomposed word at offset 6. Under exact grapheme matching, it starts at the 5th grapheme (`5@6`). With **per-grapheme NFC**, the decomposed word at the beginning matches as equivalent, adding `0@0` while keeping the original offset.

**combining:** `"e\u0301"` contains code point `e`, so searching `"e"` matches in UTF-16 and code points. Yet `e` is only part of grapheme `é`, so whole-grapheme search returns empty.

**zwj:** searching woman emoji `"👩"` inside `"👩‍💻!"` finds the leading codes, yet not a complete programmer-emoji grapheme; grapheme result is empty.

**skinTone/flag:** matching a sub-part of a modifier or flag emoji is not matching a complete grapheme. Align the policy with UI intent.

**compatibility:** circled one `"①"` and digit `"1"` differ under NFC yet collapse under NFKC. For meaningful identifiers or symbols, such merging may be undesirable.

**ligature:** both strings share the same whole-string NFKC form, yet one is a single cluster and the other is three clusters; because the demo uses **token-based** matching, it intentionally returns empty. State this distinction clearly when picking a design.

**empty:** under UTF-16, an empty pattern includes a boundary inside the surrogate pair; under code points/graphemes it does not. Never confuse boundary counts with visible character counts.

**offsetShift:** `'X'` shifts from offset `2` in the original string to offset `1` in NFC. If an API expects offsets in the original text, returning `1` is wrong.

**orphanSurrogate:** the program rejects an isolated high surrogate rather than treating it silently as an ordinary code point.

**randomCheck:** 300 random string pairs generated from ASCII letters, precomposed/decomposed accented letters, emoji, ZWJ emoji, modified emoji, compatibility symbols, and spaces. Each pair cross-checks the main methods against three oracles: `String.indexOf` for UTF-16, `substring/offsetByCodePoints` for code points, and `List.subList.equals` for grapheme tokens (exact, NFC, NFD, NFKC). On any mismatch, `AssertionError` is thrown before printing PASS.

**Verification limitation:** the oracles share Java's normalizer and grapheme segmenter; they verify **searching and offset logic** independently of the main matching loop, rather than certifying that every JDK across versions segments rare sequences identically under the latest Unicode spec. For strict UI compatibility, supplement with official test data for your target Unicode version.

## 12. Matching After Normalization and Careful Span Mapping

### Option A: Only Results on the Normalized Copy Are Needed

If the whole system **stores and processes** one canonical form (such as NFC), normalize both input text and pattern upon ingestion and search the normalized string. Indices are then defined on the **normalized data**; never claim they point into a different original string.

Example:

~~~java
String normalizedText = Normalizer.normalize(
        sourceText, Normalizer.Form.NFC);
String normalizedPattern = Normalizer.normalize(
        pattern, Normalizer.Form.NFC);
int offsetInNormalizedText =
        normalizedText.indexOf(normalizedPattern);
~~~

This is an **illustrative snippet** assuming caller-supplied `sourceText` and `pattern`, not a standalone program. Name the returned variable explicitly, such as `offsetInNormalizedText`.

### Option B: Original Offsets and Whole-Grapheme Matches Are Needed

Segment the original string, record UTF-16 boundaries of each grapheme, transform/compare each token, and return original offsets. `graphemeMatches` does exactly this.

The trade-off is that **semantics** are **per-token** normalized grapheme matching, rather than arbitrary substring matching across globally NFKC-normalized text (as shown by `"ﬃ"` vs. `"ffi"`).

### Option C: Global Normalization with Exact Original Spans

If an application truly requires **global normalized substring matching** plus exact source spans, build **provenance mapping** through normalization, recording which source segments map to target units and handling merges, splits, and code-point reordering.

Many equivalence rules also require defining highlight policies on expansions: if one source character expands into multiple target characters, should a partial match inside the expansion highlight the **entire** source character or be rejected? Define an explicit rule, test on real text, and track index spaces carefully. No universal `offsetOriginal = offsetNormalized + constant` formula exists.

## 13. Real-World Scenarios and Selection Rules

### Searching Source Code, Protocols, or Machine Data

When syntax is fixed and offsets must interoperate with `String`, **UTF-16 code-unit** matching may fit the contract. At byte level, use encoding/byte offsets. Do not apply NFC automatically to syntax tokens or security keys where **exact byte/code sequences** matter.

### Searching Display Names and Multilingual Text

**NFC canonical equivalence** handles precomposed vs. decomposed diacritics consistently, paired with **grapheme** segmentation when highlighting must preserve whole visible characters. Never assume accents or case differences are universally ignorable; confirm domain rules and test target languages.

### Searching Emoji and Chat

Family or profession emoji can use ZWJ and multiple code points; flags use two regional indicators. If UX requires matching **one whole emoji**, choose grapheme clusters and test common sequences; if searching for **component codes** inside emoji, code points may be appropriate.

### Identifiers and Security Checks

Normalization can collapse strings with differing bytes or representations. However, **confusable characters / homoglyphs** are not solved completely by NFC/NFKC; visually identical glyphs from different scripts require separate detection. For authentication, URLs, usernames, keys, or paths, follow the domain's standard instead of inventing aggressive normalization or accent stripping.

### Repeated Searches and Performance

When searching many patterns against the same text, segmentation and normalization work can be **reused**. Tokens and boundaries can be cached, provided the cache stays bound to the **exact text version and normalization form**; never reuse stale offsets after text edits.

KMP or Z-algorithm can search subsequences over **code-point sequences** or **grapheme-token sequences** given an appropriate equality relation. However, preprocessing does not erase tokenization/normalization cost, and KMP over string tokens carries per-token comparison cost that must be accounted for.

## 14. Common Mistakes

1. Treating `String.length()` as user-perceived character count.
2. Treating `charAt(i)` as a full code point when non-BMP characters use surrogate pairs.
3. Passing a code-point offset to `substring` without converting to UTF-16.
4. Returning UTF-16 offsets while labeling them “code-point counts.”
5. Returning offsets on an NFC string as if they were offsets on the original string.
6. Normalizing the pattern without normalizing the text (or vice versa).
7. Assuming NFC/NFD removes Vietnamese diacritics.
8. Assuming NFKC is safe for all product codes, identifiers, and symbols.
9. Treating normalization and case folding as the same operation.
10. Assuming code-point matching prevents splitting graphemes.
11. Assuming `"👩"` matches as a grapheme inside `"👩‍💻"` simply because the code-point prefix matches.
12. Forgetting that skin-tone or flag emoji combine multiple code points into one cluster.
13. Leaving empty patterns unspecified, causing inconsistent results across unit systems.
14. Missing overlapping matches by advancing start index by full pattern length.
15. Counting UTF-16 boundaries and passing them to grapheme APIs.
16. Treating UTF-8 byte offsets as Java UTF-16 offsets.
17. Slicing between a high and low surrogate, creating ill-formed UTF-16.
18. Allowing unpaired surrogates while calling every element of `codePoints()` a valid scalar value.
19. Using `BreakIterator` or any segmenter without verifying ZWJ/emoji rules on the deployment JDK.
20. Assuming Java `String.indexOf` normalizes Unicode automatically.
21. Assuming grapheme clusters match every script's orthographic unit in all languages.
22. Using per-grapheme normalization and claiming equivalence to global NFKC substring matching.
23. Leaving highlight behavior undefined when one source character expands into multiple target characters.
24. Ignoring string-comparison and normalization costs when analyzing token-grapheme complexity.
25. Not testing both precomposed and decomposed forms of accented characters.
26. Testing only single-code-point emoji while omitting ZWJ, modifiers, and regional indicators.
27. Assuming all JDK versions implement the same Unicode segmentation version.
28. Using `==` to compare Java `String` contents instead of `equals` or normalized content equality.
29. Not checking for `null` or malformed surrogates at external API boundaries.
30. Applying accent stripping, lowercasing, or compatibility folding without evaluating semantic and security effects.
31. Optimizing search speed before settling on the **matching unit** and **equivalence policy**.
32. Conflating a match inside a normalized copy with a highlight span **on the original text**.

## 15. Worked Exercises

**Exercise 1.** What is the Java `String` length of `"A🙂B🙂"`? **Answer:** 6 UTF-16 code units.

**Exercise 2.** In the same string, how many code points and grapheme clusters exist under the demo's rules? **Answer:** 4 code points and 4 grapheme clusters.

**Exercise 3.** What are the UTF-16 positions of `"🙂"` in `"A🙂B🙂"`? **Answer:** `1` and `4`.

**Exercise 4.** In the same example, what are the code-point indices of both matches? **Answer:** `1` and `3`; corresponding UTF-16 offsets are `1` and `4`.

**Exercise 5.** How many code points and graphemes are in `"e\u0301"`? **Answer:** 2 code points, yet normally 1 grapheme.

**Exercise 6.** Does `"e"` match `"e\u0301"` by code point? **Answer:** Yes at index `0`; yet it does not match as a whole grapheme.

**Exercise 7.** Why doesn't `"👩"` match as a whole grapheme in `"👩‍💻!"`? **Answer:** The first grapheme is the entire ZWJ emoji `"👩‍💻"`.

**Exercise 8.** Does `"👍🏽"` contain one or two graphemes? **Answer:** One grapheme, despite having separate base emoji and modifier code points.

**Exercise 9.** How many regional indicators compose `"🇻🇳"`? **Answer:** Two; under standard segmentation they form one flag grapheme.

**Exercise 10.** Are `"é"` and `"e\u0301"` equal under `String.equals` before normalization? **Answer:** No.

**Exercise 11.** Which normalization form converts both strings in Exercise 10 to the same composed form? **Answer:** NFC.

**Exercise 12.** Which form decomposes `é` into `e` plus combining acute? **Answer:** NFD.

**Exercise 13.** Can `"①"` become `"1"` under NFKC? **Answer:** Yes, via compatibility transformation.

**Exercise 14.** Is NFKC appropriate by default for all identifiers? **Answer:** No; it can merge symbols with distinct meanings.

**Exercise 15.** If original is `"e\u0301X"`, what is the UTF-16 offset of `X`? **Answer:** `2`.

**Exercise 16.** After global NFC normalization of Exercise 15, what is the offset of `X`? **Answer:** `1` on the **normalized text**, not the original text.

**Exercise 17.** Why can't a single constant convert normalized offsets to original offsets? **Answer:** Normalization can merge, split, or reorder elements at arbitrary positions.

**Exercise 18.** In Java 17, which API yields the Unicode code-point sequence? **Answer:** `String.codePoints()`; enforce a policy for unpaired surrogates beforehand.

**Exercise 19.** Which API converts a code-point index back to a UTF-16 offset? **Answer:** `offsetByCodePoints` or a prebuilt array of code-point boundaries.

**Exercise 20.** What does regex `\\X` do? **Answer:** Segments extended grapheme clusters in Java `Pattern`.

**Exercise 21.** Does `Matcher.start()` on a `\\X` match return a code-point offset or a UTF-16 offset? **Answer:** A Java `String` UTF-16 offset.

**Exercise 22.** Under the empty-pattern convention, what UTF-16 boundaries does `"A🙂"` return? **Answer:** `[0,1,2,3]`.

**Exercise 23.** Under code points/graphemes, what UTF-16 offsets does an empty pattern on `"A🙂"` return? **Answer:** `0, 1, 3`; no boundary lies inside the surrogate pair.

**Exercise 24.** Does global NFKC of `"ﬃ"` equal global NFKC of `"ffi"`? **Answer:** Yes.

**Exercise 25.** Does the demo's *token-grapheme NFKC* match `"ﬃ"` against `"ffi"`? **Answer:** No; one is 1 token, the other is 3 tokens.

**Exercise 26.** To search by code point yet highlight original text, what extra info must be returned? **Answer:** The original UTF-16 offset/span of the match.

**Exercise 27.** When searching UTF-8 bytes, can you add UTF-16 offsets to obtain byte offsets? **Answer:** No; encoding byte lengths vary per code point.

**Exercise 28.** Does NFC normalization make search case-insensitive? **Answer:** No; they are separate requirements.

**Exercise 29.** Is Unicode normalization the same as accent stripping? **Answer:** No; accents may simply move between precomposed characters and combining marks.

**Exercise 30.** To find all overlapping matches, how should the trial position advance after a match? **Answer:** Advance by **one element of the chosen unit**, not by the full pattern length.

**Exercise 31.** If normalization expands one cluster into multiple characters, what must a highlighting system do? **Answer:** Define an explicit source–target span mapping or restrict matching to whole tokens; never guess offsets.

**Exercise 32.** When prefer graphemes over code points? **Answer:** When the goal is finding/displaying user-perceived character units without splitting combining marks or ZWJ emoji.

## 16. Unicode Search Design Checklist

1. Are inputs **encoded bytes**, Java `String`s, or pre-normalized strings?
2. Is the **matching unit** documented: UTF-16 code unit, code point, or grapheme?
3. Is the **returned index unit** documented and aligned with caller APIs?
4. Do you need **all matches**, first match, and **overlapping** matches?
5. Are **empty patterns** valid and how are their boundaries defined?
6. Are **unpaired surrogates** checked or given an explicit replacement policy?
7. For non-BMP emoji, did you test **high/low surrogates** and index conversion?
8. For accents, did you test `é` vs. `e + combining acute`?
9. For ZWJ emoji, skin-tone modifiers, and flags, did you test **whole graphemes**?
10. Is **NFC/NFD canonical equivalence** required?
11. Is **NFKC/NFKD compatibility** genuinely permitted?
12. Are case-insensitivity, accent-insensitivity, or collation needed, and kept distinct from normalization?
13. Do both text and pattern use the **exact same policy**?
14. If returning normalized offsets, are they **labeled explicitly**?
15. If returning original offsets, are they **preserved/mapped** across every transformation?
16. Is per-token grapheme matching distinguished from **global normalized** substring matching?
17. Tested empty inputs, pattern longer than text, multiple matches, and overlaps?
18. For large inputs, accounted for **tokenization, normalization, token comparison, and result storage** costs?
19. Pinned/verified the Unicode/JDK version if reproducible grapheme boundaries are needed across environments?
20. Cross-checked against an independent oracle on sample inputs, without confusing match counts with visible character counts?

**Takeaway:** Before picking KMP, Z, or any other string-searching algorithm, choose the **element unit** and **equality relation**. **UTF-16** aligns with Java `String` offsets; **code points** suit Unicode code-level operations; **grapheme clusters** preserve visible characters. **NFC/NFD** address canonical equivalence, whereas **NFKC/NFKD** also merge compatibility variants. Above all, **normalization can change length and offsets**: indices on a normalized string do not automatically point to positions in the original text.
