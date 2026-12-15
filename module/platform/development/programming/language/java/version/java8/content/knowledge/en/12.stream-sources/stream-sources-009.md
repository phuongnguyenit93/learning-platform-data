# CharSequence.chars() and codePoints() — Creating Unicode-Correct IntStreams

## Learning Objectives

In Java 8, the **CharSequence** interface added two methods to create an **IntStream** source directly from a character sequence:

- **chars()**: creates a stream of **UTF-16 code units** (**char** values, each zero-extended to **int**).
- **codePoints()**: creates a stream of **Unicode code points** by combining **valid surrogate pairs** into a single int value.

These two streams produce identical results on ASCII text, yet differ for characters outside the **Basic Multilingual Plane (BMP)**, such as many emojis and certain rare scripts. That difference directly affects **character counting**, letter/digit filtering, string processing, and building Unicode-safe text.

After this lesson, you will know:

1. How CharSequence relates to String, StringBuilder, and StringBuffer.
2. Why **String.length()** counts UTF-16 units rather than always counting Unicode code points or user-perceived characters.
3. How to use **chars()**, **codePoints()**, **IntStream**, **Character**, and **StringBuilder.appendCodePoint(...)**.
4. How to detect and handle paired surrogates or **unpaired surrogates**.
5. How to distinguish **code point**, **code unit**, **grapheme cluster**, and **UTF-8 byte**.
6. How to process Unicode data from a **mutable** CharSequence without relying on undefined results.
7. Common mistakes when casting int to char, converting a code point to String, or using Character.isLetter / isDigit.

These APIs come from Java 8 and **are still used in modern Java**, including JDK 17, 21, and newer versions. All standalone programs in this lesson use **Java 8**-compatible APIs, with file names, compile/run commands, and deterministic stdout.

---

## 1. What Is CharSequence?

**java.lang.CharSequence** is an interface representing a readable sequence of **char** values indexed by position. Familiar implementations include:

- **String**: an immutable character sequence.
- **StringBuilder**: a mutable character sequence, commonly used in single-threaded logic.
- **StringBuffer**: a mutable character sequence with many synchronized methods; this does not mean a Stream pipeline over it is automatically safe during concurrent mutation.
- **CharBuffer**: a character buffer abstraction.

Core methods of CharSequence are **length()**, **charAt(int)**, **subSequence(int,int)**, and **toString()**. Starting in Java 8, the interface added two default methods:

~~~java
default java.util.stream.IntStream chars();

default java.util.stream.IntStream codePoints();
~~~

These are **illustrative API signatures**, not code you need to implement yourself. Because they live on CharSequence, implementations can be handled uniformly through the interface:

~~~java
CharSequence sequence = new StringBuilder("ABC");

long units = sequence.chars().count();
long points = sequence.codePoints().count();
~~~

This is an illustrative snippet to place inside a method; for "ABC", both results equal **3**.

**IntStream** is a primitive stream holding **int** values. Java has no standard **CharStream** equivalent. chars() and codePoints() return IntStream because of the numeric ranges required:

- A UTF-16 code unit ranges from **0** to **65535**.
- A Unicode code point can exceed **65535**, up to **0x10FFFF** in code space.

Therefore, an int emitted by **codePoints()** must not be blindly cast to char; it may require **two UTF-16 chars** to represent.

## 2. UTF-16: Code Units Differ from Code Points

Java **String** uses **16-bit char** values to represent character content in UTF-16. A char unit can be:

- A **BMP** character that is not a surrogate, represented by one code unit.
- A **high surrogate** (values **U+D800** through **U+DBFF**).
- A **low surrogate** (values **U+DC00** through **U+DFFF**).

A supplementary Unicode code point, from **U+10000** upward, is UTF-16-encoded using **two consecutive code units**: a high surrogate followed by a low surrogate.

For example, the grinning-face emoji **U+1F600** has two code units:

~~~text
Unicode code point: U+1F600   (decimal 128512)
UTF-16 high surrogate: U+D83D (decimal 55357)
UTF-16 low surrogate:  U+DE00 (decimal 56832)
~~~

**One code point** here corresponds to **two chars**. Therefore, counting chars and counting code points can yield different numbers.

Illustrative example:

~~~java
String value = "A\uD83D\uDE00B";

System.out.println(value.length());  // 4 UTF-16 code units
System.out.println(value.codePointCount(0, value.length()));  // 3
~~~

The results are **4** and **3**. The string holds A, U+1F600, B. A and B each take one code unit; the emoji takes two.

### Three Levels to Avoid Confusing

| Measure | Meaning | Example A + U+1F600 + B |
| --- | --- | --- |
| **UTF-16 code units** | Number of 16-bit char values | 4 |
| **Unicode code points** | Number of Unicode scalar/code values after pairing surrogates | 3 |
| **Grapheme clusters** | User-perceived character units | In this simple example, 3; not the general output of codePoints() |

**codePoints() is not a counter of visible user-perceived characters.** An accented letter may be represented as a base character plus a combining mark — multiple code points rendered as one grapheme cluster. A composite emoji using zero-width joiners can also contain many code points.

## 3. How Does chars() Work?

**CharSequence.chars()** returns an **IntStream** in the order of **char** values in the sequence. Each char is **zero-extended** to int: the char bits are preserved without sign extension creating negative numbers.

ASCII example:

~~~java
int[] values = "ABC".chars().toArray();
// [65, 66, 67]
~~~

Here, every char is also a single-unit BMP Unicode code point, so chars() and codePoints() yield the same numbers.

With a supplementary code point like **U+1F600**, chars() does not combine the two surrogates. It emits **two separate int values**:

~~~java
int[] units = "\uD83D\uDE00".chars().toArray();
// [55357, 56832]
~~~

The sequence **[55357,56832]** consists of two UTF-16 code units, **not** two independent Unicode scalar values representing two visible characters.

### Why Is the Name chars() Misleading?

In everyday speech, "character" means a symbol seen on screen. In Java APIs, however, **char is a 16-bit unit**. A supplementary code point needs two chars. Thus:

- **chars().count()** fits when you genuinely want to count **UTF-16 code units**.
- **chars().filter(...)** fits logic operating on individual code units, such as ASCII processing or an internal char-defined protocol.
- **chars()** is generally unsuitable if you want to operate independently on each Unicode code point, especially with non-BMP text.

If you mean "each Unicode character" in the sense of **code point**, start with codePoints().

## 4. How Does codePoints() Work?

**CharSequence.codePoints()** returns an **IntStream** of Unicode code point values:

- Non-surrogate BMP characters: the code point value is emitted directly into the stream.
- **Adjacent and properly ordered** high surrogate + low surrogate: combined into **one** supplementary code point, as via **Character.toCodePoint(high, low)**.
- Other UTF-16 code units, including **unpaired surrogates**, are widened individually to int, **not automatically replaced with U+FFFD**.

Example:

~~~java
int[] points = "A\uD83D\uDE00B".codePoints().toArray();
// [65, 128512, 66]
~~~

**Direct comparison:**

~~~text
Input: A + U+1F600 + B

chars()      -> [65, 55357, 56832, 66]
codePoints() -> [65, 128512, 66]

chars().count()      -> 4
codePoints().count() -> 3
~~~

**codePoints() does not "convert the string to UTF-32."** The API returns a Stream of int values. Storing an int array or encoding to bytes are separate steps if the application needs them.

## 5. Complete Example: UTF-16 Units and Unicode Code Points

Create file **CharSequenceUnitsDemo.java**:

~~~java
import java.util.Arrays;

public class CharSequenceUnitsDemo {

    public static void main(String[] args) {
        String text = "A\uD83D\uDE00\u00E9";

        int[] units = text.chars().toArray();
        int[] points = text.codePoints().toArray();

        System.out.println("String.length: " + text.length());
        System.out.println("chars count: " + text.chars().count());
        System.out.println("codePoints count: " +
            text.codePoints().count());

        System.out.println("UTF-16 units: " +
            Arrays.toString(units));
        System.out.println("Code points: " +
            Arrays.toString(points));

        System.out.println("String.codePointCount: " +
            text.codePointCount(0, text.length()));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 CharSequenceUnitsDemo.java
java CharSequenceUnitsDemo
~~~

Stdout:

~~~text
String.length: 4
chars count: 4
codePoints count: 3
UTF-16 units: [65, 55357, 56832, 233]
Code points: [65, 128512, 233]
String.codePointCount: 3
~~~

**Explanation:**

1. Text contains "A" (U+0041), U+1F600, and "é" (U+00E9).
2. **String.length()** is 4 because A takes 1 code unit, the emoji takes 2, and é (composed form) takes 1.
3. **chars()** emits 65, 55357, 56832, 233 — the four UTF-16 units.
4. **codePoints()** pairs 55357/56832 into **128512**, leaving three elements.
5. **String.codePointCount(0, text.length())** counts code points across the requested UTF-16 index span; the result matches codePoints() count for the full string.
6. Each terminal operation uses **a fresh Stream**. Never invoke chars() or codePoints() terminal operations twice on **the same consumed Stream object**.

Using **\uD83D\uDE00** escapes makes the surrogate pair explicit in source files. Displaying emojis directly also requires editor and font support, but the Unicode values in the API remain identical.

---

## 6. IntStream Is a Primitive Stream, Not Stream<Character>

Both methods return **IntStream**, not **Stream<Character>** or **Stream<String>**.

This enables terminal operations such as:

~~~java
long count = text.codePoints().count();

int[] points = text.codePoints().toArray();

int max = text.codePoints().max().orElse(-1);

int total = text.chars().sum();
~~~

These are illustrative snippets assuming `text` is a String. **sum()** adds the numeric values of UTF-16 units; it is rarely a meaningful text operation, though it demonstrates how IntStream handles int values.

### Converting from IntStream to Stream<String>

If you want **each code point as a separate String**:

~~~java
java.util.List<String> symbols = text.codePoints()
    .mapToObj(cp -> new String(Character.toChars(cp)))
    .collect(java.util.stream.Collectors.toList());
~~~

Here:

- **codePoints()** emits an int for each code point.
- **Character.toChars(cp)** converts the code point into a UTF-16 **char[]**: one char for BMP, two chars for supplementary code points.
- **new String(char[])** builds a String representing that element.
- **mapToObj** turns the IntStream into Stream<String>.

**Avoid writing:**

~~~java
java.util.List<String> broken = text.codePoints()
    .mapToObj(cp -> String.valueOf((char) cp))
    .collect(java.util.stream.Collectors.toList());
~~~

This snippet **illustrates an incorrect approach for supplementary Unicode**. For code point **128512**, casting to char **truncates the upper bits**, failing to recreate the emoji. Only cast int -> char when you are **certain** the value fits in a single char unit and you specifically want one code unit.

### Reassembling a String with appendCodePoint

You do not necessarily have to allocate an intermediate String per code point. You can collect the IntStream into a StringBuilder:

~~~java
String rebuilt = text.codePoints().collect(
    StringBuilder::new,
    (builder, cp) -> builder.appendCodePoint(cp),
    (left, right) -> left.append(right)
).toString();
~~~

This is a Java 8 illustrative snippet. **StringBuilder.appendCodePoint(int)** knows how to encode a code point into one or two UTF-16 chars. This avoids narrowing casts on code points.

**Limitation:** with data containing **unpaired surrogates**, do not assume the result is a sequence of valid Unicode scalar values merely because codePoints() was called. If the application requires well-formed Unicode text, add a validation step.

## 7. Complete Example: Filtering Letters, Digits, and Rebuilding Text

Create file **CodePointPipelineDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class CodePointPipelineDemo {

    public static void main(String[] args) {
        String input = "A\uD83D\uDE00B9";

        long letters = input.codePoints()
            .filter(Character::isLetter)
            .count();

        long digits = input.codePoints()
            .filter(Character::isDigit)
            .count();

        List<String> symbols = input.codePoints()
            .mapToObj(cp ->
                new String(Character.toChars(cp)))
            .collect(Collectors.toList());

        String rebuilt = input.codePoints().collect(
            StringBuilder::new,
            (builder, cp) -> builder.appendCodePoint(cp),
            (left, right) -> left.append(right)
        ).toString();

        System.out.println("Code points: " +
            Arrays.toString(input.codePoints().toArray()));
        System.out.println("Letters: " + letters);
        System.out.println("Digits: " + digits);
        System.out.println("Symbol count: " + symbols.size());
        System.out.println("Rebuilt equals input: " +
            rebuilt.equals(input));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 CodePointPipelineDemo.java
java CodePointPipelineDemo
~~~

Stdout:

~~~text
Code points: [65, 128512, 66, 57]
Letters: 2
Digits: 1
Symbol count: 4
Rebuilt equals input: true
~~~

**Analysis:**

- A and B are letters, so **Character.isLetter** counts 2.
- Digit character "9" is a digit, so **Character.isDigit** counts 1.
- Emoji U+1F600 is not considered a letter or digit by Character.isLetter/isDigit in this case.
- **Character.toChars(128512)** produces a valid surrogate pair; symbols has four String elements matching the four code points.
- **appendCodePoint** reconstructs the exact original string; equals returns true.
- Each operation calls a **fresh input.codePoints()**, since IntStream follows the same **single-use** rule as other Streams.

In broader Unicode applications, **Character.isLetter** and **isDigit** classify according to Unicode properties, not just English/ASCII characters. If the contract only accepts ASCII, write an explicit condition such as **cp >= '0' && cp <= '9'**.

### When to Use Character Methods?

Overloads taking int such as **Character.isLetter(int)**, **isDigit(int)**, **isWhitespace(int)**, and **getType(int)** are designed to work on code point values. Using codePoints() ensures these methods receive a complete supplementary code point rather than isolated surrogates.

However, **code point classification is not all of language processing**: word breaking, collation, locale-sensitive case conversion, or grapheme segmentation may require other APIs or libraries.

---

## 8. Surrogate Pairs Must Be Ordered and Adjacent

A **high surrogate** and **low surrogate** are paired only when they form **a valid UTF-16 pair in order**. A lone high surrogate or a low surrogate without an immediately preceding high surrogate is an **unpaired surrogate**.

Example with three chars:

~~~text
A + high surrogate U+D83D + B
~~~

Because there is no low surrogate immediately after the high surrogate, **codePoints()** does not pair U+D83D with B. It emits:

~~~text
[65, 55357, 66]
~~~

This matters because a Java String **can contain unpaired surrogate char values**, even though that string does not represent a well-formed sequence of Unicode scalar values.

### Does codePoints() Automatically Replace with U+FFFD?

**No.** Per the API contract, code units not belonging to a valid surrogate pair, including unpaired surrogates, are emitted as individual int values.

Therefore, do not assume calling **codePoints()** automatically repairs malformed text into valid Unicode or strips surrogates. If validating well-formed Unicode, detect unpaired surrogates and choose to **reject**, **replace**, or **report an error** per your data contract.

### isValidCodePoint(int) Alone Is Not Enough to Detect Surrogates

An often overlooked detail: **Character.isValidCodePoint(int)** checks whether a value lies in the code point range `0..0x10FFFF`. Surrogate-range values also fall inside this numeric span, even though they **are not valid standalone Unicode scalar values**.

If you want to forbid surrogate code points in output data, explicitly check the **0xD800..0xDFFF** range alongside the numeric bound. Do not rely solely on isValidCodePoint to conclude text came from well-formed UTF-16.

## 9. Complete Program: Unpaired Surrogates

Create file **UnpairedSurrogateDemo.java**:

~~~java
import java.util.Arrays;

public class UnpairedSurrogateDemo {

    public static void main(String[] args) {
        char unpairedHigh = (char) 0xD83D;
        char unpairedLow = (char) 0xDE00;

        String text = new String(
            new char[]{'A', unpairedHigh, 'B', unpairedLow});

        int[] units = text.chars().toArray();
        int[] points = text.codePoints().toArray();

        long isolatedSurrogates = text.codePoints()
            .filter(cp -> cp >= 0xD800 && cp <= 0xDFFF)
            .count();

        System.out.println("Units: " + Arrays.toString(units));
        System.out.println("Points: " + Arrays.toString(points));
        System.out.println("Unit count: " + text.length());
        System.out.println("Point count: " +
            text.codePoints().count());
        System.out.println("Isolated surrogates: " +
            isolatedSurrogates);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 UnpairedSurrogateDemo.java
java UnpairedSurrogateDemo
~~~

Stdout:

~~~text
Units: [65, 55357, 66, 56832]
Points: [65, 55357, 66, 56832]
Unit count: 4
Point count: 4
Isolated surrogates: 2
~~~

**Explanation:**

1. High surrogate U+D83D is not adjacent to a low surrogate; character B sits between it and U+DE00.
2. Without a valid surrogate pair, codePoints() emits the same four values as chars().
3. Both **55357** and **56832** lie in the surrogate range; they are not replaced with U+FFFD.
4. **isolatedSurrogates** counts 2, demonstrating a simple check over the codePoints stream.
5. This code **does not claim String automatically drops malformed data**; it shows you must choose an explicit policy for invalid data.

In real systems handling potentially malformed encoding, validate at I/O read/write boundaries rather than relying on converting to codePoints() as a sanitizer.

## 10. Distinguishing UTF-16 Code Unit, Unicode Code Point, and Grapheme Cluster

### 10.1. Accented Character Example

Two strings can render nearly identically:

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";
~~~

- **composed** is code point U+00E9 (é), one UTF-16 code unit.
- **decomposed** consists of U+0065 (e) and U+0301 (combining acute accent), two UTF-16 code units and two code points.

Results:

~~~text
composed.length()          = 1
composed.codePoints().count() = 1

decomposed.length()        = 2
decomposed.codePoints().count() = 2
~~~

Yet the two strings can be considered **canonically equivalent in Unicode**, and a user perceives **one accented letter**.

**codePoints() does not normalize** these two representations. If the need is canonically equivalent text comparison, consider **java.text.Normalizer**.

### 10.2. Composite Emoji Example

An emoji constructed from multiple code points with **zero-width joiners (ZWJ)** may display as one unified glyph on many platforms. **codePoints().count()** still counts each code point individually rather than combining them into one grapheme cluster.

Therefore, the following requirements **are not equivalent**:

- Counting UTF-16 units: String.length() or chars().count().
- Counting Unicode code points: codePoints().count() or String.codePointCount(...).
- Counting user-perceived characters: requires **grapheme cluster** handling according to appropriate Unicode/locale rules.

In Java 8, **java.text.BreakIterator** can assist with some boundary analysis; however, do not assume every implementation/version is a full extended grapheme cluster segmenter for all modern ZWJ emojis. When strict Unicode text segmentation is required, verify the algorithm and Unicode version of your chosen library.

## 11. Complete Program: Normalization Is Not Code Point Counting

Create file **UnicodeNormalizationDemo.java**:

~~~java
import java.text.Normalizer;
import java.util.Arrays;

public class UnicodeNormalizationDemo {

    public static void main(String[] args) {
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println(
            "Composed UTF-16 units: " + composed.length());
        System.out.println(
            "Decomposed UTF-16 units: " + decomposed.length());

        System.out.println(
            "Composed code points: " +
            composed.codePoints().count());

        System.out.println(
            "Decomposed code points: " +
            decomposed.codePoints().count());

        System.out.println("Composed values: " +
            Arrays.toString(composed.codePoints().toArray()));
        System.out.println("Decomposed values: " +
            Arrays.toString(decomposed.codePoints().toArray()));

        System.out.println("Raw equal: " +
            composed.equals(decomposed));

        String normalized = Normalizer.normalize(
            decomposed, Normalizer.Form.NFC);

        System.out.println("NFC equal: " +
            composed.equals(normalized));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 UnicodeNormalizationDemo.java
java UnicodeNormalizationDemo
~~~

Stdout:

~~~text
Composed UTF-16 units: 1
Decomposed UTF-16 units: 2
Composed code points: 1
Decomposed code points: 2
Composed values: [233]
Decomposed values: [101, 769]
Raw equal: false
NFC equal: true
~~~

**Explanation:**

- The two strings have different code point sequences and **String.equals** compares UTF-16 code units, so initially they are unequal.
- **Normalizer.Form.NFC** normalizes into composed form where a canonical composition exists, making the normalized string equal to composed.
- chars()/codePoints() only **traverse existing data**, without normalizing or measuring grapheme clusters.
- Do not blindly normalize data that must preserve exact original bytes/strings, such as digital signatures or identifiers with byte-level comparison contracts; pick an appropriate policy.

---

## 12. Indexing Issue: char Index Is Not Code Point Index

**String.charAt(int)** and **String.substring(int,int)** use **UTF-16 code unit indices**, not code point positions. Thus after a supplementary code point, the UTF-16 index advances by **2**, not 1.

Example:

~~~java
String text = "A\uD83D\uDE00B";
~~~

UTF-16 indices:

~~~text
Index 0: 'A'
Index 1: high surrogate U+D83D
Index 2: low surrogate  U+DE00
Index 3: 'B'
~~~

To find the UTF-16 offset of the k-th code point, use:

~~~java
int utf16Index = text.offsetByCodePoints(0, k);
~~~

With k = 2 (skipping A and U+1F600), the result is **3**. Thus:

~~~java
int index = text.offsetByCodePoints(0, 2);
String tail = text.substring(index); // "B"
~~~

**Do not write** text.substring(2) thinking "skip two Unicode characters" in this example: index 2 lands on the **low surrogate**, producing a String starting with an unpaired surrogate.

### codePointAt and codePointBefore

Outside streams, String has:

- **codePointAt(utf16Index)**: reads the code point starting at a UTF-16 index.
- **codePointBefore(utf16Index)**: reads the code point immediately preceding a UTF-16 index.
- **offsetByCodePoints(index, offset)**: shifts by a number of code points and returns the UTF-16 index.
- **codePointCount(beginIndex,endIndex)**: counts code points within a UTF-16 index range.

These APIs remain useful when accessing specific positions instead of traversing the entire string.

## 13. Complete Program: Moving Indices by Code Point

Create file **CodePointIndexDemo.java**:

~~~java
public class CodePointIndexDemo {

    public static void main(String[] args) {
        String text = "A\uD83D\uDE00B";

        int thirdIndex = text.offsetByCodePoints(0, 2);

        System.out.println("UTF-16 length: " + text.length());
        System.out.println("Code point count: " +
            text.codePointCount(0, text.length()));
        System.out.println("Third index: " + thirdIndex);
        System.out.println("Tail: " + text.substring(thirdIndex));
        System.out.println("Second code point: " +
            text.codePointAt(1));
        System.out.println("Before third index: " +
            text.codePointBefore(thirdIndex));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 CodePointIndexDemo.java
java CodePointIndexDemo
~~~

Stdout:

~~~text
UTF-16 length: 4
Code point count: 3
Third index: 3
Tail: B
Second code point: 128512
Before third index: 128512
~~~

**Analysis:** the third character by code points is B; it starts at UTF-16 index 3 because the preceding emoji occupies two code units. **codePointAt(1)** and **codePointBefore(3)** both read U+1F600. This explains why **offsetByCodePoints** must be used when converting from code point offsets to positions passed to substring.

---

## 14. Mutable CharSequence Sources: Avoid Mutating While the Stream Is Being Read

**String** is immutable, so you cannot mutate an existing String with append or setCharAt. Conversely, **StringBuilder**, **StringBuffer**, and certain other CharSequences are mutable.

Per the **CharSequence.chars()** and **codePoints()** contract, if the **CharSequence is modified while the Stream is being read**, the result is **undefined**. You cannot rely on it "always seeing the new version," "always seeing the old version," "always throwing an exception," or "automatically synchronizing."

### Good Practice: Take a Snapshot Before Creating the Stream

~~~java
StringBuilder buffer = new StringBuilder("AB");

String snapshot = buffer.toString();
int[] fixed = snapshot.codePoints().toArray();

buffer.append("C");

int[] current = buffer.codePoints().toArray();
~~~

This illustrative snippet **does not mutate buffer while a Stream is being traversed**. The snapshot is an immutable String.

**Results:**

- fixed = [65,66], reflecting "AB" at snapshot time.
- current = [65,66,67], reflecting buffer after appending C, using a **fresh Stream**.
- Creating a new stream does not snapshot mutable source data automatically if you still read directly from the mutating object.

### Do Not Misinterpret StringBuffer Synchronization

StringBuffer has synchronized methods, but that does not let you casually mutate the buffer while traversing a Stream and expect a consistent snapshot. If shared across threads, design appropriate locking/snapshotting before opening the pipeline.

### When the Source Is CharBuffer

CharBuffer maintains position/limit state and may be a memory view. When streaming from a CharBuffer CharSequence, understand the source contract and avoid modifying it during traversal. If an independent result is needed, **toString()** to snapshot the visible characters is usually simpler.

## 15. Complete Program: Snapshot and Source Updates

Create file **MutableCharSequenceDemo.java**:

~~~java
import java.util.Arrays;

public class MutableCharSequenceDemo {

    public static void main(String[] args) {
        StringBuilder builder = new StringBuilder("AB");

        String snapshot = builder.toString();
        int[] first = snapshot.codePoints().toArray();

        builder.append("C");
        int[] second = builder.codePoints().toArray();

        System.out.println("Snapshot: " +
            Arrays.toString(first));
        System.out.println("Current: " +
            Arrays.toString(second));
        System.out.println("Snapshot text: " + snapshot);
        System.out.println("Current text: " + builder);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 MutableCharSequenceDemo.java
java MutableCharSequenceDemo
~~~

Stdout:

~~~text
Snapshot: [65, 66]
Current: [65, 66, 67]
Snapshot text: AB
Current text: ABC
~~~

**Explanation:**

1. builder initially contains AB.
2. **builder.toString()** creates an immutable String snapshot.
3. After the snapshot is traversed, the program appends C to builder.
4. **builder.codePoints()** is called fresh after the update, so it reflects ABC.
5. No mutation occurs during a terminal operation; the example does not rely on undefined behavior.
6. If processing in parallel or the source is updated by another thread, control source mutations across the entire read — **do not** merely synchronize a single terminal operation.

## 16. chars()/codePoints() and the Single-Use Stream Rule

Both methods return **IntStream**, and IntStream is also a single-use Stream pipeline.

Wrong:

~~~java
java.util.stream.IntStream stream = text.codePoints();

long count = stream.count();
int[] values = stream.toArray(); // Reusing a consumed Stream.
~~~

This is an invalid illustrative snippet. After count(), you must not use the same stream object to call toArray().

Right:

~~~java
long count = text.codePoints().count();
int[] values = text.codePoints().toArray();
~~~

Each call to **text.codePoints()** creates a fresh IntStream object for a separate pass. If the source is an immutable String, both passes read identical content. If it is a mutable CharSequence modified between passes, the two results can differ.

**Do not rely on an exception to test whether a Stream is reusable.** On many implementations reuse throws IllegalStateException, yet the Stream API does not guarantee every violation is detected. Code structure must respect single-use from the start.

## 17. Counting Characters, ASCII Filtering, and Unicode Classification

### Counting Only ASCII Digits

~~~java
long asciiDigits = text.codePoints()
    .filter(cp -> cp >= '0' && cp <= '9')
    .count();
~~~

This explicitly defines the range as ASCII 0..9 only.

### Counting Unicode Digits

~~~java
long unicodeDigits = text.codePoints()
    .filter(Character::isDigit)
    .count();
~~~

**Character.isDigit(int)** can match digits from other scripts under Unicode, depending on the Unicode data supported by the JDK. It is not synonymous with an ASCII-only regex or validation policy.

### Counting Letter Code Points

~~~java
long letters = text.codePoints()
    .filter(Character::isLetter)
    .count();
~~~

This is the count of **code points** classified as letters by Character. It **is not a word count**, not a grapheme cluster count, and not necessarily the display length of a username field.

### Case Mapping Is Not Always 1:1

**Character.toUpperCase(int)** returns a single corresponding code point per the API, whereas **full string case mapping** can be more complex than 1 code point -> 1 code point. Certain languages/characters can change length when uppercasing a full string.

If the goal is uppercasing an entire String, consider:

~~~java
String uppercase = text.toUpperCase(java.util.Locale.ROOT);
~~~

or the appropriate business locale. Do not write **text.codePoints().map(Character::toUpperCase)** claiming the result is always equivalent to String.toUpperCase(Locale...) across all languages.

## 18. UTF-8 Bytes Are Not Code Points

A code point is a **Unicode code value**. UTF-8 is **an encoding** of those code points into **bytes**. Java String provides UTF-16 code units; when sent over a network or written to a UTF-8 file, byte count can differ from both length() and codePoints().count().

Example **"A" + U+1F600**:

- **String.length()** = 3 UTF-16 code units.
- **codePoints().count()** = 2 Unicode code points.
- **UTF-8 encoding** takes 1 byte for A and 4 bytes for U+1F600, totaling 5 bytes.

### Complete Example: Three Different Measurements

Create file **UnicodeEncodingSizesDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class UnicodeEncodingSizesDemo {

    public static void main(String[] args) {
        String value = "A\uD83D\uDE00";

        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);

        System.out.println("UTF-16 units: " + value.length());
        System.out.println("Code points: " +
            value.codePoints().count());
        System.out.println("UTF-8 bytes: " + utf8.length);
        System.out.println("Points: " +
            Arrays.toString(value.codePoints().toArray()));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 UnicodeEncodingSizesDemo.java
java UnicodeEncodingSizesDemo
~~~

Stdout:

~~~text
UTF-16 units: 3
Code points: 2
UTF-8 bytes: 5
Points: [65, 128512]
~~~

This is especially useful when designing length limits:

- A protocol with a **byte count** limit cannot substitute String.length().
- A UI requirement limiting **visible characters** cannot simply use codePoints().count() in every language.
- An algorithm operating on **UTF-16 offsets** must use char indices, even if text is conceptually reasoned about in code points.

Distinguishing the right unit before choosing an API matters more than trying to use Streams for every measurement.

---

## 19. Comparing Related APIs

| API | Unit / Result | When to use |
| --- | --- | --- |
| **CharSequence.length()** | Number of UTF-16 code units | char indices, buffer length |
| **CharSequence.charAt(i)** | One UTF-16 char | Accessing a single code unit |
| **CharSequence.chars()** | IntStream of char values | Traversing code units |
| **CharSequence.codePoints()** | IntStream of code point values | Traversing Unicode code points |
| **String.codePointCount(a,b)** | Code point count in UTF-16 span | Counting without building a pipeline |
| **String.codePointAt(i)** | Code point at UTF-16 index | Reading a single code point |
| **String.offsetByCodePoints(i,k)** | UTF-16 index after advancing k code points | Converting indices |
| **Character.toChars(cp)** | UTF-16 char[] for a code point | Building String properly with supplementary chars |
| **StringBuilder.appendCodePoint(cp)** | Appends code point encoded as UTF-16 | Assembling text from an int stream |
| **String.getBytes(UTF_8)** | UTF-8 byte[] | Counting/sending/writing bytes |
| **Normalizer.normalize(...)** | Unicode-normalized string | Comparing composed/decomposed forms when appropriate |

**Should you use String.codePointCount or codePoints().count()?** If you only need to count code points in a String over a UTF-16 range, **codePointCount** expresses the intent directly. If you also need to filter, map, or aggregate code point properties, **codePoints()** with IntStream is usually more natural.

### Regarding the Terms char and Character

A learner might read "char" as "character"; when handling Unicode, that term is ambiguous. In technical documentation, distinguish clearly:

- **char** = UTF-16 code unit in Java.
- **code point** = Unicode code value, which may take one or two code units.
- **grapheme cluster** = group of code points perceived by users as one displayed character, per segmentation rules.

Calling codePoints() does not solve every Unicode text-processing challenge by itself, but it is the right first step when an algorithm genuinely operates on code points.

## 20. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Interpreting **chars()** as visible characters | chars() emits UTF-16 code units | Use codePoints() when code points are needed |
| Interpreting **String.length()** as Unicode code points | UTF-16 surrogate pairs take 2 chars | Use codePointCount/codePoints |
| Interpreting **codePoints()** as grapheme clusters | Combining marks/ZWJ can form multi-code-point graphemes | Use appropriate segmentation |
| Casting **(char) cp** for every code point | Truncates data for cp > U+FFFF | Character.toChars / appendCodePoint |
| Assuming codePoints() fixes unpaired surrogates | API emits unpaired surrogate values as int | Validate/replace per policy |
| Using only **isValidCodePoint** to check well-formed scalars | Surrogate range falls within code point numeric span | Check surrogate range explicitly |
| Using **Character.isDigit** thinking it matches only ASCII 0..9 | Unicode digit classification is broader | Write explicit ASCII range if needed |
| Using Character.toUpperCase for full-string case mapping | Some mappings require multiple chars/locale rules | Use String.toUpperCase(Locale) |
| Using chars().filter(Character::isLetter) for all Unicode | Supplementary surrogates get split | Use codePoints().filter(...) |
| Treating substring indices as code point indices | substring uses UTF-16 offsets | offsetByCodePoints |
| Mutating StringBuilder while a Stream is traversing it | Undefined behavior per API | Snapshot or control mutations |
| Thinking StringBuffer synchronization makes Stream a snapshot | Method-level sync gives no snapshot contract | Snapshot to String before streaming |
| Calling count and toArray on the same IntStream | Stream is single-use | Call a fresh codePoints() each time |
| Confusing UTF-8 byte length with String.length | Two different encoding units | getBytes(UTF_8).length when bytes are needed |
| Using **Stream<Character>** as return type of chars() | chars() returns IntStream | Use IntStream or mapToObj |
| Rendering a single surrogate as a String expecting an emoji | One surrogate is not a full supplementary code point | Pair properly or use codePoints() |
| Building side-effect pipelines expecting every element to run | Streams are lazy, short-circuiting, optimized | Use contractual aggregations |

## 21. Reading CharSequence Is Not Decoding an Encoding

**CharSequence.chars()** and **codePoints()** operate on char values already represented by the CharSequence. If your input is **bytes from UTF-8**, first decode the bytes with the right charset to obtain Java text.

Never take individual UTF-8 bytes and cast them to char to build a String when non-ASCII characters exist; this corrupts Unicode and codePoints() cannot recover original content after faulty decoding.

Correct example with UTF-8 data:

~~~java
String text = new String(bytes, java.nio.charset.StandardCharsets.UTF_8);

int[] points = text.codePoints().toArray();
~~~

This is an illustrative snippet requiring a `byte[] bytes` variable. For invalid byte sequences, decoders have different error/replacement policies; if the application must detect encoding errors instead of silently replacing them, configure an appropriate decoder/`CharsetDecoder`.

Conversely, from String to bytes:

~~~java
byte[] bytes = text.getBytes(
    java.nio.charset.StandardCharsets.UTF_8);
~~~

This is **encoding**, distinct from codePoints() which merely returns int values of text already represented in Java.

## 22. Unicode and Performance: Do Not Optimize by Breaking Type Correctness

**chars()** may perform slightly less work than codePoints() in some cases because it does not pair surrogates; however, that **does not** make chars() a valid replacement for codePoints() in code-point counting algorithms. Optimizing on the wrong data unit yields wrong results.

Practical tips:

- If data is strictly guaranteed to be ASCII, chars() or direct char loops can be simple.
- If Unicode code points are required, use codePoints() even when surrogate pairs must be handled.
- If only counting String code points, **String.codePointCount(...)** can express intent more clearly than building a stream.
- If needing a List of Strings per code point, **mapToObj(cp -> new String(Character.toChars(cp)))** is clear, though it allocates new objects.
- If only summing, filtering, or computing numeric stats, stay in **IntStream** as long as possible to avoid unnecessary boxing.
- If rebuilding a string, **appendCodePoint** into StringBuilder can be cleaner than creating many intermediate Strings.
- For large datasets, benchmark in real environments rather than extrapolating performance from a tiny snippet.

Specifically, adding **parallel()** does not automatically make Unicode text processing faster. Source access, ordering operations, splitting overhead, and pipeline complexity all affect performance. Ensure the algorithm is correct sequentially before parallelizing.

## 23. Practice Exercises with Answers

### Exercise 1 — ASCII

For String "ABC", do **chars().toArray()** and **codePoints().toArray()** differ?

**Answer:** no. Both yield **[65, 66, 67]**, because each ASCII character is also a single-unit BMP code point.

### Exercise 2 — A Supplementary Emoji

For a String containing only U+1F600 via surrogate pair U+D83D U+DE00, what are the counts of both streams?

**Answer:** **chars().count() = 2** and **codePoints().count() = 1**.

### Exercise 3 — Counting A + Emoji + B

For **"A\uD83D\uDE00B"**, what do String.length(), codePoints().count(), and codePointCount(0,length()) return?

**Answer:** **4, 3, 3**.

### Exercise 4 — Casting int to char

Why can't **(char) 128512** create the right String for emoji U+1F600?

**Answer:** char is only 16 bits; casting drops the upper bits of the code point. Use **Character.toChars(128512)** or **StringBuilder.appendCodePoint(128512)**.

### Exercise 5 — Unpaired Surrogate

If a string has a high surrogate without an adjacent low surrogate, does codePoints() automatically replace it with U+FFFD?

**Answer:** **no**. It emits that surrogate value as an int. Replacing or rejecting requires explicit validation rules.

### Exercise 6 — isValidCodePoint

Is **Character.isValidCodePoint(0xD83D)** enough to conclude it is a standalone Unicode scalar value?

**Answer:** no. The surrogate region lies within the numeric range checked by this method, yet is not a valid standalone scalar value; additionally check U+D800..U+DFFF.

### Exercise 7 — Accented Strings

Why can **"\u00E9"** and **"e\u0301"** look identical yet have different codePoints().count()?

**Answer:** they are two distinct Unicode representations: one composed code point versus two code points consisting of a base letter plus a combining mark. A normalization policy is needed for canonically equivalent comparison.

### Exercise 8 — Advancing Position

From **"A\uD83D\uDE00B"**, to take a substring starting after the first two code points, what UTF-16 index is needed?

**Answer:** **3**, computable via **offsetByCodePoints(0,2)**. Index 2 points to the low surrogate, not the boundary after the emoji.

### Exercise 9 — Character.isLetter

In text with non-BMP characters, should you use chars().filter(Character::isLetter) or codePoints().filter(Character::isLetter)?

**Answer:** **codePoints()** when counting **Unicode letter code points**, since chars() splits supplementary characters into two surrogates.

### Exercise 10 — Mutable Source

If a StringBuilder is mutated while a terminal operation reads a Stream from builder.codePoints(), can any result be predicted?

**Answer:** no; the CharSequence contract states results are undefined if the sequence changes while the Stream is read. Use a **builder.toString()** snapshot or control source mutations.

### Exercise 11 — Two Terminal Calls

An IntStream from text.codePoints() already ran count(); can you call toArray() on that same IntStream?

**Answer:** no. Create a fresh Stream via **text.codePoints()** for the next pass.

### Exercise 12 — Byte Count

With String "A" + U+1F600, why can UTF-8 bytes exceed the code point count?

**Answer:** UTF-8 is a multi-byte encoding for supplementary code points. This example has **2 code points**, **3 UTF-16 code units**, and **5 UTF-8 bytes**.

### Exercise 13 — Stream<String> from codePoints

How do you represent each Unicode code point as an individual String?

**Answer:**

~~~java
List<String> pieces = text.codePoints()
    .mapToObj(cp -> new String(Character.toChars(cp)))
    .collect(Collectors.toList());
~~~

This illustrative snippet requires importing List and Collectors. It preserves supplementary code points, unlike direct char casting.

### Exercise 14 — Code Points and UI

Can **codePoints().count()** be used as the display length of every ZWJ emoji or accented character?

**Answer:** no. A grapheme cluster can contain multiple code points. If the application needs to cap visible character count, use proper grapheme segmentation rather than just counting code points.

### Exercise 15 — Choosing the API

When should you use String.codePointCount(...) instead of an IntStream?

**Answer:** when you only need to **count** code points in a String range without filtering, mapping, or collecting. When classifying, transforming, or aggregating by code point, **codePoints()** is the right stream source.

## 24. Checklist for Processing Unicode Text with Streams

**Clarify data requirements:**

- Are you counting **UTF-16 code units**, **Unicode code points**, **grapheme clusters**, or **UTF-8 bytes**?
- Can the data contain surrogate pairs, combining marks, or ZWJ emojis?
- Is the source an immutable String or a mutable CharSequence?
- If malformed UTF-16 appears, is the policy reject, replace, or pass through?

**Choose the API:**

- chars() when working with **char values/code units**.
- codePoints() when needing **Unicode code point values**.
- codePointCount when merely counting on a String.
- offsetByCodePoints to translate a code point position to a **UTF-16 index**.
- Character.toChars/appendCodePoint to reconstruct supplementary characters.
- String.getBytes(StandardCharsets.UTF_8) when actual byte length is needed.
- Normalizer when canonical Unicode equivalence is needed under the data contract.

**Safety checks:**

- Never blindly cast an int code point to char.
- Never treat codePoints() as an unpaired-surrogate fixer.
- Never mutate a mutable CharSequence while a Stream is reading it.
- Never reuse an IntStream after a terminal operation.
- Never confuse Unicode digit/letter classification with ASCII-only validation.
- Never confuse code point count with grapheme cluster count.

**Verify results:**

- Test plain ASCII.
- Test a supplementary code point U+1F600.
- Test composed/decomposed text.
- Test unpaired high and low surrogates.
- Test UTF-16 indices following a surrogate pair.
- Test mutable sources via snapshot.
- Test Unicode bytes if data travels over a network or is saved to disk.

## Summary

**CharSequence.chars()** and **CharSequence.codePoints()** are two ways to create an **IntStream from text** added in Java 8 and still essential on modern JDKs.

**chars()** emits each **UTF-16 code unit**, zero-extended to int. **codePoints()** emits each **Unicode code point**, pairing valid high/low surrogate pairs into a single value above U+FFFF. Thus a supplementary character produces **two elements in chars()** yet only **one element in codePoints()**.

When handling Unicode, distinguish **code unit**, **code point**, **grapheme cluster**, and **byte encoding**. Never cast large code points to char, never assume codePoints() repairs invalid surrogates, and never mutate a mutable CharSequence while a Stream is reading it. Use **Character.toChars**, **appendCodePoint**, **offsetByCodePoints**, **Normalizer**, or Unicode segmentation tools whenever the problem genuinely calls for them.

Knowing the exact unit your algorithm operates on and picking the API matching that unit prevents many subtle Unicode bugs in Java Stream text processing.
