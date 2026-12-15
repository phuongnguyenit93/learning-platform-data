# String Constructors Taking Charset: Decoding Bytes into Text

## 1. Concept: Bytes Do Not Inherently Carry Character Meaning

A `byte[]` array only contains byte values. To interpret it as text, you need to know the **character encoding (`charset`)** used to produce those bytes.

For example, the character `é` has Unicode code point `U+00E9`. When encoded as UTF-8, it is represented by two bytes `C3 A9`. Reading those two bytes using a different charset can yield two different characters.

The `String` constructor taking a `Charset` performs the direction:

```text
byte[] + Charset decoding rules → String
```

This is **decoding**. The reverse direction is encoding a string into bytes, for example via `text.getBytes(charset)`.

Do not say "convert the string to UTF-8" when the code calls `new String(bytes, charset)`: the result of this operation is a `String`, not a new UTF-8 byte array.

The constructors taking a `Charset` object were added in Java 6 and remain appropriate in modern Java. Examples in this lesson use JDK 17+ and `StandardCharsets` constants to express the charset clearly.

## 2. The Two Main Overloads and How to Choose

```java
new String(byte[] bytes, Charset charset)
new String(byte[] bytes, int offset, int length, Charset charset)
```

These are call forms, not standalone programs.

| Form | Portion of Data Decoded |
| --- | --- |
| `String(bytes, charset)` | The entire array |
| `String(bytes, offset, length, charset)` | `length` bytes starting at index `offset` |

Use the full-array form when the array contains exactly the full text content to be read. Use the range form when the text is a slice inside a buffer, such as after the header of a message.

Both of these overloads have `Since: 1.6` in the current Javadoc. Do not confuse that milestone with:

- The milestone when the `String` class was introduced.
- The milestone of `Charset`.
- The milestone of the class containing the `StandardCharsets` constants.

`StandardCharsets` has existed since Java 7. Therefore, an example using `StandardCharsets.UTF_8` is a modern way of writing code for an API introduced in Java 6, not verbatim source code restricted strictly to Java 6 libraries.

## 3. Charset Is a Decoding Rule, Not a Label Attached to String

A simple example:

```java
String text = new String(bytes, StandardCharsets.UTF_8);
```

This line says: **interpret the input bytes as UTF-8**.

It does not do any of the following:

- Auto-detect the original charset.
- Inspect an HTTP description or a file's metadata.
- Attach a "UTF-8" attribute that can later be read back from the `String`.
- Turn arbitrary binary data into meaningful text.
- Repair bytes that were already corrupted beforehand.

Once you have a `String`, APIs such as `length()`, `charAt()`, and `codePoints()` operate on character content according to `String`'s model. If you need to output it as bytes, you must choose a charset for the new encoding operation.

### Same Bytes, Different Charsets

Consider an array with hex values:

```text
43 61 66 C3 A9
```

- Decoding as UTF-8 produces code points `U+0043 U+0061 U+0066 U+00E9`, i.e., `Café`.
- Decoding as ISO-8859-1 produces `U+0043 U+0061 U+0066 U+00C3 U+00A9`.

The ISO-8859-1 interpretation in the example still decodes cleanly without errors; the result is simply wrong relative to the meaning the sender intended to transmit. Therefore, **the absence of an exception does not prove the charset is right**.

The source of the charset must come from the data contract: file format, protocol, defined configuration, or agreement between writer and reader. Do not guess merely because a charset produced a string that looks readable.

## 4. Why Pass Charset Explicitly?

### Keeping Intent Right at the Data Read Site

Compare:

```java
String implicit = new String(bytes);
String explicit = new String(bytes, StandardCharsets.UTF_8);
```

This is an illustrative snippet, assuming a `bytes` variable already exists.

The first line uses the JVM environment's default charset. The second line states the UTF-8 contract explicitly at the decoding site.

Even when the current default charset happens to be UTF-8, being explicit still has value: readers of the code immediately know the data rule without having to infer it from environment configuration.

Do not pick one global charset and apply it to every input. A UTF-16LE file and a UTF-8 message can appear in the same application; each data stream requires its own proper charset.

### Standard Constants Instead of Error-Prone String Names

```java
StandardCharsets.UTF_8
StandardCharsets.ISO_8859_1
StandardCharsets.UTF_16LE
```

These constants are `Charset` objects for standard charsets guaranteed to be supported by the Java platform. Within the scope of this lesson, UTF-8 is the choice when data is specified to be UTF-8, not "the charset that is always right for all bytes".

The overload taking `Charset` does not declare the checked exception `UnsupportedEncodingException` like the overload taking a charset name string does. Once you have a valid `Charset` object, there is no need to catch that checked exception around this constructor call.

That does not mean the operation cannot fail: null arguments or invalid ranges can still cause exceptions.

If a charset name comes from dynamic configuration, you can use `Charset.forName(name)` at the configuration-reading boundary. Name lookup can fail due to an invalid or unsupported name; handle the error there instead of assuming user-supplied names always succeed.

`Charset` is immutable and can be shared across threads. `CharsetDecoder` is stateful and must not be shared arbitrarily across concurrent threads; the two types have different roles.

## 5. Offset and Length Are Measured in Bytes

With:

```java
new String(packet, 1, 5, StandardCharsets.UTF_8)
```

The JVM reads the range:

```text
packet[1], packet[2], packet[3], packet[4], packet[5]
```

`length=5` is the byte count, **not the end index** and **not the output character count**.

The valid range can be expressed by the conditions:

```text
offset >= 0
length >= 0
offset <= bytes.length - length
```

The final form avoids adding two large integers and checking a sum that could overflow. The constructor validates the range per its contract; there is no need to rewrite the bounds checks yourself unless there is a specific business reason.

If the values are invalid, the constructor throws an `IndexOutOfBoundsException`. Do not rely on a specific exception message or a specific subclass when handling range errors.

### Byte Count and String Length Can Differ

In the `Café` example above:

```text
UTF-8 byte count: 5
String.length(): 4
```

For a character outside the Unicode Basic Multilingual Plane such as `U+1F600`:

```text
UTF-8 byte count: 4
String.length(): 2
Code point count: 1
```

`String.length()` counts UTF-16 code units, not input bytes, and is not a general count of user-perceived characters.

Therefore, do not use `text.length()` to deduce with certainty how many bytes to read from a UTF-8 protocol.

### A Valid Array Range Can Still Slice a Character in Half

A slice lying completely within the array does not guarantee it contains a complete encoded sequence.

If `é` uses two bytes `C3 A9`, ending the slice right after `C3` leaves an incomplete UTF-8 sequence. This is not an array index error; it is a data error under the charset.

Two kinds of errors must be kept separate:

- Out of array bounds: invalid range.
- Slicing inside a multi-byte sequence: range may be valid, yet the decoded data is malformed.

## 6. How Does the Constructor Handle Malformed Bytes?

The two overloads taking `Charset` use **the charset's default replacement string** when encountering malformed or unmappable data.

With UTF-8 in the example:

```text
Input: C3 28
Resulting code points: U+FFFD U+0028
```

`C3` is not followed by a valid UTF-8 continuation byte. The constructor uses the replacement character for the invalid part and still decodes the parenthesis `(` from byte `28`.

Key points:

- The constructor can return a `String` even when the input is invalid.
- You should not treat successful `String` creation as strict UTF-8 validation.
- The replacement character does not recover lost original information.
- There is no universal rule that "every bad byte always produces one U+FFFD" across all malformed sequences and all charsets; follow the contract and decoding algorithm.

If data used for identifiers, parsing, or storage must remain exact, decide on an explicit error policy instead of silently accepting replacement.

### To Report Errors Instead of Replacing: Use CharsetDecoder

You can configure a decoder with the `REPORT` policy:

```java
String decoded = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
```

This is an illustrative snippet; it requires the corresponding imports and handling of `CharacterCodingException`.

A newly created decoder already defaults to `REPORT` for both error types; writing them explicitly in the example helps express the policy the code requires.

Using a strict decoder only proves that the bytes are valid according to the chosen charset. It does not prove that the charset is the one the sender intended, nor does it validate business rules of the text.

## 7. Runnable Example: Right Charset, Right Range, and Error Policy

File `StringCharsetDemo.java`:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.stream.Collectors;

public final class StringCharsetDemo {
    private static String codePoints(String value) {
        return value.codePoints()
                .mapToObj(cp -> String.format(Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    public static void main(String[] args) {
        byte[] bytes = {
                0x43, 0x61, 0x66, (byte) 0xC3, (byte) 0xA9
        };
        String text = new String(bytes, StandardCharsets.UTF_8);
        System.out.println("utf8=" + codePoints(text));
        System.out.println("bytes=" + bytes.length + " chars=" + text.length());

        String wrong = new String(bytes, StandardCharsets.ISO_8859_1);
        System.out.println("latin1=" + codePoints(wrong));
        System.out.println("same=" + text.equals(wrong));

        byte[] packet = {
                0x7C, 0x43, 0x61, 0x66, (byte) 0xC3, (byte) 0xA9, 0x7C
        };
        String slice = new String(packet, 1, 5, StandardCharsets.UTF_8);
        System.out.println("slice=" + codePoints(slice));
        String cut = new String(packet, 1, 4, StandardCharsets.UTF_8);
        System.out.println("cut=" + codePoints(cut));

        bytes[0] = 0x58;
        System.out.println("afterMutation=" + codePoints(text));

        byte[] invalid = {(byte) 0xC3, 0x28};
        String replaced = new String(invalid, StandardCharsets.UTF_8);
        System.out.println("replace=" + codePoints(replaced));
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(invalid));
            System.out.println("strict=accepted");
        } catch (CharacterCodingException expected) {
            System.out.println("strict=CharacterCodingException");
        }

        byte[] emojiBytes = {
                (byte) 0xF0, (byte) 0x9F, (byte) 0x98, (byte) 0x80
        };
        String emoji = new String(emojiBytes, StandardCharsets.UTF_8);
        System.out.println("emoji bytes=" + emojiBytes.length
                + " chars=" + emoji.length()
                + " codePoints=" + emoji.codePointCount(0, emoji.length()));

        try {
            new String(packet, -1, 2, StandardCharsets.UTF_8);
        } catch (IndexOutOfBoundsException expected) {
            System.out.println("range=IndexOutOfBoundsException");
        }
    }
}
```

In Java, `byte` is a signed type. Hex literals like `0xC3` exceed the maximum positive value of `byte`, so the example casts them with `(byte)`. The bit pattern used for decoding is still byte `C3`; do not "convert a negative byte to a character" by casting directly to `char`.

The `codePoints` helper prints Unicode code points rather than relying on how the console renders characters. `Locale.ROOT` keeps formatting stable for the example.

Compile and run with JDK 17+:

```powershell
javac --release 17 -d out StringCharsetDemo.java
java -cp out StringCharsetDemo
```

Run only after compilation succeeds.

Stdout:

```text
utf8=U+0043 U+0061 U+0066 U+00E9
bytes=5 chars=4
latin1=U+0043 U+0061 U+0066 U+00C3 U+00A9
same=false
slice=U+0043 U+0061 U+0066 U+00E9
cut=U+0043 U+0061 U+0066 U+FFFD
afterMutation=U+0043 U+0061 U+0066 U+00E9
replace=U+FFFD U+0028
strict=CharacterCodingException
emoji bytes=4 chars=2 codePoints=1
range=IndexOutOfBoundsException
```

The example was compiled with `--release 17` and verified on JDK 24.0.2.

### Reading the Output

- `utf8`: all five bytes are decoded into the four code points of `Café`.
- `latin1`: the same bytes produce different content when a different charset is chosen.
- `slice`: the range starts at byte 1 and takes five bytes, stripping the two outer `|` delimiters.
- `cut`: taking four bytes truncates the final byte of the UTF-8 character, leading to a replacement character.
- `afterMutation`: mutating the array after the constructor finishes does not alter the created `String`'s content.
- `replace`: the constructor handles malformed UTF-8 data using the replacement policy.
- `strict`: the `REPORT` decoder signals the error via `CharacterCodingException`.
- `emoji`: the byte count, UTF-16 code unit count, and code point count are not the same.
- `range`: a negative offset causes a range error, which is a different error from malformed encoded data.

The label `chars` in the example's stdout stands for `String.length()`, i.e., the number of UTF-16 code units; do not use it as a definition of "visible character count".

## 8. Input Arrays, String Immutability, and Concurrency

Once created, a `String` has immutable content. The source array remains a separate mutable object; modifying the array afterward is not a way to modify the created `String`.

However, you must not let one thread mutate the byte array while another thread is calling the constructor to decode it. The Javadoc does not specify a stable outcome when the input is modified during string construction.

When using a reused buffer, clear data ownership is required:

```text
Receive the complete byte segment to be read
    ↓
Ensure that byte segment is not overwritten during decoding
    ↓
Create the String
    ↓
Only after completion, reuse the buffer
```

Do not infer from the immutability of the **result** that concurrent modification of the **input** is safe.

The offset/length form lets you select a slice of an array without first creating a subarray yourself. Nevertheless, the result is still a `String`; do not describe it as a text "view" that updates with the source array or as an operation that is always zero-allocation.

## 9. Limitations to Know When Applying

### Do Not Decode Arbitrary Network Chunks as Independent Strings

A UTF-8 character can be split across two data reads. If you call the constructor separately on each chunk and then concatenate the strings, the first chunk may suffer replacement before the missing bytes arrive.

Boundary example:

```text
Read 1: 43 61 66 C3
Read 2: A9
```

The combined byte sequence is valid UTF-8 for `Café`. Yet neither chunk is an independent, complete UTF-8 text segment at that boundary.

For streaming text data, use a character reader or a stateful decoder suited to retaining incomplete trailing bytes. The constructor is appropriate when you already have a complete byte region per the contract.

### Choose the Right Byte Order with UTF-16

`UTF_16`, `UTF_16LE`, and `UTF_16BE` are different choices. If a format specifies little-endian, use that exact option; do not treat any two bytes as a character while ignoring byte order.

BOM handling depends on the charset and input format. Do not assume all constructors detect or strip every BOM in the same way. Read the charset contract when working with data carrying byte-order marks.

### Decoding Does Not Automatically Normalize Unicode

The constructor converts bytes into character content according to the charset. It does not guarantee that equivalent representations of a character are normalized into a single canonical code point sequence.

If a system needs comparison/search under a normalization rule, that is an intentional step after decoding, not an implicit side effect of passing UTF-8.

### Binary Data Needs an Appropriate Representation

An image or compressed archive does not become text merely because `new String` returns a value. If you need to represent bytes in logs or text, use a meaningful representation such as hex or Base64 according to the goal.

Forcing binary bytes through a charset with error replacement can lose information and does not guarantee that re-encoding will recover the original bytes.

## 10. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Trying arbitrary charsets until it "looks readable" | Bytes can be valid in multiple charsets | Obtain the charset from the data contract |
| Using `length` as an end index | The constructor expects a byte count | Compute the count from the defined boundaries |
| Using character count instead of byte count | Multi-byte characters make the two numbers differ | Determine the range over byte data |
| Catching `UnsupportedEncodingException` around the Charset overload | This overload does not declare that checked exception | Use standard constants or handle name lookup at the config boundary |
| Treating a successfully created String as validated UTF-8 | The constructor applies an error-replacement policy | Use a `REPORT` decoder when malformed data must be rejected |
| Mutating the array from another thread during String construction | Input is unstable | Manage buffer ownership |
| Decoding each network read independently and concatenating | Can split inside a multi-byte sequence | Maintain decoding state or buffer complete data segments |
| Encoding/decoding multiple times to "fix garbled text" | Can introduce further loss and hide the source bug | Identify the original bytes and right charset at the boundary |

### Note on null and Overloads

Passing null for `bytes` or `charset` is not a way to request "auto-select" or produce an empty string; it is invalid argument data.

Calling `new String(bytes, null)` may also fail to compile due to ambiguity between the `String` and `Charset` overloads. Do not use null as a sentinel for the default charset. If a default is needed by design, select it explicitly before calling.

### Loss Cannot Be Fixed Simply by Re-Encoding/Decoding

Once malformed bytes have been replaced with `U+FFFD`, the original information is no longer intact in the `String`. Calling `getBytes` afterward has no general inverse to recover the bytes prior to loss.

The proper fix usually starts by preserving or re-reading the original bytes and identifying the right charset/error policy, rather than chaining arbitrary transformations.

## 11. Choosing the Right Tool for the Requirement

| Requirement | Suitable Tool |
| --- | --- |
| Have all text bytes, know the charset, replacement on error is acceptable | `String(bytes, charset)` constructor |
| Need a complete byte slice within a buffer | Constructor with offset/length |
| Need to reject malformed encoded data | `CharsetDecoder` with `REPORT` |
| Need continuous decoding across multiple byte chunks | Stateful decoder or an appropriate character reader |
| Need to turn a String into bytes for sending/writing | `getBytes(charset)` or an encoder if a custom error policy is needed |
| Need to preserve exact binary bytes | Keep `byte[]`/buffer; convert to hex/Base64 only when text representation is needed |

The main difference lies in error policy and data boundaries, not that the constructor is "always good enough" or a decoder is "always required".

## 12. Self-Verification Exercises

1. Change the `packet` range from `(1,5)` to `(1,4)` and explain why no index error occurs yet `U+FFFD` appears.
2. Change the charset for the same five bytes to ISO-8859-1. Explain why no exception does not guarantee the text is right.
3. Pass an empty array with UTF-8. Predict `String.length()` and compare it with the null array case.
4. Use a `REPORT` decoder on the truncated byte range. Compare the error-handling decision with the constructor, not just the returned object type.
5. Explain why mutating `bytes[0]` after string creation does not modify the `String`, whereas mutating it concurrently while the constructor is running is not guaranteed.
6. For the four UTF-8 bytes of `U+1F600`, state separately the byte count, code point count, and `String.length()`.
7. Design where to obtain the charset for a message that has a header specifying the encoding. Do not let the constructor guess external metadata it never receives.

The key takeaway is that **constructors taking a Charset decode a byte region according to the chosen rule; the range is measured in bytes, the result is String content, and malformed data is replaced unless a stricter control mechanism is chosen**.

## Reference Documentation

- [String — Java SE 27 Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): the two constructors taking Charset, 1.6 milestone, range checks, and error replacement.
- [Charset](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): charset semantics, name lookup, and byte order rules.
- [StandardCharsets](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charset constants and 1.7 milestone.
- [CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): error policies, stateful decoding, and concurrency limitations.
