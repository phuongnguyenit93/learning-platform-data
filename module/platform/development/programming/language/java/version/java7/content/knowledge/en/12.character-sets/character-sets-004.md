# Java 7 — Character Sets: Distinguishing Character Encoding from Byte Order

## Lesson Objectives

When a Java application stores or transmits data, two questions are very easily conflated:

1. **Character encoding / charset:** Which bytes is a text string, such as `"A€😀"`, converted into from Unicode characters? Conversely, what string are bytes interpreted back into?
2. **Byte order / endianness:** Is a multi-byte value like the integer `0x01020304` placed with the most significant byte first (**big-endian**) or the least significant byte first (**little-endian**)?

These are **two distinct aspects of data representation**, not two names for the same mechanism. A binary record can perfectly well use **UTF-8** for its text portion and **little-endian** for an `int` field. Changing `ByteBuffer.order(...)` does not turn UTF-8 into UTF-16, and choosing `StandardCharsets.UTF_8` does not determine the byte order of multi-byte integers.

Java 7 introduced `java.nio.charset.StandardCharsets` for selecting standard charsets via constants, alongside the `java.nio.ByteBuffer` and `java.nio.ByteOrder` APIs for controlling how multi-byte numeric values are read and written. Both sets of APIs remain in use on modern JDKs.

After this lesson, you will be able to:

- Distinguish **Unicode code points**, **UTF-16 code units**, **charset encoders/decoders**, and **byte arrays**.
- Compute and read bytes for UTF-8, UTF-16BE, and UTF-16LE; understand UTF-16 with a **BOM**.
- Understand why UTF-8 **has no little/big-endian issue in its encoded byte sequence**, whereas UTF-16 has byte-order variants.
- Write and read `int`/`short`/`long` using `ByteBuffer.order(ByteOrder.BIG_ENDIAN/LITTLE_ENDIAN)`.
- Avoid confusing a BOM (byte-order mark) with the charset selection for an entire record or the byte order of numeric fields.
- Distinguish **wrong-charset decoding errors** (mojibake) from **wrong-endianness reading errors** (byte-swapped numbers).
- Use explicit charsets when doing I/O; explicitly declare format/length/endianness when building binary protocols.
- Test round-trips, BOM markers, strings with non-ASCII characters, invalid payloads, and malformed length headers.

All standalone programs in this lesson were verified with **`javac --release 17` and `java` on a modern JDK**, with exact stdout. The material covers only still-applicable APIs and rules; encodings other than UTF-8 are used only for analysis or interoperating with data that has an agreed-upon format.

## 1. Two Different Representation Paths

Look at the diagram:

```text
TEXT
String: "A€"
   |
   | Charset encoder, e.g. UTF-8
   v
byte[]: 41 E2 82 AC
   |
   | Transmit/store byte[]; receiver must know the charset
   v
Charset decoder UTF-8
   |
   v
String: "A€"


INTEGER
int: 0x01020304
   |
   | Byte order (Big Endian)
   v
byte[]: 01 02 03 04

int: 0x01020304
   |
   | Byte order (Little Endian)
   v
byte[]: 04 03 02 01
```

In the **text** path, the encoder chooses how characters are represented as bytes. In the **integer** path, byte order chooses the placement of the bytes of **the same numeric value** when written out to a byte stream.

There is no reason for `String "A€"` to inherently “carry a byte order” before it is encoded. `String` in Java represents text through Unicode APIs; bytes only appear when you actually call `getBytes(charset)`, an encoder, or a text-writing API.

Similarly, a Java `int` variable is not yet a four-byte sequence in an external wire format. When calling `ByteBuffer.putInt`, you choose how to turn the value into four bytes, depending on the buffer's current byte order.

### Comparison Table

| Aspect | Character encoding / charset | Byte order / endianness |
| --- | --- | --- |
| Question | “What bytes does a character string become?” | “In what order do the bytes of a multi-byte value appear?” |
| Typical input | Unicode text / `String` | `short`, `char` code unit, `int`, `long`, `float`, `double` |
| Java API | `Charset`, `StandardCharsets`, `String.getBytes`, `CharsetDecoder` | `ByteBuffer.order`, `ByteOrder`, `putInt`, `getLong`... |
| Examples | UTF-8, UTF-16BE, UTF-16LE | BIG_ENDIAN, LITTLE_ENDIAN |
| If chosen wrongly | Text can become wrong characters, replacement characters, or decode errors | Wrong numeric values due to swapped byte positions |
| Do they interact? | Yes, especially UTF-16BE/LE because code unit encoding needs byte order | Yes, but only per the format of the field being read/written |
| What to document | Charset, BOM if any, how decode errors are handled | Byte order and width of **each numeric field** |

**Practical rule:** Do not use a generic word “encoding” to skip either choice. For binary protocols containing text, specify **both the charset for text** and the **byte order for numeric fields**.

## 2. Unicode Is Not Synonymous with UTF-8 or UTF-16

**Unicode** defines the character set and **code points**. For example:

- `A` has code point `U+0041`.
- `€` has code point `U+20AC`.
- The grinning face emoji `😀` has code point `U+1F600`.

**UTF-8** and **UTF-16** are two representation forms (Unicode Transformation Formats) with their own rules for placing code points into bytes/code units.

In Java, `String` is a sequence viewed through **UTF-16 code units**. The `String.length()` API counts code units, not necessarily the number of Unicode code points. A non-BMP character, such as `😀`, is represented by a **surrogate pair** of two code units in `String`.

```java
String text = "A\u20AC\uD83D\uDE00";

int units = text.length(); // 4 UTF-16 code units
int points = text.codePointCount(0, text.length()); // 3 Unicode code points
```

This is an illustrative snippet inside a method. The string contains 3 code points, yet `length() == 4` because the emoji occupies 2 UTF-16 code units.

### 2.1. Why Do Many People Confuse “Character = Byte”?

For `A` in the ASCII range:

```text
A (U+0041)
UTF-8    -> 41                       (1 byte)
UTF-16BE -> 00 41                    (2 bytes)
UTF-16LE -> 41 00                    (2 bytes)
```

For `€`:

```text
€ (U+20AC)
UTF-8    -> E2 82 AC                 (3 bytes)
UTF-16BE -> 20 AC                    (2 bytes)
UTF-16LE -> AC 20                    (2 bytes)
```

For `😀` (U+1F600):

```text
UTF-8    -> F0 9F 98 80              (4 bytes)
UTF-16BE -> D8 3D DE 00              (4 bytes: two code units)
UTF-16LE -> 3D D8 00 DE              (4 bytes: two code units)
```

These are test vectors that can be verified directly. UTF-8 uses 1–4 bytes for a valid Unicode code point; UTF-16 uses one or two 16-bit code units. Do not compute payload size using `text.length()` or `text.codePointCount(...)` and assume it is the byte count.

### 2.2. UTF-8 Has No Integer-Style Big/Little-Endian Option

UTF-8 specifies the **exact order** of the bytes for each character. The sequence `E2 82 AC` corresponds to `€` in UTF-8. Reversing it to `AC 82 E2` does not mean “little-endian UTF-8”; it is a different byte sequence and may not decode validly.

Therefore, there is no standard charset pair “UTF-8BE”/“UTF-8LE” to choose from. The byte order of an adjacent numeric field **does not control** the byte order of UTF-8.

**Do not reverse the order of UTF-8 bytes** just because a protocol specifies “little endian” for an `int` header. The little-endian rule in the header applies only to the fields specified by the protocol.

## 3. Program A — Same String, Multiple Ways to Encode into Bytes

Save the complete program to **`CharsetEncodingDemo.java`**:

```java
import java.nio.charset.StandardCharsets;

public final class CharsetEncodingDemo {
    private static String hex(byte[] data) {
        StringBuilder out = new StringBuilder();
        for (byte b : data) {
            if (out.length() > 0) out.append(' ');
            out.append(String.format("%02X", b & 0xFF));
        }
        return out.toString();
    }

    public static void main(String[] args) {
        String text = "A\u20AC\uD83D\uDE00";
        System.out.println("utf16Units=" + text.length());
        System.out.println("codePoints=" + text.codePointCount(0, text.length()));
        System.out.println("UTF8=" + hex(text.getBytes(StandardCharsets.UTF_8)));
        System.out.println("UTF16BE=" + hex(text.getBytes(StandardCharsets.UTF_16BE)));
        System.out.println("UTF16LE=" + hex(text.getBytes(StandardCharsets.UTF_16LE)));
        System.out.println("UTF16=" + hex(text.getBytes(StandardCharsets.UTF_16)));
        System.out.println("utf8RoundTrip=" +
                text.equals(new String(text.getBytes(StandardCharsets.UTF_8),
                        StandardCharsets.UTF_8)));
        System.out.println("utf16RoundTrip=" +
                text.equals(new String(text.getBytes(StandardCharsets.UTF_16),
                        StandardCharsets.UTF_16)));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CharsetEncodingDemo.java
java CharsetEncodingDemo
```

**Verified stdout:**

```text
utf16Units=4
codePoints=3
UTF8=41 E2 82 AC F0 9F 98 80
UTF16BE=00 41 20 AC D8 3D DE 00
UTF16LE=41 00 AC 20 3D D8 00 DE
UTF16=FE FF 00 41 20 AC D8 3D DE 00
utf8RoundTrip=true
utf16RoundTrip=true
```

### 3.1. Comparing the Results

| Java Constant | Byte Sequence Output | Characteristics |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | `41 E2 82 AC F0 9F 98 80` | UTF-8 byte sequence, no BE/LE choice needed |
| `StandardCharsets.UTF_16BE` | `00 41 20 AC D8 3D DE 00` | Each UTF-16 code unit written high byte first |
| `StandardCharsets.UTF_16LE` | `41 00 AC 20 3D D8 00 DE` | Each UTF-16 code unit written low byte first |
| `StandardCharsets.UTF_16` | `FE FF 00 41 20 AC D8 3D DE 00` | Java's `UTF_16` encoder writes a big-endian BOM in the example |

In UTF-16BE, code unit `U+0041` is output as `00 41`. In UTF-16LE, it is output as `41 00`. This is **how the bytes of 16-bit code units are ordered within a specific charset**, not the byte order of every other numeric field in the same payload.

**Note:** `UTF_16` (without BE/LE suffix) has BOM behavior governed by Java's charset contract. Do not infer from the example that *every UTF-16 file in the world must have a BOM*, or that every system must write big-endian. For reliable communication, both sides must agree on the **exact charset** and BOM rules.

### 3.2. Why `String.format("%02X", b & 0xFF)`?

Java `byte` is signed from `-128` to `127`. The `& 0xFF` mask converts it to 0–255 to print exactly two hex digits. Do not use `Integer.toHexString(b)` directly to print individual bytes when values may be negative, as it can produce unwanted sign-extended representations.

In this lesson, `hex` is solely a helper function to inspect bytes; it does not itself perform encoding/decoding or alter byte order.

### 3.3. Round-Trip Only Succeeds When Using the Same Rules

The two lines `utf8RoundTrip=true` and `utf16RoundTrip=true` show that encoding and decoding with the **corresponding charset** restores the illustrative string accurately. They **do not prove** that UTF-8 bytes can be decoded with UTF-16 or vice versa.

When working with arbitrary data that may contain invalid Unicode surrogates or characters unrepresentable in the chosen charset, behavior depends on the encoder/decoder policy and must be handled separately. Do not treat a successful round-trip on one valid Unicode string as proof that all real-world bytes are valid.

## 4. Byte Order Applies Specifically to Multi-Byte Numbers

A Java `int` is 32 bits. Example value:

```text
0x01020304

Big-endian:     01 02 03 04
Little-endian:  04 03 02 01
```

**The numeric value does not change.** Only the order of the bytes in the external memory/stream representation is being chosen. In Java, when working with `ByteBuffer`:

```java
ByteBuffer buffer = ByteBuffer.allocate(4);
buffer.order(ByteOrder.LITTLE_ENDIAN);
buffer.putInt(0x01020304);
byte[] result = buffer.array(); // 04 03 02 01
```

This is an illustrative snippet; import `java.nio.ByteBuffer` and `java.nio.ByteOrder`. The buffer's byte-order flag controls the corresponding **multi-byte read/write operations** such as `putShort`, `putInt`, `putLong`, `putChar`, and their corresponding `get...` methods. By contrast, `put(byte[])` **places existing bytes into the buffer** and does not re-encode characters or reverse the source byte sequence.

### 4.1. Program B — `NumberByteOrderDemo.java`

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

public final class NumberByteOrderDemo {
    private static String hex(byte[] data) {
        StringBuilder out = new StringBuilder();
        for (byte b : data) {
            if (out.length() > 0) out.append(' ');
            out.append(String.format("%02X", b & 0xFF));
        }
        return out.toString();
    }

    public static void main(String[] args) {
        int number = 0x01020304;
        byte[] big = ByteBuffer.allocate(4).order(ByteOrder.BIG_ENDIAN)
                .putInt(number).array();
        byte[] little = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN)
                .putInt(number).array();
        System.out.println("big=" + hex(big));
        System.out.println("little=" + hex(little));
        System.out.println("readBigCorrect=" + ByteBuffer.wrap(big)
                .order(ByteOrder.BIG_ENDIAN).getInt());
        System.out.println("readBigAsLittle=" + ByteBuffer.wrap(big)
                .order(ByteOrder.LITTLE_ENDIAN).getInt());
        ByteBuffer mixed = ByteBuffer.allocate(6)
                .order(ByteOrder.LITTLE_ENDIAN);
        mixed.putInt(number);
        mixed.put("A".getBytes(StandardCharsets.UTF_16BE));
        System.out.println("mixedLittleIntBigText=" + hex(mixed.array()));
        ByteBuffer codeUnit = ByteBuffer.allocate(2)
                .order(ByteOrder.LITTLE_ENDIAN);
        codeUnit.putChar('A');
        System.out.println("putCharLittle=" + hex(codeUnit.array()));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 NumberByteOrderDemo.java
java NumberByteOrderDemo
```

**Exact stdout:**

```text
big=01 02 03 04
little=04 03 02 01
readBigCorrect=16909060
readBigAsLittle=67305985
mixedLittleIntBigText=04 03 02 01 00 41
putCharLittle=41 00
```

### 4.2. Key Observations

- `big` and `little` differ in byte order, yet were produced from the **same `int number`**.
- `readBigCorrect` reads `01 02 03 04` as big-endian and gets the decimal value `16909060`, which is `0x01020304`.
- `readBigAsLittle` reads the **same four bytes** as little-endian and gets `67305985`, which is `0x04030201`. This is a classic endianness bug.
- `mixed` is configured as `LITTLE_ENDIAN`. `putInt(number)` writes `04 03 02 01`, but `put("A".getBytes(UTF_16BE))` **does not** reverse the bytes from the encoder; it keeps `00 41`. Thus the total is `04 03 02 01 00 41`.
- `putChar('A')` writes a **16-bit UTF-16 code unit** using the buffer's byte order, so in little-endian it produces `41 00`. This **does not turn `ByteBuffer.putChar` into a charset encoder for arbitrary Unicode text**, especially for characters requiring surrogate pairs.

### 4.3. Why Is the Mixed Example Valid?

Because a binary record can define each field differently:

```text
Field 1: 4 bytes of int, little-endian
Field 2: 2 bytes of a UTF-16BE code unit/text
```

There is no rule that “every field in the same message must share the same endianness”. Some formats define all numeric fields uniformly; others define separate groups. What matters is **specifying each field clearly** and ensuring encoder and decoder on both sides do the same thing.

## 5. What Is a BOM (Byte Order Mark), and What Is It Not?

A **BOM** is a byte marker used in some Unicode representations to help identify byte order or signal how data should be interpreted. The associated code point is `U+FEFF`.

With UTF-16, the leading bytes are commonly interpreted as:

| First two bytes | Common meaning in UTF-16 with BOM |
| --- | --- |
| `FE FF` | BOM indicating big-endian |
| `FF FE` | BOM indicating little-endian |

However, **a BOM is not a universal label** for every field in an entire file. For instance, a record may have a 4-byte little-endian header and a UTF-16BE payload with a BOM: the BOM relates to the UTF-16 text portion and does not change the byte order of the 4-byte header.

### 5.1. Java's `UTF_16` vs `UTF_16BE/LE` Differ

Among Java's standard charsets:

- `StandardCharsets.UTF_16` is the BOM-aware form of UTF-16. Its Java decoder recognizes BE/LE BOMs to select byte order; when no BOM is present, it defaults to big-endian per Java's charset contract.
- `StandardCharsets.UTF_16BE` explicitly specifies big-endian byte order.
- `StandardCharsets.UTF_16LE` explicitly specifies little-endian byte order.
- With the `UTF_16BE`/`UTF_16LE` decoders, **do not assume a BOM is automatically stripped** the way the `UTF_16` decoder handles it: a leading `U+FEFF` may be decoded into a **character inside `String`**.
- When using Java's `UTF_16` encoder, the illustrative output starts with `FE FF`. With `UTF_16BE` and `UTF_16LE`, the example does not emit a leading BOM.

This must be verified against the **actual format**. Do not rely on “similar” charset names and skip a few leading bytes in every case.

### 5.2. Program C — `BomDecodeDemo.java`

```java
import java.nio.charset.StandardCharsets;

public final class BomDecodeDemo {
    private static String points(String text) {
        StringBuilder sb = new StringBuilder();
        text.codePoints().forEach(cp -> {
            if (sb.length() > 0) sb.append(' ');
            sb.append(String.format("U+%04X", cp));
        });
        return sb.toString();
    }

    public static void main(String[] args) {
        byte[] beBom = {(byte) 0xFE, (byte) 0xFF, 0, 65};
        byte[] leBom = {(byte) 0xFF, (byte) 0xFE, 65, 0};
        System.out.println("genericBE=" + points(
                new String(beBom, StandardCharsets.UTF_16)));
        System.out.println("genericLE=" + points(
                new String(leBom, StandardCharsets.UTF_16)));
        System.out.println("explicitLE=" + points(
                new String(leBom, StandardCharsets.UTF_16LE)));
        System.out.println("wrongEndian=" + points(
                new String(new byte[]{0, 65}, StandardCharsets.UTF_16LE)));
        System.out.println("unmarkedGeneric=" + points(
                new String(new byte[]{0, 65}, StandardCharsets.UTF_16)));
        System.out.println("utf8BOM=" + points(new String(
                new byte[]{(byte) 0xEF, (byte) 0xBB, (byte) 0xBF, 65},
                StandardCharsets.UTF_8)));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BomDecodeDemo.java
java BomDecodeDemo
```

**Stdout:**

```text
genericBE=U+0041
genericLE=U+0041
explicitLE=U+FEFF U+0041
wrongEndian=U+4100
unmarkedGeneric=U+0041
utf8BOM=U+FEFF U+0041
```

### 5.3. Case-by-Case Analysis

1. `beBom` has `FE FF 00 41`: the `UTF_16` decoder recognizes the BE BOM and returns a string containing only `A`, so the code points are `U+0041`.
2. `leBom` has `FF FE 41 00`: the `UTF_16` decoder recognizes the LE BOM and still returns `A`.
3. Using the **explicit `UTF_16LE` decoder** on `FF FE 41 00`: output contains `U+FEFF` followed by `A`. The BOM here is not automatically stripped as it is when using `UTF_16`.
4. Reading `00 41` with `UTF_16LE` interprets the code unit as `U+4100`, **not `U+0041`**. This is a byte-order error **within the UTF-16 format**.
5. Reading unmarked `00 41` with `UTF_16` produces `A`, reflecting Java's default BE rule when no BOM is present.
6. `EF BB BF` is the byte form called the **UTF-8 BOM/signature**. With Java's UTF-8 decoder in the experiment, it is decoded as code point `U+FEFF` preceding `A`. UTF-8 does not need a BOM to distinguish BE/LE, and `EF BB BF` must not be interpreted as a marker “selecting little-endian” for UTF-8.

**Interoperability note:** Some applications intentionally strip a UTF-8 BOM before parsing text; others preserve `U+FEFF`. If the input format has signature rules, follow those rules. Do not delete every `U+FEFF` throughout an entire string, because a `U+FEFF` character is not implicitly metadata at every position.

## 6. Mojibake: Decoding the Right Bytes with the Wrong Charset

**Mojibake** is when text displays wrongly because bytes were interpreted using an incorrect charset. It is **different** from reading an `int` with the wrong byte order.

For example, the character `€` has UTF-8 bytes:

```text
E2 82 AC
```

If the receiver uses a single-byte charset like ISO-8859-1 to decode those three bytes, it will produce three different code points instead of `U+20AC`. This example uses ISO-8859-1 **only to illustrate wrong-charset reading and compatibility with existing data**, not as a recommendation to choose that encoding for new applications.

### 6.1. Two Distinct Kinds of Mistakes

| Discrepancy | Bytes read | Wrong choice | Consequence |
| --- | --- | --- | --- |
| Mojibake | `E2 82 AC` | Decode UTF-8 bytes as ISO-8859-1 | Different code points instead of `€` |
| Wrong integer endianness | `01 02 03 04` | Read as little instead of big | `0x04030201` instead of `0x01020304` |
| Wrong UTF-16 endianness | `00 41` | Decode UTF-16LE instead of UTF-16BE | `U+4100` instead of `U+0041` |
| Misunderstood BOM | `FF FE 41 00` | Use unsuitable decoder/contract | `U+FEFF` may appear in text or decode wrongly |
| Wrong-endian length header | `03 00 00 00` | Read as big instead of little | 50,331,648 instead of 3 |

Both bugs occur on a **byte array**, yet the question to fix them is different. Do not try to patch mojibake by swapping bytes via trial and error; identify the **original charset**. Do not patch a wrong numeric field by changing `UTF_8` to `UTF_16LE`; use the right byte order when reading the number.

## 7. Program D — Wrong-Charset Decoding and Handling Corrupted UTF-8 Bytes

Save as **`DecoderMismatchDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class DecoderMismatchDemo {
    private static String hex(byte[] data) {
        StringBuilder out = new StringBuilder();
        for (byte b : data) {
            if (out.length() > 0) out.append(' ');
            out.append(String.format("%02X", b & 0xFF));
        }
        return out.toString();
    }

    private static String points(String text) {
        StringBuilder sb = new StringBuilder();
        text.codePoints().forEach(cp -> {
            if (sb.length() > 0) sb.append(' ');
            sb.append(String.format("U+%04X", cp));
        });
        return sb.toString();
    }

    public static void main(String[] args) {
        byte[] utf8 = "\u20AC".getBytes(StandardCharsets.UTF_8);
        String correct = new String(utf8, StandardCharsets.UTF_8);
        String wrong = new String(utf8, StandardCharsets.ISO_8859_1);
        System.out.println("utf8Bytes=" + hex(utf8));
        System.out.println("correct=" + points(correct));
        System.out.println("wrong=" + points(wrong));
        System.out.println("wrongReencoded=" +
                hex(wrong.getBytes(StandardCharsets.UTF_8)));

        byte[] malformed = {(byte) 0xC3, (byte) 0x28};
        System.out.println("replacement=" +
                points(new String(malformed, StandardCharsets.UTF_8)));
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(malformed));
            System.out.println("unexpected-success");
        } catch (CharacterCodingException e) {
            System.out.println("strictFailure=" + e.getClass().getSimpleName());
        }
    }
}
```

Run command:

```bash
javac --release 17 -encoding UTF-8 DecoderMismatchDemo.java
java DecoderMismatchDemo
```

**Exact stdout:**

```text
utf8Bytes=E2 82 AC
correct=U+20AC
wrong=U+00E2 U+0082 U+00AC
wrongReencoded=C3 A2 C2 82 C2 AC
replacement=U+FFFD U+0028
strictFailure=MalformedInputException
```

### 7.1. Explaining the Decoding Failures

- When using UTF-8 properly, `E2 82 AC` produces `U+20AC`.
- When decoded as ISO-8859-1, each byte becomes an independent code point: `U+00E2`, `U+0082`, `U+00AC`.
- Re-encoding that wrong string as UTF-8 turns the bytes into `C3 A2 C2 82 C2 AC`. **Re-encoding does not automatically fix mojibake**; it only turns the already wrong code points into a different byte sequence.
- With `C3 28`, byte `C3` starts a UTF-8 sequence needing a valid next byte; `28` does not satisfy that.
- `new String(malformed, UTF_8)` uses replacement behavior for corrupted bytes per the API, producing `U+FFFD U+0028` in the example.
- `CharsetDecoder` configured with `REPORT` throws `MalformedInputException` instead of silently replacing data. `REPORT` is especially appropriate when **the format requires valid UTF-8**, such as ingesting data that must preserve accuracy or validating input data.

### 7.2. Invalid Bytes Are Not the Same as “Wrong Endianness”

Mojibake caused by using another charset can produce a **valid Unicode string with the wrong meaning** without throwing an exception. Conversely, a byte sequence invalid under UTF-8 can be replaced with `U+FFFD` or rejected by the decoder depending on policy.

Swapping bytes or changing `ByteBuffer.order` **does not fix** either problem. For data supplied externally, determine the charset from the contract, defined headers, reliable HTTP metadata, or official format documentation; do not guess from a few displayed characters.

### 7.3. When Should You Use a Strict Decoder?

- Data must follow a defined format, with no character loss allowed.
- Untrusted input data where bad encoding must be rejected before parsing.
- Checksum/signature sections or identifier processing requiring exact code point preservation.

Meanwhile, for a user-facing text viewer, a replacement policy may be acceptable if already specified. Choose according to the contract, and do not equate “throws no exception” with valid data.

## 8. Mixed Records: Integer Header and Text Payload

A real-world binary format often has at least two parts:

```text
[length: 4 bytes little-endian] [payload: UTF-8 text bytes]
```

Two independent rules:

1. `length` is the **byte count of the payload**, encoded as a 4-byte `int` in little-endian.
2. `payload` is **UTF-8 bytes** produced from text; byte order follows UTF-8 and is not reversed by `ByteBuffer.order`.

If the sender uses little-endian for length while the receiver reads big-endian, the receiver may think a 3-byte payload is 50,331,648 bytes long. This is not a character-encoding bug; it is a **bug reading the numeric field**.

### 8.1. Program E — `MixedRecordDemo.java`

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

public final class MixedRecordDemo {
    private static String hex(byte[] data) {
        StringBuilder out = new StringBuilder();
        for (byte b : data) {
            if (out.length() > 0) out.append(' ');
            out.append(String.format("%02X", b & 0xFF));
        }
        return out.toString();
    }

    private static byte[] encode(String text) {
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(4 + payload.length)
                .order(ByteOrder.LITTLE_ENDIAN)
                .putInt(payload.length)
                .put(payload)
                .array();
    }

    private static String decode(byte[] record) {
        ByteBuffer buffer = ByteBuffer.wrap(record)
                .order(ByteOrder.LITTLE_ENDIAN);
        if (buffer.remaining() < 4) {
            throw new IllegalArgumentException("header missing");
        }
        int length = buffer.getInt();
        if (length < 0 || length > buffer.remaining()) {
            throw new IllegalArgumentException("bad length");
        }
        byte[] payload = new byte[length];
        buffer.get(payload);
        if (buffer.hasRemaining()) {
            throw new IllegalArgumentException("trailing data");
        }
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        String input = "C\u00E0";
        byte[] record = encode(input);
        System.out.println("record=" + hex(record));
        System.out.println("decodedMatches=" + input.equals(decode(record)));
        System.out.println("bigEndianHeader=" + ByteBuffer.wrap(record)
                .order(ByteOrder.BIG_ENDIAN).getInt());
        try {
            byte[] bad = record.clone();
            bad[0] = 50;
            decode(bad);
            System.out.println("unexpected-success");
        } catch (IllegalArgumentException ex) {
            System.out.println("invalidHeader=" + ex.getMessage());
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MixedRecordDemo.java
java MixedRecordDemo
```

**Stdout:**

```text
record=03 00 00 00 43 C3 A0
decodedMatches=true
bigEndianHeader=50331648
invalidHeader=bad length
```

### 8.2. Why Does Encoding Produce Those Exact Bytes?

`input` is `"Cà"`:

- `C` corresponds to UTF-8 byte `43`.
- `à` (U+00E0) corresponds to two UTF-8 bytes `C3 A0`.
- The payload is therefore **3 bytes** long, even though `String.length() == 2` UTF-16 code units and there are 2 code points.
- Header `int length = 3` is written in little-endian as `03 00 00 00`.
- `buffer.put(payload)` copies the UTF-8 bytes verbatim: `43 C3 A0`.

Result:

```text
03 00 00 00 | 43 C3 A0
  int LE    | text UTF-8
```

In the example, `bigEndianHeader` reads the first four bytes as big-endian, yielding `0x03000000` = `50331648`. **Choosing the right UTF-8 charset for the text part does not fix an error in reading length.**

### 8.3. Guards When Reading Headers from Untrusted Data

Before allocating `new byte[length]`, you must check:

- Whether the record has at least 4 bytes for the header.
- `length` is non-negative.
- `length` does not exceed the remaining bytes.
- Whether there is an **application size limit**, such as a few megabytes, instead of blindly trusting external data.
- Whether the protocol allows trailing bytes; the demo rejects them.
- Whether the text is valid UTF-8; the demo uses `new String` (which has a replacement policy), so if strict UTF-8 is needed, replace it with a decoder configured with `CodingErrorAction.REPORT`.

**Additional note for the demo:** `ByteBuffer.allocate(4 + payload.length)` is meant for small, controlled payloads. In applications handling very large inputs, cap `payload.length` and avoid integer overflow when adding sizes before allocation.

### 8.4. Byte Order Does Not Change When Calling `buffer.put(payload)`

Even when the buffer is set to `LITTLE_ENDIAN`, `put(byte[])` simply copies the byte sequence verbatim. It does not know that `payload` is UTF-8, does not know what Unicode characters are, and does not automatically convert from UTF-8 to UTF-16LE.

If encoder and decoder on both sides disagree, text content can still be wrong even when the length header is read properly. Therefore, test numeric fields and payloads **separately**.

## 9. On `ByteBuffer.putChar` and UTF-16: Close, Yet Not Fully Equivalent

A Java `char` is a **16-bit UTF-16 code unit**. `ByteBuffer.putChar` writes **two bytes** of that code unit according to the buffer's byte order.

```java
ByteBuffer b = ByteBuffer.allocate(2)
        .order(ByteOrder.LITTLE_ENDIAN);
b.putChar('A'); // 41 00
```

This is an illustrative snippet, requiring `ByteBuffer` and `ByteOrder` imports. For `'A'` in the BMP, the result matches the two UTF-16LE bytes of the character `A`. However:

- A Unicode code point outside the BMP uses **two `char`s (a surrogate pair)**.
- `putChar` writes only one code unit; it **does not split code points into surrogate pairs** like a full charset encoder.
- `putChar` does not manage a BOM or policies for invalid Unicode data.
- When you need to encode a `String` into UTF-16LE, use `text.getBytes(StandardCharsets.UTF_16LE)` or the corresponding `CharsetEncoder`.

Do not equate “choosing endianness for `char`” with “designing a completely correct Unicode system”.

## 10. Default Charset and Default Byte Order: Do Not Rely Implicitly

In Java code there are APIs that allow omitting the charset parameter, such as `String.getBytes()` and `new String(byte[])`. Those overloads use the **default charset** of the environment/runtime depending on version and configuration; for data transferred between systems, **avoid relying on defaults**.

Write explicitly:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
```

This illustrative snippet requires `text` and importing `StandardCharsets`. In new programs, Unicode text exchanged over network/files generally chooses UTF-8 when the format allows. If an external contract requires UTF-16LE or another specific charset, follow that contract explicitly.

For `ByteBuffer`, the default byte order of a new buffer is normally `BIG_ENDIAN` per the API contract, yet when a format requires a specific order, **always call `order(...)` explicitly where the buffer is created/read**:

```java
ByteBuffer out = ByteBuffer.allocate(4)
        .order(ByteOrder.LITTLE_ENDIAN);
out.putInt(42);

ByteBuffer in = ByteBuffer.wrap(out.array())
        .order(ByteOrder.LITTLE_ENDIAN);
int value = in.getInt(); // 42
```

This is an illustrative snippet. The goal is not “every application chooses little-endian”; the goal is that **sender and receiver follow the same format**.

### 10.1. Do Not Infer Endianness from the Operating System or CPU

A protocol can specify big-endian regardless of whether the sending machine's CPU is little-endian. `ByteOrder.nativeOrder()` reports the native byte order of the specific environment, but **is not a substitute for a protocol specification**.

Reading files/packets using `nativeOrder()` just because the machine runs on a certain CPU risks bugs when switching platforms or communicating across systems. Always prefer the byte order specified by the protocol.

### 10.2. Do Not Rely on Hex Representation in a Debugger to Guess the Charset

A byte sequence could be:

- UTF-8 text.
- UTF-16 code units.
- Numeric headers.
- Compressed/encrypted data.
- A mixed binary sequence containing multiple fields.

To understand the meaning, you need a **schema**. Hex bytes alone are not enough to conclude whether they are text or integers.

## 11. Text File I/O vs. Binary File I/O: Choosing the Right API

### 11.1. When the File Is Text

Use text APIs with a specified charset, for example:

```java
Path file = Path.of("message.txt");
Files.writeString(file, text, StandardCharsets.UTF_8);
String loaded = Files.readString(file, StandardCharsets.UTF_8);
```

The illustrative snippet requires importing `java.nio.file.Path`, `java.nio.file.Files`, `java.nio.charset.StandardCharsets`, and a `text` variable. `Files.writeString`/`readString` are available on modern JDKs; the goal is to avoid charset ambiguity. When an application processes large files, buffered readers/writers can be used with try-with-resources for resource management.

With UTF-8 text as above, there is no need to set `ByteOrder.LITTLE_ENDIAN` for `Files.writeString`. Integer byte order is not a parameter of UTF-8 encoding.

### 11.2. When the File Is a Binary Record

Use `ByteBuffer` or an explicit codec to write numeric fields, and an encoder for text fields:

```java
byte[] nameBytes = name.getBytes(StandardCharsets.UTF_8);
ByteBuffer out = ByteBuffer.allocate(4 + nameBytes.length)
        .order(ByteOrder.LITTLE_ENDIAN);
out.putInt(nameBytes.length);
out.put(nameBytes);
byte[] record = out.array();
```

This is an illustrative snippet requiring `name` and importing `ByteBuffer`, `ByteOrder`, `StandardCharsets`. For data beyond demo scope, add payload/overflow bounds as in section 8.

**Important note:** Writing `String.length()` into the header and then writing UTF-8 bytes is a common bug. If the string contains multi-byte characters, `length()` does not equal the byte count. You must write `nameBytes.length`, unless the protocol truly defines length in another unit and the decoder follows it identically.

### 11.3. When a File Contains Both Text and Binary Fields

It might look like:

```text
Magic bytes | version | length (int, LE) | UTF-8 payload | checksum
```

Explicitly document **byte offsets, widths, endianness for numeric fields, charset, and byte length for payloads**. Simply stating “this is a UTF-8 file” is insufficient, because the header or checksum may not be text. Conversely, stating only “little-endian file” is not enough to decode the text payload.

## 12. Common Misconceptions

### 12.1. “Little-endian UTF-8” and “Big-endian UTF-8”

UTF-8 does not define BE/LE variants like UTF-16. Reversing UTF-8 bytes alters or corrupts the encoded sequence. If a format has little-endian integers alongside UTF-8, phrase it as “little-endian header; UTF-8 payload”, rather than attributing byte order to UTF-8 itself.

### 12.2. “Changing `ByteBuffer.order` Changes the String Encoding”

Incorrect. `ByteBuffer.order` affects the buffer's corresponding multi-byte `get/put` operations, not how `StandardCharsets.UTF_8`/`UTF_16BE` encodes a string. `buffer.put(encodedBytes)` copies the data as is.

### 12.3. “A UTF-8 BOM Means the File Is Little-Endian”

False. `EF BB BF` is a UTF-8 signature/BOM marker in some files, and **does not indicate big/little-endianness** for UTF-8. On Java's UTF-8 decoder in the example, it appears as `U+FEFF`.

### 12.4. “UTF-16 Always Has a BOM”

Incorrect. `UTF_16BE` and `UTF_16LE` are explicit choices; many endianness-based formats are defined without a BOM. With Java's generic `UTF_16`, the decoder has its own BOM/default-BE rules.

### 12.5. “A Little-Endian ByteBuffer Automatically Produces UTF-16LE”

False. If you call `put(byte[])` with UTF-16BE bytes, the buffer copies them verbatim. If you call `putChar`, you are only writing code units in the buffer's byte order, without managing full encoding/BOM/Unicode text rules.

### 12.6. “A Three-Character String Needs Three UTF-8 Bytes”

Incorrect. Different characters have different UTF-8 byte sizes. `"A€😀"` has 3 code points yet 8 UTF-8 bytes; `String.length()==4` because of the surrogate pair. If a header stores the byte count, take `encodedBytes.length`.

### 12.7. “`new String(bytes)` Always Reads UTF-8 Properly”

Do not rely on the default overload when data must interoperate across systems. Specify the charset explicitly. For invalid data, choose the proper decoder policy rather than assuming any arbitrary overload will always throw an error.

### 12.8. “Mojibake Is Fixed by Swapping Bytes”

Usually no. Mojibake is an issue of using the wrong charset or decoding/encoding wrongly across multiple steps. Pairwise byte swapping does not recover the original code points by default. You must understand the transmission path and original format.

### 12.9. “If the Header Number Is Read Wrongly but the Charset Is Right, the Record Is Still Fine”

False. A wrong-endian length header can cause the parser to over-allocate, report missing data, or truncate the payload. Decoding text accurately does not fix length/offset errors.

### 12.10. “Decode Errors Always Throw an Exception”

Incorrect. Many text-decoding methods have a **replacement policy** and produce `U+FFFD` for corrupted bytes. If data needs strict validation, configure `CharsetDecoder` with `CodingErrorAction.REPORT`.

### 12.11. “Native Order Is the Protocol Order”

Incorrect. A format is defined independently of the CPU. Do not choose `ByteOrder.nativeOrder()` to parse external data just because it seems optimal on the current machine.

### 12.12. “Choosing UTF-16LE for Text Means Every `int` Is Also Little-Endian”

No such inference exists. A mixed record can have separate rules per field. You need a detailed schema rather than inferring from one field's charset.

## 13. Byte-Level Test Matrix

The following table summarizes the verified vectors:

| Input / Handling | Observed Bytes or Values | Conclusion |
| --- | --- | --- |
| `"A€😀"` encoded as UTF-8 | `41 E2 82 AC F0 9F 98 80` | No endianness needed for UTF-8 |
| Same string encoded as UTF-16BE | `00 41 20 AC D8 3D DE 00` | High byte of code unit first |
| Same string encoded as UTF-16LE | `41 00 AC 20 3D D8 00 DE` | Low byte of code unit first |
| Same string encoded as Java `UTF_16` | `FE FF 00 41 20 AC D8 3D DE 00` | Includes BE BOM in Java output |
| `FE FF 00 41` decoded with Java `UTF_16` | `U+0041` | Recognizes BE BOM |
| `FF FE 41 00` decoded with Java `UTF_16` | `U+0041` | Recognizes LE BOM |
| `FF FE 41 00` decoded with Java `UTF_16LE` | `U+FEFF U+0041` | Explicit LE does not strip U+FEFF like generic |
| `EF BB BF 41` decoded as UTF-8 in Java demo | `U+FEFF U+0041` | UTF-8 BOM does not indicate endianness |
| `0x01020304` written via `putInt` BE | `01 02 03 04` | Big-endian numeric |
| `0x01020304` written via `putInt` LE | `04 03 02 01` | Little-endian numeric |
| `01 02 03 04` read via `getInt` LE | `0x04030201` | Wrong endianness causes wrong number |
| `"€"` UTF-8 decoded as ISO-8859-1 | `U+00E2 U+0082 U+00AC` | Mojibake due to wrong charset |
| `C3 28` decoded as UTF-8 with replacement | `U+FFFD U+0028` | Invalid UTF-8 byte replaced |
| `C3 28` decoded as UTF-8 strict | `MalformedInputException` | Strict validation detects error |
| `"Cà"` written with int LE length + UTF-8 payload | `03 00 00 00 43 C3 A0` | Header and text have two independent rules |
| Reading `03 00 00 00` as BE | `50331648` | Wrong-endian header can be very dangerous |

### 13.1. Test-Writing Procedure

1. Use an **ASCII-only** test vector to establish a baseline.
2. Add multi-byte UTF-8 characters (`€`, `à`) and non-BMP code points (`😀`).
3. Verify output using **hex bytes**, not just strings printed on the terminal; terminals have their own charset configurations.
4. Test UTF-16BE, UTF-16LE, and UTF-16 with/without BOM per the contract.
5. For integers, test values like `0x01020304` so byte order is obvious rather than `0` or `1` (since small values easily hide endianness bugs).
6. Build record parsers with both right and wrong byte orders; ensure out-of-bounds header lengths are blocked.
7. Construct malformed UTF-8 and verify replacement or REPORT policy.
8. Perform encode/decode round-trips with the right charset; do not treat that as proof of cross-language interoperability before testing against the external endpoint.
9. When non-Java systems are involved, use a shared **public hex test vector**, verifying byte order and charset for each field.
10. Check metadata/version/width if the format requires them, not just the resulting String.

### 13.2. When to Compare Bytes vs. When to Compare Text

If verifying a **protocol**, compare encoded bytes against expected hex. If only checking text semantics after decoding under a lossless contract, `String.equals` may suffice for the content — provided you know the decoder used the right charset and did not silently replace corrupted characters.

If a protocol has a BOM, comparing raw bytes still requires considering valid BOMs under the contract. Two payloads with the same text yet different BOMs or byte orders may **not be equal at the byte level**, even if interpreted into identical text by an appropriate decoder.

## 14. Project Practice: API Design Checklist

Before writing an adapter that reads/writes a file/socket:

- [ ] Distinguished whether the source is text, numeric binary, or a mixed record.
- [ ] Selected an **explicit** charset for every text field.
- [ ] Not inferring byte length from `String.length()` when using UTF-8.
- [ ] Specified explicit byte order for multi-byte fields.
- [ ] Not using `ByteOrder.nativeOrder()` as a substitute for the wire contract.
- [ ] If UTF-16 is used, determined BE/LE, BOM, and behavior on input without BOM.
- [ ] If UTF-8 BOM may appear, defined whether to keep/strip the signature per spec.
- [ ] Tested non-ASCII and non-BMP characters.
- [ ] Checked header length for negative values, buffer overflow, quota overflow, integer overflow, and trailing data.
- [ ] Defined policy for malformed/unmappable sequences (REPORT or replacement) per contract.
- [ ] Included byte-level test vectors for `0x01020304` and multilingual text.
- [ ] Not reversing bytes of UTF-8 text when handling header endianness.
- [ ] Included sender → receiver tests using the exact API/format in use.
- [ ] For critical data, not relying on a one-time visually correct byte-stream check; automated regression tests exist.

## 15. Self-Study Exercises

**Exercise 1 — Two concepts.** Explain in one sentence each: choosing `StandardCharsets.UTF_8` and choosing `ByteOrder.LITTLE_ENDIAN`. Why can they be used inside the same serialization function?

**Exercise 2 — Computing bytes.** Predict the bytes of `"A€"` when encoded in UTF-8, UTF-16BE, and UTF-16LE. Run `CharsetEncodingDemo` to verify.

**Exercise 3 — Code points and code units.** For `"A€😀"`, why are there 3 code points yet `String.length() == 4`? How many bytes does the UTF-8 result have?

**Exercise 4 — Header endianness.** Rewrite `NumberByteOrderDemo` using `0x0A0B0C0D`. Predict the BE/LE bytes and the value obtained when using a wrong-endian decoder.

**Exercise 5 — UTF-16 BOM.** Why do `new String(FF FE 41 00, UTF_16)` and `new String(FF FE 41 00, UTF_16LE)` yield different code point counts in the Java experiment? State the role of `U+FEFF`.

**Exercise 6 — UTF-8 BOM.** Data `EF BB BF 41` contains a `U+FEFF` character when decoded with Java `UTF_8`. How would you handle this marker if a format allows only the letter `A` and forbids a signature?

**Exercise 7 — Mojibake.** Take the UTF-8 bytes of `€` and decode them as ISO-8859-1 as a counterexample. Compare code points and bytes after re-encoding as UTF-8. Why does re-encoding not recover the original data?

**Exercise 8 — Strict decoding.** Try UTF-8 bytes `C3 28`. Compare `new String(bytes, UTF_8)` with `UTF_8.newDecoder().onMalformedInput(REPORT)`. When is each policy appropriate?

**Exercise 9 — Mixed record.** Modify `MixedRecordDemo` to change the 4-byte length to big-endian while updating the decoder to match the contract. Does the UTF-8 payload need to change byte order?

**Exercise 10 — Fixing a header bug.** A receiver gets `03 00 00 00 43 C3 A0` yet reads the first 4 bytes as `50331648`. Determine whether the bug is in charset or byte order; why should you not allocate an array based on that wrong number?

**Exercise 11 — Interoperability.** A non-Java service sends `UTF-16LE` without a BOM. Choose the right decoder and test with `41 00 AC 20`. What could happen if the author used generic `UTF_16` instead of `UTF_16LE`?

**Exercise 12 — API review.** A method accepts a `String`, writes `getBytes()` without passing a charset, and then `putInt(length)` without choosing an order. List every implicit assumption and rewrite it using `StandardCharsets.UTF_8`, `ByteOrder`, and a length computed from actual byte count.

## Official Documentation Still Applicable

- [Java SE 17 — `java.nio.charset.StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): constants for UTF-8, UTF-16BE, UTF-16LE, UTF-16, and standard charsets.
- [Java SE 17 — `java.nio.charset.Charset`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/Charset.html): charset concepts, byte/code-unit conversion, BOM.
- [Java SE 17 — `java.nio.charset.CharsetDecoder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetDecoder.html): how bytes are decoded into characters.
- [Java SE 17 — `java.nio.charset.CodingErrorAction`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, and handling invalid data.
- [Java SE 17 — `java.nio.ByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): `order`, `putInt`, `getInt`, `putChar`, and raw byte operations.
- [Java SE 17 — `java.nio.ByteOrder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteOrder.html): big-endian and little-endian.
- [Java SE 17 — `java.lang.String`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `getBytes(Charset)`, `String(byte[], Charset)`, `length()`, and `codePointCount()`.
- [Java SE 17 — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `readString`/`writeString` with explicit charsets.

**Conclusion:** **Charset** answers *how characters turn into bytes*; **byte order** answers *how the bytes of a multi-byte value are arranged*. UTF-8 does not have little/big-endian variants; UTF-16 has code-unit byte ordering and BOM rules that must be documented explicitly. For records containing both text and numbers, define the payload's charset and the header's endianness **separately**, verify with hex, handle invalid data properly, and do not rely on runtime defaults.