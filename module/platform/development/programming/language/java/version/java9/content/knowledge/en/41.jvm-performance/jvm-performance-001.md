# Compact Strings and Latin-1 or UTF-16 Representation Inside HotSpot

Compact Strings is a memory optimization introduced by HotSpot in Java 9. Instead of storing every character of a String using two bytes as in the previous char array representation, HotSpot can store String contents using one byte per Latin-1 unit when the entire content falls within that range. If a String contains any character outside Latin-1, HotSpot uses the UTF-16 representation.

This optimization changes the internal implementation of the JVM without changing the public contract of the `String` class. Code continues to use `length()`, `charAt()`, `codePointAt()`, `equals()`, and other String APIs as before. To understand Compact Strings accurately, three concepts must be distinguished: the internal representation in HotSpot, the UTF-16 code unit used by the String API, and the encoding used when converting data into bytes outside the JVM.

## 1. What problem does Compact Strings solve?

Most strings in many applications contain primarily ASCII or Latin-1 characters: names, identifiers, URLs, emails, logs, protocol data, and Western European text. If every character unit always occupied two bytes, these strings would use more memory than necessary to represent their content.

JEP 254 introduced Compact Strings in JDK 9. In HotSpot, a String stores its content in a byte array along with a coder that indicates how those bytes are interpreted:

- Latin-1 coder: each character in the range U+0000 to U+00FF is stored using one byte.
- UTF-16 coder: content requiring representation outside the Latin-1 range is stored as UTF-16 code units, with each code unit using two bytes.

Therefore, a string containing only Latin-1 characters can use nearly half the payload memory compared to storing two bytes per code unit. The actual savings for the entire object is less than or equal to the payload savings, because the String and the byte array still have object headers, alignment, and other memory management overhead.

## 2. How does HotSpot choose Latin-1 or UTF-16?

HotSpot uses a coder to determine how to interpret the String's byte array. In the current OpenJDK HotSpot implementation, processing operations are split into two internal forms corresponding to `StringLatin1` and `StringUTF16`.

| String content | Compact Strings internal representation |
|---|---|
| Contains only U+0000 to U+00FF | Latin-1, one byte per character unit |
| Has at least one character greater than U+00FF | UTF-16, two bytes per UTF-16 code unit |
| Has supplementary characters such as emoji | UTF-16, typically using a surrogate pair |

For example:

- `"Hello"` contains only ASCII, so it can use the Latin-1 coder.
- `"café"` contains `é` (U+00E9), which is still within Latin-1, so it can use the Latin-1 coder.
- `"漢字"` contains characters outside Latin-1, so it requires the UTF-16 coder.
- `"A😀B"` contains the emoji U+1F600. This code point is greater than U+FFFF and is represented in UTF-16 by a surrogate pair.

This decision applies to the entire String. If even one character falls outside Latin-1, that String requires the UTF-16 form; HotSpot does not store most of the string in Latin-1 and convert only the exception character to UTF-16.

## 3. Latin-1 is not synonymous with ASCII

ASCII covers only U+0000 to U+007F. Latin-1 extends to U+00FF, thereby including additional characters such as `é`, `ñ`, `ü`, and characters in the Latin-1 Supplement block.

This means a string with Western European diacritics can still be stored in Latin-1 form. Conversely, characters such as Chinese characters, Japanese characters, many Vietnamese characters with distinct combined diacritics, and many other symbols outside the Latin-1 range cause the String to use the UTF-16 form.

Do not conclude that all accented text must use UTF-16. Each code point must be examined precisely: characters like `é` (U+00E9) are in Latin-1, whereas `ế` (U+1EBF) is outside this range. A String containing `ế` therefore requires the UTF-16 representation in Compact Strings.

## 4. The internal coder does not change how String works

Java String has semantics based on a sequence of UTF-16 code units. Compact Strings does not turn String into a public byte sequence and does not change how APIs handle indices.

Important APIs:

| API | Meaning |
|---|---|
| `length()` | Number of UTF-16 code units, not number of code points or bytes |
| `charAt(index)` | Returns a UTF-16 code unit of type char |
| `codePointAt(index)` | Returns the code point at the specified position |
| `codePointCount(begin, end)` | Counts code points in the code unit range |
| `codePoints()` | Creates an IntStream of code points |
| `getBytes(charset)` | Encodes String content into bytes according to an external charset |

For ordinary BMP characters, one code point typically corresponds to one UTF-16 code unit. For supplementary characters, one code point requires two code units: a high surrogate and a low surrogate. Thus `"A😀B".length()` equals 4, while the code point count is 3.

Compact Strings may store a Latin-1 string using one byte per character, but `length()` still returns the number of UTF-16 code units per the String contract. This is an important point: do not use `length()` to infer the internal byte count or code point count.

## 5. Java 17 example: Latin-1, BMP, and supplementary characters

The following program compares the number of UTF-16 code units, the number of code points, and the number of bytes when UTF-8 encoded. These three numbers describe three different aspects of the same String.

**Main.java**

```java
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class Main {
    private static void describe(String label, String value) {
        int codePoints = value.codePointCount(0, value.length());
        int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;

        System.out.println(label + " text=" + value);
        System.out.println("length=" + value.length()
                + ", codePoints=" + codePoints
                + ", utf8Bytes=" + utf8Bytes);
    }

    public static void main(String[] args) {
        String latin1 = "café";
        String bmp = "漢字";
        String supplementary = "A😀B";

        describe("latin-1", latin1);
        describe("bmp", bmp);
        describe("supplementary", supplementary);

        int emoji = supplementary.codePointAt(1);
        System.out.println("index1IsHighSurrogate="
                + Character.isHighSurrogate(supplementary.charAt(1)));
        System.out.println("codePointAt1="
                + String.format(Locale.ROOT, "U+%X", emoji));
        System.out.println("sameLogicalValue="
                + latin1.equals(new String(latin1)));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Stdout output:

```text
latin-1 text=café
length=4, codePoints=4, utf8Bytes=5
bmp text=漢字
length=2, codePoints=2, utf8Bytes=6
supplementary text=A😀B
length=4, codePoints=3, utf8Bytes=6
index1IsHighSurrogate=true
codePointAt1=U+1F600
sameLogicalValue=true
```

Interpretation:

- `café` has four UTF-16 code units and four code points. When UTF-8 encoded, the content takes five bytes. Under HotSpot Compact Strings, this string can use Latin-1 because all code points do not exceed U+00FF.
- `漢字` has two UTF-16 code units and two code points. Both characters are outside Latin-1, so the String uses the UTF-16 coder.
- `A😀B` has four UTF-16 code units but only three code points. `charAt(1)` returns the high surrogate; `codePointAt(1)` combines the surrogate pair and returns U+1F600.

The UTF-8 byte count in the example is the result of encoding outside the JVM. It is not the number of bytes HotSpot is using to store the String. You cannot use `getBytes(UTF_8)` to infer the internal coder.

## 6. Compact Strings can be enabled or disabled in HotSpot

On HotSpot, Compact Strings is enabled by default. You can pass a JVM option to disable this optimization:

```bash
java -XX:-CompactStrings -cp out Main
```

Or enable it explicitly:

```bash
java -XX:+CompactStrings -cp out Main
```

When Compact Strings is disabled, HotSpot uses the UTF-16 representation for String instead of choosing Latin-1 for eligible strings. The return values from `length()`, `codePointCount()`, `charAt()`, `equals()`, and the UTF-8 output in the example remain unchanged. The difference lies in storage and internal JVM memory/CPU costs.

`-XX` options are HotSpot/OpenJDK-specific options, not part of the Java language specification. Other JVMs may have their own implementations or options. Only use this flag when the actual runtime supports it and when you have measured its impact on a representative workload.

## 7. Performance benefits and costs

Compact Strings primarily aims to reduce the footprint of common string data:

- Latin-1 strings require one payload byte per character unit instead of two bytes.
- A smaller heap can improve data density and cache locality.
- Less payload can reduce the amount of data GC must scan or move in appropriate scenarios.
- Strings containing characters outside Latin-1 still require the UTF-16 form and do not receive the same payload savings.

In return, String operations must know the coder of the content and execute the corresponding processing path. HotSpot has specialized implementations for Latin-1 and UTF-16 to optimize common operations. You should not assume that every operation with Latin-1 is always faster or that every workload improves by the same proportion.

The impact depends on content distribution, number of Strings, operations performed, GC, heap sizing, and JVM version. If you need to compare performance, use JMH with production-representative data, appropriate warm-up, and measure both throughput and allocation/memory footprint.

## 8. What Compact Strings does not do

| Misconception | Reality |
|---|---|
| String becomes just byte[] and APIs return bytes | The byte array is an implementation detail; String APIs preserve UTF-16 semantics |
| Latin-1 is only ASCII | Latin-1 covers U+0000 to U+00FF |
| Every Unicode character takes one byte | Only content falling entirely within Latin-1 uses the Latin-1 coder |
| length() returns byte count | length() counts UTF-16 code units |
| One char is always one code point | Supplementary code points require a surrogate pair |
| UTF-8 byte count reveals the internal coder | UTF-8 is an external encoding; the internal coder is HotSpot's own decision |
| Disabling Compact Strings changes String content | Disabling the flag only changes the representation and may affect performance/memory |
| Latin-1 reduces the entire object by exactly 50% | Payload can be nearly half; object header, array header, and alignment still exist |

## 9. Notes when working with Unicode

When processing text, choose APIs according to the data unit required by your business logic:

- Use `length()` when you need the number of UTF-16 code units per the Java contract.
- Use `codePointCount()` or `codePoints()` when you need to count/iterate over Unicode code points.
- Use `BreakIterator` or an appropriate Unicode processing library when you need to split display characters (grapheme clusters). A grapheme may consist of multiple code points, such as a base letter with combining marks or an emoji with modifiers.
- Choose an explicit charset such as `StandardCharsets.UTF_8` when reading/writing bytes. Do not rely on the internal representation of String to decide the charset for files, network protocols, or databases.
- Do not use reflection, `Unsafe`, or assumptions about private String fields in application code. The byte array and coder structure are implementation details that may change across JVMs or versions.

## 10. Verification checklist

- Does the content fall completely within U+0000 to U+00FF?
- If there are characters outside Latin-1, is it understood that the entire String switches to the UTF-16 coder?
- Does the code distinguish between UTF-16 code units, Unicode code points, and UTF-8 bytes?
- Is `length()` being used as if it counted code points or bytes?
- Are surrogate pairs handled properly when iterating over supplementary characters?
- Is the external charset specified explicitly when converting String to bytes?
- Is anything depending on private fields or the internal layout of a specific HotSpot version?
- If considering disabling Compact Strings, has it been benchmarked on a realistic workload?

Compact Strings in HotSpot reduces payload memory for Strings containing only Latin-1 characters by using one byte per character unit; Strings with characters outside this range use the UTF-16 representation. This is an implementation optimization introduced in Java 9 that does not change String APIs or semantics. Continue distinguishing UTF-16 code units, code points, and external byte encodings to handle Unicode accurately, regardless of whether Compact Strings is enabled or disabled.
