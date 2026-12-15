# Handling Invalid Data with `CharsetDecoder` and `CharsetEncoder` in Java

## 1. Why Control Transcoding Errors?

Applications often receive data from files, HTTP, queues, databases, or devices, and then convert between **bytes** and **Unicode characters**. In Java, `String` / `CharBuffer` store data as *UTF-16 code units*, whereas files or protocols transmit bytes according to a specific **charset**: UTF-8, US-ASCII, UTF-16...

There are at least two situations where normal conversion cannot proceed:

- **Invalid input bytes** under the selected charset, for example byte `0xC3` in UTF-8 without a valid following byte.
- **Unrepresentable Unicode characters** in the output charset, for example `é` when exporting text as US-ASCII.

If you only want to display an untrusted snippet of text, the application might accept replacement characters. If you are verifying digital signatures, identifiers, data structures, account numbers, or a protocol requiring valid UTF-8, silently replacing/dropping characters can cause data to be misinterpreted.

Two standard classes in `java.nio.charset` solve this with an explicit policy:

- `CharsetDecoder`: **bytes → Unicode characters**.
- `CharsetEncoder`: **Unicode characters → bytes**.

Both let you choose how invalid data is handled, instead of leaving it to the default behavior of convenience APIs. These APIs remain in use on **modern Java**, including Java 21; this lesson does not recommend legacy APIs or relying on the machine's default charset.

**Learning outcomes:** distinguish `malformed` and `unmappable`, configure `REPORT`/`REPLACE`/`IGNORE`, test lossless/lossy results, process `ByteBuffer`/`CharBuffer` in batch and streaming modes, understand `CoderResult`/`flush`, and select a policy suited for production data.

## 2. Two Conversion Directions and Where Errors Arise

~~~text
ByteBuffer -- CharsetDecoder --> CharBuffer / String
              ^
              | configure how invalid bytes are handled

CharBuffer / String -- CharsetEncoder --> ByteBuffer
                        ^
                        | configure how unrepresentable characters are handled
~~~

This is a data diagram, not Java code.

| Aspect | `CharsetDecoder` | `CharsetEncoder` |
| --- | --- | --- |
| Input | `ByteBuffer` | `CharBuffer` |
| Output | `CharBuffer` | `ByteBuffer` |
| Instantiation | `charset.newDecoder()` | `charset.newEncoder()` |
| One-shot conversion | `decode(ByteBuffer)` | `encode(CharBuffer)` |
| Incremental conversion | `decode(in, out, endOfInput)` | `encode(in, out, endOfInput)` |
| Malformed handling | `onMalformedInput(action)` | `onMalformedInput(action)` |
| Unmappable handling | `onUnmappableCharacter(action)` | `onUnmappableCharacter(action)` |
| Replacement configuration | `replaceWith(String)` | `replaceWith(byte[])` |
| Ending an incremental session | `flush(CharBuffer)` | `flush(ByteBuffer)` |

**Do not confuse units:** a `byte` in a `ByteBuffer` is not a character; a `char` in Java is a **UTF-16 code unit**, not necessarily a complete Unicode code point. Characters outside the Basic Multilingual Plane may require a **surrogate pair**; if that pair is split improperly during an encoding session, the data may be treated as malformed.

### 2.1. What Is Malformed Input?

*Malformed* means the input units **do not form a valid sequence** under the input charset/representation.

Examples:

- A UTF-8 decoder receives byte `0xC3`, yet the next byte is `0x28`, not a continuation byte `0x80..0xBF`. That is a **malformed** UTF-8 sequence.
- A UTF-8 encoder receives a *high surrogate* `char` `\\uD800` without a corresponding *low surrogate*, making the input UTF-16 sequence **malformed**.

Errors of this kind are typically reported with `MalformedInputException` when using one-shot conversion methods in `REPORT` mode.

### 2.2. What Is an Unmappable Character?

*Unmappable* means the input sequence is **structurally valid**, yet **cannot be mapped** to a valid character/byte in the output charset.

Example: `é` (U+00E9) is a valid Unicode character, but US-ASCII has no byte code to represent it. A `CharsetEncoder` using `StandardCharsets.US_ASCII` will throw `UnmappableCharacterException` when configured with `REPORT`.

In the decoding direction, a charset can also have a structurally valid byte sequence that maps to no Unicode character; such errors are handled via `onUnmappableCharacter`. However, **not every charset can reproduce both error types** for arbitrary sequences; for example, UTF-8 does not need `UnmappableCharacterException` for bytes `0xC3 0x28`, because that is malformed.

### 2.3. Quick Comparison

| Input | Direction | Charset | Issue | Proper handling |
| --- | --- | --- | --- | --- |
| `41 C3 28 42` | Decode | UTF-8 | `C3 28` malformed | Report, replace, or ignore per policy |
| `AéB` | Encode | US-ASCII | `é` unmappable | Report, replace, or use a charset that can represent `é` |
| A lone `\\uD800` | Encode | UTF-8 | UTF-16 malformed | Report/replace/ignore; if streaming, wait for more input before EOF |
| `€` (U+20AC) | Encode | UTF-8 | Valid, mappable | Produces `E2 82 AC` |
| `A` | Encode | US-ASCII | Valid, mappable | Produces `41` |

Note: `\\uD800` in the table is code-unit notation, **not a valid standalone Unicode character** to display to users.

## 3. Three `CodingErrorAction` Policies

When creating a decoder/encoder, you can **separately** configure behavior for malformed and unmappable cases:

~~~java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

CharsetEncoder encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
~~~

This is an illustrative snippet requiring imports for `CharsetDecoder`, `CharsetEncoder`, `StandardCharsets`, and `CodingErrorAction` from `java.nio.charset`.

| Action | On invalid data | Does it lose original data? | When to consider |
| --- | --- | --- | --- |
| `CodingErrorAction.REPORT` | Reports error to caller: `CharacterCodingException` in one-shot APIs, or error `CoderResult` in incremental APIs | Does not arbitrarily convert bad data into valid data | Data with strict charset contract; import/validation, identifiers, protocols |
| `CodingErrorAction.REPLACE` | Drops the invalid unit sequence and appends the replacement value | **Yes**, original cannot be recovered from replaced output | Displaying content where partial loss is acceptable |
| `CodingErrorAction.IGNORE` | Skips the invalid unit sequence, appending nothing | **Yes**, often hard to detect where data was lost | Only when business logic intentionally permits dropping it with proper auditing |

**Default of newly created objects:** according to the Javadoc, `CharsetDecoder.newDecoder()` and `CharsetEncoder.newEncoder()` default to **`REPORT` for both malformed and unmappable**. To keep code transparent and avoid relying on memorized defaults, strict examples can declare actions explicitly.

**Warning about convenience APIs:** this **does not** mean `new String(bytes, charset)` or `charset.decode(buffer)` also defaults to reporting errors. Many convenience conversion APIs configure **replacement** to produce output even when input is invalid. Section 5 includes a test confirming the difference.

### 3.1. Choosing Different Policies per Error Kind

You can treat malformed as unacceptable while allowing replacement for unmappable:

~~~java
CharsetEncoder encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPLACE);
~~~

This is an illustrative snippet: malformed UTF-16 input is reported as an error, whereas a valid Unicode character outside US-ASCII is replaced with a replacement byte. The choice must reflect **the data contract**, not an attempt to silence warnings.

Similarly, a decoder has two independent settings. `onMalformedInput` does not automatically change `onUnmappableCharacter`, and vice versa.

## 4. One-Shot Methods: Controlling Checked Exceptions

A simple way to use a decoder for **strict UTF-8 validation**:

~~~java
static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    return decoder.decode(ByteBuffer.wrap(bytes)).toString();
}
~~~

This method must be placed inside a class with imports for `ByteBuffer`, `CharsetDecoder`, `CodingErrorAction`, `CharacterCodingException`, and `StandardCharsets`. Do not use the `String` constructor if the requirement is **to detect** invalid bytes.

For a complete input buffer, `CharsetDecoder.decode(ByteBuffer)` performs **reset → decode → flush** internally and returns a `CharBuffer` ready to read; when encountering invalid data under `REPORT`, it throws `CharacterCodingException`, typically a subtype:

- `MalformedInputException` for an invalid byte sequence.
- `UnmappableCharacterException` for a valid sequence that cannot be mapped.

In the reverse direction:

~~~java
static ByteBuffer encodeAsciiStrict(String value)
        throws CharacterCodingException {
    CharsetEncoder encoder = StandardCharsets.US_ASCII.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    return encoder.encode(CharBuffer.wrap(value));
}
~~~

This is an illustrative method inside a class. For `"AéB"`, US-ASCII cannot encode `é`, and the method will throw `UnmappableCharacterException`. If business requirements demand preserving Vietnamese or international characters, consider **UTF-8** instead of deliberately replacing data via US-ASCII.

### 4.1. Why Must Data Be Read from the Current Buffer Position?

`ByteBuffer.wrap(bytes)` creates a buffer with `position = 0` and `limit = bytes.length`. `decode` reads only the data within `remaining()`. `CharBuffer.wrap(text)` behaves similarly in the opposite direction.

Encoding/decoding methods **consume data from the current position**, which modifies the input buffer's `position`. Do not assume the original buffer retains its position after conversion. When you need to re-read input, prepare a new buffer or use `duplicate()`/`asReadOnlyBuffer()` appropriately.

## 5. Complete Java 21 Program — Testing the Three Actions, Custom Replacement, and Chunked Data

Create `src/main/java/demo/CharsetCodingErrorExample.java`:

~~~java
package demo;

import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CoderResult;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.StringJoiner;
import java.util.stream.Collectors;

public final class CharsetCodingErrorExample {
    private CharsetCodingErrorExample() {}

    static String codePoints(String value) {
        return value.codePoints()
                .mapToObj(cp -> String.format(Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    static String hex(ByteBuffer value) {
        ByteBuffer copy = value.asReadOnlyBuffer();
        StringJoiner joiner = new StringJoiner(" ");
        while (copy.hasRemaining()) {
            joiner.add(String.format(Locale.ROOT, "%02X", Byte.toUnsignedInt(copy.get())));
        }
        return joiner.toString();
    }

    static String decodeUtf8(byte[] input, CodingErrorAction action)
            throws CharacterCodingException {
        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(action)
                .onUnmappableCharacter(action);
        return decoder.decode(ByteBuffer.wrap(input)).toString();
    }

    static ByteBuffer encodeAscii(String input, CodingErrorAction action)
            throws CharacterCodingException {
        CharsetEncoder encoder = StandardCharsets.US_ASCII.newEncoder()
                .onMalformedInput(action)
                .onUnmappableCharacter(action);
        return encoder.encode(CharBuffer.wrap(input));
    }

    static void decodeSplitUtf8() throws CharacterCodingException {
        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT);
        ByteBuffer in = ByteBuffer.allocate(8);
        CharBuffer out = CharBuffer.allocate(8);

        in.put(new byte[] {(byte) 0xE2, (byte) 0x82});
        in.flip();
        CoderResult first = decoder.decode(in, out, false);
        System.out.println("stream-first=" + first + ",remaining=" + in.remaining());

        in.compact();
        in.put(new byte[] {(byte) 0xAC, (byte) '!'});
        in.flip();
        CoderResult second = decoder.decode(in, out, true);
        System.out.println("stream-final=" + second + ",remaining=" + in.remaining());

        CoderResult flushed = decoder.flush(out);
        System.out.println("stream-flush=" + flushed);

        out.flip();
        System.out.println("stream-points=" + codePoints(out.toString()));
    }

    static void incompleteAtEof() {
        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT);
        ByteBuffer in = ByteBuffer.wrap(new byte[] {(byte) 0xE2, (byte) 0x82});
        CharBuffer out = CharBuffer.allocate(8);
        CoderResult beforeEof = decoder.decode(in, out, false);
        CoderResult atEof = decoder.decode(in, out, true);
        System.out.println("incomplete-before-eof=" + beforeEof);
        System.out.println("incomplete-at-eof=" + atEof);
        try {
            atEof.throwException();
        } catch (CharacterCodingException ex) {
            System.out.println("incomplete-error=" + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) throws CharacterCodingException {
        byte[] brokenUtf8 = {0x41, (byte) 0xC3, 0x28, 0x42};
        try {
            decodeUtf8(brokenUtf8, CodingErrorAction.REPORT);
        } catch (CharacterCodingException ex) {
            System.out.println("utf8-report=" + ex.getClass().getSimpleName());
        }
        System.out.println("utf8-replace="
                + codePoints(decodeUtf8(brokenUtf8, CodingErrorAction.REPLACE)));
        System.out.println("utf8-ignore="
                + codePoints(decodeUtf8(brokenUtf8, CodingErrorAction.IGNORE)));

        CharsetDecoder customDecoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPLACE)
                .replaceWith("*");
        System.out.println("utf8-custom="
                + codePoints(customDecoder.decode(ByteBuffer.wrap(brokenUtf8)).toString()));
        System.out.println("string-constructor="
                + codePoints(new String(brokenUtf8, StandardCharsets.UTF_8)));

        String text = "A\\u00E9B";
        try {
            encodeAscii(text, CodingErrorAction.REPORT);
        } catch (CharacterCodingException ex) {
            System.out.println("ascii-report=" + ex.getClass().getSimpleName());
        }
        System.out.println("ascii-replace="
                + hex(encodeAscii(text, CodingErrorAction.REPLACE)));
        System.out.println("ascii-ignore="
                + hex(encodeAscii(text, CodingErrorAction.IGNORE)));

        CharsetEncoder customEncoder = StandardCharsets.US_ASCII.newEncoder()
                .onUnmappableCharacter(CodingErrorAction.REPLACE)
                .replaceWith(new byte[] {0x21});
        System.out.println("ascii-custom="
                + hex(customEncoder.encode(CharBuffer.wrap(text))));

        String unpairedHighSurrogate = "\\uD800";
        try {
            StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(unpairedHighSurrogate));
        } catch (CharacterCodingException ex) {
            System.out.println("surrogate-report=" + ex.getClass().getSimpleName());
        }
        System.out.println("surrogate-replace="
                + hex(StandardCharsets.UTF_8.newEncoder()
                        .onMalformedInput(CodingErrorAction.REPLACE)
                        .encode(CharBuffer.wrap(unpairedHighSurrogate))));

        decodeSplitUtf8();
        incompleteAtEof();
    }
}
~~~

From the directory containing `src/`, using a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/CharsetCodingErrorExample.java
java -cp out demo.CharsetCodingErrorExample
~~~

**Exact stdout** (tested on Java 21):

~~~text
utf8-report=MalformedInputException
utf8-replace=U+0041 U+FFFD U+0028 U+0042
utf8-ignore=U+0041 U+0028 U+0042
utf8-custom=U+0041 U+002A U+0028 U+0042
string-constructor=U+0041 U+FFFD U+0028 U+0042
ascii-report=UnmappableCharacterException
ascii-replace=41 3F 42
ascii-ignore=41 42
ascii-custom=41 21 42
surrogate-report=MalformedInputException
surrogate-replace=3F
stream-first=UNDERFLOW,remaining=2
stream-final=UNDERFLOW,remaining=0
stream-flush=UNDERFLOW
stream-points=U+20AC U+0021
incomplete-before-eof=UNDERFLOW
incomplete-at-eof=MALFORMED[2]
incomplete-error=MalformedInputException
~~~

**Note on output formatting:** the example intentionally prints `U+XXXX` code points and hex bytes instead of the `�` character directly, so stdout can be verified even when terminals use different display settings. The hex values in the output **have no `0x` prefix**; `41 3F 42` corresponds to the three bytes `0x41 0x3F 0x42`.

### 5.1. Explaining the UTF-8 Group

The original data `41 C3 28 42` represents `A`, followed by an invalid sequence because `C3` is not followed by a continuation byte, then `(` and `B`.

- `REPORT` throws `MalformedInputException`. The input must be handled as an error rather than being silently legalized.
- `REPLACE` replaces the invalid unit with the Unicode replacement character `U+FFFD`, yielding code points `U+0041 U+FFFD U+0028 U+0042`.
- `IGNORE` drops the invalid unit without inserting a replacement: only `A(B` remains with three code points.
- `replaceWith("*")` lets you choose the decoder's replacement string; `U+002A` is `*`.
- `new String(brokenUtf8, StandardCharsets.UTF_8)` produces `U+FFFD`. This convenience constructor is **not a strict UTF-8 validation API**; it replaces malformed input per its contract.

Core takeaway: `IGNORE` and `REPLACE` produce results **from which the original bytes cannot be accurately recovered**. Do not use these two policies when data needs byte-level syntactic validation or lossless conversion must be guaranteed.

### 5.2. Explaining the US-ASCII Group

The input string is `AéB`. US-ASCII can represent `A` and `B`, but cannot represent `é`:

- `REPORT` throws `UnmappableCharacterException`.
- `REPLACE` uses the US-ASCII encoder's default replacement in the test environment, byte `3F` (`?`), yielding `41 3F 42`.
- `IGNORE` drops `é`, leaving `41 42`.
- `replaceWith(new byte[] {0x21})` substitutes `!`, yielding `41 21 42`. Caller-configured replacement bytes must be valid in the target charset.

Do not claim that **every charset's** replacement is `?`. The Javadoc states that an encoder's default replacement is **usually**, though not always, `?`. To know for sure, inspect `encoder.replacement()` or set an explicit value and verify its validity.

### 5.3. Why Is a Lone Surrogate Malformed, Not Unmappable?

Java String/CharBuffer are based on UTF-16 code units. A lone *high surrogate* does not form a well-formed UTF-16 sequence. Thus `StandardCharsets.UTF_8.newEncoder()` detects `MalformedInputException` under `REPORT`.

When `REPLACE` is chosen on the UTF-8 encoder in the example, the actual replacement byte is `3F`. This **differs** from the UTF-8 decoder's default replacement character `U+FFFD`. Same action name, yet **the replacement unit of the two directions differs**: a decoder produces `String`, while an encoder produces `byte[]`.

## 6. Using Incremental Methods: `CoderResult`, `endOfInput`, `flush`

For very large files/streams, data may arrive in multiple chunks and a character may be split across a **buffer boundary**. In that case, use:

~~~java
CoderResult result = decoder.decode(in, out, endOfInput);
~~~

This is an illustrative snippet; `in` is a `ByteBuffer`, `out` is a `CharBuffer`, and `endOfInput` indicates whether more input will follow after the current chunk.

Unlike the one-shot `decode(ByteBuffer)` method that throws `CharacterCodingException` under `REPORT`, the incremental method returns a **`CoderResult`** for the caller's loop to process.

| `CoderResult` | Meaning | What the caller must do |
| --- | --- | --- |
| `UNDERFLOW` | All available input was processed or more input is needed to complete a sequence | If more data is coming, retain unconsumed bytes and refill; if truly EOF, pass `endOfInput=true` |
| `OVERFLOW` | Output buffer lacks space for the next result | `flip()`, drain/write output, `clear()` or `compact()`, then call again |
| `isMalformed()` | Encountered structurally invalid input when action is `REPORT` | Report error or call `result.throwException()`; check `result.length()` if you need the count of invalid input units |
| `isUnmappable()` | Valid input that cannot be mapped when action is `REPORT` | Handle as an encoding/decoding policy error; do not silently drop data |

`result.isError()` returns true for malformed or unmappable, **not** for overflow/underflow. When you need to throw the matching checked exception from an error `CoderResult`, call `result.throwException()` inside the `isError()` branch. Do not call it indiscriminately on `UNDERFLOW`/`OVERFLOW` just to “check”, as those states behave differently from coding errors.

### 6.1. A UTF-8 Byte Sequence Split Between Two Chunks

The character `€` (U+20AC) is UTF-8 encoded as `E2 82 AC`. In the program in section 5:

1. The first chunk contains only `E2 82`; the decoder is called with `endOfInput=false`. Result is `UNDERFLOW`, with **2 remaining unconsumed bytes**.
2. `in.compact()` preserves the remaining bytes so `AC` and `!` can be appended after them.
3. After `in.flip()`, call `decode(in, out, true)` on the **final chunk**. Result is `UNDERFLOW`, with zero remaining bytes.
4. Call `decoder.flush(out)` and check its result, then `out.flip()` to read code points.
5. The result is `U+20AC U+0021` — the Euro sign and exclamation mark, with **no** spurious error at the chunk boundary.

**Note:** `UNDERFLOW` when `endOfInput=false` and `in.remaining()>0` **does not** prove the input is corrupted. It may simply be a split valid sequence waiting for the remaining bytes.

### 6.2. What If Input Truly Ends While Missing Bytes?

`incompleteAtEof()` tests the same `E2 82` **without** `AC` following:

- Calling `decode(..., false)` returns `UNDERFLOW` because more bytes might still arrive.
- The final `decode(..., true)` returns `MALFORMED[2]` because EOF confirms those two bytes form an incomplete sequence.
- `atEof.throwException()` throws `MalformedInputException` matching the state.

This explains why **you must not report malformed every time a stream read returns incomplete bytes**. Only when EOF is certain is an incomplete trailing sequence confirmed malformed (or handled under another action).

### 6.3. Correct Call Sequence for a Stateful Decoder/Encoder

For an incremental session:

1. Create a new decoder/encoder or call `reset()` **before** starting a new session.
2. Call `decode`/`encode` with `endOfInput=false` for non-final chunks.
3. On the final chunk, call with `endOfInput=true` and continue handling `OVERFLOW` if the output fills up.
4. Once the final input is processed, call `flush(output)`. If `flush` returns `OVERFLOW`, drain the output and **call `flush` again** until `UNDERFLOW`.
5. Only reuse the decoder/encoder for new data after finishing the session and calling `reset()` properly.

Skipping `flush()` or calling `decode(..., false)` after a session has ended is not proper state handling. For some stateful charsets, flushing can emit additional output; do not assume every charset has state as simple as UTF-8.

### 6.4. Rules for Working with Buffers

- `flip()`: switches from **writing to the buffer** to **reading from the buffer**.
- `compact()`: keeps **unread** input by moving it to the start of the buffer to make room for new data; essential for split byte sequences.
- `clear()`: prepares the buffer for fresh writes, **without preserving** remaining input; misusing it can drop unconsumed bytes.
- `remaining()`: number of elements between `position` and `limit`.
- `OVERFLOW`: space must be freed in output. Enlarging a buffer without handling already-produced chars/bytes can lose or duplicate data.

`CharsetDecoder` and `CharsetEncoder` are **stateful and not thread-safe**. Do not use one instance concurrently across multiple threads or for distinct data streams. Create a new instance per session, or enforce single ownership and sequential `reset()`.

## 7. Incremental Encoding When a UTF-16 Surrogate Pair Is Split

Just as UTF-8 bytes can be split across chunks, a UTF-16 **high surrogate** and **low surrogate** can land across two appends to a `CharBuffer`. Do not report malformed prematurely before EOF.

Standalone example creating emoji U+1F600 from the pair `\\uD83D` + `\\uDE00`, then encoding to UTF-8. Create `EncoderSplit.java`:

~~~java
import java.nio.*;
import java.nio.charset.*;

public class EncoderSplit {
    public static void main(String[] args) {
        CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT);
        CharBuffer input = CharBuffer.allocate(4);
        ByteBuffer output = ByteBuffer.allocate(8);
        input.put('\\uD83D');
        input.flip();
        CoderResult first = encoder.encode(input, output, false);
        System.out.println("encoder-first=" + first + ",remaining=" + input.remaining());
        input.compact();
        input.put('\\uDE00');
        input.flip();
        CoderResult last = encoder.encode(input, output, true);
        System.out.println("encoder-final=" + last + ",remaining=" + input.remaining());
        System.out.println("encoder-flush=" + encoder.flush(output));
        output.flip();
        StringBuilder sb = new StringBuilder();
        while (output.hasRemaining()) {
            if (sb.length() != 0) {
                sb.append(" ");
            }
            sb.append(String.format("%02X",Byte.toUnsignedInt(output.get())));
        }
        System.out.println("encoder-hex=" + sb);
    }
}
~~~

Using JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all EncoderSplit.java
java EncoderSplit
~~~

**Exact stdout:**

~~~text
encoder-first=UNDERFLOW,remaining=1
encoder-final=UNDERFLOW,remaining=0
encoder-flush=UNDERFLOW
encoder-hex=F0 9F 98 80
~~~

On the first call, the encoder leaves **one high surrogate** in the input buffer (unconsumed while waiting for the low surrogate); after `compact()` and appending the low surrogate, the pair is encoded into four valid UTF-8 bytes. If the high surrogate remains unpaired when `endOfInput=true`, the `REPORT` policy reports **malformed**.

The example uses `StringBuilder` and `ByteBuffer` to print hex without relying on whether the terminal supports rendering emojis.

## 8. Replacement Values: Decoder Uses `String`, Encoder Uses `byte[]`

The two customization methods take **different parameter types**:

~~~java
decoder.replaceWith("*");                     // String for output text
encoder.replaceWith(new byte[] {(byte) '?'}); // byte[] for output data
~~~

This is an illustrative snippet in a context that has the corresponding decoder/encoder. The replacement value is used only when the action for that error kind is `REPLACE`.

### 8.1. `CharsetDecoder.replaceWith(String)`

- The replacement is a Unicode character string for the decoder output.
- According to the Javadoc, the replacement must be non-null, non-empty, and no longer than `maxCharsPerByte()` per the implementation's constraints.
- The typical default of a `CharsetDecoder` is the Unicode replacement character `\\uFFFD` (U+FFFD).
- If using a special replacement such as `"*"`, downstream code cannot distinguish a real `*` from an `*` inserted by the decoder. Consider logging errors or preserving raw data when diagnostics are needed.

### 8.2. `CharsetEncoder.replaceWith(byte[])`

- The replacement is a **valid byte sequence in the output charset**.
- It must be non-null, non-empty, no longer than `maxBytesPerChar()`, and must pass **`isLegalReplacement(...)`** per the contract.
- For US-ASCII, byte `0x21` (`!`) is valid, so the example outputs `41 21 42`.
- Do not assume `EF BF BD` works for every encoder. `U+FFFD` is a **Unicode character**, while the replacement bytes for a specific charset can be completely different.
- An invalid replacement sequence can corrupt the output protocol even when the remaining bytes are valid; choose values deliberately and test round-trips when needed.

**Do not use `REPLACE` as a security filter.** It maps multiple distinct original input sequences into one output, which can make previously distinct identifiers look identical. When verifying signatures, keys, or structure, use a strict decoder/encoder and reject invalid data.

## 9. Working with Files and Streams in Applications

When you need to read UTF-8 text from a file and **report an error if bytes are invalid**, pass an explicitly configured decoder to `InputStreamReader`:

~~~java
CharsetDecoder strictUtf8 = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Reader reader = new InputStreamReader(
        Files.newInputStream(path), strictUtf8)) {
    // Read the reader using a character buffer.
}
~~~

This is an **illustrative snippet**, requiring `java.nio.file.Files`, `Path path`, `java.io.Reader`, `java.io.InputStreamReader`, and the corresponding charset imports. `try-with-resources` closes the reader and underlying stream upon completion or error. Decoding errors will be surfaced through the reader's I/O mechanism instead of silently turning malformed input into valid text.

In the writing direction, to enforce US-ASCII output and **reject unmappable characters**:

~~~java
CharsetEncoder strictAscii = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Writer writer = new OutputStreamWriter(
        Files.newOutputStream(path), strictAscii)) {
    writer.write(text);
}
~~~

This is also an **illustrative snippet**, requiring `java.io.Writer`, `java.io.OutputStreamWriter`, `Path path`, and `String text`. In practice, use **UTF-8** for new protocols unless the specification forces a narrower charset. Do not change the output charset just to avoid a data error that the specification requires handling properly.

**Distinction:** passing a configured `CharsetDecoder`/`CharsetEncoder` differs from passing only a `Charset` to the constructor. Do not assume every Reader/Writer overload shares the same policy as a strict coder you configured yourself.

### 9.1. Do Not Rely on the System Default Charset

Good:

~~~java
String text = new String(bytes, StandardCharsets.UTF_8);
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
~~~

These are illustrative snippets with a `bytes` variable. They **specify the charset**, which is better than implicitly relying on the environment default. However, these convenience APIs **can replace invalid data**, so they **do not replace strict codecs** when data must be validated.

Separate two decisions:

1. **Which charset?** E.g., UTF-8, US-ASCII, UTF-16 per the protocol.
2. **What to do when input is invalid/unencodable?** `REPORT`, `REPLACE`, or `IGNORE`.

Simply saying “use UTF-8” is not enough to specify the policy for handling invalid data.

## 10. Designing Error Handling, Logging, and Data Integrity

### 10.1. Recommended Action by Purpose

| Purpose | Usually Appropriate Choice | Why |
| --- | --- | --- |
| Importing data constrained by a valid UTF-8 spec | `REPORT` | Detects discrepancies early without silently corrupting data |
| Data used for identifiers, critical configs, or business rules | `REPORT` | Prevents replacement/ignore from altering values |
| Displaying external text where users still need to read valid parts | `REPLACE` if product allows | Avoids failing the entire screen, though data loss must be understood |
| Secondary text extraction accepting dropped bad segments under a strict contract | Controlled `IGNORE` | Data can be lost completely at error sites without trace |
| Encoding Unicode text into US-ASCII | `REPORT` or switch to UTF-8 per spec | Avoids arbitrarily turning `é`, Vietnamese, or emojis into `?` |
| Stream chunked across a character boundary | `decode(..., false)` for non-final chunks, keeping remaining input | Avoids falsely reporting malformed when bytes are merely incomplete |
| Data ends while missing bytes/surrogates | Final call with `endOfInput=true` | Only at true EOF is an incomplete sequence an error |
| Needing to diagnose codec failures in a pipeline | Log charset, error type, offset/length, and source appropriately | Avoids logging only replacement text and losing root cause |

### 10.2. Do Not Equate Validation with Unicode Normalization

A string may **decode as valid UTF-8** and still contain unwanted characters from a business perspective. Additional steps may be needed:

- Check syntax/length/field bounds per specification.
- Check control characters, disallowed characters, or name/identifier input rules.
- Consider Unicode normalization when the spec requires it — that is **not** the job of `CharsetDecoder`/`CharsetEncoder`.
- When working with digital signatures or hashes, determine whether signed/hashed data is **raw bytes** or normalized text. Do not arbitrarily decode with `REPLACE` before verification.

A strict decoder only guarantees input is valid under the **charset**; it does not prove data is safe for SQL, HTML, URLs, paths, or business logic. Those layers require separate validation/escaping/parameterization.

### 10.3. Distinguishing Codec Failure from Insufficient Buffer Capacity

`OVERFLOW` in `CoderResult` is **not** an invalid input error. It simply indicates the output buffer is full. If a system throws a data error on `OVERFLOW`, it will reject completely valid inputs simply because a small buffer was chosen.

Conversely, `UNDERFLOW` does not by itself prove all input was fully decoded: it may indicate missing bytes/surrogates requiring the next chunk. You must inspect **`remaining()`**, EOF state, and the `flush` sequence.

### 10.4. Exception Management and Retries

- With strict one-shot APIs, catch or declare `CharacterCodingException`. Distinguish subtypes `MalformedInputException` and `UnmappableCharacterException` if handling policies differ.
- With incremental APIs, when `CoderResult.isError()`, you can call `throwException()` to get the corresponding exception or handle it via an explicit policy.
- Once decoding fails, do not try to continue on the **same coder in a business-wise undefined state** without a proper recovery procedure. You may need to `reset()` and re-run from clean input.
- If logging invalid bytes, avoid logging sensitive info or full binary payloads. Logging a **byte offset**, charset name, error length, and a controlled context snippet is usually much more useful.

### 10.5. Thread Safety and Reuse

`CharsetDecoder` and `CharsetEncoder` are **stateful and not safe for concurrent use by multiple threads**. Create a new instance per conversion session or manage ownership so each instance is used sequentially, following `reset → input → final → flush`.

One instance must not be used concurrently for two separate byte streams simply because both are UTF-8. `StandardCharsets.UTF_8` itself is the charset object and can create new coders; the **new coder** is the stateful object.

## 11. Common Mistakes and How to Fix Them

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Calling `new String(bytes, UTF_8)` and claiming bytes are definitely valid | Constructor replaces malformed bytes with replacement | Use `UTF_8.newDecoder().onMalformedInput(REPORT).decode(...)` |
| Assuming `REPLACE` preserves data | Invalid bytes/characters were replaced and originals cannot be recovered | Use only when data loss is acceptable |
| Using `IGNORE` to fix all inputs | Drops data, can alter identifier meaning | Prefer `REPORT`; if ignoring, have a business justification |
| Configuring only `onMalformedInput` | `unmappable` errors still follow a separate action | Set both actions when a complete policy is needed |
| Treating `C3 28` as unmappable | Confuses invalid UTF-8 structure with unrepresentable character | This is **malformed** UTF-8 |
| Treating `é` in US-ASCII as malformed Unicode | Misclassifies the error | This is **unmappable** because `é` is valid yet has no US-ASCII byte |
| Using replacement bytes `EF BF BD` for every encoder | Invalid for narrow charsets | `replaceWith(byte[])` must use a byte sequence valid in that charset |
| Splitting a byte stream into chunks and decoding each with a new decoder | Breaks multi-byte UTF-8 characters across chunks | Use one incremental decoder, retaining unprocessed bytes |
| Getting `UNDERFLOW` with remaining bytes and discarding them | Loses leading bytes of an incomplete sequence | `compact()` to keep remaining input, then append more |
| Getting `OVERFLOW` and reporting malformed | Confuses full output buffer with data error | Drain/output buffer and continue calling the coder |
| Not calling `endOfInput=true` at the end | Fails to catch truncated sequences at EOF | End the session with the right flag, then `flush` |
| Calling the coder again after completion without `reset()` | Can cause `IllegalStateException` or bad state | Create a new coder or reset before a new session |
| Sharing one encoder/decoder across multiple threads simultaneously | Race conditions and corrupted state | Each independent session uses its own coder |
| Checking only the charset while forgetting business validation | Valid UTF-8 text can still violate the schema | Handle validation and security in separate layers |

## 12. Self-Check Questions

**Q1.** When a UTF-8 decoder receives byte `C3` followed by `28`, is this malformed or unmappable? Why?

**Answer:** **Malformed**, because `28` is not a valid UTF-8 continuation byte for `C3`; the byte sequence structure violates UTF-8.

**Q2.** When a US-ASCII encoder receives character `é`, which error does `REPORT` report?

**Answer:** `UnmappableCharacterException`, because the Unicode character `é` is valid yet US-ASCII has no corresponding code.

**Q3.** Can `REPLACE` and `IGNORE` produce the exact original bytes upon round-trip?

**Answer:** Not guaranteed. Both policies can lose original information; replacement alters data and ignore drops data. Use only when *lossy* behavior is acceptable.

**Q4.** Why does a new decoder default to `REPORT` while `new String(bytes, UTF_8)` can produce `U+FFFD` without throwing?

**Answer:** They are **different APIs with different error-handling contracts**. A new `CharsetDecoder` defaults to strict; the `String` constructor taking a charset is designed to replace malformed/unmappable input instead of throwing checked exceptions.

**Q5.** A UTF-8 chunk contains `E2 82` and the server is still sending data. Should malformed be reported immediately when `decode(..., false)` returns `UNDERFLOW` with 2 remaining bytes?

**Answer:** No. Keep the unconsumed bytes and wait for the chunk containing `AC` to complete `€`. If true EOF occurs without the final byte, `decode(..., true)` with `REPORT` will report malformed.

**Q6.** An incremental decoder returns `OVERFLOW` while input still remains. What should you do?

**Answer:** Consume/write the characters already in the output buffer, make space available again, and **continue calling `decode`**. `OVERFLOW` is not a coding error.

**Q7.** Do decoder and encoder `replaceWith` take the same parameter type?

**Answer:** No. Decoder takes `replaceWith(String)`; encoder takes `replaceWith(byte[])`. Replacement bytes must be valid in the target charset.

**Q8.** `CharsetEncoder` encounters a lone high surrogate `\\uD800` at the end of input with charset UTF-8. What does `REPORT` report?

**Answer:** `MalformedInputException`, because the UTF-16 input sequence is not well-formed; not `UnmappableCharacterException`.

**Q9.** Is it safe to share a single `CharsetDecoder` across two simultaneous HTTP requests if both use UTF-8?

**Answer:** Not safe; coders are stateful and not thread-safe. Create a separate decoder per session, or enforce sequential usage with proper `reset()`.

## 13. Checklist and Official Documentation

- [ ] Select an explicit charset, such as `StandardCharsets.UTF_8`, without relying on the default charset.
- [ ] Distinguish `malformed` (structurally invalid input) from `unmappable` (valid input that cannot be mapped).
- [ ] Choose `REPORT` when data integrity/preservation matters; `REPLACE`/`IGNORE` are deliberate choices accepting data loss.
- [ ] Configure `onMalformedInput` and `onUnmappableCharacter` individually per contract.
- [ ] Remember decoder replacement is `String`, encoder replacement is `byte[]`; verify `isLegalReplacement` when customizing replacement bytes.
- [ ] Use `CharsetDecoder.decode(ByteBuffer)` / `CharsetEncoder.encode(CharBuffer)` for whole payloads requiring exception control.
- [ ] When streaming, preserve remaining input with `compact()`, and handle `UNDERFLOW`/`OVERFLOW` properly.
- [ ] Pass `endOfInput=true` on the final call and `flush` afterward; `reset` before a new session.
- [ ] Do not share a stateful coder across multiple threads.
- [ ] Do not treat valid Unicode as business-safe data; handle validation and escaping in separate layers.
- [ ] Use `javac --release 21 -Xlint:all` and compare stdout for error and non-error cases.

**Official documentation (APIs still applicable in modern Java):**

- [Java SE 21 — CharsetDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetDecoder.html): decoding, malformed/unmappable, replacement, streaming sequence, and thread safety.
- [Java SE 21 — CharsetEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encoding, `replaceWith(byte[])`, `isLegalReplacement(...)`, and `flush`.
- [Java SE 21 — CodingErrorAction](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, `IGNORE`.
- [Java SE 21 — CoderResult](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CoderResult.html): `UNDERFLOW`, `OVERFLOW`, `isMalformed`, `isUnmappable`, and `throwException`.
- [Java SE 21 — StandardCharsets](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets without arbitrary string lookups.
- [Java SE 21 — InputStreamReader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStreamReader.html) and [OutputStreamWriter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/OutputStreamWriter.html): integrating custom-configured coders into I/O.
- [Java SE 21 — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html): distinguishing byte/charset convenience conversions from strict coders.

**Conclusion:** `CharsetDecoder` and `CharsetEncoder` turn “wrongly encoded data” into an **explicit policy**. `REPORT` enforces validity requirements, `REPLACE` substitutes lossily, and `IGNORE` drops data. With streaming, properly handle incomplete input, output buffers, EOF, and flushing. This knowledge applies directly on modern JDKs and is not a legacy workflow.