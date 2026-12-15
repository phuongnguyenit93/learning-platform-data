# Return Value and Character Count Unit of `Reader.transferTo` (Java 10+)

## 1. Core Rules

`java.io.Reader.transferTo(Writer out)` was added in **Java 10** and remains a standard, useful API in modern Java. The method reads the **remaining characters** from the current `Reader`, writes them to the provided `Writer` in the exact order read, and **returns the number of characters actually transferred**.

~~~java
public long transferTo(Writer out) throws IOException
~~~

This is the **API signature of the `Reader` class**, not a method you need to define yourself.

Most important points of this lesson:

- The return value has **type `long`**, not `int`, `void`, or `String`.
- The counting unit is **Java's `char`, i.e., UTF-16 code units** when working with Unicode text under the `Reader`/`Writer` model.
- **Not the byte count**, **not necessarily the Unicode code point count**, and **not the number of user-perceived characters (*grapheme clusters*)**.
- Counts the amount **actually remaining at the current read position**, without recounting data the `Reader` already consumed earlier.
- On success, the `Reader` is at **end of stream (EOF)**. Calling `transferTo` again on an open Reader already at EOF returns **`0L`**.
- The method **does not automatically close** either the `Reader` or the `Writer`.
- If an I/O error occurs, the method **throws `IOException`**, rather than returning a special `long` sentinel value to signal failure.

If the total number of transferred characters exceeds `Long.MAX_VALUE`, the API contract specifies returning **`Long.MAX_VALUE`** (saturating at the limit of the `long` type). This is an extremely large and rare case in practice, but shows the return value is designed for data that can exceed the counting capacity of `int`.

## 2. Simple Example: Return Value Equals 7

~~~java
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;

// Code placed inside a method with throws IOException:
try (Reader source = new StringReader("Java 10");
     StringWriter destination = new StringWriter()) {

    long count = source.transferTo(destination);

    System.out.println(count);                  // 7
    System.out.println(destination.toString()); // Java 10
}
~~~

Because `"Java 10"` consists of seven Java `char` units, `count` receives `7L`. In such a simple case, you can observe:

~~~java
"Java 10".length() == 7 // true
~~~

However, **do not deduce that `transferTo` always equals the length of the original source string**. That holds only when the Reader starts at the beginning of the text, still has all characters, and transfers everything successfully.

### Does `var` correctly infer `long`?

Yes. In Java 10 and above:

~~~java
var count = source.transferTo(destination); // Static type: long
~~~

`var` only replaces the local declaration type with inference from the call; it does not change the API's return type. When passing as a parameter or storing large values, keep the `long` type:

~~~java
long transferred = source.transferTo(destination);
~~~

Do not write:

~~~java
// int count = source.transferTo(destination);
// Compilation error: cannot implicitly narrow long to int.
~~~

Casting `(int)` only makes sense if you have proactively checked the range; never cast arbitrarily because information can be lost when the character count is large.

## 3. `Reader` Transfers **`char`s**, Not Bytes

Java separates two kinds of I/O APIs:

| API | Input stream → output stream | Counting unit of `transferTo` |
| --- | --- | --- |
| `Reader.transferTo(Writer)` | **Character** stream → **character** stream | Number of `char` units transferred; returns `long` |
| `InputStream.transferTo(OutputStream)` | **Byte** stream → **byte** stream | Number of **bytes** transferred; returns `long` |

Both methods share the name `transferTo`, yet **differ in statistical unit**. `InputStream.transferTo` is the byte-stream API, whereas this lesson focuses on `Reader.transferTo`.

For example, the string `"é"` as a single Unicode code point U+00E9 typically has:

- `String.length() == 1` (one UTF-16 unit).
- `String.codePointCount(0, 1) == 1` (one code point).
- When encoded as **UTF-8**, `getBytes(StandardCharsets.UTF_8).length == 2` (two bytes).

If you pass `"é"` through `StringReader.transferTo(StringWriter)`, the return value is **`1`**, not `2`. The method does not inspect the byte count of a UTF-8 representation to compute its result.

### What about transferring text files?

~~~java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;

// Illustrative snippet inside a method with throws IOException:
try (Reader reader = Files.newBufferedReader(
             Paths.get("input.txt"), StandardCharsets.UTF_8);
     Writer writer = Files.newBufferedWriter(
             Paths.get("output.txt"), StandardCharsets.UTF_8)) {

    long chars = reader.transferTo(writer);
    System.out.println("Transferred UTF-16 units: " + chars);
}
~~~

This is an **illustrative file-handling snippet**: `input.txt` must exist in the working directory and `output.txt` will be created or overwritten per the default behavior of `Files.newBufferedWriter`.

- `Files.newBufferedReader(..., UTF_8)` **decodes bytes** from the file into Java `char`s.
- `transferTo` counts `char`s passing across the `Reader`/`Writer` interface.
- `Files.newBufferedWriter(..., UTF_8)` **re-encodes characters** into bytes to store in the file.

Because decoding and encoding are separate steps, you cannot treat `chars` as the byte count of the output file. If you need **file size**, check with the corresponding file API, such as `Files.size(path)` after the data has finished writing, instead of using the result of `Reader.transferTo`.

## 4. Unicode: One Code Point Can Occupy **Two `char`s**

This is the most common counting mistake. Java's `String` uses the UTF-16 model; a Unicode character outside the *Basic Multilingual Plane* (BMP), such as the smiling face emoji 🙂 (U+1F642), is represented by a **surrogate pair consisting of two `char` units**.

Example creating text with a supplementary character without depending on Java source-file encoding:

~~~java
String face = new String(Character.toChars(0x1F642));
String text = "A" + face + "B";
~~~

The displayed text consists of:

1. `A` — one `char`.
2. 🙂 — **two `char`s** forming one Unicode code point.
3. `B` — one `char`.

Therefore:

~~~java
System.out.println(text.length()); // 4
System.out.println(
        text.codePointCount(0, text.length())); // 3
System.out.println(
        text.getBytes(java.nio.charset.StandardCharsets.UTF_8).length); // 6
~~~

When transferred with `Reader.transferTo`:

~~~java
try (Reader source = new StringReader(text);
     StringWriter destination = new StringWriter()) {

    long copied = source.transferTo(destination);
    System.out.println(copied);                       // 4
    System.out.println(text.equals(destination.toString())); // true
}
~~~

**`copied == 4`**, because the Reader counts four UTF-16 units, not three code points or six UTF-8 bytes.

### Three distinct concepts

| Quantity | Measurement | Value for `"A" + 🙂 + "B"` |
| --- | --- | --- |
| **UTF-16 code units** | `text.length()` | `4` |
| **Unicode code points** | `text.codePointCount(0, text.length())` | `3` |
| **UTF-8 bytes** | `text.getBytes(StandardCharsets.UTF_8).length` | `6` |
| **`char`s transferred by Reader** | `source.transferTo(writer)` | `4` |

A **grapheme cluster** (user-perceived character) is yet another concept. For example, a letter combined with a diacritic mark may consist of multiple code points even though the human eye sees one character. `Reader.transferTo` **does not perform grapheme segmentation** nor does it normalize Unicode before counting.

**Correct testing rule:** compare the return value against the number of `char`s in the data read, not the number of emojis or visible characters on screen.

## 5. The Return Value Only Counts the **Remaining** Portion of the `Reader`

`transferTo` starts at the Reader's **current position**. If the Reader was previously read, skipped, or partially consumed, the method does not rewind to the start.

~~~java
try (Reader source = new StringReader("XYZ");
     StringWriter destination = new StringWriter()) {

    int first = source.read(); // Read and consume 'X'.

    long remaining = source.transferTo(destination);

    System.out.println((char) first); // X
    System.out.println(remaining);    // 2
    System.out.println(destination);  // YZ
}
~~~

This is a `StringReader` example in which the initial source had three `char`s, yet only `Y` and `Z` remained when calling `transferTo`. The correct result is **`2L`**, not `3L`.

Operations that can affect the read position:

- `read()` or `read(char[])` consumes data.
- `skip(n)` may skip a number of characters.
- Specific operations such as `BufferedReader.readLine()` may have consumed line terminators as well.
- `mark/reset`, when supported by the Reader and used validly, can reposition the read pointer.

Do not know only the initial capacity and compute the remaining amount by arbitrary subtraction without understanding the source position. **The return value of `transferTo` is the actual amount transferred in that call**, if the method completes normally.

## 6. Value `0L` When the Source Is Empty or Already at EOF

Two normal situations return `0`:

### Source is empty from the beginning

~~~java
try (Reader source = new StringReader("");
     Writer target = new StringWriter()) {

    long count = source.transferTo(target);
    System.out.println(count); // 0
}
~~~

### Source was already read to completion by a previous `transferTo` call

~~~java
try (Reader source = new StringReader("AB");
     StringWriter target = new StringWriter()) {

    long first = source.transferTo(target); // 2
    long second = source.transferTo(new StringWriter()); // 0

    System.out.println(first);  // 2
    System.out.println(second); // 0
}
~~~

`0` **is not an error code**, but the number of `char` units successfully transferred when there are no more characters to read.

**Distinction:** `Reader.read()` returns `-1` at EOF; `Reader.transferTo` returns **`0`** if there is nothing to transfer. Do not write `if (count == -1)` to detect EOF for `transferTo`.

If the `Reader` is closed at an improper time or encounters a read/write error, instead of always returning `0`, it may **throw `IOException`**. Never treat `0` as a promise that "the file does not exist" or "the Reader is broken."

## 7. Do Not Count Content Already Present in the `Writer`

A `Writer` may already contain text before receiving new data. `transferTo` only returns **the number of characters taken from the Reader to transfer during this call**, not the total output length after writing.

~~~java
try (Reader source = new StringReader("XYZ");
     StringWriter target = new StringWriter()) {

    target.write("prefix:");
    source.read(); // Consume 'X'.

    long transferred = source.transferTo(target);

    System.out.println(transferred);     // 2
    System.out.println(target.toString()); // prefix:YZ
    System.out.println(target.toString().length()); // 9
}
~~~

Breakdown:

- `"prefix:"` consists of **7 `char`s** already present beforehand.
- The remainder of the Reader is `"YZ"`, consisting of **2 `char`s**.
- The Writer afterward contains `"prefix:YZ"`, which has **9 `char`s**.
- `transferTo` still returns **`2L`**, not `9L`.

This is why the API must not be defined as "returns the length of the Writer" or "returns total characters since the Writer was created." If a `Writer` writes to a device, network, buffer, or transforms output, retrieving the length of retained data may even be **impossible**. The value of `transferTo` reflects the transfer call, not the final size of a storage device.

## 8. Line Endings and Control Characters Are Still Counted

`Reader.transferTo` **does not split data into lines** and **does not strip line-ending characters**. It transfers the `char` units provided by the Reader.

With a string containing CRLF:

~~~java
String lines = "A\r\nB"; // A, CR, LF, B.

try (Reader source = new StringReader(lines);
     StringWriter target = new StringWriter()) {

    long count = source.transferTo(target);
    System.out.println(count); // 4
}
~~~

`"\r"` (carriage return) is one `char`, `"\n"` (line feed) is one `char`; these two characters form a CRLF pair totaling **two `char`s**. Adding `A` and `B` gives **4 `char`s**.

Other examples:

| String provided by Reader | `char` count | Notes |
| --- | --- | --- |
| `"A\nB"` | `3` | LF = 1 `char` |
| `"A\r\nB"` | `4` | CR and LF are two `char`s |
| `"\t"` | `1` | Tab is one `char` |
| `""` | `0` | Empty |
| `"A" + 🙂 + "B"` | `4` | Supplementary emoji uses two UTF-16 code units |

If a specialized `Reader` has already transformed or stripped line endings while supplying data, `transferTo` counts **the `char`s actually returned by the Reader**. It does not promise to reconstruct original bytes or the initial line-ending format of a file.

## 9. Complete Java Program and Verified Output

Save file **`ReaderTransferCountDemo.java`**:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;

public class ReaderTransferCountDemo {

    public static void main(String[] args) throws IOException {

        // 1. Basic ASCII string: 7 chars.
        String ascii = "Java 10";

        try (Reader source = new StringReader(ascii);
             StringWriter target = new StringWriter()) {

            long copied = source.transferTo(target);

            System.out.println("asciiCount=" + copied);
            System.out.println(
                    "asciiSame=" + ascii.equals(target.toString()));

            // Reader is exhausted after the first transfer.
            System.out.println(
                    "asciiSecond=" + source.transferTo(new StringWriter()));
        }

        // 2. One Unicode code point can occupy two UTF-16 chars.
        String emojiText = "A"
                + new String(Character.toChars(0x1F642))
                + "B";

        try (Reader source = new StringReader(emojiText);
             StringWriter target = new StringWriter()) {

            long copied = source.transferTo(target);

            System.out.println("unicodeTransferred=" + copied);
            System.out.println("utf16Length=" + emojiText.length());
            System.out.println("codePoints="
                    + emojiText.codePointCount(0, emojiText.length()));
            System.out.println("utf8Bytes="
                    + emojiText.getBytes(StandardCharsets.UTF_8).length);
            System.out.println(
                    "unicodeSame=" + emojiText.equals(target.toString()));
        }

        // 3. Reader is partially consumed,
        // Writer already has data.
        try (Reader source = new StringReader("XYZ");
             StringWriter target = new StringWriter()) {

            int first = source.read();
            target.write("prefix:");
            long rest = source.transferTo(target);

            System.out.println("first=" + (char) first);
            System.out.println("remainingCount=" + rest);
            System.out.println("target=" + target.toString());

            System.out.println(
                    "lastCount=" + source.transferTo(new StringWriter()));
        }

        // 4. CRLF consists of two chars.
        try (Reader source = new StringReader("A\r\nB");
             StringWriter target = new StringWriter()) {

            System.out.println(
                    "lineBreakCount=" + source.transferTo(target));
            System.out.println(
                    "lineBreakUtf16=" + target.toString().length());
        }

        // 5. Empty Reader returns 0, not -1.
        try (Reader source = new StringReader("")) {
            System.out.println(
                    "emptyCount=" + source.transferTo(new StringWriter()));
        }

        // 6. Null Writer is an invalid argument.
        try (Reader source = new StringReader("X")) {
            try {
                source.transferTo(null);
            } catch (NullPointerException ex) {
                System.out.println("nullWriter=NPE");
            }
        }
    }
}
~~~

Compile and run with **JDK 17+**; `Reader.transferTo` has been available since Java 10 and the example does not use unnecessary new features:

~~~bash
javac ReaderTransferCountDemo.java
java ReaderTransferCountDemo
~~~

**`stdout` result verified on JDK 24:**

~~~text
asciiCount=7
asciiSame=true
asciiSecond=0
unicodeTransferred=4
utf16Length=4
codePoints=3
utf8Bytes=6
unicodeSame=true
first=X
remainingCount=2
target=prefix:YZ
lastCount=0
lineBreakCount=4
lineBreakUtf16=4
emptyCount=0
nullWriter=NPE
~~~

Explanation of key lines:

1. `asciiCount=7`: ASCII string has seven `char`s.
2. `asciiSecond=0`: Reader is at EOF after the first successful transfer.
3. `unicodeTransferred=4`, `codePoints=3`, `utf8Bytes=6`: the same text has three measurements with **different units**.
4. `remainingCount=2` even though Writer holds `prefix:YZ` (nine `char`s): `X` was read beforehand, and the preexisting prefix is not added to the `transferTo` result.
5. `lineBreakCount=4`: CRLF counts as two units.
6. `emptyCount=0`: an empty Reader normally transfers zero characters.
7. `nullWriter=NPE`: Writer must not be `null`.

In the cases above, output is designed to be deterministic and does not depend on whether the console can display supplementary Unicode symbols, because the program prints **counts** rather than printing the emoji directly.

## 10. Edge Case: `long` Type and Saturation at `Long.MAX_VALUE`

`Reader.transferTo` returns `long` to represent data amounts larger than `Integer.MAX_VALUE` (2,147,483,647). There is no reason to cast the result down to `int` merely because small examples return single-digit numbers.

According to the current Javadoc, if the **total number of characters transferred** exceeds `Long.MAX_VALUE`, the method returns **`Long.MAX_VALUE`**. This is a **return-value saturation** mechanism, and does not mean the Reader is only allowed to transfer at most `Long.MAX_VALUE` units or truncates the stream there.

~~~java
long charsTransferred = reader.transferTo(writer);
~~~

The snippet above illustrates usage inside a method with valid, declared `reader`/`writer`, which may throw `IOException`. For ordinary data, `charsTransferred` is the exact count of `char`s transferred. For data exceeding the range of `long`, only the saturated value is returned per contract.

**Do not use `int` as an arbitrary counter for large text datasets.** If another API expects an `int`, check whether range validation is needed before converting:

~~~java
if (charsTransferred > Integer.MAX_VALUE) {
    throw new IllegalStateException("Too many characters for int");
}
int safeCount = (int) charsTransferred;
~~~

Common example error:

~~~java
// int count = reader.transferTo(writer); // Compilation error
// var count = reader.transferTo(writer); // Correct: long
~~~

## 11. I/O Errors: No Return Value When Incomplete

If reading from `Reader` or writing to `Writer` fails, `transferTo` may throw **`IOException`**. In that case, the call **does not return normally** with a `long` so you can see "how many characters were written."

~~~java
try (Reader source = ...; Writer target = ...) {
    long chars = source.transferTo(target);
    // Reached only when transferTo completes normally.
} catch (IOException ex) {
    // Log/evaluate error state per application contract.
}
~~~

The snippet above is **Java pseudocode** illustrating handling, because `...` must be replaced with actual Reader/Writer creation before compiling.

What to understand:

- I/O can fail **after part of the data has been read or written**.
- The Reader may **not yet be at EOF**, and one or both streams may be in an inconsistent state for continuation.
- **Do not assume the output is still empty** when an error occurs.
- The Javadoc recommends **promptly closing both streams** if an I/O error occurs. `try-with-resources` helps ensure closing upon leaving the block.
- There is no guarantee that calling `transferTo` again will resume at the exact point where the error stopped; handling depends on the source, destination, and system recovery capabilities.

The `out` argument must be non-null; passing `null` causes **`NullPointerException`**, not a special count value.

**Do not confuse `IOException` with `-1`:** in single-character/array read methods, `-1` signals EOF; `transferTo` is designed to transfer to the end and return the success count, or throw an exception upon failure.

## 12. The Method Does Not Automatically `close` or `flush`

The Javadoc states that `Reader.transferTo` **does not close** `Reader` and **does not close** `Writer`. Likewise, you should not rely on it automatically calling `flush` on data still sitting in the destination Writer's buffer.

Good practice example:

~~~java
try (Reader reader = java.nio.file.Files.newBufferedReader(
             java.nio.file.Paths.get("input.txt"),
             java.nio.charset.StandardCharsets.UTF_8);
     Writer writer = java.nio.file.Files.newBufferedWriter(
             java.nio.file.Paths.get("output.txt"),
             java.nio.charset.StandardCharsets.UTF_8)) {

    long chars = reader.transferTo(writer);
    System.out.println("chars=" + chars);
}
// End of try-with-resources: resources are closed automatically.
// The Writer may flush buffered data during close per its contract.
~~~

When `transferTo` **returns** `chars`, that does not necessarily prove that **all bytes have been durably written to disk**. Encoding, buffering, the filesystem, and closing/flushing operate under different contracts.

If the application needs to confirm bytes saved, file size, or durability, you must consider **Writer/FileChannel and storage-system APIs**; the `char` count alone does not substitute for those checks.

### Should you call `flush()`?

Depends on the Writer. With `BufferedWriter`, close via `try-with-resources` or flush intentionally when you need to push written content out. But do not build a rule into your program that "`Reader.transferTo` always flushes" — the API does not promise that.

### Should you use `StringWriter` for huge data?

`StringWriter` keeps content in memory, which suits examples and small strings. If reading a very large text stream from a file or network, collecting the whole result in `StringWriter` can consume substantial memory. Switch to `BufferedWriter` or an appropriate streaming destination if the goal is stream copying without holding the entire string in RAM.

## 13. `transferTo` and Character Counting for Business Needs

The `long` value from `Reader.transferTo` is well suited for:

- Recording how many `char` units were transferred between text-processing components.
- Logging the activity count of a character-stream transfer once it has completed successfully.
- Cross-checking against the remaining `char` count of a `StringReader`/`CharArrayReader` whose position and data are known.
- Counting characters **after decoding** from bytes into `char`s via `InputStreamReader`.

It is **not sufficient** if the business logic needs to know:

- **Byte count** read or written in a specific charset.
- **Unicode code point count** of the text.
- **Grapheme cluster count** that the user sees on screen.
- **Line count** or word count of the text.
- **Disk size** of the file after saving.
- **Remaining character count before transferring** without actually executing the transfer operation.

In these cases, use the right measurement tool: `InputStream.transferTo` for bytes, `String.codePointCount` for code points once you have a string, or dedicated Unicode/line-count algorithms for graphemes and lines.

If you want to transfer into a `StringWriter` and also count code points of a **small result**, you can do so afterward:

~~~java
String content = destination.toString();
int codePoints = content.codePointCount(0, content.length());
~~~

For large data volumes, do not push everything into a `StringWriter` just to count code points unnecessarily; instead, design a streaming counter that handles surrogate pairs properly.

## 14. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong | Proper understanding/fix |
| --- | --- | --- |
| "`Reader.transferTo` returns byte count." | Reader/Writer are character APIs. | Counts `char`s; for bytes, use byte streams/appropriate charset. |
| "Returns `int` like `Reader.read()`." | Signature returns `long`. | Declare `long` or use `var`. |
| "One emoji always counts as 1." | Supplementary Unicode typically needs two UTF-16 code units. | Compare `String.length()` with `codePointCount`. |
| "`transferTo` counts all data the Reader ever had." | It starts at the current position. | Previously read data is not recounted. |
| "Writer length after writing equals the return value." | Writer may already contain prior content. | Return value counts only the part transferred in this call. |
| "EOF returns `-1`." | `-1` is the signal of `read()`. | Exhausted `transferTo` returns `0L` normally. |
| "On IOException there is still a `long` count of partially written chars." | Method throws an exception, returning no success count. | Handle potentially partial state and close resources. |
| "`transferTo` automatically closes Reader and Writer." | Javadoc states clearly it does not close them. | Use try-with-resources. |
| "The count means data is durably written to disk." | Buffering/encoding/storage differ from character counting. | Manage flush/close and verify I/O if needed. |
| "Result always equals `String.length()` of the whole source." | Reader may be partially read or transformed. | Compare only against the actual remaining part transferred. |

## 15. Self-Check Questions

### Exercise 1 — source already read by one character

~~~java
try (Reader reader = new StringReader("ABC");
     StringWriter writer = new StringWriter()) {

    reader.read(); // Consume A
    long chars = reader.transferTo(writer);
    System.out.println(chars);
    System.out.println(writer);
}
~~~

**Answer:** Prints `2` and `BC`. The result is not `3` because `A` was already read before the `transferTo` call.

### Exercise 2 — UTF-16 vs. code points

~~~java
String text = "X" + new String(Character.toChars(0x1F642)) + "Y";

try (Reader reader = new StringReader(text);
     Writer writer = new StringWriter()) {
    System.out.println(reader.transferTo(writer));
}
~~~

**Answer:** Prints `4`, because `X` and `Y` each use one `char`, while code point U+1F642 uses two `char`s.

### Exercise 3 — Writer already contains a prefix

~~~java
try (Reader reader = new StringReader("HI");
     StringWriter writer = new StringWriter()) {

    writer.write("PRE-");
    System.out.println(reader.transferTo(writer));
    System.out.println(writer.toString().length());
}
~~~

**Answer:** Prints `2` and `6`. Only `HI` is transferred during the call, while `PRE-` was already present.

### Exercise 4 — repeated call after EOF

~~~java
try (Reader reader = new StringReader("ok")) {
    System.out.println(reader.transferTo(new StringWriter()));
    System.out.println(reader.transferTo(new StringWriter()));
}
~~~

**Answer:** Prints `2` then `0`. The first call read to EOF; the second has no `char` units left to transfer.

### Exercise 5 — in what unit do the two `transferTo` overloads differ?

**Answer:** `InputStream.transferTo(OutputStream)` counts **bytes**, whereas `Reader.transferTo(Writer)` counts **`char`/UTF-16 units**. Despite having the same `long` return type, do not compare the two numbers directly as if they had the same unit when text contains Unicode and multi-byte charsets.

### Exercise 6 — what happens when `IOException` occurs mid-transfer?

**Answer:** There is no normal `long` return value. Part of the data may have been written, the Reader may not be at EOF yet, and both streams must be closed/handled accordingly. Do not assume the output is empty or that it can be safely resumed.

## 16. Summary and Reference Documentation

- `Reader.transferTo(Writer)` exists since **Java 10** and remains active and appropriate in modern Java.
- Return value is **`long` count of characters successfully transferred**, in **Java `char`s (UTF-16 code units)** rather than bytes/code points/graphemes.
- Result counts only **the remaining part of the Reader at its current position**, excluding preexisting Writer content.
- Transfers to EOF on success; an empty Reader or one already at EOF returns **`0L`**.
- When total transferred exceeds `Long.MAX_VALUE`, the return value **saturates** at `Long.MAX_VALUE`.
- `IOException` reports read/write errors that may occur after partial data transfer; `NullPointerException` when Writer is null.
- The method **does not automatically close resources** and is not a contract confirming data has been flushed or durably persisted.

**Official documentation:**

- [Java SE 26 — `Reader.transferTo(Writer)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)) — `long` type, transferred character count, EOF, `Long.MAX_VALUE` saturation, exceptions, and stream-closing responsibility.
- [Java SE 26 — `String`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html) — UTF-16 model, `String.length()`, and `codePointCount`.
- [Java SE 26 — `InputStream.transferTo(OutputStream)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html#transferTo(java.io.OutputStream)) — similarly named method that **counts bytes**.
