# `flush()` Requirements per the Write Destination Contract When Using `Reader.transferTo(Writer)`

**Topic:** `Reader.transferTo` — Java 10 and above.

`Reader.transferTo(Writer out)` reads the remaining characters of a source and writes them in order to a supplied `Writer`. An important point in I/O stream design is that **calling `transferTo` successfully does not mean data has been `flush`ed to the final write destination**. Deciding whether to call `flush()`, when to call it, and whether to close the writer must be based on the **destination Writer's contract** and **resource ownership**.

`Reader.transferTo` was added in Java 10 and remains a current API. The examples in this lesson use Java 10 source level; no deprecated methods or APIs are used. The content also clearly distinguishes flushing buffers from guaranteeing durable writes to disk or acknowledgment by a network peer.

## 1. Understand `transferTo` Properly Before Thinking About `flush`

Signature:

~~~java
public long transferTo(Writer out) throws IOException
~~~

Meaning per the `java.io.Reader` Javadoc:

1. Reads remaining characters from the current position of `Reader`, writing them in order to `out` until the source is exhausted.
2. Returns the number of **`char` units** transferred, of type `long`. This is not UTF-8 encoded bytes or file size.
3. On success, the reader is at end of stream (*EOF*).
4. **Does not auto-close** the Reader or Writer.
5. May block during reading/writing. If I/O fails, copying may have partially completed; do not assume the reader or writer remains in a consistent state.
6. If the `out` parameter is `null`, throws `NullPointerException`.

**Regarding `flush`:** the `Reader.transferTo` contract **does not promise to call `out.flush()` automatically** or ensure every buffer in the destination writer has been pushed out. The program needs to decide the flush step based on the writer and intended use. A custom writer might forward data directly inside `write`, whereas a buffered writer can retain characters before sending them out.

Common syntax:

~~~java
long copied = reader.transferTo(writer);
writer.flush(); // only when output must be pushed out immediately
~~~

This is an **illustrative code snippet inside a method**; `reader`/`writer` are already initialized and open. Calling `flush()` when necessary is the **responsibility of the code coordinating the Writer**, not a side effect to blindly expect from `transferTo`.

## 2. Three Layers of Responsibility: Transferring Characters, Flushing, and Closing

| Operation | Who is responsible? | Primary commitment | Must not infer |
| --- | --- | --- | --- |
| `reader.transferTo(writer)` | Reader coordinates reading and writing to `Writer` | Transfers `char`s in order to the writer's write calls; returns character count | Does not promise writer was flushed/closed or data is durable |
| `writer.flush()` | Caller or layer owning writer per output contract | Pushes data held in buffers of writer and underlying writer/output stream chain | Does not commit that bytes reached physical storage hardware or peer processed them |
| `writer.close()` | **Owner of the writer**, usually via `try-with-resources` | Closes writer, normally flushing first per `Writer.close()` contract | Should not close a writer still owned and needed by another component |

Java's `Writer.flush()` has the contract of forwarding data stored in buffers of the writer/output stream chain to the next destination. For OS-managed file destinations, the Javadoc explicitly notes that flush **does not guarantee bytes have actually been written to the physical disk device**. If the application requires data durability across power loss, you must design synchronization/commit measures appropriate to the write destination; `flush` alone is not enough.

A practical conclusion:

- **Finished transferring and about to close a writer you own:** `try-with-resources` ensures `close` is called, and `close` flushes per contract. There is no need to automatically add an extra `flush` right before `close` just to avoid losing buffered data; you can call it if the application has a specific checkpoint beforehand.
- **Shared writer or one that must stay open:** do not `close` unilaterally. If the destination must see data immediately after copying, call `flush` at the protocol boundary defined by the owner.
- **In-memory-only writer:** `StringWriter` writes content into an in-memory `StringBuffer`; its `flush` has no meaning of pushing data to a filesystem or network. Not every writer type needs flushing after every write.

Do not write a blanket rule to "always flush after every `transferTo`" or "never flush because transferTo finished." Both ignore the **write destination's contract**.

## 3. Why Do Buffered Writers Need Attention?

`BufferedWriter` collects characters in a buffer to reduce writes to the underlying writer. With data smaller than the buffer and no other buffer-flush trigger yet, newly written content may **not yet appear at the underlying writer**.

Data flow diagram:

~~~text
Reader
  |
  | transferTo(writer) -> writer.write(...) calls
  v
BufferedWriter [character buffer]
  |
  | owner's flush() or close()
  v
OutputStreamWriter [encodes characters into bytes, may buffer]
  |
  | flush() forwards further down the chain
  v
OutputStream / file / socket / other destination
~~~

This is a conceptual diagram, not a claim that every writer uses that exact number of buffers or that every `write` stops in a buffer. When the buffer fills, or `BufferedWriter` decides to pass a large slice straight through, data can reach lower layers **before `flush()` is called**. Therefore **do not use "already saw some bytes" to conclude all data has been pushed out**.

With wrappers like `BufferedWriter`, flush the **outermost** writer owning the chain and let the call propagate down to underlying writers. Once an original writer is wrapped, avoid writing directly to the original writer in parallel without a clear synchronization protocol.

## 4. Standalone Example 1 — Verifying `transferTo` Does Not Auto-Call `flush/close`

Save the following program to **`TransferFlushDemo.java`**:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.Writer;

public class TransferFlushDemo {
    static final class TrackingWriter extends Writer {
        final StringBuilder text = new StringBuilder();
        int flushCount;
        int closeCount;
        boolean closed;

        @Override
        public void write(char[] chars, int off, int len) throws IOException {
            if (closed) {
                throw new IOException("closed");
            }
            text.append(chars, off, len);
        }

        @Override
        public void flush() {
            flushCount++;
        }

        @Override
        public void close() {
            closeCount++;
            closed = true;
        }
    }

    public static void main(String[] args) throws IOException {
        TrackingWriter target = new TrackingWriter();

        try (Reader reader = new StringReader("hello")) {
            long count = reader.transferTo(target);
            System.out.println("written=" + count);
            System.out.println("data=" + target.text);
            System.out.println("flushes=" + target.flushCount);
            System.out.println("closes=" + target.closeCount);
            System.out.println("reader-at-eof=" + reader.read());
        }

        target.write("!");
        System.out.println("after-write=" + target.text);

        target.flush();
        System.out.println("after-flush=" + target.flushCount);

        target.close();
        System.out.println("after-close=" + target.closeCount);
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 TransferFlushDemo.java
java TransferFlushDemo
~~~

**Exact stdout:**

~~~text
written=5
data=hello
flushes=0
closes=0
reader-at-eof=-1
after-write=hello!
after-flush=1
after-close=1
~~~

Explanation:

1. `count=5` because the source has 5 `char`s.
2. `flushes=0` confirms that in the case of **`StringReader.transferTo(TrackingWriter)` in this program**, `flush` is not auto-called.
3. `closes=0` shows the writer remains open; `write("!")` can continue.
4. `reader.read()` returns `-1` because it is at EOF, not because the reader closed itself. `try-with-resources` closes the reader upon leaving the block.
5. `after-flush=1` and `after-close=1` occur because **the program itself** calls those two operations.

This is a **behavior-demonstration test**, not a recommendation to always count `flush` calls in applications. The design rule to apply is **do not rely on `transferTo` as a flush guarantee under the Reader contract**.

## 5. Standalone Example 2 — `BufferedWriter` Holds Data Until Flush/Close

An experiment makes the distinction between "transferred to `BufferedWriter`" and "transferred to the underlying writer" clearly observable. Save **`BufferedDestinationDemo.java`**:

~~~java
import java.io.BufferedWriter;
import java.io.StringReader;
import java.io.StringWriter;

public class BufferedDestinationDemo {
    public static void main(String[] args) throws Exception {
        StringWriter underlying = new StringWriter();
        BufferedWriter buffered = new BufferedWriter(underlying, 128);

        long copied = new StringReader("alpha\nbeta").transferTo(buffered);
        System.out.println("copied=" + copied);
        System.out.println("before-flush=" + underlying.toString().length());

        buffered.flush();
        System.out.println(
                "after-flush=" + underlying.toString().replace("\n", "|"));

        buffered.write("!");
        buffered.close();
        System.out.println(
                "after-close=" + underlying.toString().replace("\n", "|"));
    }
}
~~~

Run:

~~~bash
javac --release 10 BufferedDestinationDemo.java
java BufferedDestinationDemo
~~~

Stdout:

~~~text
copied=10
before-flush=0
after-flush=alpha|beta
after-close=alpha|beta!
~~~

Key explanation points:

- The string `"alpha\nbeta"` has **10 `char` units**, hence `transferTo` returns 10.
- In this experiment the buffer has a capacity of 128 characters; the data is short and does not fill the buffer, so immediately after `transferTo`, `underlying` has zero characters.
- `buffered.flush()` pushes what remains in `BufferedWriter` into `StringWriter`; at that point `underlying` holds the exact string with the newline character.
- `"!"` is written afterward, then `buffered.close()` flushes the remainder before closing. The result after close includes `!`.

**Do not generalize `before-flush=0` into a rule for every buffer and every data size.** This is a fixed result of an example with a short payload and a large buffer. If the payload is large, the writer may flush chunks on its own before `flush` is called; **not having flushed still does not guarantee everything reached the destination**.

## 6. If Destination Is a File: Ownership Decides `flush` vs. `close`

For a complete text file copy task, the executing component usually **owns both Reader and Writer**. The clean approach is `try-with-resources`:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class TextFileCopy {
    public static long copy(Path input, Path output) throws IOException {
        try (BufferedReader source =
                     Files.newBufferedReader(input, StandardCharsets.UTF_8);
             BufferedWriter target =
                     Files.newBufferedWriter(
                             output,
                             StandardCharsets.UTF_8,
                             StandardOpenOption.CREATE,
                             StandardOpenOption.TRUNCATE_EXISTING)) {
            return source.transferTo(target);
        }
    }
}
~~~

This is an **illustrative class with a complete method but no `main`**; call `copy` with valid `Path`s in an application. All APIs exist in Java 10.

`return source.transferTo(target)` computes the character count, then **try-with-resources still closes `target`** upon exiting the block. Closing a `Writer` flushes its buffer per contract before releasing resources. Thus there is no need for an extra `target.flush()` just to finish the copy **when it closes successfully at the end of the operation**.

Several notes:

- Choose an explicit charset, such as `StandardCharsets.UTF_8`; `transferTo` transfers **characters**, while reader/writer handle reading/writing bytes and encoding.
- `StandardOpenOption.TRUNCATE_EXISTING` erases old contents of the destination file if it already exists and is opened with appropriate write options; do not use this option if your goal is appending.
- Do not open the same file as both input and output with truncate mode and expect a safe copy: the source file can be wiped when creating the writer. Cases where two `Path`s point to the same file must be guarded separately.
- Successful `close` or `flush` **does not mean** data is guaranteed to survive power loss; durability needs appropriate filesystem/transaction mechanisms.
- If I/O fails mid-way, output may contain only **part of the text**. A workflow requiring atomicity may need to write to a temp file, verify success, and move/replace the file as supported by the filesystem.

### Caller-owned Writer: must not close unilaterally

If a function only borrows a Writer supplied by the caller, separate responsibilities:

~~~java
static long copyToSharedWriter(Reader source, Writer destination)
        throws IOException {
    return source.transferTo(destination);
}
~~~

This is an **illustrative method**, requiring imports `Reader`, `Writer`, `IOException`. The function **does not** close and **does not auto-flush** because it does not own the output protocol.

The caller decides:

~~~java
long copied = copyToSharedWriter(source, sharedWriter);
sharedWriter.flush(); // when the caller's contract requires publishing data immediately
// Do not close sharedWriter here if other parts still need it.
~~~

This is an illustrative snippet inside a method and assumes both variables are open. If the destination is a Writer shared across multiple write sources, the caller also needs **synchronization** and proper record-boundary conventions, not just calling `flush`.

## 7. `OutputStreamWriter`: Flushing Characters Through the Byte-Encoding Layer

`OutputStreamWriter` bridges two worlds: character data of `Reader`/`Writer` and bytes of an `OutputStream`. It encodes per a charset such as UTF-8; the `char` count from `transferTo` does not necessarily equal the final byte count.

### Standalone Example 3 — UTF-8 and flushing through a writer chain

Save **`CharsetFlushDemo.java`**:

~~~java
import java.io.BufferedWriter;
import java.io.ByteArrayOutputStream;
import java.io.OutputStreamWriter;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;

public class CharsetFlushDemo {
    public static void main(String[] args) throws Exception {
        String payload = "A\uD83D\uDE80B\n";

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        BufferedWriter target = new BufferedWriter(
                new OutputStreamWriter(bytes, StandardCharsets.UTF_8), 128);

        long chars = new StringReader(payload).transferTo(target);
        System.out.println("char-units=" + chars);
        System.out.println("before-flush-bytes=" + bytes.size());

        target.flush();
        System.out.println("after-flush-bytes=" + bytes.size());

        String decoded = new String(
                bytes.toByteArray(), StandardCharsets.UTF_8);
        System.out.println("decoded-equal=" + payload.equals(decoded));

        target.close();
    }
}
~~~

Run:

~~~bash
javac --release 10 CharsetFlushDemo.java
java CharsetFlushDemo
~~~

**Exact stdout:**

~~~text
char-units=5
before-flush-bytes=0
after-flush-bytes=7
decoded-equal=true
~~~

In the `payload` literal, between `A` and `B` is a Unicode character represented by a **UTF-16 surrogate pair**. The string has 5 `char`s: `A` (1), surrogate pair (2), `B` (1), newline (1). When encoded as UTF-8 bytes, the two surrogate units form one code point taking 4 bytes, so the entire payload has 7 bytes.

`before-flush-bytes=0` is simply the result of buffers not needing to flush yet in this example. After `target.flush()`, both `BufferedWriter` and `OutputStreamWriter` in the chain are asked to push unsent data down to `ByteArrayOutputStream`. Comparing decoded strings confirms data accuracy.

**Two independent rules:** `transferTo` returns transferred character count, whereas `flush` controls when data is pushed through the writer chain. Do not treat the returned `long` value as proof that a file or socket has written all bytes at the final destination.

## 8. `PrintWriter(autoFlush=true)` Is Not Insurance for `transferTo`

`PrintWriter` has an `autoFlush` option, yet its specific contract must be understood. With `PrintWriter` having auto-flush enabled, calls to **`println`, `printf`, or `format`** are the operations that trigger automatic flushing per the class's rules. Merely calling `write(...)`, even when the string contains newline characters, **does not trigger auto-flush**.

Because `Reader.transferTo(Writer)` uses character-write operations on the writer, **do not assume `autoFlush=true` will flush right after transferring**.

### Standalone Example 4 — `PrintWriter` and auto-flush

Save **`PrintWriterFlushDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;

public class PrintWriterFlushDemo {
    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        PrintWriter target = new PrintWriter(
                new OutputStreamWriter(bytes, StandardCharsets.UTF_8), true);

        long chars = new StringReader("note").transferTo(target);
        System.out.println("chars=" + chars);
        System.out.println("bytes-before=" + bytes.size());

        target.flush();
        System.out.println("bytes-after=" + bytes.size());

        System.out.println("result=" +
                new String(bytes.toByteArray(), StandardCharsets.UTF_8));
        System.out.println("writer-error=" + target.checkError());
        target.close();
    }
}
~~~

Run:

~~~bash
javac --release 10 PrintWriterFlushDemo.java
java PrintWriterFlushDemo
~~~

Stdout:

~~~text
chars=4
bytes-before=0
bytes-after=4
result=note
writer-error=false
~~~

In this example `autoFlush=true` does not make data appear immediately in `ByteArrayOutputStream` after `transferTo`. Only after `target.flush()` are 4 bytes present. Additionally, **`PrintWriter.checkError()` can flush when checking error state**; do not use it to observe a "before-flush" state while expecting the buffer to remain untouched.

**An important difference in error reporting:** many `PrintWriter` methods do not throw `IOException` to the caller, instead recording an internal error flag; check via `checkError()` when needed. Therefore, for copy tasks requiring precise I/O error reporting and immediate abort on write failure, `BufferedWriter`/`OutputStreamWriter` usually integrate better with `throws IOException` than relying on `PrintWriter`.

## 9. When Is Calling `flush` After `transferTo` Truly Necessary?

| Destination type | Should `flush` right after transfer? | Contract/notes |
| --- | --- | --- |
| In-memory-only `StringWriter` | Usually **not needed** | Content is already in `StringWriter`'s internal buffer; no file/socket waiting for flush |
| `BufferedWriter` whose lower layer must read immediately after copy, still open | **Yes**, at the boundary needing observation | Flush outermost writer to push buffered data |
| File writer **about to be closed** via `try-with-resources` | No separate flush required just to finish | `close` flushes first; handle close exceptions properly |
| File writer remaining open for multiple write parts | **Per output policy** | Flush at checkpoints/data boundaries needing visibility, not forced for every tiny slice |
| `OutputStreamWriter` to an output stream | When encoded bytes must be pushed to underlying stream | Charset and encoder buffers affect when bytes appear |
| Socket/text protocol requiring a message sent so peer starts processing | Usually need flush after writing **complete and properly framed** message | Flush does not replace terminators, length prefixes, parse rules, or acknowledgments |
| Logging or telemetry using a buffered writer | Per latency SLA and batching policy | Flushing every record increases overhead; batch flush if contract allows |
| `PrintWriter(autoFlush=true)` receiving data from `transferTo` | **Cannot rely solely on autoFlush** | `PrintWriter` auto-flush applies to `println/printf/format`, not every `write` |
| Output needing guaranteed survival across power loss | `flush` is **not enough** | Requires durability/commit mechanism suited to write destination |

The right choice balances **timeliness** and **performance**. Flushing after every tiny fragment can negate buffering benefits. Conversely, failing to flush in an interactive protocol can leave the recipient waiting forever even after the sender finished `transferTo`.

### Interactive network scenario

Suppose a text protocol dictates each message ends with a newline. When the Reader holds content **without a newline**, `transferTo` does not add a terminator automatically. Calling `flush` alone without writing the newline may still leave the recipient considering the message incomplete.

An illustrative method inside an application:

~~~java
static void sendLine(Reader message, Writer networkWriter)
        throws IOException {
    message.transferTo(networkWriter);
    networkWriter.write('\n'); // line boundary per assumed protocol
    networkWriter.flush();     // push buffered output
}
~~~

This pattern is **suitable only** when the protocol actually uses newline as delimiter, message content needs no escaping, and the caller owns flush responsibility. If the protocol uses a length prefix or other framing rule, follow that protocol instead of appending a newline. **`flush` does not confirm remote receipt/processing**; if delivery guarantees are needed, design separate ACK/transactions.

### Case where you just need to build a string

~~~java
StringWriter memory = new StringWriter();
source.transferTo(memory);
String result = memory.toString();
~~~

This is an illustrative snippet inside a method with an open Reader `source`. No flush is needed to read the string already sitting in `StringWriter`. This shows that flushing rules depend entirely on the **write destination**, not on the presence of `transferTo`.

## 10. Mid-Transfer I/O Failure: Flush Is Not a Recovery Mechanism

`Reader.transferTo` can throw `IOException` when reading the source or writing to the destination. Errors can arise **after part of the characters have already been read and written**. In that case:

- The resulting `long` is not returned normally, because the method exits via exception.
- You must not infer that the reader remains at its position prior to the copy, or that the writer contains no data.
- The Javadoc recommends closing both streams promptly after an I/O failure. If using `try-with-resources`, closing is ensured when leaving the block.
- Do not treat `flush` as a way to "fix" an incomplete write. Flush only tries to push remaining buffered data; it does not recover lost portions or guarantee business-level ordering.
- For tasks requiring atomicity, build temporary-write/commit/rollback mechanisms tailored to the target system.

### Standalone Example 5 — Writer fails after accepting partial data

Save **`PartialFailureDemo.java`**:

~~~java
import java.io.IOException;
import java.io.StringReader;
import java.io.Writer;

public class PartialFailureDemo {
    static final class FailingWriter extends Writer {
        final StringBuilder accepted = new StringBuilder();
        boolean closed;

        @Override
        public void write(char[] data, int offset, int length)
                throws IOException {
            accepted.append(data, offset, Math.min(length, 3));
            throw new IOException("sink-failed");
        }

        @Override
        public void flush() throws IOException {
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    public static void main(String[] args) throws Exception {
        FailingWriter target = new FailingWriter();

        try (StringReader source = new StringReader("abcdef");
             FailingWriter owned = target) {
            try {
                source.transferTo(owned);
            } catch (IOException expected) {
                System.out.println("error=" + expected.getMessage());
                System.out.println("partial=" + owned.accepted);
            }
        }

        System.out.println("closed-by-owner=" + target.closed);
    }
}
~~~

Run:

~~~bash
javac --release 10 PartialFailureDemo.java
java PartialFailureDemo
~~~

Stdout:

~~~text
error=sink-failed
partial=abc
closed-by-owner=true
~~~

`FailingWriter` intentionally accepts three characters and then throws `IOException`. This is a mock writer for testing; it is not a real file-saving writer pattern. The example shows `transferTo` can fail **after a partial write**. `try-with-resources` still closes the writer because the application owns it. Do not rely on how many characters were actually read from `source` after failure: that detail depends on the Reader and buffering.

## 11. Common Mistakes in Practice

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Thinking `transferTo` flushed the writer because it returned `long` | Buffered write destination may not see all data yet | Identify destination contract; call `flush` when visibility before close is needed |
| Always calling `flush` after every tiny `write` | Loses buffering benefits, increases I/O calls | Flush at appropriate transaction/message/checkpoint boundaries |
| Using `close` instead of `flush` on a shared writer | Other parts cannot keep writing | Never close resources you do not own |
| Owning a writer but forgetting to close | Buffered data may remain unsent and resources leak | Use `try-with-resources` |
| Assuming `BufferedWriter` always holds data until flush | When buffer fills, data may be pushed out earlier | Do not rely on internal buffer state as a contract |
| Using `StringWriter` and worrying flush is required to read the string | Confuses the meaning of flush | Read `toString()` directly |
| Using `PrintWriter(autoFlush=true)` thinking `transferTo` will auto-flush | `write` does not trigger autoFlush under `PrintWriter` rules | Call `flush` explicitly; consider `checkError` and error-reporting contract |
| Thinking `flush` ensures file is fsynced to disk | May only push data to the OS | Use dedicated durability mechanisms if required |
| Thinking `flush` guarantees the remote peer received the message | Does not confirm the remote application read/processed it | Design framing and ACK if the protocol requires them |
| Treating `transferTo`'s return count as bytes | Wrong with multi-byte encodings/Unicode surrogates | Distinguish `char` (UTF-16 code unit) from encoded bytes |
| Catching `IOException` and continuing to use the same writer without checking state | May leave partial output and corrupted data | Close, report error, consider rewriting from a resettable source |
| Closing underlying Writer before closing outermost wrapper | Easily breaks flush/close order | Manage resource chain consistently; normally own the outermost wrapper |

## 12. Review Checklist When Using `reader.transferTo(writer)`

1. **Who owns Reader and Writer?** Which component has authority to `close`? Do not close a shared writer arbitrarily.
2. **Does the destination Writer buffer?** Is there a `BufferedWriter`, `OutputStreamWriter`, or `PrintWriter` in the chain?
3. **When does the caller need to observe output?** Immediately after `transferTo`, after a batch, at close, or after an ACK?
4. **Is this a protocol message?** Have newline/length prefix/terminator been written? `flush` does not create framing.
5. **Is the destination a file, socket, or memory?** `StringWriter` differs from `BufferedWriter`, and files differ from connections expecting responses.
6. **Is durability guaranteed required?** If so, `flush` alone does not solve it; use storage-system mechanisms.
7. **Does throughput matter?** Flushing too frequently may hurt batching.
8. **Is encoding specified properly?** With byte streams, explicitly select the right charset; `transferTo` only works on `char`s.
9. **What if I/O fails mid-way?** Are partial output handling and resource closing in place?
10. **Are tests based on contract or coincidence?** Do not assume `BufferedWriter` is always empty/full for a fixed size or that flush is unnecessary just because some data appeared on an output stream.

A reliable unit test should check the **observation point suited to the destination**: with a buffered writer, verify state before/after `flush` under controlled conditions; with a protocol, test a complete message and response; with durable files, test the commit mechanism rather than just `flush`.

## 13. Self-Check Questions

1. After `long n = reader.transferTo(writer);`, can you assert the writer has been flushed?
2. Does `transferTo` automatically close the source or destination?
3. In the `BufferedDestinationDemo` example, why is `underlying` empty before flush even though `copied=10`?
4. With `StringWriter`, is `flush` required before `toString()` to see newly written data?
5. If the writer belongs to the caller and still needs further writes, should you use `close` or `flush` to push the buffer out?
6. Why does a file writer closed via `try-with-resources` typically not need a separate `flush` right before close?
7. Does `transferTo` return bytes or `char` units? How might a non-BMP character affect that number?
8. Does `PrintWriter(autoFlush=true)` automatically flush after every `write` from `transferTo`?
9. Why does calling `flush` not replace a text protocol's message terminator?
10. If a Writer throws `IOException` after a partial write, can you treat output as intact and keep using the Reader from its prior position?

**Answers:**

1. No. The `Reader.transferTo` contract does not guarantee the writer was flushed; examine destination requirements and call `flush` where appropriate.
2. Closes neither.
3. The payload was smaller than the 128-character buffer in the experiment; data stayed inside `BufferedWriter`'s buffer until flush.
4. No; `StringWriter` already holds content in memory.
5. Flush per protocol contract; never close someone else's resource.
6. `Writer.close()` flushes before closing; an owned resource closed successfully is a valid completion point.
7. `char` count (UTF-16 units), not byte count; a non-BMP character can take two `char`s.
8. No; `PrintWriter` auto-flush is specified for `println`, `printf`, and `format`, not every `write`.
9. Flush pushes buffers; it does not define message boundaries or syntax; the recipient still expects protocol-compliant data.
10. No; errors can happen after partial writes, leaving both streams in an inconsistent state. Close and handle errors/recovery separately.

## 14. Applicable Official Java Documentation References

- **Oracle Javadoc — `Reader.transferTo(Writer)` (Java 10):** https://docs.oracle.com/javase/10/docs/api/java/io/Reader.html#transferTo(java.io.Writer)
- **Oracle Javadoc — `Reader` (Java SE 25), transfer contract, EOF, and close:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html
- **Oracle Javadoc — `Writer.flush()` and `Writer.close()`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Writer.html
- **Oracle Javadoc — `BufferedWriter`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedWriter.html
- **Oracle Javadoc — `OutputStreamWriter`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStreamWriter.html
- **Oracle Javadoc — `PrintWriter` and auto-flush rules:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintWriter.html
- **Oracle Javadoc — `Files.newBufferedWriter`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html

**Takeaway:** `Reader.transferTo(Writer)` is responsible only for **transferring characters to the Writer** and returning the transferred character count; it **does not promise the Writer has been `flush`ed or closed**. If the Writer must publish data immediately, the coordinating owner calls `flush` per the **output contract**. If you own the writer and close it properly with `try-with-resources`, `close` flushes first. `flush` is not `fsync` and does not mean the recipient successfully processed the data.
