# CharSequence.codePoints and Non-BMP Characters in Java

## 1. Objectives and Real-World Scenarios

In Java, `String` and `CharSequence` implementations represent text as **UTF-16 code units** (16-bit `char` values). This does not mean "every Unicode character occupies one `char`." For instance, the emoji **😀** has code point **U+1F600**, lies **outside the Basic Multilingual Plane (BMP)**, and requires two UTF-16 code units, known as a **surrogate pair**.

If you use `String.length()` to count code points, use `substring` to slice in the middle of a surrogate pair, or cast an `int` code point to `char`, an application can miscount, create invalid Unicode data, lose emojis, or corrupt text when exporting to UTF-8.

`CharSequence.codePoints()`, introduced in **Java 8** and still present in current JDKs, is a convenient API for iterating by code point rather than code unit:

```java
IntStream points = sequence.codePoints();
```

*The snippet assumes `sequence` is a `CharSequence` and `java.util.stream.IntStream` is imported.*

This lesson helps you:

- Distinguish **byte**, **UTF-16 code unit**, **Unicode code point**, **Unicode scalar value**, and **grapheme cluster**.
- Know precisely what `length`, `charAt`, `chars`, and `codePoints` measure or return.
- Iterate, filter, build strings, and slice strings properly with supplementary characters.
- Understand why **unpaired surrogates can still appear in `codePoints()` results**.
- Convert between UTF-16 indices and code-point ordinals.
- Distinguish code points from accented letters, ZWJ emojis, and flags (grapheme clusters).
- Distinguish Unicode normalization from UTF-8 and Base64 processing.
- Safely handle mutable `StringBuilder`/`StringBuffer`/`CharBuffer` instances, especially late-binding streams.
- Verify performance, correctness, and edge cases using Java 17+.

Core APIs remain supported. Runnable examples use **Java 17+** (such as `Stream.toList()` and `String.formatted()`), while `CharSequence.codePoints()` has been available since Java 8. Per Special Note, the content avoids deprecated APIs.

## 2. Four Easily Confused Units

| Unit | Definition | Example `😀` |
| --- | --- | --- |
| Code point | Unicode value from U+0000 to U+10FFFF | U+1F600 |
| UTF-16 code unit | A 16-bit `char` in Java | **2 units:** U+D83D, U+DE00 |
| UTF-8 byte | Byte units when encoded to UTF-8 | **4 bytes:** F0 9F 98 80 |
| Grapheme cluster | Cluster typically treated by users as one visible character | Usually 1 cluster |

For `"A😀B"`: `length() = 4`, `codePoints().count() = 3`, UTF-8 size is 6 bytes, and in simple cases there are 3 grapheme clusters.

**BMP** is the range U+0000..U+FFFF. Beyond the BMP, from U+10000 to U+10FFFF, are **supplementary code points**. Not every non-BMP character is an emoji: there are also musical symbols, historical scripts, and mathematical symbols.

Within the BMP, two ranges are reserved:

- **High surrogate:** U+D800..U+DBFF.
- **Low surrogate:** U+DC00..U+DFFF.

When a valid high surrogate immediately precedes a low surrogate, the pair encodes **one** supplementary code point. When a high or low surrogate appears alone, it is an **unpaired surrogate**, not a valid Unicode scalar value.

A **Unicode scalar value** is a code point **outside** the surrogate range. Some `Character` methods check only the numeric code point range, so scalar validation must be distinguished from numeric range checks.

## 3. How Do `chars()` and `codePoints()` Differ?

`CharSequence.chars()` returns an `IntStream` of `char` values zero-extended to `int`, **without combining surrogate pairs**.

`CharSequence.codePoints()` returns an `IntStream` of code points, **combining valid high–low pairs**, and returning other code units (including unpaired surrogates) as `int`.

Save `UnitsAndPointsDemo.java`:

```java
import java.util.List;

public class UnitsAndPointsDemo {
    public static void main(String[] args) {
        String emoji = new String(
                Character.toChars(0x1F600));
        String music = new String(
                Character.toChars(0x1D11E));
        CharSequence text = "A" + emoji + music + "B";

        List<String> units = text.chars()
                .mapToObj(cp -> "U+%04X".formatted(cp))
                .toList();
        List<String> points = text.codePoints()
                .mapToObj(cp -> "U+%04X".formatted(cp))
                .toList();

        System.out.println("utf16Length = " + text.length());
        System.out.println("charUnits = " + text.chars().count());
        System.out.println("codePoints = " +
                text.codePoints().count());
        System.out.println("units = " + units);
        System.out.println("points = " + points);
    }
}
```

```bash
javac UnitsAndPointsDemo.java
java UnitsAndPointsDemo
```

```text
utf16Length = 6
charUnits = 6
codePoints = 4
units = [U+0041, U+D83D, U+DE00, U+D834, U+DD1E, U+0042]
points = [U+0041, U+1F600, U+1D11E, U+0042]
```

The two units U+D83D and U+DE00 represent one emoji; U+D834 and U+DD1E represent one musical symbol. `char` is not wide enough to hold those code points individually. **Keep values from `codePoints()` in `int`**; never cast them down to `char`.

### 3.1. Using the API at the `CharSequence` Interface Level

`String`, `StringBuilder`, `StringBuffer`, and `CharBuffer` all support `codePoints()`. They can emit identical code point values while differing in mutability.

Save `SequenceKindsDemo.java`:

```java
import java.nio.CharBuffer;

public class SequenceKindsDemo {
    public static void main(String[] args) {
        String emoji = new String(
                Character.toChars(0x1F600));
        String text = "A" + emoji + "B";

        String[] labels = {
                "String", "StringBuilder",
                "StringBuffer", "CharBuffer"
        };
        CharSequence[] sequences = {
                text,
                new StringBuilder(text),
                new StringBuffer(text),
                CharBuffer.wrap(text)
        };

        for (int i = 0; i < sequences.length; i++) {
            CharSequence cs = sequences[i];
            System.out.println(labels[i] + " = "
                    + cs.length() + "/"
                    + cs.codePoints().count());
        }
    }
}
```

```bash
javac SequenceKindsDemo.java
java SequenceKindsDemo
```

```text
String = 4/3
StringBuilder = 4/3
StringBuffer = 4/3
CharBuffer = 4/3
```

**Note:** A `CharSequence` is not necessarily immutable, nor does it have a universal equality contract across implementations. If you need stable content for map keys, comparisons, or concurrent processing, consider converting to `String` under appropriate synchronization/ownership.

## 4. UTF-16 Index Differs from Code Point Ordinal

`String.charAt(index)`, `String.substring(begin,end)`, and even `String.codePointAt(index)` all accept **UTF-16 code unit indices**.

Example `"A😀B"`:

```text
UTF-16 index        0      1      2      3
UTF-16 unit         A    D83D   DE00     B
                         \     /
code point          A      😀            B
ordinal             0      1             2
```

`codePointAt(1)` returns **U+1F600**, whereas `codePointAt(2)` (starting at the low surrogate) returns **U+DE00**, **without** looking backward to combine the preceding high surrogate.

To find the position after `n` code points, use `String.offsetByCodePoints(startUtf16Index,n)`; to count within a range, use `String.codePointCount(beginUtf16,endUtf16)`.

Save `CodePointIndexDemo.java`:

```java
public class CodePointIndexDemo {
    public static void main(String[] args) {
        String emoji = new String(
                Character.toChars(0x1F600));
        String text = "A" + emoji + "B";

        System.out.println("utf16Length = " + text.length());
        System.out.println("pointCount = " +
                text.codePointCount(0, text.length()));
        System.out.println("at1 = U+%04X"
                .formatted(text.codePointAt(1)));
        System.out.println("at2 = U+%04X"
                .formatted(text.codePointAt(2)));
        System.out.println("before3 = U+%04X"
                .formatted(text.codePointBefore(3)));
        System.out.println("after2Points = " +
                text.offsetByCodePoints(0, 2));
        System.out.println("back2Points = " +
                text.offsetByCodePoints(text.length(), -2));
    }
}
```

```bash
javac CodePointIndexDemo.java
java CodePointIndexDemo
```

```text
utf16Length = 4
pointCount = 3
at1 = U+1F600
at2 = U+DE00
before3 = U+1F600
after2Points = 3
back2Points = 1
```

`offsetByCodePoints` may have to **scan** part of the string; it does not turn `String` into an O(1) random-access structure by code point. If accessing by ordinal repeatedly, consider `int[] cps = s.codePoints().toArray()` or building an offset table once.

## 5. Unpaired Surrogates: `codePoints()` Is Not a Validator

If a high surrogate is not followed by a low surrogate or a low surrogate stands alone, the code point stream **still returns those values as `int`**. It does not throw an exception by default or automatically replace them with U+FFFD.

`Character.isValidCodePoint` only checks that a number is within `0..0x10FFFF`. **U+D83D still makes this method return true**, even though it is not a Unicode scalar value.

Save `UnpairedSurrogatesDemo.java`:

```java
import java.util.List;

public class UnpairedSurrogatesDemo {
    private static boolean isScalar(int cp) {
        return Character.isValidCodePoint(cp)
                && (cp < 0xD800 || cp > 0xDFFF);
    }

    public static void main(String[] args) {
        char high = Character.highSurrogate(0x1F600);
        char low = Character.lowSurrogate(0x1F600);
        String broken = "X" + high + "Y" + low;

        List<String> points = broken.codePoints()
                .mapToObj(cp -> "U+%04X".formatted(cp))
                .toList();

        System.out.println("length = " + broken.length());
        System.out.println("points = " + points);
        System.out.println("numericValid = " +
                Character.isValidCodePoint(high));
        System.out.println("allScalars = " +
                broken.codePoints()
                        .allMatch(UnpairedSurrogatesDemo::isScalar));
    }
}
```

```bash
javac UnpairedSurrogatesDemo.java
java UnpairedSurrogatesDemo
```

```text
length = 4
points = [U+0058, U+D83D, U+0059, U+DE00]
numericValid = true
allScalars = false
```

**Distinction:** checking scalar validity differs from `Character.isDefined(cp)`. An unassigned scalar in the JDK's Unicode version can still be valid data. Do not blindly reject all code points unknown to `Character` unless the business domain requires it.

### 5.1. Policy for Handling Malformed Data

Define an explicit contract:

- **Reject**: refuse strings containing unpaired surrogates.
- **Replace**: replace unpaired surrogates with U+FFFD.
- **Preserve**: retain raw UTF-16 code units for a specific compatibility purpose; do not assume lossless UTF-8 transport.

Example replacing unpaired surrogates without touching valid surrogate pairs:

Save `ScalarSanitizerDemo.java`:

```java
public class ScalarSanitizerDemo {
    private static boolean isScalar(int cp) {
        return Character.isValidCodePoint(cp)
                && (cp < 0xD800 || cp > 0xDFFF);
    }

    static String sanitize(CharSequence cs) {
        StringBuilder result = new StringBuilder();
        cs.codePoints().forEach(cp -> {
            result.appendCodePoint(isScalar(cp) ? cp : 0xFFFD);
        });
        return result.toString();
    }

    public static void main(String[] args) {
        String bad = "A" +
                Character.highSurrogate(0x1F600) + "B";
        String clean = sanitize(bad);

        System.out.println("beforeValid = " +
                bad.codePoints().allMatch(
                        ScalarSanitizerDemo::isScalar));
        System.out.println("afterValid = " +
                clean.codePoints().allMatch(
                        ScalarSanitizerDemo::isScalar));
        System.out.println("replacementCount = " +
                clean.codePoints()
                        .filter(cp -> cp == 0xFFFD).count());
    }
}
```

```bash
javac ScalarSanitizerDemo.java
java ScalarSanitizerDemo
```

```text
beforeValid = false
afterValid = true
replacementCount = 1
```

**Do not equate `Character.isValidCodePoint` with checking well-formed UTF-16.** When input arrives from a byte stream, also configure a charset decoder and malformed-input policy (e.g., `CodingErrorAction.REPORT`).

## 6. Slicing Strings by Code Point Without Splitting a Surrogate Pair

`substring` takes a UTF-16 range; slicing `"A😀B"` after two code units leaves the first piece ending with a **high surrogate** and the second starting with a **low surrogate**. Both pieces individually are malformed data.

Slicing by code point ordinal:

```java
int begin = s.offsetByCodePoints(0, startCp);
int end = s.offsetByCodePoints(begin, countCp);
String result = s.substring(begin, end);
```

*The snippet requires `s` to be a `String`, and `startCp` and `countCp` to be non-negative and within bounds.*

Save `SafeCodePointSliceDemo.java`:

```java
public class SafeCodePointSliceDemo {
    static String slice(String source,
                        int startCp, int countCp) {
        if (startCp < 0 || countCp < 0) {
            throw new IllegalArgumentException("negative range");
        }
        int begin = source.offsetByCodePoints(0, startCp);
        int end = source.offsetByCodePoints(begin, countCp);
        return source.substring(begin, end);
    }

    public static void main(String[] args) {
        String smile = new String(
                Character.toChars(0x1F600));
        String clef = new String(
                Character.toChars(0x1D11E));
        String text = "A" + smile + "B" + clef + "C";
        String middle = slice(text, 1, 3);

        System.out.println("sourceUnits = " + text.length());
        System.out.println("sourcePoints = " +
                text.codePoints().count());
        System.out.println("middleUnits = " + middle.length());
        System.out.println("middlePoints = " +
                middle.codePoints().count());
        System.out.println("sliceCorrect = " +
                middle.equals(smile + "B" + clef));
    }
}
```

```bash
javac SafeCodePointSliceDemo.java
java SafeCodePointSliceDemo
```

```text
sourceUnits = 7
sourcePoints = 5
middleUnits = 5
middlePoints = 3
sliceCorrect = true
```

`offsetByCodePoints` can throw `IndexOutOfBoundsException` if the range exceeds the code point count. If `start`/`count` come from an API, validate bounds or translate the exception into a clear domain error. Slicing by code point also **does not** guarantee preserving multi-code-point **grapheme clusters** (combining marks, ZWJ emojis).

### 6.1. Splitting Fragments by UTF-16 Limit

If splitting by code-unit capacity (rather than code-point ordinal), check boundaries between high and low surrogates:

```java
int cut = desiredEnd;
if (cut > 0 && cut < text.length()
        && Character.isHighSurrogate(text.charAt(cut - 1))
        && Character.isLowSurrogate(text.charAt(cut))) {
    cut--;
}
String left = text.substring(0, cut);
String right = text.substring(cut);
```

*The snippet requires `0 <= desiredEnd <= text.length()`; this is not a standalone program.*

Save `SafeChunkBoundaryDemo.java`:

```java
public class SafeChunkBoundaryDemo {
    private static boolean wellFormed(String s) {
        return s.codePoints().noneMatch(
                cp -> cp >= 0xD800 && cp <= 0xDFFF);
    }

    public static void main(String[] args) {
        String smile = new String(
                Character.toChars(0x1F600));
        String text = "A" + smile + "B";

        String naiveLeft = text.substring(0, 2);
        String naiveRight = text.substring(2);

        int cut = text.offsetByCodePoints(0, 2);
        String safeLeft = text.substring(0, cut);
        String safeRight = text.substring(cut);

        System.out.println("naiveWellFormed = " +
                (wellFormed(naiveLeft) &&
                 wellFormed(naiveRight)));
        System.out.println("safeCut = " + cut);
        System.out.println("safeWellFormed = " +
                (wellFormed(safeLeft) &&
                 wellFormed(safeRight)));
        System.out.println("restored = " +
                (safeLeft + safeRight).equals(text));
    }
}
```

```bash
javac SafeChunkBoundaryDemo.java
java SafeChunkBoundaryDemo
```

```text
naiveWellFormed = false
safeCut = 3
safeWellFormed = true
restored = true
```

If the input string already contains unpaired surrogates, choosing a split point cannot repair the content. In a buffered **data stream**, a high surrogate at the end of one buffer may need to wait for the low surrogate in the next buffer before processing the code point.

## 7. Manual Loop Traversal When UTF-16 Offsets Are Needed

`CharSequence.codePoints()` is convenient for stream pipelines. If you need the **UTF-16 offset** of each code point for highlighting or tokenizing text, use `Character.codePointAt` and `Character.charCount`:

```java
for (int index = 0; index < cs.length();) {
    int cp = Character.codePointAt(cs, index);
    // process cp, index
    index += Character.charCount(cp);
}
```

*The snippet assumes `cs` is not modified during traversal.*

Save `ManualCodePointIterationDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class ManualCodePointIterationDemo {
    public static void main(String[] args) {
        String smile = new String(
                Character.toChars(0x1F600));
        CharSequence text = "A" + smile + "B";

        List<Integer> positions = new ArrayList<>();
        List<Integer> values = new ArrayList<>();

        for (int i = 0; i < text.length();) {
            int cp = Character.codePointAt(text, i);
            positions.add(i);
            values.add(cp);
            i += Character.charCount(cp);
        }

        System.out.println("positions = " + positions);
        System.out.println("count = " + values.size());
        System.out.println("sameAsStream = " +
                values.equals(text.codePoints().boxed().toList()));
    }
}
```

```bash
javac ManualCodePointIterationDemo.java
java ManualCodePointIterationDemo
```

```text
positions = [0, 1, 3]
count = 3
sameAsStream = true
```

For an unpaired surrogate, `Character.codePointAt` returns the surrogate value and `charCount` is 1. To iterate right-to-left, `Character.codePointBefore(CharSequence,index)` combined with `charCount` avoids starting in the middle of a pair.

## 8. Rebuilding Strings from Code Points

A supplementary code point is stored in an `int`. Current methods:

- `Character.toChars(int cp)` produces an array of one or two `char`s.
- `StringBuilder.appendCodePoint(int cp)` appends the proper UTF-16 units.
- `new String(int[] codePoints,int offset,int count)` builds a string from a code point array.

**Do not** use `(char)0x1F600` because casting drops the high bits.

Save `BuildFromCodePointsDemo.java`:

```java
public class BuildFromCodePointsDemo {
    public static void main(String[] args) {
        int emoji = 0x1F600;

        String byChars = "A" +
                new String(Character.toChars(emoji)) + "B";
        String byBuilder = new StringBuilder()
                .appendCodePoint('A')
                .appendCodePoint(emoji)
                .appendCodePoint('B')
                .toString();

        int[] points = {'A', emoji, 'B'};
        String byArray = new String(
                points, 0, points.length);

        boolean badRejected = false;
        try {
            Character.toChars(0x110000);
        } catch (IllegalArgumentException e) {
            badRejected = true;
        }

        System.out.println("utf16Units = " + byChars.length());
        System.out.println("pointCount = " +
                byChars.codePoints().count());
        System.out.println("sameStrings = " +
                (byChars.equals(byBuilder) &&
                 byBuilder.equals(byArray)));
        System.out.println("charCountEmoji = " +
                Character.charCount(emoji));
        System.out.println("invalidRejected = " + badRejected);
    }
}
```

```bash
javac BuildFromCodePointsDemo.java
java BuildFromCodePointsDemo
```

```text
utf16Units = 4
pointCount = 3
sameStrings = true
charCountEmoji = 2
invalidRejected = true
```

`Character.toChars` rejects values outside the code point range. However, **code points in the surrogate range** still need to be excluded if the application requires Unicode scalar values; a constructor succeeding does not mean the UTF-16 data is well-formed.

## 9. Using `IntStream` for Filtering and Statistics

`codePoints()` is an `IntStream`, so it composes with `filter`, `map`, `mapToObj`, `count`, `anyMatch`, `toArray`, and `forEach`. Methods like `Character.isLetterOrDigit(int cp)` and `isSupplementaryCodePoint(int cp)` accept `int` directly without casting.

Save `CodePointFilteringDemo.java`:

```java
public class CodePointFilteringDemo {
    public static void main(String[] args) {
        String smile = new String(
                Character.toChars(0x1F600));
        String clef = new String(
                Character.toChars(0x1D11E));
        String text = "A" + smile + clef + "9";

        long supplementary = text.codePoints()
                .filter(Character::isSupplementaryCodePoint)
                .count();
        long alphanumeric = text.codePoints()
                .filter(Character::isLetterOrDigit)
                .count();

        StringBuilder filtered = new StringBuilder();
        text.codePoints()
                .filter(Character::isLetterOrDigit)
                .forEach(filtered::appendCodePoint);

        System.out.println("points = " +
                text.codePoints().count());
        System.out.println("supplementary = " +
                supplementary);
        System.out.println("alphanumeric = " + alphanumeric);
        System.out.println("filtered = " + filtered);
    }
}
```

```bash
javac CodePointFilteringDemo.java
java CodePointFilteringDemo
```

```text
points = 4
supplementary = 2
alphanumeric = 2
filtered = A9
```

**Do not automatically strip combining marks, variation selectors, or ZWJ** merely because `isLetterOrDigit` returns false for them: doing so can alter an accented letter or break an emoji sequence. Validation policies for usernames, multilingual text, and search must consider proper Unicode categories and domain context.

`Character` classifications also depend on the Unicode version supported by the JDK. A newly added character may not yet be classified by an older JDK, even though it is a valid scalar.

## 10. Code Points Differ from Grapheme Clusters

Examples:

- `"e" + U+0301` = e and COMBINING ACUTE ACCENT, **2 code points** yet usually rendered as one accented letter.
- WOMAN U+1F469 + ZWJ U+200D + LAPTOP U+1F4BB = **3 code points** yet usually rendered as one profession emoji.
- The Vietnam flag can be built from **2 regional indicators**, usually rendered as a single flag.

`codePoints().count()` **cannot count visible characters** in every case. Current Java regex supports `\\X` for a Unicode extended grapheme cluster. Segmentation depends on the JDK's Unicode version; final visual rendering also depends on the platform and font.

Save `GraphemeCountDemo.java`:

```java
import java.util.regex.Pattern;

public class GraphemeCountDemo {
    static long graphemes(String text) {
        return Pattern.compile("\\X")
                .matcher(text).results().count();
    }

    public static void main(String[] args) {
        String accent = "e" + (char) 0x0301;
        String jobEmoji =
                new String(Character.toChars(0x1F469))
                + (char) 0x200D
                + new String(Character.toChars(0x1F4BB));
        String flag =
                new String(Character.toChars(0x1F1FB))
                + new String(Character.toChars(0x1F1F3));

        System.out.println("accent = " +
                accent.length() + "/" +
                accent.codePoints().count() + "/" +
                graphemes(accent));
        System.out.println("zwj = " +
                jobEmoji.length() + "/" +
                jobEmoji.codePoints().count() + "/" +
                graphemes(jobEmoji));
        System.out.println("flag = " +
                flag.length() + "/" +
                flag.codePoints().count() + "/" +
                graphemes(flag));
    }
}
```

```bash
javac GraphemeCountDemo.java
java GraphemeCountDemo
```

```text
accent = 2/2/1
zwj = 5/3/1
flag = 4/2/1
```

The ratios are **UTF-16 units / code points / grapheme clusters**. If strict compliance with a specific Unicode/CLDR version or specialized segmentation rules is needed, use an explicit versioned test suite; consider a dedicated Unicode library such as ICU4J when JDK scope is insufficient.

### 10.1. Reversing a String Without Breaking Graphemes

`StringBuilder.reverse()` has logic to keep high–low surrogate order intact for valid pairs, yet **does not automatically preserve all graphemes**. A combining mark may end up before its base character.

Save `ReverseGraphemeDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.MatchResult;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

public class ReverseGraphemeDemo {
    public static void main(String[] args) {
        String emoji = new String(
                Character.toChars(0x1F600));
        String accent = "e" + (char) 0x0301;
        String text = "A" + accent + emoji + "B";
        String expected = "B" + emoji + accent + "A";

        String reversedUnits =
                new StringBuilder(text).reverse().toString();

        List<String> clusters = Pattern.compile("\\X")
                .matcher(text).results()
                .map(MatchResult::group)
                .collect(Collectors.toCollection(ArrayList::new));
        Collections.reverse(clusters);
        String reversedClusters = String.join("", clusters);

        System.out.println("clusters = " + clusters.size());
        System.out.println("builderKeepsEmoji = " +
                (reversedUnits.codePoints()
                        .filter(cp -> cp == 0x1F600)
                        .count() == 1));
        System.out.println("builderCorrect = " +
                reversedUnits.equals(expected));
        System.out.println("clusterCorrect = " +
                reversedClusters.equals(expected));
    }
}
```

```bash
javac ReverseGraphemeDemo.java
java ReverseGraphemeDemo
```

```text
clusters = 4
builderKeepsEmoji = true
builderCorrect = false
clusterCorrect = true
```

Reversing by code point can also break multi-code-point graphemes. For UI features that reverse text as perceived by users, use **graphemes** as the unit, not merely "do not split surrogates."

## 11. Unicode Normalization Does Not Happen Inside `codePoints()`

A visible character like "é" can be represented as:

- U+00E9: one **precomposed code point**.
- U+0065 and U+0301: letter e and combining mark, **two code points**.

`String.equals` compares UTF-16 units, so the two strings are not equal prior to normalization. `java.text.Normalizer` provides `NFC` and `NFD` for canonical normalization, as well as NFKC/NFKD for compatibility normalization when needed.

Save `UnicodeNormalizationDemo.java`:

```java
import java.text.Normalizer;

public class UnicodeNormalizationDemo {
    public static void main(String[] args) {
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println("equalBefore = " +
                composed.equals(decomposed));
        System.out.println("composedCount = " +
                composed.codePoints().count());
        System.out.println("decomposedCount = " +
                decomposed.codePoints().count());

        String left = Normalizer.normalize(
                composed, Normalizer.Form.NFC);
        String right = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);

        System.out.println("equalNFC = " +
                left.equals(right));
        System.out.println("equalNFD = " +
                Normalizer.normalize(composed,
                        Normalizer.Form.NFD).equals(
                Normalizer.normalize(decomposed,
                        Normalizer.Form.NFD)));
    }
}
```

```bash
javac UnicodeNormalizationDemo.java
java UnicodeNormalizationDemo
```

```text
equalBefore = false
composedCount = 1
decomposedCount = 2
equalNFC = true
equalNFD = true
```

Normalization can **change the code point count**. It is not equivalent to case folding or defense against homoglyph/confusable spoofing. Define clear input, search, and storage policies rather than assuming all "look-alike" strings must be equal.

## 12. Mutable `CharSequence` and the Late-Binding Mechanism

Javadoc states that streams from `CharSequence.codePoints()` and `chars()` bind to the sequence **when the terminal stream operation begins**; for mutable sequences, the spliterator is late-binding. If the sequence is modified **while the terminal operation is reading**, the result is **undefined** per contract.

Save `LateBindingDemo.java`:

```java
import java.util.stream.IntStream;

public class LateBindingDemo {
    public static void main(String[] args) {
        StringBuilder builder = new StringBuilder("A");

        IntStream delayed = builder.codePoints();
        builder.appendCodePoint(0x1F600);

        long atTerminal = delayed.count();
        String snapshot = builder.toString();
        builder.append('B');

        System.out.println("atTerminal = " + atTerminal);
        System.out.println("snapshot = " +
                snapshot.codePoints().count());
        System.out.println("builderNow = " +
                builder.codePoints().count());
    }
}
```

```bash
javac LateBindingDemo.java
java LateBindingDemo
```

```text
atTerminal = 2
snapshot = 2
builderNow = 3
```

Here mutation happens **before or after the terminal operation**, not concurrently during stream traversal. Do not use this example to justify mutating a `StringBuilder` from another thread while `codePoints()` is being consumed.

When stable content is needed, use an immutable `String`. If a builder is mutated by multiple threads without coordination, even calling `builder.toString()` may not yield a consistent snapshot. Proper ownership or synchronization is required.

## 13. UTF-8, Byte Count, and Base64 Are Separate Layers

`codePoints()` produces internal Unicode numbers in Java, **not bytes**. `String.getBytes(StandardCharsets.UTF_8)` encodes into bytes, and `Base64` encodes bytes into ASCII. For instance, `"A😀B"` is 4 UTF-16 units, 3 code points, and **6 UTF-8 bytes**.

For malformed Unicode like an unpaired surrogate, convenience encoding methods typically use a **replacement policy**. To **report an error** rather than losing information, use `CharsetEncoder` with `CodingErrorAction.REPORT`.

Save `Utf8Base64Demo.java`:

```java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class Utf8Base64Demo {
    public static void main(String[] args) {
        String emoji = new String(
                Character.toChars(0x1F600));
        String text = "A" + emoji + "B";

        byte[] bytes = text.getBytes(
                StandardCharsets.UTF_8);
        String b64 = Base64.getEncoder()
                .encodeToString(bytes);
        String back = new String(
                Base64.getDecoder().decode(b64),
                StandardCharsets.UTF_8);

        String malformed = "A" +
                Character.highSurrogate(0x1F600) + "B";
        boolean reported = false;

        try {
            StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(malformed));
        } catch (CharacterCodingException e) {
            reported = true;
        }

        System.out.println("utf16 = " + text.length());
        System.out.println("points = " +
                text.codePoints().count());
        System.out.println("utf8Bytes = " + bytes.length);
        System.out.println("base64RoundTrip = " +
                text.equals(back));
        System.out.println("malformedReported = " +
                reported);
    }
}
```

```bash
javac Utf8Base64Demo.java
java Utf8Base64Demo
```

```text
utf16 = 4
points = 3
utf8Bytes = 6
base64RoundTrip = true
malformedReported = true
```

Base64 **is not encryption**. If the real requirement is limiting upload byte size, measure the byte array (and potentially the Base64-encoded size), rather than using `String.length` or code point count as a proxy.

## 14. Building a Code Point Array and Cost Considerations

When you need repeated indexed access to code points:

```java
int[] points = text.codePoints().toArray();
String rebuilt = new String(points, 0, points.length);
```

*The snippet requires well-formed `text` if the output needs valid Unicode scalars.*

Save `CodePointArrayRoundTripDemo.java`:

```java
import java.util.Arrays;

public class CodePointArrayRoundTripDemo {
    public static void main(String[] args) {
        String smile = new String(
                Character.toChars(0x1F600));
        String music = new String(
                Character.toChars(0x1D11E));
        String text = "Q" + smile + music;

        int[] points = text.codePoints().toArray();
        String rebuilt = new String(
                points, 0, points.length);

        int unitsFromPoints = Arrays.stream(points)
                .map(Character::charCount).sum();

        System.out.println("arraySize = " + points.length);
        System.out.println("utf16Units = " + text.length());
        System.out.println("unitsFromPoints = " +
                unitsFromPoints);
        System.out.println("sameText = " +
                text.equals(rebuilt));
    }
}
```

```bash
javac CodePointArrayRoundTripDemo.java
java CodePointArrayRoundTripDemo
```

```text
arraySize = 3
utf16Units = 5
unitsFromPoints = 5
sameText = true
```

For a single pass over text, `codePoints()` is usually sufficient. Creating an `int[]` gives random access by ordinal at the cost of **memory allocation**. Calling `offsetByCodePoints(0,i)` repeatedly for increasing `i` can cause quadratic rescanning; a UTF-16 index loop or building an array once is better.

`String.length()` normally returns UTF-16 length quickly, not code point count. For stream-vs-loop performance questions, **benchmark on representative data** rather than guessing from a 3-character example.

## 15. Exercises and Solutions

**Exercise 1:** For `"A😀B"`, compute `length`, `chars().count()`, and `codePoints().count()`, and state the exact unit of each number.

**Exercise 2:** Call `codePointAt(1)` and `codePointAt(2)` on the string above. Why does one call return the emoji while the other returns the low surrogate?

**Exercise 3:** Construct a string containing an isolated high surrogate; test `Character.isValidCodePoint` and write a predicate checking for Unicode scalars.

**Exercise 4:** Write `substringByCodePoints` using `offsetByCodePoints`. Test with a string containing two supplementary code points and an ASCII letter in between.

**Exercise 5:** Compare `"e\u0301"`, a ZWJ emoji, and a flag: unit count, code point count, grapheme cluster count. Pick the right unit for a UI input length limit.

**Exercise 6:** For `"\u00E9"` and `"e\u0301"`, explain why `equals` is false before normalization yet true after NFC.

**Exercise 7:** Reverse a string containing combining marks, contrasting `StringBuilder.reverse` with reversing by regex `\\X`.

**Exercise 8:** Encode `"A😀B"` to UTF-8 and Base64, then decode back. When encountering an unpaired surrogate, how do you make a strict encoder report an error?

### 15.1. Capstone Program

Save `CodePointsPracticeDemo.java`:

```java
public class CodePointsPracticeDemo {
    static boolean scalar(int cp) {
        return Character.isValidCodePoint(cp)
                && (cp < 0xD800 || cp > 0xDFFF);
    }

    static String slice(String text, int first, int count) {
        if (first < 0 || count < 0) {
            throw new IllegalArgumentException("negative range");
        }
        int begin = text.offsetByCodePoints(0, first);
        int end = text.offsetByCodePoints(begin, count);
        return text.substring(begin, end);
    }

    public static void main(String[] args) {
        String emoji = new String(
                Character.toChars(0x1F600));
        String text = "A" + emoji + "B";
        String bad = "A" +
                Character.highSurrogate(0x1F600) + "B";

        System.out.println("length = " + text.length());
        System.out.println("points = " +
                text.codePoints().count());
        System.out.println("sliceCorrect = " +
                slice(text, 1, 1).equals(emoji));
        System.out.println("validText = " +
                text.codePoints().allMatch(
                        CodePointsPracticeDemo::scalar));
        System.out.println("validBroken = " +
                bad.codePoints().allMatch(
                        CodePointsPracticeDemo::scalar));
    }
}
```

```bash
javac CodePointsPracticeDemo.java
java CodePointsPracticeDemo
```

```text
length = 4
points = 3
sliceCorrect = true
validText = true
validBroken = false
```

The remaining exercises have corresponding solutions and programs in `CodePointIndexDemo`, `SafeCodePointSliceDemo`, `GraphemeCountDemo`, `ReverseGraphemeDemo`, `UnicodeNormalizationDemo`, and `Utf8Base64Demo`.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `String.length()` as Unicode character count | Double-counts supplementary chars | Use `codePointCount`/`codePoints().count()` |
| Using `chars()` to get whole emojis | Receives 2 surrogates | Use `codePoints()` |
| Casting `int cp` to `char` | Truncates supplementary chars | Use `toChars`/`appendCodePoint` |
| Fetching the nth code point via `codePointAt(n)` | `n` is a UTF-16 index | Use `offsetByCodePoints` |
| Slicing `substring` between high/low surrogates | Creates unpaired surrogates | Check boundaries / slice by code points |
| Thinking `codePoints()` validates text | Unpaired surrogates are still emitted | Scalar validation / strict encoder |
| Using only `isValidCodePoint` | Surrogates lie within valid range | Exclude U+D800..U+DFFF |
| Treating a code point as a grapheme | Breaks accents / ZWJ emojis / flags | Regex `\\X` or dedicated segmentation |
| Using `StringBuilder.reverse` on accented text | Can misplace combining marks | Reverse by cluster if needed |
| Filtering out combining marks / ZWJ | Corrupts display | Domain-appropriate filter policy |
| Comparing differently normalized strings | Look identical yet not equal | Normalize per contract |
| Measuring UTF-8 size with `length` | Wrong byte limit | `getBytes(UTF_8).length` |
| Thinking Base64 is security | Leaks data without access control | Separate HTTPS/encryption/permissions |
| Mutating `StringBuilder` inside a terminal stream | Undefined per Javadoc | Snapshot / ownership / synchronization |
| Inferring performance from a tiny string | Misleading benchmark | Measure real workloads, warmup, profiler |

## 17. Production Readiness Checklist

- Is the required unit **UTF-8 byte**, UTF-16 code unit, code point, or grapheme?
- Could data contain non-BMP characters and surrogate pairs? Tested with U+1F600/U+1D11E?
- Is `codePoints` used instead of `chars` when iterating by code point?
- Are all indices passed to `substring/charAt/codePointAt` valid UTF-16 offsets?
- Does chunk slicing avoid cutting between high and low surrogates?
- Could unpaired surrogates arrive from external data or bad slicing?
- Is **reject/replace/preserve** defined for malformed text?
- Is the surrogate range excluded explicitly if Unicode scalar values are required?
- Does multilingual input / combining marks / ZWJ emoji require grapheme segmentation?
- Are backend and frontend normalizing consistently?
- Is any `StringBuilder` or `CharBuffer` mutated while a stream terminal operation runs?
- Is an explicit UTF-8 charset used before Base64, file writes, or network requests?
- Is data checked for silent replacement when encoding malformed UTF-16?
- Which JDK Unicode version governs `Character.isLetter`/Unicode methods in use?
- Are unnecessary `int[]` allocations or repeated ordinal scans avoided?
- Do examples run on Java 17+ with stdout independent of emoji rendering fonts?

## 18. Official Oracle Sources

- `CharSequence` and `chars()/codePoints()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/CharSequence.html
- `String`, `codePointAt`, `offsetByCodePoints`, UTF-16: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html
- `Character`, Unicode representation, surrogate helpers: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html
- `StringBuilder` and `reverse`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/StringBuilder.html
- `Pattern`, grapheme cluster matcher `\\X`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html
- `Normalizer`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html
- `CharsetEncoder` and `CodingErrorAction`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html
- `Base64`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html

**Summary:** `CharSequence.codePoints()` is the current standard way to traverse Java **code points** from UTF-16, properly combining valid surrogate pairs. It **does not** repair unpaired surrogates, **does not** count grapheme clusters, and **does not** return UTF-8 bytes. Choose the right unit for counting, slicing, and validation, convert indices via `offsetByCodePoints`, use `Character` with `int`, and test thoroughly with non-BMP characters, combining marks, emoji sequences, and malformed inputs.
