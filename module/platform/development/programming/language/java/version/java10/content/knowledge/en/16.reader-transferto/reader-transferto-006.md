# Resource Ownership and Closing `Reader`, `Writer` When Using `Reader.transferTo` (Java 10+)

## 1. Objective and Core Conclusion

`java.io.Reader.transferTo(Writer out)` was introduced in **Java 10** to transfer all remaining characters in a `Reader` to a `Writer`. This method replaces a manual character read/write loop with a short call:

~~~java
long copiedCharacters = reader.transferTo(writer);
~~~

**The most important rule:** `transferTo` **closes neither `reader` nor `writer`**. Closing resources is the responsibility of the code that **owns** those objects, according to the API contract. Java does not implicitly transfer ownership merely because a `Reader` is asked to write data to a `Writer`.

This lesson focuses on the question: **Who must call `close()`, and when?** After this lesson, you will understand:

- What `Reader.transferTo(Writer)` actually does, and what it **does not** do.
- Distinguishing resources **opened by the function itself** from resources **passed in by the caller**.
- Using `try-with-resources` to manage `Reader` and `Writer` without accidentally closing resources owned by someone else.
- Closing order with multiple resources, and the effects of `close()`, `flush()`, and wrappers.
- How to handle `IOException`, exceptions inside `close()`, and **suppressed exceptions**.
- Risks when working with `System.in`, `System.out`, shared writers, or partially written output data.
- How to design copy functions that are reusable and easy to test.

**Version:** `Reader.transferTo(Writer)` exists since Java 10 and still applies in modern Java. The standalone examples below use **JDK 17+**, without relying on preview features or deprecated APIs.

## 2. Official Contract of `Reader.transferTo`

Signature:

~~~java
public long transferTo(Writer out) throws IOException
~~~

Defined behavior:
1. Reads all remaining characters from the current `Reader`.
2. Writes those characters to `Writer out` in the order read.
3. Returns the **number of characters transferred**, of type `long`, upon successful completion.
4. Upon normal completion, the `Reader` has reached **end of stream (EOF)**.
5. Does not call `close()` on either `Reader` or `Writer`.

If `out == null`, the method throws `NullPointerException`. If reading/writing fails, `IOException` may arise **after partially transferring some data**; there is no rollback guarantee.

~~~java
Reader reader = new StringReader("Java 10");
Writer writer = new StringWriter();

long count = reader.transferTo(writer);

System.out.println(count);             // 7
System.out.println(writer.toString()); // Java 10
System.out.println(reader.read());     // -1, already at EOF
~~~

This is an illustrative snippet requiring imports for `java.io.Reader`, `Writer`, `StringReader`, `StringWriter`, placed inside a method declaring `throws IOException` or having a `try/catch`.

**Important note:** `reader.read() == -1` after transferring **does not mean the reader has been closed**. EOF is merely the state where no more characters remain to be read. A closed `Reader` normally disallows further reads, though post-`close()` behavior of each implementation depends on that class's contract.

### Character count differs from byte count

`transferTo` operates on **characters** (`char`/UTF-16 units provided by `Reader`), not raw bytes:

~~~java
var source = new StringReader("A😀B");
var target = new StringWriter();
long chars = source.transferTo(target);

System.out.println(chars);                 // 4
System.out.println(target.toString());     // A😀B
~~~

The string above has three **Unicode code points** (`A`, emoji, `B`), yet the emoji is represented by a *surrogate pair* of two UTF-16 units; `String.length()` is 4 and the character count transferred by `Reader` is also 4. Do not use the returned count as the UTF-8 file byte count or the number of user-perceived characters.

### Not auto-closing also does not imply auto-flushing

The `transferTo` documentation commits to **not closing** both objects, yet **gives no guarantee that every writer will be `flush()`ed** after the call. If you use `BufferedWriter` or a buffered writer, pushing data out immediately may require `flush()` **per the writer owner's contract**. When a writer is properly closed, the implementation typically handles buffers according to its `close()` specification.

Do not write a helper that automatically calls `flush()` or `close()` on every passed-in writer if the caller still needs to keep writing; an API should state that policy explicitly.

## 3. What Does "Resource Ownership" Mean?

In Java, *resource ownership* is a **design convention and API contract**, not a type automatically inferred by Java. The question to answer is: which piece of code is responsible for completing the lifecycle of a reader/writer and releasing the resources it manages?

Useful practical rules:

| Scenario | Who usually owns it? | Who closes it? |
| --- | --- | --- |
| Function calls `Files.newBufferedReader(path)` itself | The function opening the reader | That function, usually via `try-with-resources` |
| Function calls `Files.newBufferedWriter(path)` itself | The function opening the writer | That function, usually via `try-with-resources` |
| Caller passes `Reader` to helper `copy(reader, writer)` | Caller, unless API explicitly states ownership transfer | Caller |
| Caller passes `Writer` to helper | Caller, unless API explicitly states ownership transfer | Caller |
| Library receives a shared writer for logging/reporting | The component that creates and manages the writer | That component, not a single-write helper |
| Wrapper like `BufferedReader` wrapping another reader | Depends on contract of who created wrapper/underlying stream | Closing wrapper usually closes underlying stream too |

**Safe default principle:** *A function that only borrows a resource from its caller should not close that resource.* A function that **opens** a resource itself should close it before returning or hand it to an explicit owner to manage further.

There is no semantic boundary inside `Reader.transferTo` that automatically "transfers writer ownership" to the reader. `reader.transferTo(writer)` transfers only **content**.

## 4. Pattern A: Function Opens Both Reader and Writer — Closes Both Itself

When a function opens both files itself, it is responsible for closing both resources:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileTextCopy {
    public static long copy(Path source, Path destination)
            throws IOException {

        try (Reader reader =
                    Files.newBufferedReader(source, StandardCharsets.UTF_8);
             Writer writer =
                    Files.newBufferedWriter(destination, StandardCharsets.UTF_8)) {

            return reader.transferTo(writer);
        }
    }
}
~~~

**This is a complete illustrative class file containing a `copy` method, without `main`; to run it, call it from another program.** Section 8 has a complete demo program with `javac`/`java` commands.

Walkthrough:
1. `Files.newBufferedReader` opens the reader and uses the UTF-8 decoder.
2. `Files.newBufferedWriter` opens the writer and uses the UTF-8 encoder.
3. `reader.transferTo(writer)` transfers characters, **without auto-closing** streams.
4. Upon leaving the `try` block, `try-with-resources` calls `close()` on resources initialized successfully.
5. Because `reader` is declared **first** and `writer` **second**, `writer` is **closed before `reader`** (reverse declaration order).
6. If closing the writer throws `IOException`, the method can throw an error even though `transferTo` finished and computed the `long`; do not treat obtaining a character count as a guarantee that all writing/flushing/closing succeeded.

**Caution with destination files:** `Files.newBufferedWriter` with default options can create a new file or truncate an existing destination file. If you do not want to replace existing data, choose `StandardOpenOption.CREATE_NEW` or a temp-file write strategy per application requirements. `transferTo` does not provide atomic file update transactions.

The code uses **text Reader/Writer**, suitable when decoding/encoding characters is needed. If you need to copy *binary* files preserving exact bytes, use a byte API like `Files.copy` or `InputStream.transferTo(OutputStream)` instead of going through Reader/Writer.

## 5. Pattern B: Helper Receives Caller's Reader and Writer — Does Not Auto-Close

Design a helper that **borrows** resources explicitly:

~~~java
static long transferBorrowed(Reader input, Writer output) throws IOException {
    return input.transferTo(output);
}
~~~

This snippet sits inside a class importing `java.io.Reader`, `Writer`, `IOException`; it neither opens nor closes any stream itself.

The caller decides the lifecycle:

~~~java
try (Reader reader = Files.newBufferedReader(pathIn, StandardCharsets.UTF_8);
     Writer writer = Files.newBufferedWriter(pathOut, StandardCharsets.UTF_8)) {

    long transferred = transferBorrowed(reader, writer);
    System.out.println("Transferred chars: " + transferred);
}
~~~

This is an illustrative snippet requiring `Path` variables `pathIn`, `pathOut` and corresponding imports.

Benefits of this principle:
- The helper can be called across multiple reads/writes on the same writer.
- The caller can continue calling `writer.write(...)` afterward.
- The caller retains control to `flush()` when needed and close once all work is done.
- Helpers compose easily with `StringReader`, `StringWriter`, file streams, network streams, or application-managed writers.

### Why is closing the caller's writer inside a helper risky?

~~~java
static long badTransfer(Reader input, Writer output) throws IOException {
    try (output) { // NOT right if output is owned by the caller.
        return input.transferTo(output);
    }
}
~~~

If the caller wants to keep using `output`, the helper already closed it upon exiting `try`. With file/network writers, subsequent writes can fail. Unless an API **explicitly states ownership transfer**, a helper like this often creates hard-to-trace lifecycle bugs.

**Do not conclude based on `StringWriter`**: `StringWriter.close()` normally has no effect, so tests using `StringWriter` can mask accidental writer-closing bugs. Also test with a tracking writer or one that rejects operations after closing, or read the actual writer's contract.

## 6. Pattern C: Function Opens Reader Itself but Receives Writer from Caller — Closes Only Reader

A mixed method may open the input resource while **borrowing the output**:

~~~java
static long appendFileToWriter(Path source, Writer destination)
        throws IOException {

    try (Reader input =
                 Files.newBufferedReader(source, StandardCharsets.UTF_8)) {
        return input.transferTo(destination);
    }
    // Do not close destination: caller still owns the writer.
}
~~~

This is an illustrative snippet inside a class importing `Path`, `Files`, `StandardCharsets`, `Reader`, `Writer`, `IOException`.

The contract should be documented as follows:
- The function **closes the reader it opened itself**, whether copying succeeds or fails.
- The function **does not close the passed-in writer**.
- The function **does not promise to auto-flush the writer**; the caller decides when to flush or close.
- If `transferTo` throws `IOException` mid-way, the writer may have received partial data. The caller must decide whether to continue, discard, or close the writer.

In real applications, document these behaviors clearly in the method Javadoc, especially for public library APIs.

## 7. `try-with-resources`: Mechanism and Closing Order

`Reader` and `Writer` implement `Closeable`/`AutoCloseable`, so they can be declared in `try-with-resources`:

~~~java
try (Reader input = openInput();
     Writer output = openOutput()) {

    input.transferTo(output);
}
~~~

This is an **illustrative snippet** where `openInput()`/`openOutput()` are placeholder methods that must be defined; the complete program in Section 8 uses concrete classes.

Rules:
- Resources are **initialized from left to right**.
- Successfully initialized resources are **closed from right to left**.
- If initializing the writer fails after the reader was opened, the already-initialized reader is still closed.
- If `transferTo` succeeds, `close()` still runs upon leaving the block, even with `return`.
- If `transferTo` throws an exception, `close()` is still attempted for all resources.
- If closing multiple resources also fails, Java uses **suppressed exceptions** so error information is not lost.

Example with two resources:

~~~text
Initialize: reader → writer
Transfer:   reader.transferTo(writer)
Close:      writer → reader
~~~

You can place externally created resources into `try` if the variables are **final or effectively final** (syntax available since Java 9):

~~~java
Reader input = new StringReader("Java");
Writer output = new StringWriter();

try (input; output) {
    input.transferTo(output);
}
~~~

**Be careful:** only put resources you own, or resources whose closing the caller **delegated** to you, into `try-with-resources`. `try(input; output)` closes both, even though they were declared earlier. *Effectively final* is a syntactic condition to reuse an existing variable; it **does not** mean the code automatically becomes a valid owner.

### When wrapping a Reader/Writer with a wrapper

~~~java
var underlying = Files.newBufferedReader(path, StandardCharsets.UTF_8);
var wrapped = new java.io.BufferedReader(underlying);
~~~

The snippet above illustrates the wrapper relationship, **not complete code with guaranteed resource closing**.

Closing `wrapped` normally closes the underlying reader it wraps as well. Therefore:
- Do not let a helper close a shared wrapper if the caller still needs the underlying reader.
- Avoid duplicatively managing both the wrapper and the underlying reader across multiple layers with different owners.
- When **you create the complete wrapper chain yourself**, usually manage the **outermost wrapper** with `try-with-resources`; it closes the underlying resource per the wrapper contract.
- If a wrapper wraps a stream **not owned by you**, do not close the wrapper when `close()` propagates down to the underlying stream — unless the contract permits it.

A common bug is wrapping `System.out` with `OutputStreamWriter`, then putting that wrapper into `try-with-resources`; when the wrapper closes, `System.out` may be closed too, affecting the rest of the program.

## 8. Standalone Java 17+ Program: Proving Who Closes and When

Create file **ReaderTransferOwnershipDemo.java**:

~~~java
import java.io.FilterReader;
import java.io.FilterWriter;
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;

public class ReaderTransferOwnershipDemo {

    static final class TraceReader extends StringReader {
        boolean closed;

        TraceReader(String content) {
            super(content);
        }

        @Override
        public void close() {
            closed = true;
            System.out.println("close reader");
            super.close();
        }
    }

    static final class TraceWriter extends StringWriter {
        boolean closed;

        @Override
        public void close() {
            closed = true;
            System.out.println("close writer");
            // StringWriter holds no file resources.
        }
    }

    static final class FailingCloseReader extends FilterReader {
        FailingCloseReader() {
            super(new StringReader("X"));
        }

        @Override
        public void close() throws IOException {
            throw new IOException("reader close failed");
        }
    }

    static final class FailingCloseWriter extends FilterWriter {
        FailingCloseWriter() {
            super(new StringWriter());
        }

        @Override
        public void close() throws IOException {
            throw new IOException("writer close failed");
        }
    }

    // Function only borrows Reader/Writer: no close, no flush.
    static long copyBorrowed(Reader input, Writer output)
            throws IOException {
        return input.transferTo(output);
    }

    static void borrowedExample() throws IOException {
        var input = new TraceReader("Hi");
        var output = new TraceWriter();

        // Caller manages both resources.
        try (input; output) {
            long chars = copyBorrowed(input, output);

            System.out.println("borrowed chars = " + chars);
            System.out.println("borrowed text = " + output.toString());
            System.out.println("borrowed still open = "
                    + (!input.closed && !output.closed));

            // Still writable because copyBorrowed did not close output.
            output.write("!");
            System.out.println("borrowed appended = "
                    + output.toString());
        }

        System.out.println("borrowed closed = "
                + (input.closed && output.closed));
    }

    static void ownedExample() throws IOException {
        var input = new TraceReader("A\nB");
        var output = new TraceWriter();

        try (input; output) {
            long chars = input.transferTo(output);
            System.out.println("owned chars = " + chars);
            System.out.println("owned text = "
                    + output.toString().replace("\n", "|"));
            System.out.println("reader at EOF = "
                    + (input.read() == -1));
            System.out.println("owned open in block = "
                    + (!input.closed && !output.closed));
        }

        System.out.println("owned closed = "
                + (input.closed && output.closed));
    }

    static void failureExample() {
        // Intentionally cause errors in both the try body and both close operations.
        try (var input = new FailingCloseReader();
             var output = new FailingCloseWriter()) {

            input.transferTo(output);
            throw new IOException("body failed");

        } catch (IOException ex) {
            System.out.println("primary = " + ex.getMessage());
            for (int i = 0; i < ex.getSuppressed().length; i++) {
                System.out.println("suppressed[" + i + "] = "
                        + ex.getSuppressed()[i].getMessage());
            }
        }
    }

    public static void main(String[] args) throws IOException {
        borrowedExample();
        ownedExample();
        failureExample();
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac ReaderTransferOwnershipDemo.java
java ReaderTransferOwnershipDemo
~~~

**Exact output:**

~~~text
borrowed chars = 2
borrowed text = Hi
borrowed still open = true
borrowed appended = Hi!
close writer
close reader
borrowed closed = true
owned chars = 3
owned text = A|B
reader at EOF = true
owned open in block = true
close writer
close reader
owned closed = true
primary = body failed
suppressed[0] = writer close failed
suppressed[1] = reader close failed
~~~

### Part-by-Part Analysis

**Borrowed section:**
- `copyBorrowed` transfers two characters `H`, `i` and **does not close** `TraceReader` or `TraceWriter`.
- `borrowed still open = true` confirms neither received a `close()` call when the helper returned.
- The caller appends `!` to the writer, producing `Hi!`.
- Upon exiting `try (input; output)`, Java closes **output before input**, in reverse order of declaration.
- After the block, both are marked closed.

**Owned section:**
- `"A\nB"` is 3 `char` units long, so `transferTo` returns `3`.
- `reader.read() == -1` confirms EOF was reached; neither is closed **inside the try block yet**.
- Upon exiting the block, `try-with-resources` calls `close()` on writer then reader.

**Failure section:**
- After transferring data, the example **intentionally** throws `IOException("body failed")` from the `try` body.
- During cleanup, writer closes first and throws `IOException("writer close failed")`; reader closes next and throws `IOException("reader close failed")`.
- The error from the `try` body is the **primary exception**. Both close errors are attached to `getSuppressed()` in writer, reader order.
- The example illustrates `try-with-resources` exception management; do not use these `FailingClose...` classes for real I/O.

**Note on `TraceWriter`:** this is a custom tracking class based on `StringWriter`; its `close()` method merely records the event. Because `StringWriter` does not represent a file or socket, do not use this example as proof that **every writer allows writing after closing**. In the example, the follow-up write occurred strictly **before** the caller closed the writer.

## 9. When `transferTo` Fails: Close Resources and Handle Partial Data

`Reader.transferTo` can throw `IOException` while:
- Reading data from `Reader`;
- Writing data to `Writer`;
- Operating on a source/destination that failed, was closed elsewhere, or cannot continue I/O.

When an error occurs, **some characters may already have been read or written**. Do not assume the reader is still at the beginning, the writer received no data, or the destination file is untouched.

~~~java
try (Reader reader =
             Files.newBufferedReader(source, StandardCharsets.UTF_8);
     Writer writer =
             Files.newBufferedWriter(destination, StandardCharsets.UTF_8)) {

    long copied = reader.transferTo(writer);
    System.out.println("Transferred: " + copied);

} catch (IOException ex) {
    System.err.println("Copy failed: " + ex.getMessage());
    for (Throwable suppressed : ex.getSuppressed()) {
        System.err.println("Close also failed: " + suppressed);
    }
}
~~~

This is an illustrative snippet inside a method with `Path` variables `source`, `destination`, along with imports `Files`, `StandardCharsets`, `Reader`, `Writer`, `IOException`.

`try-with-resources` helps **close opened resources even when copying fails**. However, **closing successfully does not mean partially written output content is automatically rolled back**.

If the task requires "complete success or keep the old file intact," design an extra step to write to a temporary file, verify completion, and replace the destination when eligible. `Reader.transferTo` does not provide atomic file transactions.

### Exceptions when closing also matter

A buffered `Writer` may raise an error during `flush()`/`close()`; if code only handles errors from `transferTo`, you might miss errors in the output finalization phase.

`try-with-resources` ensures `close()` is called without silently swallowing errors: if the try body succeeded yet close fails, the close exception is thrown; if the try body already threw an error, close errors appear in `getSuppressed()`.

**Do not automatically turn every close error into a log entry and proceed as if the operation succeeded** when the output data is required to be written completely.

## 10. `flush()` and `close()`: Different Purposes

| Operation | Primary meaning | Automatically releases all resources? |
| --- | --- | --- |
| `reader.transferTo(writer)` | Reads characters from reader, writes to writer | No |
| `writer.flush()` | Requests writer to push buffered data per contract | No |
| `writer.close()` | Closes writer, releases resources, and handles finalization per implementation | Yes, for resources the writer owns |
| `reader.close()` | Closes reader, releases source resources | Yes, for resources the reader owns |
| `try-with-resources` | Calls `close()` on declared resources upon exiting block | Yes, per each `AutoCloseable`'s mechanism |

When the writer belongs to the caller, an API like `appendTo(writer)` should state explicitly **whether it flushes or not**. Several reasonable choices exist:
- **Helper does not flush:** caller batches multiple writes then flushes once for performance.
- **Helper flushes per contract:** suited when the call must make data available immediately, considering writer cost and behavior.
- **Helper does not close:** this is typically the default for writers borrowed from the caller.

Whether `flush()` makes data permanently durable on storage hardware is a separate question: `Writer.flush()` is not an *fsync* or durability transaction guarantee.

### Do not accidentally close `System.out`

Illustrative example printing text data to the console:

~~~java
try (Reader input =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {

    Writer console = new OutputStreamWriter(
            System.out, StandardCharsets.UTF_8);

    input.transferTo(console);
    console.flush(); // Want content to appear immediately.
    // DO NOT put console into try-with-resources here:
    // closing the wrapper can close System.out.
}
~~~

This snippet requires importing `Reader`, `Writer`, `OutputStreamWriter`, `Files`, `StandardCharsets` and a `Path` variable `path`; it is a **non-standalone illustrative snippet**.

Note that the wrapper lifecycle must be designed cleanly for the system. The `OutputStreamWriter` wrapper here has no separate closing owner because `System.out` is a shared stream managed by the runtime; do not apply this pattern to a socket or file **owned by you**, because skipping `close()` there causes resource leaks.

## 11. Typical Ownership Scenarios

| Scenario | Recommendation |
| --- | --- |
| Function `copyText(Path from, Path to)` opens both files | Use `try-with-resources`, close both |
| Function `copy(Reader in, Writer out)` receives both from caller | Close neither resource; state contract clearly |
| Function opens file `Reader` but receives `Writer out` | Close the self-opened reader, keep caller's writer open |
| Function receives reader but opens file writer itself | Close the self-opened writer, do not close borrowed reader |
| Writing to a shared writer across multiple calls | Do not close writer inside individual helpers |
| `BufferedWriter` wrapper on a helper-opened file | Close the outermost wrapper in `try-with-resources` |
| `OutputStreamWriter` wrapper on `System.out` | Avoid closing wrapper if close propagates to `System.out`; flush as needed |
| Error occurs mid-transfer | Ensure cleanup of owned source/destination, handle partial file |
| Need ordered closing with multiple resources | Remember `try-with-resources` closes in **reverse declaration order** |
| Transfer finishes and caller needs to write more | Helper does not close; caller manages further writes and flush/close |

The choices above are **API conventions**. If a system has a distinct, explicit ownership-transfer agreement, follow that agreement and document it clearly for callers.

## 12. Common Mistakes and Misconceptions

### Misconception 1 — "`Reader.transferTo` automatically closes Reader and Writer"

No. The Java 10+ contract explicitly states the method **closes neither**. If you open file reader/writer yourself and just call `transferTo` without closing, you risk resource leaks or incomplete buffered output.

### Misconception 2 — "A function receiving a writer parameter must close it after writing"

Not by default. The caller typically owns the passed-in writer. Closing the writer inside a helper can break subsequent operations or implicitly close a file/socket/standard stream.

### Misconception 3 — "EOF means the Reader is closed"

No. A successful `transferTo` moves the reader to EOF, yet **does not call `close()`**. Do not confuse exhausted-data state with resource lifecycle.

### Misconception 4 — "When a function returns inside try, `close()` does not run"

False. `try-with-resources` still closes the resources it manages before exiting the block, even on `return`; close errors can affect the outcome with an exception.

### Misconception 5 — "Two resources are closed in declaration order"

False. They are closed in **reverse initialization order**. If `reader` is declared before `writer`, `writer` closes first.

### Misconception 6 — "`StringWriter.close()` causes no error, so any Writer remains writable after closing"

False. `StringWriter` is a special in-memory implementation. File writers, socket writers, `BufferedWriter`, and wrappers behave very differently after close. Do not generalize from `StringWriter`.

### Misconception 7 — "`transferTo` guarantees immediate flushing"

There is no such general guarantee in the method's contract. When buffered data must be pushed immediately, the caller or owner should decide on `flush()` based on the actual writer.

### Misconception 8 — "On error, zero characters were transferred"

False. Reading/writing may have progressed partially before throwing `IOException`. There is no default rollback or atomic commit mechanism.

### Misconception 9 — "Closing multiple independent wrappers over the same stream is harmless"

Do not assume that. Closing a wrapper normally propagates to the underlying stream. If multiple components each believe they own one stream, premature or duplicate closing can happen, causing hard-to-diagnose failures. Assign one clear owner.

### Misconception 10 — "`try (borrowedReader; borrowedWriter)` is fine because the variables are effectively final"

Effectively final is only a **syntactic requirement**. `try-with-resources` will call `close()` on both objects. If owned by the caller, closing them inside the helper still violates the ownership contract.

### Misconception 11 — "Every character counted corresponds to one byte"

False. `Reader`/`Writer` handle characters; the returned `long` is not the file's byte size. Byte size depends on encoding and content.

### Misconception 12 — "`try-with-resources` swallows close errors"

False. When both the body and close fail, close errors appear in the suppressed list of the primary error. If there was no prior error, the close error is thrown directly.

## 13. Knowledge Self-Check

**Question 1.** Does `reader.transferTo(writer)` automatically close `reader` and `writer`?

**Answer:** No. Closing belongs to the resource owners per contract.

**Question 2.** A function `copy(Reader input, Writer output)` receiving both arguments from the caller should close what by default?

**Answer:** Typically **close neither**, because they are borrowed resources. The caller handles cleanup unless the API contract specifies ownership transfer.

**Question 3.** If a function calls `Files.newBufferedReader` and `Files.newBufferedWriter` itself, what is the appropriate handling?

**Answer:** Use `try-with-resources` to manage both, transfer data inside the block, and close on exit.

**Question 4.** In `try (Reader a = ...; Writer b = ...)`, which resource closes first?

**Answer:** `b` (writer) closes before `a` (reader), because closing occurs in reverse declaration order.

**Question 5.** Why does `reader.read() == -1` after transfer not prove the reader is closed?

**Answer:** `-1` indicates EOF has been reached. `transferTo` does not call `close`, so these are two distinct states.

**Question 6.** Does `transferTo` return a `long` counting bytes or characters?

**Answer:** **Characters** supplied by the Reader; not encoded output byte count. With supplementary Unicode characters, UTF-16 unit count can also differ from code point count.

**Question 7.** If the writer is a caller-owned `BufferedWriter` and the caller wants to keep using it, should the helper close it?

**Answer:** No, unless the caller explicitly grants closing authority. When buffered data needs flushing, the caller decides `flush()` or closes when finished.

**Question 8.** Should an `OutputStreamWriter` wrapping `System.out` be put into `try-with-resources` in a normal helper?

**Answer:** Usually no, because `close()` on the wrapper can close `System.out` shared by other components.

**Question 9.** If `transferTo` fails mid-way, is the destination file guaranteed unchanged?

**Answer:** No. Partial writes may have occurred. Handle resources and partial-data strategy; if all-or-nothing is required, design an additional mechanism.

**Question 10.** If errors happen both in the body and while closing two resources, where do the close errors go?

**Answer:** The body error is the primary exception; close errors are attached in `getSuppressed()` via `try-with-resources`.

## 14. End-of-Lesson Takeaways

1. **`Reader.transferTo(Writer)` (Java 10+) transfers only characters; it does not close Reader or Writer.**
2. Resource ownership is a **design contract**, not automatically inferred by Java from a copy call.
3. **Whoever opens typically closes**; helpers receiving caller resources typically **do not close** them.
4. For resources you own, use **`try-with-resources`** to guarantee closing on success, error, or `return`.
5. `try-with-resources` closes resources **in reverse order** and retains close error details as **suppressed exceptions** when needed.
6. EOF does not mean closed; `transferTo` does not guarantee flushing every writer.
7. Mind wrappers and standard streams: closing a wrapper can close the underlying stream too.
8. If copying fails, output data may have been partially written. `transferTo` does not auto-rollback.

**Official reference documentation, still applicable:**
- [Oracle Java SE 17 — `Reader.transferTo(Writer)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)).
- [Oracle Java SE 17 — `Writer.flush()` and `close()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Writer.html).
- [Java Language Specification 17, §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3).
- [Oracle Java SE 17 — `Files.newBufferedReader` / `newBufferedWriter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html).
