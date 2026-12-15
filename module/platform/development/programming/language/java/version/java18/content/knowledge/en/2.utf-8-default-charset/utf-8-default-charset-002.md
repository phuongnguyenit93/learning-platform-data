# Distinguishing Bytes, Characters, Code Points, and Code Units When Reading or Writing Vietnamese and Emojis

## 1. One String, Many Ways to Count

When processing Unicode text in Java, the question **“How many characters long is this string?”** can have several right answers depending on what is being measured. This is especially apparent with Vietnamese diacritics and emojis.

For example, the emoji `👩‍💻` usually looks like **a single symbol** on screen, yet it consists of **three Unicode code points**, is represented by **five UTF-16 code units** in the `String` API, and occupies **11 bytes** when encoded in UTF-8.

Within the scope of Java 18 and modern JDKs:

- **Byte:** an 8-bit unit of data in a file, network stream, or `byte[]` array. The byte count depends on the charset used for encoding.
- **Code unit:** a unit of a Unicode encoding form. For `String` in Java, indices and `char` represent **UTF-16 code units, each 16 bits wide**.
- **Code point:** a Unicode code position, usually denoted `U+...`. A valid Unicode code point outside the BMP is represented by **two UTF-16 code units**; in UTF-8 it may require **four bytes**.
- **User-perceived character:** usually understood as a **grapheme cluster**: a group of code points treated as a single unit when humans read or edit text. A grapheme cluster can comprise multiple code points and is not guaranteed to be rendered as exactly one glyph in every font or terminal.

The term “character” also appears in many documents to refer to a single `char` or a single code point, so business requirements must explicitly state the *counting unit*.

### Representation Layers Diagram

```text
One user-perceived cluster:         👩‍💻          (1 grapheme cluster)
Unicode code points:               U+1F469  U+200D  U+1F4BB
                                      │        │        │
UTF-16 code units in String:       2 units   1 unit   2 units = 5
UTF-8 bytes when writing/sending:  4 bytes   3 bytes  4 bytes = 11
```

Both **UTF-8** and **UTF-16** represent the same Unicode content, but their unit counts and boundaries differ. The UTF-8 by default rule from **JEP 400** (since JDK 18) does not change `String.length()` to count bytes or code points.

## 2. Comparison Table for Vietnamese and Emojis

Assume the strings below contain valid Unicode, are encoded in UTF-8, and are segmented according to *extended grapheme cluster* rules.

| Value | Unicode code points | UTF-8 bytes | UTF-16 code units (`length()`) | Code points | Grapheme clusters |
| --- | --- | ---: | ---: | ---: | ---: |
| `A` | `U+0041` | 1 | 1 | 1 | 1 |
| `ắ` (precomposed form, NFC) | `U+1EAF` | 3 | 1 | 1 | 1 |
| `a\u0306\u0301` (`a` + breve + acute, decomposed form) | `U+0061 U+0306 U+0301` | 5 | 3 | 3 | 1 |
| `🙂` | `U+1F642` | 4 | 2 | 1 | 1 |
| `👩‍💻` | `U+1F469 U+200D U+1F4BB` | 11 | 5 | 3 | 1 |
| `🇻🇳` | `U+1F1FB U+1F1F3` | 8 | 4 | 2 | 1 |

**Common points of confusion:**

1. The letter **`ắ`** can have two canonically equivalent Unicode representations: one precomposed code point `U+1EAF` or three code points `U+0061 U+0306 U+0301`. The two strings may look identical, but their byte counts, code unit counts, and raw `String.equals()` results differ.
2. The emoji **`🙂`** is a supplementary code point outside the BMP (`U+1F642`), so in UTF-16 it occupies **two** `char` values (a *surrogate pair*).
3. The emoji **`👩‍💻`** contains a **zero-width joiner — ZWJ (`U+200D`)** between two emojis. Counting code points yields three, whereas under standard grapheme segmentation the whole sequence is one unit.
4. The flag **`🇻🇳`** consists of two *regional indicator* code points. Counting code points yields two, while the grapheme cluster count is usually one; visual rendering also depends on the font and environment.

**Note on Vietnamese diacritics:** `\u0306` is *combining breve*, and `\u0301` is *combining acute accent*. Because these are combining marks, they should not be treated as standalone “letters” when handling a user-perceived unit.

## 3. Bytes: Actual Data When Reading Files and Exchanging Over a Network

Whenever a string crosses an I/O boundary, the application must know which **charset** is used to convert `String` to `byte[]` and vice versa.

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

String text = "ắ🙂";

byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
System.out.println(utf8.length);           // 7 bytes = 3 + 4
System.out.println(HexFormat.of().formatHex(utf8));
// e1baaff09f9982

String decoded = new String(utf8, StandardCharsets.UTF_8);
System.out.println(text.equals(decoded));   // true
```

In this example, `ắ` is encoded as `E1 BA AF`, and `🙂` is encoded as `F0 9F 99 82`. Concatenating these groups produces seven bytes. Seven is **neither** the number of visible characters **nor** the value of `String.length()` (which is three here).

In Java, `byte` is a signed type ranging from `-128` to `127`. When displaying hex as unsigned byte values, you can use `Byte.toUnsignedInt(b)` or `b & 0xFF`.

### Why Must You Never Truncate Bytes at an Arbitrary Position?

Suppose you need to limit data sent over an API to **at most 6 UTF-8 bytes**. The string `"ắ🙂"` is seven bytes long. If you take only the first six bytes, you cut off the final byte of the `🙂` emoji and end up with an **invalid** UTF-8 sequence.

Byte-limit checks must be evaluated on the **encoded data**. If you need to truncate content to fit within a limit, iterate by code point or grapheme cluster and re-test the encoded size incrementally; never slice in the middle of a multi-byte UTF-8 sequence.

## 4. Code Units: `char` and `String.length()` in Java

The `String` API has UTF-16 semantics: **`length()` returns the number of UTF-16 code units**, `charAt(index)` returns the code unit at that index, and the indices used by `substring()`, `indexOf()`, and `offsetByCodePoints()` are also based on `char` positions.

This is the active API contract even though the JVM may use an optimized internal storage format. You should not infer internal memory layout solely from `length()`.

```java
String emoji = "🙂";

System.out.println(emoji.length());                    // 2
System.out.println(Character.isHighSurrogate(
        emoji.charAt(0)));                             // true
System.out.println(Character.isLowSurrogate(
        emoji.charAt(1)));                             // true
System.out.printf("U+%X%n", emoji.codePointAt(0));      // U+1F642
System.out.println(emoji.codePointCount(0, emoji.length())); // 1
```

UTF-16 uses a *surrogate pair* consisting of:

- **High surrogate:** values from `U+D800` to `U+DBFF`.
- **Low surrogate:** values from `U+DC00` to `U+DFFF`.

Therefore, a single `char` is **not guaranteed** to hold a complete Unicode code point. This is why you should not use a `for (int i = 0; i < s.length(); i++)` loop with `charAt(i)` when your goal is to iterate over code points.

A similar hazard occurs when slicing strings:

```java
String emoji = "🙂";
String invalidPiece = emoji.substring(0, 1);
// invalidPiece contains only a high surrogate and is no longer a valid
// UTF-16 representation of the original emoji. Do not use it to store/send text.
```

`substring(0, 1)` is completely valid in terms of Java indexing, but the result contains an **unpaired surrogate**. If later encoded to UTF-8, the encoder must handle the malformed UTF-16 unit according to its error/replacement policy; the original emoji cannot be recovered from that slice.

## 5. Code Points: Iterating Over Each Unicode Value

For valid Unicode, `String.codePoints()`, `String.codePointAt()`, and `String.codePointCount()` let you work at the code point level.

Example iterating over a string containing Vietnamese text and an emoji:

```java
String text = "ắ🙂";

text.codePoints().forEach(cp ->
        System.out.printf("U+%04X%n", cp)
);
// U+1EAF
// U+1F642
```

If you also need to track positions within the `String` (in UTF-16 units), advance the index by the exact number of code units for each code point:

```java
String text = "ắ🙂";

for (int i = 0; i < text.length(); ) {
    int cp = text.codePointAt(i);
    System.out.printf("index=%d, codePoint=U+%X%n", i, cp);
    i += Character.charCount(cp);
}
// index=0, codePoint=U+1EAF
// index=1, codePoint=U+1F642
```

`Character.charCount(cp)` returns `1` or `2` depending on the code point. To extract the **first code point**, you can use `offsetByCodePoints`:

```java
String text = "🙂ắ";
int end = text.offsetByCodePoints(0, 1); // 2 UTF-16 code units
String firstCodePoint = text.substring(0, end);
System.out.println(firstCodePoint);      // 🙂
```

Be sure to distinguish: this extracts **one code point**, which is not necessarily **one user-perceived character**. For `"👩‍💻"`, the first code point is only `👩`; the full cluster also requires ZWJ and `💻`.

Technically, a Java `String` can contain an unpaired surrogate. In that case, `codePoints()` still returns that surrogate value as an individual element, which does not mean the content has become a valid sequence of Unicode scalar values. When working with untrusted data sources, validate and handle invalid encodings at the input boundary.

## 6. Grapheme Clusters: The Unit Closest to “One Character” on Screen

Unicode defines text segmentation rules to group related code points into *extended grapheme clusters* (Unicode Standard Annex #29). This concept is more appropriate than `length()` or `codePointCount()` when handling cursor movement, deleting a visible character, or enforcing user-facing input limits.

Java supports the regex pattern **`\X`** to match a Unicode extended grapheme cluster and **`\b{g}`** for cluster boundaries. In a Java string literal, the regex must be written `"\\X"` because the backslash must be escaped:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

Pattern clusterPattern = Pattern.compile("\\X");
String text = "a\u0306\u0301👩‍💻";

Matcher matcher = clusterPattern.matcher(text);
while (matcher.find()) {
    System.out.println("Cluster: [" + matcher.group() + "]");
}
// Cluster: [ắ]    (usually displays like ắ; the data may still be decomposed)
// Cluster: [👩‍💻]
```

You can count the clusters using:

```java
long graphemeCount = Pattern.compile("\\X")
        .matcher("a\u0306\u0301👩‍💻")
        .results()
        .count();
System.out.println(graphemeCount); // 2
```

**Do not equate a grapheme cluster with a glyph:** how a font renders a cluster can vary. For example, some environments without ZWJ emoji support may render the symbols separately even though the text still forms one grapheme cluster under segmentation rules.

Unicode rules and version data bundled with the JDK can be updated across releases. For products that require exact, consistent Unicode segmentation across multiple platforms or versions, test your actual set of languages and emojis against the Unicode standard version targeted by the product.

## 7. Two Identical-Looking Strings May Not Have the Same Bytes

Vietnamese commonly encounters **precomposed letters** and **decomposed letters with combining marks**. They can be canonically equivalent under Unicode while differing in code units.

```java
import java.text.Normalizer;
import java.nio.charset.StandardCharsets;

String composed = "ắ";              // U+1EAF
String decomposed = "a\u0306\u0301"; // U+0061 U+0306 U+0301

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.length());           // 1
System.out.println(decomposed.length());         // 3

System.out.println(composed.getBytes(StandardCharsets.UTF_8).length);
// 3
System.out.println(decomposed.getBytes(StandardCharsets.UTF_8).length);
// 5

String normalized = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);
System.out.println(composed.equals(normalized)); // true
```

`Normalizer.Form.NFC` converts text into canonically composed form wherever possible, which is suitable when the data contract specifies NFC. `Normalizer.Form.NFD` converts text into canonically decomposed form. Normalization is not a substitute for specifying a charset: **a charset determines how bytes represent Unicode; normalization determines how content is represented as a sequence of code points**.

Do not normalize data indiscriminately everywhere if there are requirements to preserve exact bytes, digital signatures, or protocols based on the original string. Before comparing, searching, or storing text, establish a normalization policy suited to the business requirements.

## 8. Practical Program Measuring All Four Units

The following example runs on Java 18+ and modern JDKs. It uses `StandardCharsets.UTF_8` to obtain the byte count, `String` APIs for code units and code points, and the `\X` regex to measure extended grapheme clusters.

```java
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

public class UnicodeUnitsDemo {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");

    static void inspect(String label, String value) {
        int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
        int utf16Units = value.length();
        int codePoints = value.codePointCount(0, value.length());
        long clusters = GRAPHEME.matcher(value).results().count();

        String codes = value.codePoints()
                .mapToObj(cp -> String.format("U+%04X", cp))
                .collect(Collectors.joining(" "));

        System.out.printf(
                "%-16s bytes=%d units=%d points=%d clusters=%d (%s)%n",
                label, utf8Bytes, utf16Units, codePoints, clusters, codes);
    }

    public static void main(String[] args) {
        inspect("ASCII", "A");
        inspect("a dau NFC", "ắ");
        inspect("a + 2 dau", "a\u0306\u0301");
        inspect("smiley", "🙂");
        inspect("emoji ZWJ", "👩‍💻");
        inspect("co Viet Nam", "🇻🇳");
    }
}
```

Save the source file in UTF-8, compile, and run:

```bash
javac -encoding UTF-8 UnicodeUnitsDemo.java
java UnicodeUnitsDemo
```

Expected numbers (ignoring alignment padding differences):

```text
ASCII            bytes=1 units=1 points=1 clusters=1 (U+0041)
a dau NFC        bytes=3 units=1 points=1 clusters=1 (U+1EAF)
a + 2 dau        bytes=5 units=3 points=3 clusters=1 (U+0061 U+0306 U+0301)
smiley           bytes=4 units=2 points=1 clusters=1 (U+1F642)
emoji ZWJ        bytes=11 units=5 points=3 clusters=1 (U+1F469 U+200D U+1F4BB)
co Viet Nam      bytes=8 units=4 points=2 clusters=1 (U+1F1FB U+1F1F3)
```

The program verifies the core point: **the same string yields different counts under each measurement unit**. If the terminal lacks emoji font support, visual rendering may differ, while the data measurements still come from the APIs and Unicode content.

## 9. Reading/Writing Vietnamese Files in the Context of JEP 400

**JEP 400** makes UTF-8 the default charset for Java SE APIs that depend on `Charset.defaultCharset()` starting in JDK 18. This makes Java code less dependent on the operating system and locale, but it **does not change** the UTF-16 code unit meaning of `String.length()`. The startup compatibility setting `-Dfile.encoding=COMPAT` can also cause the default charset to differ from UTF-8 depending on the environment.

When a file format or protocol is specified as UTF-8, state the charset explicitly so the data contract can be verified:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class VietnameseUtf8File {
    public static void main(String[] args) throws Exception {
        String original = "Tiếng Việt 🇻🇳 👩‍💻";
        Path file = Path.of("vietnamese-utf8.txt");

        // Write and read UTF-8 explicitly, regardless of the default charset.
        Files.writeString(file, original, StandardCharsets.UTF_8);
        String loaded = Files.readString(file, StandardCharsets.UTF_8);

        System.out.println(original.equals(loaded)); // true
        System.out.println(
                Files.size(file) == original.getBytes(
                        StandardCharsets.UTF_8).length); // true
    }
}
```

When comparing results:

- `Files.size(file)` is the **actual number of bytes in the file** (here the file is overwritten with UTF-8 text, adding no extra bytes beyond the string).
- `loaded.length()` is the **number of UTF-16 code units**.
- `loaded.codePointCount(0, loaded.length())` is the **number of code points** according to the Java API.
- `Pattern.compile("\\X").matcher(loaded).results().count()` is the **number of extended grapheme clusters**.

`Files.readString(path)` and `Files.writeString(path, text)` already used UTF-8 when no charset was passed; this is not new behavior specific to JEP 400. Passing `StandardCharsets.UTF_8` is still recommended when you want to make the data format explicit.

**When the original data is not UTF-8:** choose the source file's actual charset when reading. Legacy data cannot be fixed merely by upgrading the JDK or forcing a `String` into UTF-8. For malformed UTF-8 byte sequences (for example, truncated in the middle of an emoji), `Files.readString` can throw a read/decoding exception; detect and handle it per application requirements instead of silently treating invalid bytes as valid characters.

## 10. Choosing the Right Measurement for Each Requirement

| Requirement | Appropriate unit | How to implement in Java |
| --- | --- | --- |
| Limit a payload/file to 1024 UTF-8 bytes | **Bytes** | `text.getBytes(StandardCharsets.UTF_8).length` or count bytes while writing |
| Compute indices for `substring`, `charAt`, offset-based `String` APIs | **UTF-16 code units** | `text.length()`, `charAt()`; preserve surrogate boundaries |
| Inspect individual Unicode code points or convert a code point to characters | **Code points** | `codePoints()`, `codePointAt()`, `Character.toChars()` |
| Count or delete each “visible character” in an input field | **Grapheme clusters** | `Pattern.compile("\\X")`, test against real emoji/language sets |
| Compare Vietnamese text that may contain combining marks | **Normalization** before comparison when required by contract | `Normalizer.normalize(text, Normalizer.Form.NFC)` |

If an API design accepts a field named `maxCharacters`, you must define whether “characters” means **code points**, **grapheme clusters**, or **UTF-16 code units**. You cannot assume that these three counts are always equal.

### Common Mistakes to Avoid

1. **Equating `String.length()` with the number of UTF-8 bytes:** only true for simple data such as ASCII characters.
2. **Equating `char` with an emoji:** supplementary emojis outside the BMP require two `char`s.
3. **Calling `substring()` at an arbitrary index:** can split a surrogate pair or slice through a combining-mark/ZWJ sequence.
4. **Counting code points and claiming that is the visible character count:** letters with combining marks and combined emojis can consist of multiple code points in one grapheme cluster.
5. **Assuming JEP 400 normalizes all strings:** JEP 400 only sets the default charset for relevant APIs; Unicode normalization is a separate concern.
6. **Confusing terminal rendering with underlying data:** a terminal lacking font/emoji support may render differently even when bytes, code points, and the Java string are completely correct.

## 11. Practice Exercises

**Exercise 1.** For the string `"🙂a"`, determine the number of UTF-8 bytes, `length()`, and the number of code points.

*Answer:* `4 + 1 = 5` bytes, `2 + 1 = 3` UTF-16 code units, and `1 + 1 = 2` code points. There are two grapheme clusters.

**Exercise 2.** Two users both enter the letter `ắ`. One source returns `"\u1EAF"`; another returns `"a\u0306\u0301"`. Can they be compared directly with `equals()`?

*Answer:* The two representations look alike, but raw `equals()` returns `false`. If business logic requires canonically equivalent comparison, normalize both strings to `Normalizer.Form.NFC` before comparing.

**Exercise 3.** An API allows at most 4 UTF-8 bytes. Does `"🙂"` fit? What about `"🙂A"`? Can you shrink the second string to four bytes by slicing the byte array at index 4?

*Answer:* `"🙂"` fits in exactly four bytes; `"🙂A"` is five bytes and exceeds the limit. To shorten it, remove `A` or truncate along an appropriate Unicode boundary; do not slice a byte sequence arbitrarily. For this particular string, the first **four** bytes happen to form the complete valid emoji, but that is only because index 4 happens to fall on an encoding boundary, not because slicing at byte index 4 is generally safe.

**Exercise 4.** An input field needs a limit of 20 “characters” in the sense that a user can delete each emoji cluster and accented letter one by one. Is `text.length() <= 20` appropriate?

*Answer:* No, if each grapheme cluster counts as one character. Define the counting policy based on extended grapheme clusters (e.g., the `\X` regex), test with combining marks, flags, and ZWJ emojis, and also enforce a separate byte limit if the backend has a payload restriction.

## 12. Conclusion

- **Bytes** answer how much space encoded data takes in a file or network packet.
- **UTF-16 code units** answer questions about `String` indices and `length()` in Java.
- **Code points** answer questions about individual Unicode code positions.
- **Grapheme clusters** are usually closest to a user-perceived “character.”

Since Java 18, JEP 400 provides a consistent **UTF-8 default charset** across typical JVM environments. When reading and writing Vietnamese text and emojis, explicitly specify UTF-8 at I/O boundaries and choose the right unit of measurement for each requirement. This knowledge remains applicable on modern JDKs and does not rely on deprecated APIs.

### References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 27 — String: UTF-16 code units, codePointAt, codePointCount, and codePoints](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html).
- [Oracle Java SE 27 — Character: Unicode code points and UTF-16](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html).
- [Oracle Java SE 27 — Pattern: \X and \b{g} constructs](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Pattern.html).
- [Oracle Java SE 27 — Normalizer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Normalizer.html).
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://unicode.org/reports/tr29/).
- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://unicode.org/reports/tr15/).
