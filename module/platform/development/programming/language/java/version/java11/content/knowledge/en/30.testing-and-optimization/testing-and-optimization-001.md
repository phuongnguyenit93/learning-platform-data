# Strings, Arrays, Index Ranges, and Empty Values — Testing and Optimization in Java 11

## 1. Objectives and Scope

When working with `String`, `T[]`, or index-based data slices, dangerous bugs usually do not lie in large algorithms, but in very small cases: **null**, **empty strings**, **whitespace-only strings**, **zero-length arrays**, **empty slices at the end**, **off-by-one**, **Unicode supplementary characters**, **integer overflow when adding offset + length**, or **APIs that silently pad missing data instead of reporting an error**. These mistakes commonly appear in parsers, CSV imports, HTTP payloads, file I/O, user interfaces, caches, and high-performance code paths.

This lesson belongs to the **Testing and Optimization** group: instead of merely listing Java methods, it presents **input/output contracts, boundary testing, seeded random testing, common pitfalls, and optimization decisions after measurement**. All core APIs exist in **Java 11** and continue to be supported in modern JDKs. The main example compiles with `javac --release 11`, without using internal APIs or obsolete habits.

After this lesson, you will be able to:

1. Distinguish `null`, `""`, whitespace-only strings, the literal string `"null"`, `null` arrays, and zero-length arrays.
2. Understand `String.isEmpty()` versus `isBlank()`, `trim()` versus `strip()`, and why **NBSP U+00A0** is not considered whitespace by `Character.isWhitespace`.
3. Understand that Java `String` is indexed by **UTF-16 code units**: `length()`, `charAt`, and `substring` differ from `codePointCount`, `codePoints`, and user-perceived characters.
4. Write conditions for **half-open ranges `[fromInclusive, toExclusive)`** and safe offset-size checks using `Objects.checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`.
5. Know that `Arrays.copyOfRange` can **silently pad with 0/null when `to > length`** rather than always throwing an exception; use a bounds-checking wrapper when a strict slice is required.
6. Test `System.arraycopy` for overlapping memory regions, `Arrays.equals`, `Arrays.mismatch`, deep/shallow copying, and mutability.
7. Avoid losing trailing empty values with `String.split(regex, -1)`, and understand `String.lines()` for strings ending with a line terminator.
8. Test ordering and boundaries on empty data, single-element data, start/end positions, malformed indices, Unicode, and reproducible seeded fuzzing.
9. Choose `StringBuilder`, `StandardCharsets.UTF_8`, pre-validation, and JMH when optimization is genuinely needed, rather than microbenchmarks lacking warm-up.
10. Have a standalone Java 11 program containing 12 self-verifying test groups.

**Special Note:** only use knowledge that still applies today. `String.isBlank/strip/lines/repeat` have been available since Java 11; `Objects.checkIndex`, `Arrays.mismatch`, and the Unicode APIs remain in current use. Do not rely on `sun.*`, hacks accessing private String storage, or outdated microbenchmarking tricks.

## 2. Concept Table Before Writing Code

| Value/Expression | Meaning | What to Check |
| --- | --- | --- |
| `String value = null` | No `String` object | Calling `value.length()` throws `NullPointerException` |
| `String value = ""` | String exists, with **0 UTF-16 code units** | `isEmpty() == true`; `isBlank() == true` |
| `" \t\n"` | Not empty, but contains only Java whitespace | `isEmpty() == false`; `isBlank() == true` |
| `"null"` | Four characters `n,u,l,l` | Not the same as the `null` value |
| `new int[0]` | Array exists, length 0 | Accessing `a[0]` fails; slice `[0,0)` is valid |
| `int[] a = null` | No array object | `a.length` throws NPE; not equivalent to `new int[0]` |
| `[from,to)` | Includes `from`, excludes `to` | `0 <= from <= to <= length` |
| `(offset,count)` | Starting position and element count | `0 <= offset`, `0 <= count`, `offset+count <= length` after overflow check |
| UTF-16 index | Position of `char`/code unit | Supplementary emoji typically spans 2 code units |
| Unicode code point | Scalar value (or unpaired surrogate in a non-well-formed string) | Does not always correspond to one glyph/grapheme |
| User-perceived grapheme | Displayed character that may consist of multiple code points | Emoji ZWJ/combining marks require a segmenter matching the Unicode version |

**API design principle:** explicitly decide whether inputs **allow null or not**, whether index ranges can be **empty or not**, and whether missing data should **report an error or silently pad**. Never let that behavior depend accidentally on a utility method.

## 3. String: null, empty, blank, and Unicode Whitespace

### 3.1. isEmpty Only Measures length == 0

~~~java
String a = "";
String b = " ";
String c = null;

// a.isEmpty() == true
// b.isEmpty() == false
// c.isEmpty() => NullPointerException
~~~

This is an **illustrative snippet**, not a `main` file. To check whether a nullable value has no content, first **define the contract**:

~~~java
static boolean isNullOrEmpty(String value) {
    return value == null || value.isEmpty();
}

static boolean isNullOrBlank(String value) {
    return value == null || value.isBlank();
}
~~~

The two checks differ: `" "` is **non-empty** yet **blank**. Do not use `String.valueOf(null)` to represent missing data in machine-readable form: it produces the **literal `"null"`**, which is easily confused with a string actually containing those four characters.

### 3.2. isBlank and strip Are in Java 11

`String.isBlank()` and `String.strip()` rely on `Character.isWhitespace(int)`; `trim()` strips code units with values **≤ U+0020**, so it is not equivalent to Unicode-aware whitespace logic.

~~~java
"\u2003".isBlank()            // true: EM SPACE U+2003
"\u2003Hi\u2003".strip()       // "Hi"
"\u2003".trim().isEmpty()     // false
"\u00A0".isBlank()            // false: NBSP U+00A0
"\u00A0Hi\u00A0".strip()       // preserves NBSP
~~~

The literals use Java Unicode escapes for reproducible behavior. **U+00A0 NBSP**, **U+2007 FIGURE SPACE**, and **U+202F NARROW NO-BREAK SPACE** are space separators **not considered whitespace by `Character.isWhitespace`** in Java. Do not claim that `strip()` removes **every** character that the Unicode `White_Space` property might list.

`stripLeading()` and `stripTrailing()` allow stripping only one end. When reading data where whitespace is meaningful (passwords, text editors, CSV quoted fields), **do not strip arbitrarily**. When normalizing display names, establish a clear policy for NBSP, Unicode normalization, and locale, rather than silently turning every string into blank.

### 3.3. An Explicit Null Contract Beats Arbitrary Fallbacks

~~~java
Objects.requireNonNull(input, "input");                // fail fast
String safe = Objects.requireNonNullElse(input, "");    // explicit default
boolean same = Objects.equals(left, right);             // null-safe equality
~~~

- `requireNonNull` is appropriate when **null is a programming bug** and the method must receive a real string.
- `requireNonNullElse` is appropriate when the contract **intentionally allows a default**; the default must not be null.
- `Objects.equals` is useful when two references may be null; note that it **does not** replace `Arrays.equals` for comparing array contents.

Do not convert **null** to empty at every layer if doing so loses the distinction between "not provided" and "provided as empty". For public APIs, define this via Javadoc/validation and clear tests.

## 4. String Indexing: UTF-16 Is Not User-Perceived Character Count

### 4.1. Code Units, Code Points, and Grapheme Clusters

Java `String.length()` returns **the number of UTF-16 code units**. For example:

~~~text
String = "A" + U+1F642 (🙂) + "e" + U+0301 (combining acute) + "B"

UTF-16 code units:
  'A'       = 1
  🙂        = 2 (surrogate pair)
  'e'       = 1
  U+0301    = 1
  'B'       = 1
  total     = 6

Unicode code points: 5
User-perceived graphemes (typically): 4
~~~

Therefore `charAt(1)` of the string above is a **high surrogate**, not a complete emoji; `substring(1,2)` can produce a string containing only **an unpaired surrogate**.

Use:
- `codePointAt(indexUtf16)` when you need the code point at a **UTF-16 index**.
- `codePointCount(0, s.length())` to count code points.
- `offsetByCodePoints(0, n)` to convert a code point position to a UTF-16 offset.
- `s.codePoints()` to iterate over code points.
- `substring(fromUtf16,toUtf16)` once exact **UTF-16 offsets** have been determined.

**Code points are not always graphemes either:** the string `e + U+0301` typically displays as one accented character but consists of 2 code points. Some emoji consist of multiple code points joined by ZWJ. If slicing by user-visible grapheme, use a Unicode grapheme boundary mechanism matching the application's version/data; do not use `substring` or `codePoints` and claim they always slice by glyph.

### 4.2. Slicing by Code Point Without Splitting a Surrogate Pair

~~~java
static String codePointSlice(String value, int from, int to) {
    Objects.requireNonNull(value, "value");
    int length = value.codePointCount(0, value.length());
    Objects.checkFromToIndex(from, to, length);
    int beginUtf16 = value.offsetByCodePoints(0, from);
    int endUtf16 = value.offsetByCodePoints(0, to);
    return value.substring(beginUtf16, endUtf16);
}
~~~

This is an **illustrative snippet** (whose principle is included in the complete program below), not a grapheme segmentation function. For example, `codePointSlice("A🙂B",1,2)` returns the emoji intact; index 1 is a **code-point position**, not a UTF-16 position.

If you need to slice many segments repeatedly from a very long string, calling `codePointCount` and `offsetByCodePoints` repeatedly can incur extra string scans. Optimize after profiling: you can precompute offsets for a stable structure or process once via a code point stream, rather than hand-writing arithmetic on surrogate offsets.

### 4.3. Unicode Normalization for Content Comparison

~~~java
String composed = "\u00E9";     // é: one code point
String decomposed = "e\u0301";  // e + combining acute

composed.equals(decomposed);    // false

Normalizer.normalize(composed, Normalizer.Form.NFC)
    .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFC)); // true
~~~

This is illustrative code requiring `java.text.Normalizer`. `String.equals` compares code units and does not automatically perform canonical normalization. Depending on context, a normalized form (such as **NFC**) helps when comparing accented names/tags. However, normalization **does not replace** locale-aware collation, Unicode confusable detection, or identifier security rules. For passwords/tokens with byte-level specifications, automatic normalization can break the protocol.

## 5. Index Ranges: One Convention, Many APIs

### 5.1. Half-Open [from,to)

In Java, APIs such as `substring(begin,end)`, `Arrays.copyOfRange(a,from,to)`, and `List.subList(from,to)` commonly use **start inclusive, end exclusive**. For an array/string of length `n`:

~~~text
0 <= from <= to <= n

[0,n)      => all n elements
[0,0)      => empty range at the beginning
[n,n)      => empty range at the end
[i,i)      => empty range in the middle of the string/array
[n-1,n)    => exactly the last element
[n,n+1)    => out of bounds
[-1,0)     => negative index
[2,1)      => reversed range
~~~

**An element index differs from a range endpoint.** `charAt(n)` or `a[n]` is invalid, whereas `substring(n,n)` or `Arrays.copyOfRange(a,n,n)` can be valid. This is a common source of off-by-one bugs.

### 5.2. Bounds Checking with Current Objects Methods

Java 11 provides built-in:

~~~java
Objects.checkIndex(index, length);
Objects.checkFromToIndex(fromInclusive, toExclusive, length);
Objects.checkFromIndexSize(offset, count, length);
~~~

- `checkIndex` is valid when `0 <= index < length`.
- `checkFromToIndex` is valid when `0 <= from <= to <= length`.
- `checkFromIndexSize` is valid when `offset >= 0`, `count >= 0`, and mathematically `offset + count <= length`.
- These methods return the index/`from` value when valid, and throw `IndexOutOfBoundsException` when invalid.
- **`checkFromIndexSize` prevents integer overflow**; do not hand-write `if (offset + count > length)` when `offset + count` can overflow `int` into negative values.

For example, when `offset = Integer.MAX_VALUE-3`, `count = 10`, and `length=Integer.MAX_VALUE`, integer addition overflows. `Objects.checkFromIndexSize` still **rejects** this range properly, whereas a naive integer-addition check can fail.

### 5.3. Range (offset,count) Differs from Range [from,to)

I/O or buffer APIs typically take `offset, length`; `substring` APIs take `from,to`. Mixing the two styles leads to bugs:

~~~java
// Wrong if size is an element count:
array = Arrays.copyOfRange(source, offset, size);

// Right once offset/count is validated:
Objects.checkFromIndexSize(offset, size, source.length);
array = Arrays.copyOfRange(source, offset, offset + size);
~~~

After validation, `offset + size <= source.length`, so the addition is safe. With untrusted data, validate **before** allocating the result array; do not let an attacker pick an excessively large offset/length to cause `OutOfMemoryError` or bypass bounds checks.

## 6. Arrays: Exact Copying, Zero-Padding, and Mutability

### 6.1. Arrays.copyOfRange Has a Trap

`Arrays.copyOfRange(original,from,to)` **allows `to > original.length`** in many overloads. It creates a new array of length `to-from` and **pads the missing elements**:

- `int[]`, `byte[]`, `long[]`: padded with **0**.
- `boolean[]`: padded with **false**.
- `char[]`: padded with **U+0000**.
- `Object[]`: padded with **null**.

Example:

~~~java
int[] source = {7, 8};
int[] padded = Arrays.copyOfRange(source, 1, 4);
// padded = [8, 0, 0]
~~~

If a parser treats 2 missing elements as **malformed input**, do not use bare `copyOfRange` and silently accept 0 as real data. Strict wrapper:

~~~java
static int[] copyExact(int[] source, int from, int to) {
    Objects.requireNonNull(source, "source");
    Objects.checkFromToIndex(from, to, source.length);
    return Arrays.copyOfRange(source, from, to);
}
~~~

**`Arrays.copyOfRange(source,source.length,source.length)` is valid** and returns an empty array. Conversely, `from > source.length` fails; `from > to` fails. `Arrays.copyOf` can also pad when increasing `newLength`. The distinction between **bounds-checked slice** and **copy-with-padding** must be stated in the API contract.

### 6.2. System.arraycopy and Overlapping Arrays

~~~java
int[] values = {1, 2, 3, 4};
System.arraycopy(values, 0, values, 1, 3);
// values = [1, 1, 2, 3]
~~~

`System.arraycopy` handles **overlapping** source/destination regions with semantics equivalent to copying through a temporary copy; there is no need to hand-write a left-to-right `for` loop that could overwrite unread data.

Inputs must have non-null source/dest, compatible types, and valid indices/count. For reference arrays, Java still checks type compatibility and can throw `ArrayStoreException` when copying into an incompatible component type; do not swallow the error and leave the destination array partially modified.

### 6.3. ==, equals, mismatch, clone

~~~java
int[] a = {1, 2};
int[] b = {1, 2};

a == b;                 // false: different objects
Arrays.equals(a, b);    // true: equal by value
Arrays.mismatch(a, b);  // -1: no differing index
~~~

`Arrays.mismatch` has been available since Java 9 and remains current; it returns the first differing index, or `-1` if contents match (for arrays of the same type). `Arrays.compare` is useful when lexicographical ordering is needed, but do not use it when only equality is required.

`a.clone()` or `Arrays.copyOf(a,a.length)` creates a new array; for a **primitive array**, values are copied. For **`Object[]`**, the copy is **shallow**: references in both arrays still point to the child objects. For `int[][]`, `clone()` only copies the outer array; nested arrays remain shared. To compare nested-array contents, use `Arrays.deepEquals`, or write deep-cloning logic according to the contract.

### 6.4. Arrays.asList and List.of Are Not the Same

~~~java
String[] backing = {"a", "b"};
List<String> view = Arrays.asList(backing);
view.set(0, "x");       // backing[0] becomes "x"
view.add("c");          // UnsupportedOperationException

List<String> fixed = List.of("a", "b");
fixed.set(0, "x");      // UnsupportedOperationException
List.of((String)null);  // NullPointerException
~~~

This is **illustrative code** with intentional error lines, not meant to run straight in production. `Arrays.asList` returns a **fixed-size list backed by the array**, allowing `set` but not `add/remove`. `List.of` returns an unmodifiable list and **disallows null**. `Arrays.asList(new int[]{1,2})` creates a list with **a single element of type `int[]`**, not a two-element `List<Integer>`.

If you need a list that supports adding/removing, use `new ArrayList<>(Arrays.asList(...))` or create an appropriate collection; do not try to force a fixed-size view to be mutable via a cast.

## 7. Empty Values in Parsers, split, and lines

### 7.1. split Drops Trailing Empty Fields by Default

~~~java
"a,,".split(",");       // ["a"]
"a,,".split(",", -1);   // ["a", "", ""]
~~~

Because `split(regex)` is equivalent to `split(regex,0)`, **trailing empty strings are discarded**. For TSV/CSV-like data where trailing empty fields are valid, use a **negative limit** when you want to keep them. However, `String.split` is **not a full CSV parser**: quoted commas, escaped quotes, and multi-line quoted fields must be handled by a parser with the proper contract.

`split` takes a **regular expression**, not a literal delimiter in all cases. For example, splitting on a dot requires `split("\\.")` in Java source; `split(".")` means the regex dot matching nearly every character.

### 7.2. Java 11's String.lines()

`String.lines()` returns a `Stream<String>` of lines, recognizing line terminators **LF (`\n`)**, **CR (`\r`)**, and **CRLF (`\r\n`)**, and stripping the terminator from each element.

~~~java
"".lines().count();          // 0
"a\n".lines().count();       // 1, no extra empty line added at the end
"\n".lines().count();        // 1, one empty line
"a\r\nb\r".lines().count();  // 2
~~~

`lines()` can be processed lazily, making it suitable for splitting lines without materializing a large array. However, it does **not** preserve the terminators or trailing empty-line artifacts; if exact bytes/line-endings must be preserved, keep the raw string/bytes and define a different parser.

### 7.3. Types of Empty Cases That Should Appear in a Test Matrix

| Input | Check |
| --- | --- |
| `null` | Fail-fast or explicit fallback matching the contract? |
| `""` | Empty string not confused with absent? |
| `" "`, `"\t"`, `"\n"` | Blank yet non-empty? |
| `"\u2003"` | Java whitespace, stripped properly? |
| `"\u00A0"` | NBSP not treated as Java whitespace? |
| `"a,,"` | Trailing empty fields preserved? |
| `"\n"` | One empty line? |
| Zero-element array | `[0,0)` valid, `a[0]` fails? |
| Single-element array | Last element and end-exclusive handled properly? |
| Range `[n,n)` | Empty-at-end valid? |
| Range `[n,n+1)` | Reports error, does not silently pad? |
| Adding very large offset/count | Avoids integer overflow? |
| Emoji, combining marks, Vietnamese | Splits surrogate pair or loses normalization? |

## 8. Standalone Java 11 Program: Testing 12 Groups

The file `StringsArraysRangesLab.java` tests **null/blank**, Unicode, normalization, String ranges, `Objects` checks, array copy/overlap, list mutability, split/lines, and **deterministic seeded** random checks. It uses no JUnit or external libraries so anyone can run it with JDK 11. `check(...)` throws `AssertionError` even without `-ea` enabled.

Exception assertions use `expect(type, Runnable, caseName)`: if **no exception** or **the wrong type** is thrown, the test fails immediately. For random checks, indices are chosen within valid bounds; results are compared against an independent construction, helping catch index bugs without repeating the same algorithm.

### 8.1. Complete File: StringsArraysRangesLab.java

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public final class StringsArraysRangesLab {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static void expect(Class<? extends Throwable> type,
                               Runnable operation, String scenario) {
        try {
            operation.run();
        } catch (Throwable cause) {
            if (type.isInstance(cause)) return;
            throw new AssertionError(scenario + ": expected " + type.getName()
                    + ", got " + cause.getClass().getName(), cause);
        }
        throw new AssertionError(scenario + ": expected " + type.getName());
    }

    private static int[] copyExact(int[] values, int from, int to) {
        Objects.requireNonNull(values, "values");
        Objects.checkFromToIndex(from, to, values.length);
        return Arrays.copyOfRange(values, from, to);
    }

    private static byte[] copyByOffset(byte[] values, int offset, int count) {
        Objects.requireNonNull(values, "values");
        Objects.checkFromIndexSize(offset, count, values.length);
        return Arrays.copyOfRange(values, offset, offset + count);
    }

    private static String codePointSlice(String value, int from, int to) {
        Objects.requireNonNull(value, "value");
        int length = value.codePointCount(0, value.length());
        Objects.checkFromToIndex(from, to, length);
        int startUtf16 = value.offsetByCodePoints(0, from);
        int endUtf16 = value.offsetByCodePoints(0, to);
        return value.substring(startUtf16, endUtf16);
    }

    private static void testNullAndEmpty() {
        String absent = null;
        String empty = "";
        String blank = " \t\n";
        String literal = "null";
        check(absent == null && empty != null && empty.isEmpty(), "null vs empty");
        check(!literal.isEmpty() && !literal.isBlank(), "literal null string");
        check(blank.isBlank() && !blank.isEmpty(), "blank vs empty");
        check(Objects.equals(absent, null) && !Objects.equals(absent, empty),
                "null-safe equality");
        check("fallback".equals(Objects.requireNonNullElse(absent, "fallback")),
                "explicit fallback");
        expect(NullPointerException.class, () -> Objects.requireNonNull(absent),
                "fail-fast null");
        expect(NullPointerException.class, () -> absent.length(), "null access");
        check(new int[0].length == 0 && new String[0].length == 0,
                "zero-length arrays");
        check(!Arrays.equals((int[]) null, new int[0]),
                "null array differs from empty");
        System.out.println("PASS null versus empty and blank contracts");
    }

    private static void testWhitespace() {
        String emSpace = "\u2003";
        String nbSpace = "\u00A0";
        check(emSpace.isBlank() && emSpace.strip().isEmpty(),
                "EM SPACE is Java whitespace");
        check(!nbSpace.isBlank() && nbSpace.strip().equals(nbSpace),
                "no-break space is not Java whitespace");
        check(emSpace.trim().equals(emSpace),
                "trim removes only code units <= U+0020");
        check("\u2003Hi\u2003".strip().equals("Hi"), "Unicode strip");
        check("  Hi  ".stripLeading().equals("Hi  "), "stripLeading");
        check("  Hi  ".stripTrailing().equals("  Hi"), "stripTrailing");
        check(" \t\n".isBlank() && "".isBlank(), "Java 11 isBlank");
        System.out.println("PASS Unicode whitespace and strip boundaries");
    }

    private static void testUnicode() {
        String value = "A\uD83D\uDE42e\u0301B";
        check(value.length() == 6, "UTF-16 code units");
        check(value.codePointCount(0, value.length()) == 5, "code point count");
        check(Character.isHighSurrogate(value.charAt(1)), "high surrogate");
        check(Character.isLowSurrogate(value.charAt(2)), "low surrogate");
        check(value.codePointAt(1) == 0x1F642, "supplementary code point");
        check(value.substring(1, 2).length() == 1,
                "UTF-16 substring may split surrogate pair");
        check(codePointSlice(value, 1, 2).equals("\uD83D\uDE42"),
                "code-point safe emoji slice");
        check(codePointSlice(value, 2, 4).equals("e\u0301"),
                "base plus combining mark");
        check(codePointSlice(value, 0, 0).isEmpty(), "empty code-point slice");
        check(codePointSlice(value, 5, 5).isEmpty(), "end code-point slice");
        expect(IndexOutOfBoundsException.class,
                () -> codePointSlice(value, 0, 6), "invalid code point range");
        System.out.println("PASS UTF-16 code units versus code points");
    }

    private static void testNormalization() {
        String composed = "\u00E9";
        String decomposed = "e\u0301";
        check(!composed.equals(decomposed),
                "canonically equivalent strings can differ");
        check(Normalizer.normalize(composed, Normalizer.Form.NFC).equals(
                Normalizer.normalize(decomposed, Normalizer.Form.NFC)),
                "NFC normalization");
        check(composed.codePointCount(0, composed.length()) == 1
                && decomposed.codePointCount(0, decomposed.length()) == 2,
                "grapheme not always code-point count");
        System.out.println("PASS canonical Unicode normalization");
    }

    private static void testStringRanges() {
        String value = "abc";
        check(value.charAt(0) == 'a' && value.charAt(2) == 'c',
                "valid element indices");
        check(value.substring(0, 3).equals("abc"), "full half-open range");
        check(value.substring(3, 3).isEmpty(), "empty end range");
        check(value.substring(1, 1).isEmpty(), "empty middle range");
        expect(StringIndexOutOfBoundsException.class, () -> value.charAt(3),
                "element index equals length");
        expect(StringIndexOutOfBoundsException.class,
                () -> value.substring(2, 1), "reversed half-open range");
        expect(StringIndexOutOfBoundsException.class,
                () -> value.substring(0, 4), "end exceeds string length");
        System.out.println("PASS half-open String index boundaries");
    }

    private static void testObjectsChecks() {
        check(Objects.checkIndex(2, 3) == 2, "valid element index");
        check(Objects.checkFromToIndex(0, 0, 0) == 0, "empty zero range");
        check(Objects.checkFromToIndex(0, 3, 3) == 0, "full range");
        check(Objects.checkFromIndexSize(2, 1, 3) == 2,
                "valid offset and size");
        check(Objects.checkFromIndexSize(3, 0, 3) == 3,
                "empty slice at end");
        expect(IndexOutOfBoundsException.class,
                () -> Objects.checkIndex(3, 3), "index equals bound");
        expect(IndexOutOfBoundsException.class,
                () -> Objects.checkIndex(-1, 3), "negative index");
        expect(IndexOutOfBoundsException.class,
                () -> Objects.checkFromToIndex(3, 2, 4), "reversed range");
        expect(IndexOutOfBoundsException.class,
                () -> Objects.checkFromIndexSize(3, 1, 3), "past end");
        expect(IndexOutOfBoundsException.class,
                () -> Objects.checkFromIndexSize(
                        Integer.MAX_VALUE - 3, 10, Integer.MAX_VALUE),
                "sum overflow avoided");
        expect(IndexOutOfBoundsException.class,
                () -> Objects.checkFromIndexSize(0, -1, 3), "negative size");
        System.out.println("PASS Objects range checks and overflow safety");
    }

    private static void testArrayRanges() {
        int[] original = {7, 8};
        check(Arrays.equals(copyExact(original, 0, 2), original),
                "exact full array range");
        check(copyExact(original, 2, 2).length == 0, "empty array end slice");
        check(Arrays.equals(copyExact(original, 1, 2), new int[]{8}),
                "single element slice");
        expect(IndexOutOfBoundsException.class,
                () -> copyExact(original, 1, 3),
                "strict caller range rejects overrun");
        check(Arrays.equals(Arrays.copyOfRange(original, 1, 4),
                new int[]{8, 0, 0}), "JDK copyOfRange pads with zeros");
        check(Arrays.equals(copyByOffset(new byte[]{3, 4, 5}, 1, 2),
                new byte[]{4, 5}), "validated offset and length");
        expect(IndexOutOfBoundsException.class,
                () -> copyByOffset(new byte[]{1, 2}, 2, 1),
                "offset plus size out of bounds");
        int[] overlap = {1, 2, 3, 4};
        System.arraycopy(overlap, 0, overlap, 1, 3);
        check(Arrays.equals(overlap, new int[]{1, 1, 2, 3}),
                "System.arraycopy handles overlap");
        int[] copy = original.clone();
        copy[0] = 99;
        check(original[0] == 7, "clone makes independent primitive array");
        check(Arrays.mismatch(new int[]{1, 2}, new int[]{1, 3}) == 1,
                "mismatch first differing index");
        check(Arrays.mismatch(new int[]{1, 2}, new int[]{1, 2}) == -1,
                "mismatch returns -1 for equal arrays");
        System.out.println("PASS array slices, padding, overlap, and mismatch");
    }

    private static void testArrayListViews() {
        String[] backing = {"a", "b"};
        List<String> view = Arrays.asList(backing);
        view.set(0, "x");
        check(backing[0].equals("x"), "Arrays.asList writes through");
        expect(UnsupportedOperationException.class, () -> view.add("c"),
                "Arrays.asList has fixed size");
        List<String> immutable = List.of("a", "b");
        expect(UnsupportedOperationException.class,
                () -> immutable.set(0, "x"), "List.of unmodifiable");
        expect(NullPointerException.class, () -> List.of((String) null),
                "List.of rejects null");
        check(Arrays.asList(new int[]{1, 2}).size() == 1,
                "primitive array is one List element");
        List<String> growable = new ArrayList<>(view);
        growable.add("c");
        check(growable.size() == 3 && view.size() == 2,
                "copy for resizable list");
        System.out.println("PASS fixed-size, unmodifiable, and resizable lists");
    }

    private static void testSplitAndLines() {
        check(Arrays.equals("a,,".split(","), new String[]{"a"}),
                "default split drops trailing empty fields");
        check(Arrays.equals("a,,".split(",", -1),
                new String[]{"a", "", ""}), "negative limit retains empties");
        check("".lines().count() == 0, "empty string has zero lines");
        check("a\n".lines().count() == 1, "terminator adds no extra line");
        check("\n".lines().count() == 1, "one empty terminated line");
        check("a\r\nb\r".lines().count() == 2,
                "CRLF and CR terminators");
        check("ab".repeat(3).equals("ababab"), "Java 11 repeat");
        System.out.println("PASS split, lines, and repeat edge cases");
    }

    private static void testRandomArraySlices() {
        Random random = new Random(20261107L);
        for (int iteration = 0; iteration < 10_000; iteration++) {
            int length = random.nextInt(33);
            int[] source = new int[length];
            for (int i = 0; i < length; i++) source[i] = random.nextInt();
            int from = random.nextInt(length + 1);
            int to = from + random.nextInt(length - from + 1);
            int[] actual = copyExact(source, from, to);
            int[] expected = new int[to - from];
            System.arraycopy(source, from, expected, 0, expected.length);
            check(Arrays.equals(actual, expected),
                    "random array slice iteration " + iteration);
            check(source.length == length, "input not resized");
        }
        System.out.println("PASS 10000 seeded array range cases");
    }

    private static void testRandomUnicodeSlices() {
        int[] alphabet = {'A', '\u1EAF', 0x1F642, 'e', 0x0301, 0x2003, '\n'};
        Random random = new Random(3452026L);
        for (int iteration = 0; iteration < 5_000; iteration++) {
            int count = random.nextInt(19);
            StringBuilder builder = new StringBuilder();
            for (int i = 0; i < count; i++) {
                builder.appendCodePoint(alphabet[random.nextInt(alphabet.length)]);
            }
            String value = builder.toString();
            int from = random.nextInt(count + 1);
            int to = from + random.nextInt(count - from + 1);
            int[] codePoints = value.codePoints().toArray();
            int[] expected = Arrays.copyOfRange(codePoints, from, to);
            String expectedString = new String(expected, 0, expected.length);
            check(codePointSlice(value, from, to).equals(expectedString),
                    "random Unicode slice iteration " + iteration);
        }
        System.out.println("PASS 5000 seeded Unicode range cases");
    }

    private static void testBuilderAndUtf8() {
        StringBuilder builder = new StringBuilder();
        for (int i = 0; i < 1000; i++) builder.append('x');
        check(builder.length() == 1000, "builder length");
        check(builder.toString().equals("x".repeat(1000)),
                "builder and repeat agree");
        String text = "\u00E9\uD83D\uDE42";
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        check(bytes.length == 6 && text.length() == 3,
                "UTF-8 byte count differs from UTF-16 length");
        check(new String(bytes, StandardCharsets.UTF_8).equals(text),
                "explicit UTF-8 roundtrip");
        System.out.println("PASS StringBuilder and UTF-8 roundtrip");
    }

    public static void main(String[] args) {
        testNullAndEmpty();
        testWhitespace();
        testUnicode();
        testNormalization();
        testStringRanges();
        testObjectsChecks();
        testArrayRanges();
        testArrayListViews();
        testSplitAndLines();
        testRandomArraySlices();
        testRandomUnicodeSlices();
        testBuilderAndUtf8();
        System.out.println("ALL STRING ARRAY RANGE TESTS PASSED");
    }
}
~~~


### 8.2. Compiling and Running

With **JDK 11 or later**, save the code in a file named `StringsArraysRangesLab.java`:

~~~bash
javac --release 11 -encoding UTF-8 StringsArraysRangesLab.java
java StringsArraysRangesLab
~~~

**Exact stdout when all assertions PASS:**

~~~text
PASS null versus empty and blank contracts
PASS Unicode whitespace and strip boundaries
PASS UTF-16 code units versus code points
PASS canonical Unicode normalization
PASS half-open String index boundaries
PASS Objects range checks and overflow safety
PASS array slices, padding, overlap, and mismatch
PASS fixed-size, unmodifiable, and resizable lists
PASS split, lines, and repeat edge cases
PASS 10000 seeded array range cases
PASS 5000 seeded Unicode range cases
PASS StringBuilder and UTF-8 roundtrip
ALL STRING ARRAY RANGE TESTS PASSED
~~~

**Why not use unseeded random results per machine?** The two generative tests use `new Random(20261107L)` and `new Random(3452026L)`, so with the same seed they can reproduce the exact same data sequence during debugging. However, **a fixed seed does not prove every input is correct**. Run additional seeds, inputs generated by a fuzzer/property-based framework, and a redacted production bug corpus when applying to a real library.

### 8.3. What Does Each Test Group Verify?

1. **Null/empty/blank:** distinguishes NPE from empty string and blank; `Objects.equals` and `requireNonNullElse` preserve well-defined null semantics.
2. **Unicode whitespace:** checks that `EM SPACE U+2003` is recognized by `isBlank/strip`, `NBSP U+00A0` is not considered Java whitespace, and distinguishes `trim`.
3. **UTF-16:** uses emoji U+1F642 to guarantee 2 code units, checks high/low surrogates, and slices by code point without splitting the emoji.
4. **Normalization:** precomposed `é` and `e + combining acute` are unequal under `String.equals`, yet become equivalent after NFC.
5. **String ranges:** `[0,n)`, `[n,n)`, `[i,i)` are valid; `charAt(n)`, `substring(2,1)`, and `substring(0,n+1)` throw exceptions.
6. **Objects bounds:** verifies boundaries 0, n, negative, reversed, invalid offset+length, and **integer overflow**.
7. **Arrays:** the strict wrapper rejects overrun; bare `copyOfRange` zero-pads; `System.arraycopy` handles overlap; cloned arrays do not share references; `Arrays.mismatch` identifies the first differing index.
8. **Array-backed list:** `Arrays.asList` allows `set` and writes back to the array, but cannot `add`; `List.of` is unmodifiable and rejects null; a primitive array is a single element in a List.
9. **split/lines:** `split(",", -1)` retains trailing blanks; `lines()` does not add a trailing empty line; Java 11 `repeat`.
10. **10,000 random array slices:** compares `copyExact` against `System.arraycopy` on inputs of size 0..32 and valid ranges.
11. **5,000 random Unicode slices:** builds Unicode strings from code points (including Vietnamese diacritics, emoji, combining marks) and compares with `new String(codePointsSubset,0,count)`.
12. **Builder/UTF-8:** `StringBuilder` constructs repeated strings; clearly shows 2 Unicode characters `é🙂` have **3 UTF-16 code units yet 6 UTF-8 bytes** and round-trips with `StandardCharsets.UTF_8`.

### 8.4. Testing Invalid Inputs Must Be "First-Class"

A single valid-input test will miss most bugs. For a `slice(source,from,to)` function, the minimum test table is:

| Case | Expected |
| --- | --- |
| `source = null` | NPE with contract message. |
| `source.length = 0, [0,0)` | Returns zero-length array. |
| `source.length = 0, [0,1)` | IndexOutOfBoundsException. |
| `source.length = 1, [0,1)` | Retains the single element. |
| `source.length = 1, [1,1)` | Returns empty array. |
| `[-1,0)` | Exception. |
| `[1,0)` | Exception. |
| `[0,n+1)` | Exception if contract is strict. |
| `[n,n)` | Valid. |
| `offset=Integer.MAX_VALUE-3,count=10` | Exception before addition causes overflow. |
| Input array after copying | **Not** mutated. |
| Full range `[0,n)` | Result has equal content to original array, yet is a **new object** if copy is called. |

If the application contract **intentionally wants zero-padding** (e.g., preparing a fixed-size binary frame), tests must clearly express that distinction and not use the strict wrapper. **A good API does not always throw an exception; what matters is consistency with its contract.**

## 9. Optimization: Measure First, Preserve Correctness

### 9.1. Do Not Optimize by Arbitrarily Removing Range Validation

A call to `Objects.checkFromToIndex` may look like a few extra lines of code, but it protects the API against bad data, `offset+count` overflow, and unintended padding behavior. In many cases the JIT can inline or eliminate redundant checks when ranges are proven valid; **do not assume** that removing validation makes the program faster without benchmarking the actual workload.

Exception behavior is also part of the contract. Removing bounds checks can turn a clear `IndexOutOfBoundsException` into silently copied/padded data, causing corruption far from its source.

### 9.2. StringBuilder and Allocation

`String` is immutable. Repeatedly concatenating strings with `result += part` in some code paths can create many intermediate strings, though the compiler/JIT also has its own optimizations, especially for concatenation expressions. Do not assume every `+` is slow; for short expressions, `+` is often readable and performs well.

When building a long string in a loop:

~~~java
StringBuilder builder = new StringBuilder();
for (String element : elements) {
    builder.append(element);
}
String result = builder.toString();
~~~

This is an **illustrative snippet**, assuming `elements` already exists; in the runnable program above, the builder is tested against 1,000 characters and `String.repeat`. `StringBuilder` is not thread-safe; do not share the same mutable instance across multiple threads without proper synchronization.

If the approximate size is known, you can use `new StringBuilder(estimatedCapacity)` to reduce resizing, but do not compute capacity using unchecked integer addition. With user-supplied input, limit the element count/total length to prevent memory DoS. `String.repeat(n)` can consume large amounts of memory; also bound `n` when untrusted.

### 9.3. UTF-8 Bytes Are Not String Length

~~~java
String text = "\u00E9\uD83D\uDE42"; // é🙂
int utf16Units = text.length(); // 3
int byteCount = text.getBytes(StandardCharsets.UTF_8).length; // 6
~~~

If a protocol/file/network buffer specifies **byte length**, do not use `String.length()` to allocate buffers, build `Content-Length`, or compute offsets. Encode/decode with an explicit charset (`StandardCharsets.UTF_8`), valid from Java 11 onward. When processing binary data, prefer `byte[]` or `ByteBuffer` with byte offsets, and do not mix byte indices with String UTF-16 indices.

### 9.4. When Should You Use Streams?

`String.codePoints()` and `String.lines()` return streams that help build expressive pipelines. However, if code runs in a hot loop over short inputs, streams/lambdas/boxing can have different overhead compared to loops; Java JIT and escape analysis vary across JDKs. Use **JMH** and real profiling to compare:

- Throughput or latency with production-representative inputs.
- Length distributions: 0, 1, 16, 1 KiB, 1 MiB; plenty of emoji/combining marks.
- Garbage allocation rate, GC pressure, peak heap.
- Warm-up, forks, isolation, Blackhole, OS/JVM flags, thread counts.
- Run on the same JDK version/vendor and the same GC when comparing microbenchmarks.

**Do not** put `System.nanoTime()` around a single `substring()` call and use a single nanosecond number as proof. The JVM has JIT warm-up, dead-code elimination, constant folding, GC, and scheduler noise. This lesson verifies **correctness** with runnable tests; performance must be measured separately with a harness designed for that goal.

### 9.5. Do Not Create or Copy Arrays Unnecessarily

Every `Arrays.copyOfRange` allocates a **new array**. When high throughput is needed, it is sometimes better to pass a tuple `(array,offset,length)` or `ByteBuffer.slice()` instead of copying. However, a slice/view **shares memory** with the original data, creating issues:
- The caller might mutate the backing array after passing it.
- Another thread might observe the data changing.
- Holding a view referencing a large backing array increases memory retention.
- Slice indexing depends on position/limit/offset semantics that differ from `String`.

Decide **copy vs view** using ownership/immutability contracts and allocation rate measurements. **Do not** skip copying and accidentally introduce data races or leak private data from a reused buffer region.

### 9.6. JFR and Memory Profiling

When suspecting that String/array operations increase GC:
- Inspect JFR allocation events, GC statistics, and profiler CPU flamegraphs.
- Observe application p95/p99 latency, not just the time per copy operation.
- Track allocation rate, object sizes, instance counts, retention, and GC pauses.
- Separate the cost of UTF-8 encode/decode, normalization, regex, arraycopy, and data structure overhead.
- Test under realistic workloads, not just small ASCII strings.
- Do not infer from a single run that Unicode algorithms are always slower than regex, or that loops are always faster than streams.

## 10. Common Pitfalls and How to Fix Them

| Pitfall | Why It Is Wrong | Fix |
| --- | --- | --- |
| Calling `s.isEmpty()` when `s == null` | NPE | Fail-fast or explicit nullable contract. |
| Using `isEmpty()` to reject whitespace-only strings | `"   "` is not empty | `isBlank()` if Java whitespace is the intended meaning. |
| Trusting `strip()` to remove NBSP | NBSP is not Java `isWhitespace` | Define a separate normalization policy. |
| Using `trim()` to handle all Unicode whitespace | `trim` only strips code units ≤ U+0020 | `strip` if appropriate, plus Unicode tests. |
| Equating `null` with `""` everywhere | Loses absent vs provided-empty signal | Define the contract and test both. |
| Using `String.length()` as grapheme count | Counts UTF-16 units | Use code points or an appropriate grapheme boundary API. |
| `substring` slicing in the middle of an emoji | Slices by UTF-16 code unit | Convert from code-point index with `offsetByCodePoints`. |
| Treating code point = glyph | Combining marks/ZWJ sequences | Use a grapheme cluster segmenter when UI requires it. |
| Comparing `é` and `e + combining acute` with `equals` and concluding they always differ | Canonical forms differ | Normalize NFC/NFD per contract. |
| Accessing `a[a.length]` | Valid indices are only `0..n-1` | `Objects.checkIndex`. |
| Rejecting `substring(n,n)` even though it is a valid empty range | Confusing element index with exclusive endpoint | Check with `checkFromToIndex`. |
| Treating `Arrays.copyOfRange(a,0,n+1)` as a strict slice | API may pad | Strict wrapper checks bounds first. |
| Using `offset+count <= length` without overflow check | Int can wrap | `Objects.checkFromIndexSize`. |
| Forgetting to check negative size | Invalid range | Validate before allocate/copy. |
| Manually copying overlap with a forward `for` loop | Overwrites unread elements | `System.arraycopy`. |
| Comparing `int[]` with `==` or `Objects.equals` | Compares references | `Arrays.equals` / `mismatch`. |
| Cloning only outer `int[][]` | Nested arrays remain shared | Proper deep copy, verify ownership. |
| Using `Arrays.asList` then `add` | Fixed-size view | `new ArrayList<>(view)`. |
| Using `List.of` with null | `List.of` throws NPE | Exclude null or choose a structure with a clear contract. |
| Expecting `Arrays.asList(intArray)` to yield `List<Integer>` | Primitive array is a single element | Intentional boxing. |
| `split(",")` losing trailing empty columns | Default limit 0 drops trailing empties | `split(",",-1)`; real CSV needs a dedicated parser. |
| `String.lines()` losing line separators | Returns line content without separator | Keep original text when exact round-trip is needed. |
| Using `String.length()` as UTF-8 byte size | Byte count differs from UTF-16 length | `getBytes(UTF_8).length`. |
| Concluding performance from a single `nanoTime()` | JIT/GC/noise/DCE | JMH and production profiling. |
| Skipping empty arrays in fuzzing | Misses `[0,0)` boundary bugs | Random lengths including 0 and explicit edge tests. |
| Unseeded random tests | Hard to reproduce failures | Log/save seed, shrink failing case. |

## 11. Practice Exercises

**Exercise 1 — Strict string slice:** Write `strictSubstring(s,from,to)` accepting a non-null `String` and **UTF-16 offsets**, rejecting `from<0`, `to<from`, `to>length`. Compare tests with `substring`, and when the input contains surrogate pairs, clearly document that the API **can split between code points**.

**Exercise 2 — Unicode-safe masking:** Given a String with supplementary emoji and combining marks, replace code points in range `[from,to)` with `*` without splitting surrogates. Write tests for 0-length, 1 code point, end-of-string, and invalid bounds. If displayed to users, extend the requirement to be grapheme-aware, since code-point masking can still separate a base character from its combining mark.

**Exercise 3 — Strict byte-frame reader:** Read `byte[] bytes` with `offset,size`, requiring `0 <= offset <= length` and `size <= length-offset`. Test overflow with `Integer.MAX_VALUE`, negative size, and 0-length buffers; compare `System.arraycopy` with `Arrays.copyOfRange` after validation.

**Exercise 4 — Empty fields:** Split `"id,,active,"` into exactly 4 columns; compare `split(",")` and `split(",",-1)`. Add a case with a quoted comma to explain why `String.split` is insufficient for production CSV.

**Exercise 5 — Mutability:** Create `String[] a`, `List<String> view = Arrays.asList(a)`, and modify elements through both the view and the array. Then copy via `new ArrayList<>(view)`; verify they are independent when changing size. Test `List.of(null)` with `expect`.

**Exercise 6 — Performance measurement:** Compare `StringBuilder` against concatenation in a loop at various lengths using **JMH**, with proper warm-up/forks and data not subject to constant folding; report both time/op and allocation bytes/op, explaining the results by JDK.

**Exercise 7 — Random properties:** Use a seeded generator to produce 50,000 arrays of sizes 0..128 and valid ranges. Invariants:
- `copy.length == to - from`.
- Every `copy[i] == source[from+i]`.
- `source` is not mutated.
- `copyExact(source,n,n)` returns empty.
- Invalid ranges always throw `IndexOutOfBoundsException`, never zero-padding.

## 12. Self-Assessment Questions

**1.** How do `null` and `""` differ? — `null` has no object; `""` is a String with UTF-16 length 0.

**2.** `" ".isEmpty()` and `" ".isBlank()`? — `false` and `true`.

**3.** `"\u00A0".isBlank()` in Java 11? — `false`; NBSP is not considered whitespace by `Character.isWhitespace`.

**4.** Why is `"A🙂B".length()` equal to 4? — A supplementary emoji occupies 2 UTF-16 code units.

**5.** Is `String.codePointCount` equal to the number of visible characters? — Not always; combining marks and ZWJ sequences can have multiple code points in one grapheme.

**6.** Is `substring(3,3)` valid on `"abc"`? — Yes, an empty range at the end.

**7.** Is `charAt(3)` valid on `"abc"`? — No, valid element indices lie in `[0,3)`.

**8.** What does `Arrays.copyOfRange(new int[]{7,8},1,4)` return? — `[8,0,0]`, automatically zero-padded.

**9.** How do you create a strict slice without padding? — `Objects.checkFromToIndex(from,to,a.length)` before `Arrays.copyOfRange`.

**10.** Why not manually use `offset+size` for bounds checking? — `int` addition can overflow. `Objects.checkFromIndexSize` is safe and expresses the contract clearly.

**11.** Does `System.arraycopy` handle overlap within the same array? — Yes.

**12.** How do `Arrays.equals(a,b)` and `a==b` differ? — Comparing array contents versus comparing object identity.

**13.** What is `Arrays.asList(new int[]{1,2}).size()`? — 1, because the single element is an `int[]`.

**14.** Does `List.of(null)` accept null? — No, it throws NPE.

**15.** How does `"a,,".split(",")` differ from `split(",",-1)`? — The default drops trailing empty fields; `-1` retains all 3.

**16.** What is `"a\n".lines().count()`? — 1, without adding a trailing empty line.

**17.** What are `length()` and UTF-8 bytes of `é🙂`? — 3 UTF-16 units and 6 UTF-8 bytes.

**18.** Why is a seed needed for random testing? — To reproduce the exact failing case and debug more easily; multiple seeds/corpora are still needed.

**19.** Is `StringBuilder` always faster than `+`? — No absolute claim can be made; real workloads must be benchmarked with JMH/GC allocation measurement.

**20.** When may empty be returned instead of throwing an error? — When **the API contract explicitly states** empty is a valid result; never silently turn malformed data into empty.

## 13. Pre-Merge Checklist

- [ ] Clearly define nullable, non-null, blank, and empty contracts.
- [ ] Use `isBlank/strip` according to `Character.isWhitespace`; check NBSP if inputs contain special Unicode.
- [ ] Do not use `String.length()` as grapheme count or byte length.
- [ ] Include supplementary emoji, combining marks, and normalization cases when processing Vietnamese names/strings.
- [ ] Use `[from,to)` consistently; allow `[n,n)` when the contract states empty slices are valid.
- [ ] Use `Objects.checkIndex/checkFromToIndex/checkFromIndexSize`, avoiding int overflow.
- [ ] Know `copyOfRange` zero/null-pads past the end; never silently accept malformed input.
- [ ] Verify `System.arraycopy` overlap and array mutability/copy semantics.
- [ ] Compare array contents with `Arrays.equals`/`deepEquals` at the appropriate dimension.
- [ ] Verify `Arrays.asList` fixed-size backed view and `List.of` unmodifiable/no-null behavior.
- [ ] For trailing empty fields, use `split(regex,-1)` or a proper parser for the data format.
- [ ] Write unit tests for null, empty, one element, start/end, negative, reversed, out-of-bounds, and overflow.
- [ ] Use reproducible seeded randomized/property tests compared against an independent oracle.
- [ ] When optimizing, use JMH/JFR/GC profilers rather than trading correctness for intuitive microbenchmarks.
- [ ] Actually test with `javac --release 11`, running all 12 groups to PASS and all-tests PASS.
- [ ] For Java 11 baseline products, also run the suite on a **JDK 11 runtime** alongside newer JDKs.

## 14. Official, Currently Applicable References

1. [Java SE 11 String API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html) — `length`, `isBlank`, `strip`, `lines`, `substring`, `repeat`, `codePoints`, and `split`.
2. [Java SE 26 String API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html) — comparison with current APIs.
3. [Java SE 11 Character API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Character.html) — `isWhitespace`, surrogate pairs, code points.
4. [Java SE 11 Objects API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Objects.html) — `checkIndex`, `checkFromToIndex`, `checkFromIndexSize`, `requireNonNullElse`.
5. [Java SE 11 Arrays API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Arrays.html) — `copyOfRange` padding, `equals`, `mismatch`, and `asList`.
6. [Java SE 11 System.arraycopy API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int)).
7. [Java SE 11 Normalizer API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/text/Normalizer.html) — NFC/NFD.
8. [Java SE 11 StandardCharsets API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html) — UTF-8 encoding.
9. [Java SE 11 List API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/List.html) — `List.of`.
10. [Java SE 11 Random API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Random.html) — deterministic seeded tests.
11. [OpenJDK JMH project](https://openjdk.org/projects/code-tools/jmh/) — modern JVM microbenchmarking methodology.
12. [Java SE 26 Arrays API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html) — comparison of current slicing and mismatch behavior.
