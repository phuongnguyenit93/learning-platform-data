# Current Read Position and Source End Point When Using `Reader.transferTo(Writer)` in Java

## Lesson Objectives

`java.io.Reader.transferTo(Writer)` was added in **Java 10** and remains the standard API in modern Java. This method transfers all **remaining characters** from a `Reader` to a `Writer` in the exact order read. Most importantly: `transferTo` **does not rewind to the start of the source**. It starts at the **current read position** and, if it completes normally, leaves the Reader at **end of stream (EOF)**.

After this lesson, you will be able to:

- Determine exactly what data is transferred when `read()`, `read(char[])`, `skip()`, or `BufferedReader.readLine()` was called beforehand.
- Explain why `transferTo` stops at **EOF**, not at a newline, buffer boundary, or when `ready()` returns `false`.
- Understand that the `long` return value is the **number of Java characters transferred**, not bytes, lines, or final Writer size.
- Predict what happens on a second call after EOF, when using `mark/reset`, and when the source has not signaled completion.
- Properly manage the Reader/Writer lifecycle, cases where the operation may block, unbounded sources, and I/O errors.
- Run a Java 17+ example with verified output.

## 1. Contract of `Reader.transferTo`

API signature:

~~~java
public long transferTo(Writer out) throws IOException
~~~

`transferTo` is an **instance method** on `Reader`; for example:

~~~java
Reader input = new StringReader("abc");
Writer output = new StringWriter();

long count = input.transferTo(output);
~~~

During a **normal successful** call:

1. The Reader reads from its **current position**, not necessarily from the start of data.
2. Characters are written to `out` in the exact order they are read.
3. The process continues until **no characters remain in the source** (EOF).
4. The Reader is at EOF when the method returns normally.
5. The method returns a `long` representing the amount of **characters transferred in this specific call**.
6. `transferTo` **does not automatically close** either the Reader or the Writer.

If `out == null`, the call throws `NullPointerException`. If reading or writing encounters an I/O error, the method throws `IOException`; the state of the Reader/Writer after an error is not necessarily the same as after normal completion.

**There are no offset or length parameters** in `Reader.transferTo(Writer)`. To transfer a slice according to an application-defined limit, you must adjust the position/source or use a separate bounded copy loop.

## 2. How Is the "Current Read Position" Understood?

Picture the Reader as a cursor advancing through a sequence of characters. Each read or skip can advance the logical position forward:

~~~text
Initial source:      H E A D | b o d y \n n e x t
Initial position:    ^
After skip(5):                 ^
transferTo(...) reads:         b o d y \n n e x t
After success:                                   ^ EOF
~~~

The `|` in the diagram is a content separator character, and `\n` represents an actual newline character. The symbol `^` points to the **logical position of the next character to be read**.

Example:

~~~java
try (var reader = new StringReader("HEAD|body\nnext");
     var writer = new StringWriter()) {

    long skipped = reader.skip(5);
    long transferred = reader.transferTo(writer);

    System.out.println(skipped);      // 5
    System.out.println(transferred);  // 9
    // writer contents include "body", newline, "next".
}
~~~

The input string consists of `HEAD|` (5 characters) and `body\nnext` (9 characters). `skip(5)` excludes the first 5 characters **from what remains to be read**. Therefore `transferTo` transfers only the 9 trailing characters; it does not re-read `HEAD|`.

`skip(n)` returns the number of characters **actually** skipped, not necessarily `n` if near EOF. Do not deduce that `skip(1000)` always skips a full 1000 characters.

### 2.1. If `read()` was called

~~~java
try (var reader = new StringReader("ABCDE");
     var writer = new StringWriter()) {

    int first = reader.read();         // Consumed 'A'
    long count = reader.transferTo(writer);

    System.out.println((char) first); // A
    System.out.println(count);        // 4
    System.out.println(writer);       // BCDE
}
~~~

The character `A` was already consumed by `read()`; `transferTo` does not add it back into the Writer.

### 2.2. If a character array was read

~~~java
try (var reader = new StringReader("abcdef");
     var writer = new StringWriter()) {

    char[] prefix = new char[2];
    int readCount = reader.read(prefix); // 2: 'a', 'b'
    long copied = reader.transferTo(writer);

    System.out.println(readCount);      // 2
    System.out.println(copied);         // 4
    System.out.println(writer);         // cdef
}
~~~

Similarly, `read(char[], off, len)` consumes the number of characters **actually returned**. If a read operation has advanced the Reader, only the unread portion is transferred.

## 3. How `BufferedReader.readLine()` Affects the Remainder

The most error-prone case is reading one line first, then using `transferTo` to transfer the rest.

~~~java
try (var reader = new BufferedReader(
            new StringReader("one\nTWO\nthree"));
     var writer = new StringWriter()) {

    String first = reader.readLine(); // "one"
    long copied = reader.transferTo(writer);

    System.out.println(first);       // one
    System.out.println(copied);      // 9
    // writer contains "TWO", newline, "three".
}
~~~

`readLine()` returns the line content **without the line-ending characters**; it also consumes the corresponding line terminator if present. Thus the Reader sits right before the `T` of the second line. The remaining `TWO\nthree` has (3 + 1 + 5 = 9) characters.

For lines ending in `\r\n` (CRLF), `readLine()` also recognizes and consumes the line terminator; `transferTo` starts from the **logical position after the line read**, without printing the already-consumed CRLF again.

**Note on buffering:** `BufferedReader` may read ahead some characters into an internal buffer, yet the logical position that the API continues to expose is the position **after consumed data**. Do not mix reading directly from the underlying Reader with reading through the wrapping `BufferedReader`, because the buffer may have read ahead and made results unpredictable. Keep all operations consistent on the same `BufferedReader` object.

## 4. When Does `transferTo` Actually Stop?

**The normal termination condition is EOF**, meaning the read side has determined there are no more characters to provide. It **does not** stop merely because:

- Encountering `\n` or `\r\n`: line breaks are still character data.
- Encountering an empty string or blank line: line content does not signal the end of the entire source.
- Finishing one buffer read: the method keeps reading subsequent batches while source data remains.
- `ready()` returning `false`: this only describes immediate non-blocking readability, **it does not prove EOF**.
- Receiving a few characters from a connection: the source may still send more characters later.

With `StringReader` or a finite text file, EOF arrives once all content is read. With sources like pipes, sockets, or interactive input, `transferTo` can **keep waiting** for data until the supplier signals end of stream. If the supplier keeps the stream open, the call may never finish.

Under the `Reader.transferTo` contract, the method **may block indefinitely** while reading from the source or writing to the destination; the application must account for both producer and consumer lifecycles. Do not treat "saw one line sent" as a signal that `transferTo` must stop.

### `ready()` is not an EOF test

~~~java
// Do not rely on this pattern to decide data is exhausted:
if (!reader.ready()) {
    // Cannot conclude the reader has reached EOF.
}
~~~

`Reader.ready()` describes whether the next character can be read without blocking (with implementation-specific nuances). To detect EOF when **reading manually**, check for `read(...)` returning `-1` on a positive-length read request; when using `transferTo`, the method itself has already read to EOF when it returns normally.

## 5. Once EOF Is Reached, What State Are Reader and Writer In?

### 5.1. Reader is at the end of the source, yet still open

~~~java
try (var reader = new StringReader("abc");
     var writer = new StringWriter()) {

    long first = reader.transferTo(writer);
    int after = reader.read();
    long second = reader.transferTo(new StringWriter());

    System.out.println(first);  // 3
    System.out.println(after);  // -1
    System.out.println(second); // 0
}
~~~

For `StringReader`, the first call transfers three characters and moves the position to EOF. The next `read()` returns `-1`; the next `transferTo` has nothing left to transfer and returns 0.

**EOF differs from closing the stream.** After a successful `transferTo`, the Reader remains open. If a Reader is **closed**, many subsequent read operations throw `IOException` instead of returning `-1`. Do not treat `close()` as a way of "reading to completion" equivalent to EOF.

### 5.2. Writer is not automatically closed; preexisting content is kept

~~~java
try (var reader = new StringReader("abc");
     var writer = new StringWriter()) {

    writer.write("prefix:");
    long copied = reader.transferTo(writer);
    writer.write("!");

    System.out.println(copied); // 3
    System.out.println(writer); // prefix:abc!
}
~~~

`copied` equals **3**, not the length of `prefix:abc!`. The call only counts characters it transferred from the Reader; it counts neither characters already in the Writer nor characters written **afterward**.

`transferTo` does not close the Reader or Writer, and **does not replace a required flush step** on a buffered Writer. If data must be pushed to the destination at a specific point, call `flush()` per the Writer's contract. When using `try-with-resources`, resource closing happens **upon exiting the block**, not because `transferTo` closed them automatically.

## 6. `mark()` and `reset()`: Under What Circumstances Can You Re-read?

`transferTo` **does not auto-rewind**. However, some Readers support marking and resetting position; for instance, `StringReader` has `markSupported() == true`.

~~~java
try (var reader = new StringReader("xyz");
     var first = new StringWriter();
     var second = new StringWriter()) {

    reader.mark(10);
    System.out.println(reader.transferTo(first));  // 3

    reader.reset(); // StringReader supports returning to the marked position.
    System.out.println(reader.transferTo(second)); // 3

    System.out.println(first.toString().equals(second.toString())); // true
}
~~~

Here, the second call has data to read only because **`reset()` changed the position**. It is not that `transferTo` re-read the content on its own.

Keep in mind:

- Not every Reader supports `mark/reset`: check `markSupported()` if your API accepts an arbitrary Reader.
- For Readers like `BufferedReader`, the `mark` can become invalidated if reading exceeds `readAheadLimit`. After a long `transferTo`, do not assume `reset()` will always succeed.
- `reset()` changes the Reader's position; it **does not erase content already written to the Writer**. If you reuse the same Writer and transfer again after resetting, that data will be written a second time.
- If you need to re-read an entire file, the clear approach is usually to open a **new Reader**, rather than relying on every Reader type being able to rewind.

## 7. `long` Return Value: Character Count, Not Byte Count

`Reader` and `Writer` operate at the **character level**. The `long` value from `transferTo` measures the number of Java character units transferred. It is **not**:

- The number of UTF-8/UTF-16 encoded bytes written to a file.
- The number of lines or total characters from the start of the source if partially consumed.
- The number of characters already present in the Writer before the transfer.
- The number of **Unicode code points** if there are non-BMP characters represented by UTF-16 surrogate pairs.

For example, U+1F642 is represented in Java by **two `char`s**:

~~~java
String text = "A" + new String(Character.toChars(0x1F642)) + "B";

try (var reader = new StringReader(text);
     var writer = new StringWriter()) {

    reader.read(); // Consume 'A'.
    long count = reader.transferTo(writer);

    System.out.println(count); // 3: two chars of U+1F642 and 'B'
    System.out.println(writer.toString().codePointCount(
            0, writer.toString().length())); // 2 code points
}
~~~

Therefore, in a program you must distinguish:

| Quantity | Above example |
| --- | --- |
| Number of `char`s transferred by `transferTo` | 3 |
| Number of Unicode code points in transferred part | 2 |
| Number of bytes if encoding transferred part to UTF-8 | Depends on charset; cannot be inferred from `char` count |

With `InputStream.transferTo(OutputStream)`, the story is different: `InputStream` handles **bytes**, whereas `Reader.transferTo(Writer)` handles **characters** after decoding from bytes if the source was created via `InputStreamReader`. Do not mix up the counts of the two APIs.

## 8. Complete Java 17+ Program

Save the following code as **ReaderTransferPositionDemo.java**:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.io.StringWriter;

public class ReaderTransferPositionDemo {
    public static void main(String[] args) throws IOException {
        // (1) Position after skip(5), Writer with prefix.
        try (var reader = new StringReader("HEAD|body\nnext");
             var writer = new StringWriter()) {
            long skipped = reader.skip(5);
            writer.write("P:");
            long moved = reader.transferTo(writer);

            System.out.println("skipped: " + skipped);
            System.out.println("transferred: " + moved);
            System.out.println(
                    "writer: " + writer.toString().replace("\n", "\\n")
            );
            System.out.println("writer total chars: " + writer.toString().length());
            System.out.println("after read: " + reader.read());
            System.out.println(
                    "second transfer: " + reader.transferTo(new StringWriter())
            );

            writer.write("!");
            System.out.println(
                    "writer still open: " + writer.toString().endsWith("!")
            );
        }

        // (2) Read first line, then transfer the remainder.
        try (var reader = new BufferedReader(
                    new StringReader("one\nTWO\nthree"));
             var writer = new StringWriter()) {
            System.out.println("first line: " + reader.readLine());
            long moved = reader.transferTo(writer);
            System.out.println("line tail chars: " + moved);
            System.out.println(
                    "line tail: " + writer.toString().replace("\n", "\\n")
            );
        }

        // (3) Count UTF-16 char units, not Unicode code points.
        String unicode = "A" + new String(Character.toChars(0x1F642)) + "B";
        try (var reader = new StringReader(unicode);
             var writer = new StringWriter()) {
            System.out.println("first character: " + (char) reader.read());
            long moved = reader.transferTo(writer);

            System.out.println("unicode char units: " + moved);
            System.out.println(
                    "unicode code points: " +
                    writer.toString().codePointCount(
                            0, writer.toString().length())
            );
        }

        // (4) Re-read only because Reader supports mark/reset.
        try (var reader = new StringReader("xyz");
             var first = new StringWriter();
             var second = new StringWriter()) {
            reader.mark(10);
            System.out.println(
                    "first marked transfer: " + reader.transferTo(first)
            );
            reader.reset();
            System.out.println(
                    "after reset transfer: " + reader.transferTo(second)
            );
            System.out.println(
                    "equal after reset: " +
                    first.toString().equals(second.toString())
            );
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac ReaderTransferPositionDemo.java
java ReaderTransferPositionDemo
~~~

Exact output (the `\n` symbol is printed as **two characters** `\` and `n` via `replace`):

~~~text
skipped: 5
transferred: 9
writer: P:body\nnext
writer total chars: 11
after read: -1
second transfer: 0
writer still open: true
first line: one
line tail chars: 9
line tail: TWO\nthree
first character: A
unicode char units: 3
unicode code points: 2
first marked transfer: 3
after reset transfer: 3
equal after reset: true
~~~

**Result comparison:**

1. `skip(5)` moves the Reader past `HEAD|`; `transferTo` transfers `body\nnext` consisting of 9 `char`s.
2. The Writer already held `P:` (2 characters), so the final length after the call equals `2 + 9 = 11`, yet the return value remains 9.
3. After reading to EOF, `read()` returns `-1`, and the subsequent `transferTo` transfers 0 characters.
4. Appending `!` to the still-open Writer succeeds; `transferTo` does not close the Writer.
5. `readLine()` consumed `one` and the line break, so the remaining `TWO\nthree` comprises 9 `char`s.
6. The non-BMP character U+1F642 occupies 2 `char` units, so after consuming `A`, the remainder has 3 `char`s but only 2 code points.
7. `mark/reset` allows `StringReader` to return to the marked position; two transfers to separate Writers both read `xyz`.

This program has deterministic output and requires no network, files, or external libraries.

## 9. When the Source Is a File: Specify Charset and Manage Resources

`Reader.transferTo` works with characters, so when sourcing from a byte file you must choose the right charset. With Java 17+, you can use `Files.newBufferedReader` and `Files.newBufferedWriter`:

~~~java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// Illustrative snippet inside a method with throws IOException.
// Both paths must be distinct; do not overwrite the source file itself.
Path source = Path.of("input.txt");
Path target = Path.of("copy.txt");

try (Reader in = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     Writer out = Files.newBufferedWriter(target, StandardCharsets.UTF_8)) {

    long moved = in.transferTo(out);
    System.out.println("chars transferred: " + moved);
}
~~~

The transferred portion still starts from the **current position** of `in`. In the example above, the Reader is newly opened so it starts at the beginning of the file. If some characters were read or `skip`ped before `transferTo`, only the remainder is transferred. `out` writes these characters in the chosen charset; the byte count of `copy.txt` **may differ** from `moved`.

`Files.newBufferedWriter(target, UTF_8)` under default configuration can create or overwrite old contents of the destination file; choose appropriate paths and open options. Do not share the same path for source and destination in a copy example, because overwriting can destroy original data.

**Try-with-resources** closes both objects upon exiting the block (even on error). Do not misunderstand that closing happens because of `transferTo`: the resource-management syntax itself performs that step.

## 10. EOF, Wait Time, and Non-Terminating Sources

### 10.1. Files, strings, and connections have different "ends of source"

| Source | Typical time of EOF | Things to note |
| --- | --- | --- |
| `StringReader("abc")` | After reading the entire string | Deterministic EOF, easy to test |
| `BufferedReader` reading a finite file | After reading all file contents through the Reader | An empty single buffer is not an independent termination condition |
| `InputStreamReader` on `System.in` | When input actually signals EOF | Pressing Enter only produces a newline, usually not ending `transferTo` |
| Reader on pipe/socket | When the supplier signals end per protocol/stream | Can block while waiting for data or EOF |
| `Reader.nullReader()` (Java 11+) | Immediately upon reading, if still open | `transferTo` returns 0 because there are no characters |

If a source may stay alive indefinitely, `transferTo` has no "stop after N characters" parameter and no newline stop condition. When limits, timeouts, or interruption protocols are needed, design a bounded reading mechanism at the application layer.

### 10.2. Do not guess performance or read counts

The `transferTo` syntax makes code clear and avoids hand-writing a read/write loop when transferring **all remaining content**. However, the API contract does not promise a fixed buffer size, number of `read` or `write` calls, or completion time across all environments.

With `StringWriter`, all data is retained in memory; if the source is very large, destination memory can grow with content. Use a Writer to a file or a streaming consumer when you do not need to keep everything in a String, while still controlling input size and duration.

If you only need to read **one slice** or **one message** on a long-lived connection, direct `transferTo` may be unsuitable: it tries to read to the Reader's EOF, not stop at an arbitrary application-defined message boundary.

## 11. Read/Write Error Cases: No Atomicity

`Reader.transferTo` may throw `IOException` when the Reader fails to read or the Writer fails to write. Before the exception arises, the method **may have already read part of the source and written part of the destination**.

Important points:

- Do not assume the Reader has definitely reached EOF if `transferTo` throws an error.
- Do not assume the Writer has received zero characters; output may be partially written.
- There is no **rollback** contract or atomic transaction for Reader/Writer.
- After an I/O error, the state of one or both streams may be inconsistent; the API documentation recommends closing both promptly.
- If you need to avoid exposing an incomplete output file, design the flow to write to a **temporary file**, close/verify success, and then publish or rename according to safe filesystem practices.

Structural handling example:

~~~java
try (Reader in = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     Writer out = Files.newBufferedWriter(target, StandardCharsets.UTF_8)) {
    long count = in.transferTo(out);
    // Only on the success branch use count as the number of transferred characters.
} catch (IOException ex) {
    // Handle output copy that may be incomplete; log/report error per application.
    throw ex;
}
~~~

The snippet above is an **illustrative code fragment** inside a method with `Path` variables `source`, `target` and corresponding imports; it is not a standalone program. Do not automatically retry using the same Reader after an I/O error without knowing the read position and destination state.

## 12. Common Mental Errors

| Misconception | Reality | How to fix |
| --- | --- | --- |
| "`transferTo` always copies from the beginning." | Starts at the **current read position**. | Open a new Reader or valid `reset` if you want to re-read. |
| "Called `readLine()`, then `transferTo` will transfer the first line too." | The read line and its delimiter have already been consumed. | Write the first line separately if you want to keep it; note you cannot automatically restore the exact delimiter if lost. |
| "Stops at a newline." | The method continues until **EOF**. | If processing a single line, use `readLine` or custom bounding logic. |
| "`ready()==false` means EOF." | `ready` describes non-blocking readability, not source exhaustion. | Rely on `read` returning `-1` when reading manually. |
| "`transferTo` transfers exact bytes matching the returned `long`." | Returns the count of Java character units. | Distinguish chars, code points, and bytes by charset. |
| "Transfer finished means Reader/Writer are closed." | `transferTo` closes neither stream. | Use try-with-resources and `flush` when needed. |
| "At EOF, calling again re-reads from the start." | Does not auto-rewind; with `StringReader` subsequent calls return 0. | Create a new Reader or `reset` when valid. |
| "An I/O error means nothing was written." | Partial transfer may have occurred. | Handle partial output and close resources. |
| "A blank line, empty buffer, or lack of immediate data means EOF." | The source may still have data and `transferTo` can block. | Separate message boundaries from EOF; set wait/quota policies. |
| "Every Reader supports `mark/reset`." | Capability depends on implementation and read-ahead limit. | Check `markSupported`, or create a new Reader. |
| "After `BufferedReader` reads, you can freely continue reading the underlying Reader." | Buffer may have read ahead, easily corrupting logical position. | Keep operations on the same wrapper Reader. |

## 13. Self-Check Exercises

### Exercise 1 — pre-reading and EOF

Predict the results:

~~~java
try (var r = new StringReader("0123456789");
     var w = new StringWriter()) {
    r.read();             // '0'
    long skipped = r.skip(3);
    long transferred = r.transferTo(w);

    // A. skipped = ?
    // B. transferred = ?
    // C. w.toString() = ?
    // D. r.read() = ?
}
~~~

**Answers:**

- A = `3`: skips `'1'`, `'2'`, `'3'`.
- B = `6`: `"456789"` remains.
- C = `"456789"`, because the read/skipped part is not transferred.
- D = `-1`, because `transferTo` brought `StringReader` to EOF.

### Exercise 2 — `readLine` and blank lines

~~~java
try (var r = new BufferedReader(
            new StringReader("A\n\nBC"));
     var w = new StringWriter()) {
    String first = r.readLine();
    long transferred = r.transferTo(w);

    // first = ?
    // transferred = ?
    // what does w contain?
}
~~~

**Answer:** `first` is `"A"`; `readLine()` consumed `A\n`; the remainder is `\nBC` comprising **3 characters**, so `transferred == 3`. A blank line **does not** terminate the whole source.

### Exercise 3 — character count vs. Writer length

~~~java
try (var r = new StringReader("XY");
     var w = new StringWriter()) {
    w.write("prefix-");
    long transferred = r.transferTo(w);

    // transferred = ?
    // w.toString().length() = ?
}
~~~

**Answer:** `transferred == 2`; `w.toString().length() == 9` because `"prefix-"` is 7 characters long, plus 2 transferred characters. The `long` result does not count data previously in the Writer.

## 14. Takeaways and Standard Documentation

- **`Reader.transferTo(Writer)` since Java 10** transfers the **remaining characters from the current read position to EOF**.
- **`read` and `skip` consume prior input**; `BufferedReader.readLine` consumes line terminators as well.
- On the success path, the Reader reaches EOF; for a `StringReader` already at EOF, the next `transferTo` returns `0`.
- The `long` result is the number of **Java characters transferred**, not bytes, lines, or the entire Writer.
- `transferTo` **does not close Reader or Writer**; try-with-resources manages resources, and the Writer needs flushing when the destination contract requires it.
- The method can **block** until the source signals EOF; it does not stop at a newline, empty buffer, or `ready()==false`.
- If `IOException` occurs, output content may be incomplete; do not assume completion or that nothing was written.
- `mark/reset` enables re-reading only if the specific Reader supports it and the mark remains valid.

Official documentation applicable to modern Java:

- [Java SE 17 — `Reader.transferTo(Writer)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer))
- [Java SE 17 — `Reader.read`, `skip`, `ready`, `mark/reset`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Reader.html)
- [Java SE 17 — `BufferedReader.readLine()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/BufferedReader.html#readLine())
- [Java SE 17 — `StringReader`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/StringReader.html)
- [Java SE 17 — `Files.newBufferedReader` and `newBufferedWriter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)

**Conclusion:** When calling `transferTo`, ask two questions: **"Where is the Reader currently positioned?"** and **"When does the source actually signal EOF?"**. Those two answers determine which characters get transferred, the returned count, and whether the call finishes or continues waiting.
