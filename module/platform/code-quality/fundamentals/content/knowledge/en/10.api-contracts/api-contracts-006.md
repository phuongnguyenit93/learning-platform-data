# Side Effects, Ownership, and Resource-Closing Responsibilities

## 1. Lesson Objectives

In the **API Contracts** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine an aspect often overlooked when designing methods and classes: **besides the return value, what else does the call change, who is responsible for objects or resources passed across the boundary, and who must close those resources?**

The module aims to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. Clarifying side effects and ownership helps readers predict behavior, prevent resource leaks or premature resource closing, and allow implementation changes while still upholding the contract.

After this lesson, you will be able to:

- Distinguish a return value from the **side effects** of an API.
- Identify who **owns**, who merely **borrows**, and when ownership **transfers**.
- Explain the closing rules for `AutoCloseable`, `try-with-resources` scope, and error propagation when writing/closing fails.
- Design a Java API that writes to a caller-provided `Writer` and another API that opens/closes a file itself.
- Recognize bugs such as returning an already-closed stream, closing shared dependencies, or running async work beyond a resource's lifetime.
- Write tests verifying ownership, error paths, and resource states at API boundaries.

## 2. An API Contract Includes More Than a Method Signature

A signature like this describes the name, input types, and return type, yet **does not convey full behavior**:

```java
void exportReport(List<ReportRow> rows, Writer destination)
        throws IOException;
```

Callers need to know: does the method write to `destination`? Does it close it when done? Does it call `flush`? If an error occurs halfway through writing, is the already-written data rolled back? May the method retain `destination` for use after returning?

These answers belong to the API's **behavioral contract**, even though Java does not express all of them through data types.

| Contract Component | Example Questions |
| --- | --- |
| Business intent | Is the API exporting a report, executing a transaction, or merely calculating? |
| Input/output | Which data types are valid; what is returned or thrown? |
| Side effects | Does it write files, update state, send network requests, log, or consume data? |
| Ownership | May the caller still use the object after the call? |
| Lifecycle | Who opens, who closes, and who is responsible when an operation fails? |
| Completion timing | Do side effects finish when the method returns or after an async task? |
| Safety on repeat | Can it be called again after a timeout without creating duplicate operations? |

An API is considered **understandable** when these decisions can be reasonably inferred from names, types, and concise docs; **reliable** when the implementation honors its commitments; and **easy to change** when internal details can be modified without forcing callers to relearn implicit lifecycle rules.

## 3. Side Effects: What Happens Outside the Return Value?

A **side effect** is any observable change or interaction beyond the computed return value. Examples:

- Modifying an object or collection to which the caller still holds a reference.
- Writing to a file, writing to a database, or publishing a message.
- Sending an HTTP request, calling a payment gateway, sending an email.
- Consuming an `InputStream`, advancing its read position.
- Closing, flushing, or releasing a resource owned by another component.
- Logging, incrementing a metric, or reading system time/randomness so results depend on the environment.

Consider two APIs that both return `long` yet have vastly different characteristics:

```java
long calculateTotal(long subtotalVnd, long feeVnd);

long chargeCustomer(String orderId, long amountVnd);
```

`calculateTotal` can be a pure calculation: same inputs yield the same result and mutate no external state. `chargeCustomer` can create a real financial transaction. Even though both return `long`, they cannot be treated as equivalent computations when retrying or testing.

**Side effects are not inherently bad code.** Useful programs usually have to write data and communicate externally. Problems arise when side effects **are hidden, lack clear boundaries, or are uncontrolled**.

### Impact When Called Repeatedly

| Operation Kind | When Called Again With Same Inputs | What Needs Clarifying |
| --- | --- | --- |
| Pure calculation | Creates no extra external changes | Data types, edge cases, errors |
| Reading a stream | May read from the next position instead of initial data | Can the stream be reread; who manages position and closing? |
| Writing report to `Writer` | May append the same content a second time | Append or overwrite? Can it be re-exported? |
| Sending a notification | May send twice | Is there a deduplication key or first-attempt outcome? |
| Recording a transaction | May duplicate impact even if prior attempt timed out | Idempotency, reconciliation, and transaction state |

**Idempotent** means repeating the operation per contract produces no additional observable impact beyond the first application. An HTTP call using a specific method does not by itself guarantee the implementation is idempotent; you must check the actual API's rules, persistence, and real side effects.

## 4. Resource Ownership: Three Common Relationships

For an object with a lifecycle (file, connection, stream, socket, transaction), you must define **who has the authority to decide when it is no longer in use**.

### 4.1. Caller Owns, Callee Only Borrows

The caller creates or accepts responsibility for managing the resource and passes it into another method. The callee only uses it for the permitted duration of the call; **it does not close or retain it** unless the contract permits.

Example:

```java
void writeRows(List<ReportRow> rows, Writer destination)
        throws IOException;
```

`destination` belongs to the caller. `writeRows` may write during the synchronous call, yet must not close, flush, or retain a reference for later writing unless the contract says so. The caller may need to write multiple sections into the same file.

### 4.2. Callee Creates and Owns

If a method opens a resource itself to complete an entire synchronous job, that same method usually **closes the resource on both success and failure paths**.

For example, `writeFile(Path path, ...)` opens a `Writer` itself; its implementation uses `try-with-resources` and returns after writing/closing finishes. The caller only handles the outcome or exception.

### 4.3. Transferring Ownership to the Caller

Some APIs **return an open resource** for the caller to use after the method finishes. In that case, the caller must close it per contract.

```java
Stream<String> openLines(Path path) throws IOException;
```

If the method uses `Files.lines(path)` and returns the stream, the stream remains tied to the file. The caller must place it in `try-with-resources`; the callee **must not close it before returning**.

### Other Models That Must Be Explicitly Documented

| Model | Who Decides Closing? | Notes |
| --- | --- | --- |
| **Exclusive ownership** | Component creating and holding the resource during its lifecycle | Close when done, even on exception. |
| **Temporary borrowing** | Original owner | Do not close and do not retain reference past permitted duration. |
| **Ownership transfer** | Recipient after transfer | Documentation must state the new responsibility and effective point. |
| **Shared** | A higher-level lifecycle owner, such as container or application | Do not let individual requests close shared dependencies. |
| **Borrowed from pool** | Per pool contract: `close` usually returns the resource to the pool | Do not assume `close` always destroys the physical connection. |

**Practical rule:** the creator usually owns the resource, **unless transfer of ownership or lifecycle infrastructure dictates otherwise**. "Whoever creates it closes it" is a useful starting point, yet insufficient for factories returning open streams, connection pools, or injected dependencies.

## 5. Java 17 Example: Exporting CSV With a Clear Ownership Contract

Suppose a reporting module exports a list of item quantities by SKU. The requirements are defined as:

1. `sku` is non-blank, `quantity` is a non-negative integer.
2. `writeRows` writes CSV **synchronously** to a caller-supplied `Writer`; **it does not close, flush, or retain a reference**.
3. `writeFile` opens a UTF-8 file itself; **it closes the resource it opened**, even when writing fails.
4. If an `IOException` occurs, the error propagates to the caller; content at the destination may be **partially written**.
5. The example illustrates resource management and does not guarantee atomic or transaction-safe file writes.

### 5.1. Data Types and Method Writing to a Borrowed Resource

```java
// CsvReportExporter.java
import java.io.IOException;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Objects;

public final class CsvReportExporter {
    private CsvReportExporter() {}

    public record ReportRow(String sku, long quantity) {
        public ReportRow {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (quantity < 0) {
                throw new IllegalArgumentException(
                        "quantity must not be negative");
            }
        }
    }

    /**
     * Writes CSV rows synchronously. destination is owned by the caller;
     * this method does not close, flush, or retain this reference.
     * If an IOException occurs, written data may be partial.
     */
    public static void writeRows(
            List<ReportRow> rows, Writer destination) throws IOException {
        Objects.requireNonNull(rows, "rows");
        Objects.requireNonNull(destination, "destination");
        // Snapshot the list references; record ReportRow has immutable components.
        List<ReportRow> snapshot = List.copyOf(rows);

        destination.write("sku,quantity\n");
        for (ReportRow row : snapshot) {
            destination.write(quoteCsv(row.sku()));
            destination.write(",");
            destination.write(Long.toString(row.quantity()));
            destination.write("\n");
        }
    }

    private static String quoteCsv(String value) {
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }

    /**
     * Creates and closes its own Writer for this file.
     * On error, the file may contain incomplete data.
     */
    public static void writeFile(
            Path file, List<ReportRow> rows) throws IOException {
        Objects.requireNonNull(file, "file");
        List<ReportRow> snapshot =
                List.copyOf(Objects.requireNonNull(rows, "rows"));

        try (Writer writer = Files.newBufferedWriter(
                file, StandardCharsets.UTF_8)) {
            writeRows(snapshot, writer);
        }
    }
}
```

The contract is expressed at two levels:

- `writeRows` receives a **borrowed resource**. It calls neither `close` nor `flush`, so the caller can keep writing or decide when to flush buffered data to the target. `IOException` is not swallowed.
- `writeFile` **owns** the `Writer` it creates. `try-with-resources` closes the resource upon exiting the block, even if an exception occurs during writing.
- `List.copyOf` snapshots the list before writing, avoiding structural modification of the input list during iteration through the same reference; the example uses a `record` holding `String` and `long`, so rows cannot be mutated after creation either. For very large reports, copying the entire list may be unsuitable and require a dedicated streaming protocol.
- `quoteCsv` is a formatting detail, not a resource-management example. Syntactically escaping CSV still **does not** by itself address separate risks when opening untrusted data in spreadsheet software; real products require corresponding output policies.

### 5.2. Caller Using the Contract Correctly

When the caller already owns the `Writer` and wants to write multiple sections into the same file:

```java
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class ReportJob {
    public static void main(String[] args) throws Exception {
        Path output = Path.of("inventory.csv");
        var rows = List.of(
                new CsvReportExporter.ReportRow("SKU-A", 2),
                new CsvReportExporter.ReportRow("SKU-B", 0));

        try (Writer writer = Files.newBufferedWriter(
                output, StandardCharsets.UTF_8)) {
            CsvReportExporter.writeRows(rows, writer);
            // Caller still owns writer and can write more if
            // the report format specifies a subsequent section.
        }
    }
}
```

The caller opened `Writer`, so it places it in `try-with-resources`. If instead it calls `CsvReportExporter.writeFile(output, rows)`, the caller does not receive an open `Writer` to manage; the export method itself closes the resource.

**`flush`** and **`close`** must be distinguished. `flush` requests pushing buffered data in relevant layers without ending the lifecycle; `close` ends resource usage and typically flushes remaining buffers. An API borrowing a `Writer` should not auto-flush if the contract leaves flush timing to the caller. Conversely, an API owning the `Writer` must ensure it is closed when finished. Both operations can throw `IOException`.

### 5.3. Exceptions During Closing Must Not Be Forgotten

`try-with-resources` closes resources in reverse order of declaration, even when the block body throws an exception. If **both the primary operation and `close` throw errors**, the exception from the primary operation is kept as the primary exception, while the closing error is attached as a **suppressed exception**.

```java
try (Writer writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    CsvReportExporter.writeRows(rows, writer);
} catch (IOException e) {
    // Log/add context at an appropriate error-handling boundary.
    // e.getSuppressed() may contain errors thrown during close.
    throw e;
}
```

Do not manually close in `finally` and accidentally lose the original exception. If you choose to manage a resource manually outside `try-with-resources` for a special contract, define how both the primary error and release error are preserved.

## 6. Testing Ownership and Failure Paths

Beyond verifying valid CSV content, you must verify that **the API does not close borrowed resources** and **does not hide write errors**. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.io.Writer;
import java.util.List;
import org.junit.jupiter.api.Test;

class CsvReportExporterTest {
    private static final class TrackingWriter extends Writer {
        final StringBuilder content = new StringBuilder();
        boolean closed;
        int flushCount;

        @Override
        public void write(char[] chars, int offset, int length)
                throws IOException {
            if (closed) {
                throw new IOException("writer is closed");
            }
            content.append(chars, offset, length);
        }

        @Override
        public void flush() throws IOException {
            if (closed) {
                throw new IOException("writer is closed");
            }
            flushCount++;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    @Test
    void writingToBorrowedWriterDoesNotCloseOrFlushIt()
            throws IOException {
        var writer = new TrackingWriter();
        var rows = List.of(
                new CsvReportExporter.ReportRow("SKU-A", 2));

        CsvReportExporter.writeRows(rows, writer);

        assertEquals("sku,quantity\n\"SKU-A\",2\n",
                writer.content.toString());
        assertFalse(writer.closed);
        assertEquals(0, writer.flushCount);

        // Caller can still use the resource after the call.
        writer.write("next section");
    }

    @Test
    void writeFailureIsPropagated() {
        Writer brokenWriter = new Writer() {
            @Override
            public void write(char[] chars, int off, int len)
                    throws IOException {
                throw new IOException("write failed");
            }
            @Override
            public void flush() {}
            @Override
            public void close() {}
        };

        IOException failure = assertThrows(IOException.class,
                () -> CsvReportExporter.writeRows(
                        List.of(new CsvReportExporter.ReportRow("A", 1)),
                        brokenWriter));
        assertEquals("write failed", failure.getMessage());
    }
}
```

These tests verify the contract on the borrowed-resource side. For `writeFile`, add tests for the happy path using temporary files, tests for I/O errors when the filesystem fails, and verification that the caller path does not treat a partially written file as a complete report. In practice, **finishing file writes and closing the stream does not mean data has been durably synced to the storage device**; if there is a requirement against data loss on power failure, an appropriate durability contract and storage mechanism are required.

## 7. Three Classic Lifecycle Bugs

### 7.1. Closing a Resource Before the Caller Can Use It

Broken example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static Stream<String> brokenLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines; // Already closed upon leaving the try block.
    }
}
```

The method returns a `Stream` yet closes it before the caller processes it. With a file-backed stream, the caller can hit errors when reading data.

A proper contract when **transferring ownership**:

```java
static Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path); // Caller is responsible for closing.
}

static long countNonBlank(Path path) throws IOException {
    try (Stream<String> lines = openLines(path)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
```

If you only need a fully loaded list, you can use an API returning `List<String>` by reading everything and closing the file internally. However, that choice has different memory costs compared to a lazy stream.

### 7.2. Closing a Shared Resource From a Subcomponent

Suppose the application creates a shared HTTP client and passes it to multiple services. A service calling `close()` on the client after each request can break other calls. The contract must state **who manages the client's lifecycle**: for instance, the container/application creates it and closes it on shutdown, while services only borrow it to make requests.

Do not infer from the name `close` that every library does the same thing. For pooled connections, `close` typically returns the connection to the pool; for shared resources, closing can affect every user. Follow the lifecycle defined in library documentation and application design.

### 7.3. Asynchronous Tasks Outliving Resource Scope

Design bug example: opening an `InputStream` inside `try-with-resources`, starting a task to read the stream on another thread, and returning a `CompletableFuture` immediately. When the method returns, the stream is already closed while the task has not finished reading.

For async APIs, define **who owns the resource until the future/stream completes**, who closes it on success, failure, or cancellation, and who is responsible when the caller does not wait for the result. One option is creating and closing the resource **inside the async work**; another is explicitly transferring ownership to a result object with a lifecycle. Passing a `Writer` or `InputStream` across to another thread without defining a concurrency contract typically causes hard-to-reproduce bugs.

## 8. Side Effects Affect Testability and Changeability

When side effects are gathered at clear boundaries, business logic can be tested with suitable test doubles:

```java
interface NotificationSender {
    void send(Notification notification) throws DeliveryException;
}

record Notification(String recipientId, String text) {}

class DeliveryException extends Exception {
    DeliveryException(String message) {
        super(message);
    }
}
```

If a service only needs to send notifications, it can depend on `NotificationSender` instead of opening sockets or calling a concrete API directly. A fake sender recording requested notifications allows testing message-selection logic. However, tests with fakes **do not verify** that the real adapter uses the right authentication, timeouts, retries, or third-party error behavior: those parts need testing at integration boundaries.

Avoid **hiding side effects behind misleading names**. For instance, `calculateInvoice()` sounds read-only, yet silently saving the invoice and emailing it makes callers prone to retrying it or calling it during preview flows. Separate `calculateInvoice` from `saveInvoice` and `sendInvoiceNotification` if those responsibilities are genuinely independent and need different lifecycles.

On the other hand, there is no need to create an interface for every write or every resource object. Add boundaries only when they help express responsibilities, test behavior, or isolate a dependency with a clear reason to change.

## 9. When Errors Occur Mid-Way: Responsibility and Atomicity

A data-writing contract must also answer **"how much was written when an error occurs?"**.

In the CSV example, `writeRows` may have written the header and several rows before throwing `IOException`. Since the `Writer` belongs to the caller, the method cannot decide on its own whether to delete the whole file, rewind to a previous position, or keep already-written data. Therefore, the contract explicitly states **partial results are possible**.

If business logic requires a report to appear only when complete, you can design at a higher level:

1. Write content to a **temporary file** in the appropriate same storage area.
2. Finish writing, close the resource, and check for errors.
3. Replace the target using a move operation suited to the filesystem's capabilities.
4. Define how to handle failures during the move or temporary-file cleanup.

Note: an **atomic move** can only be used when the filesystem supports it, and unsupported cases must be handled; atomicity at the rename level does not by itself guarantee durability on power loss. Hence, do not claim that `writeFile` in the example guarantees "all-or-nothing."

With databases, partial writes are handled via transactions and commit scopes; with messaging or payment systems, idempotency/outbox or reconciliation mechanisms may be required. The general rule is **do not expose false success when a side effect failed or only partially completed**.

## 10. How to Write Clear Contracts in Java

Good API documentation should express what callers **need to know to use it rightly**, rather than explaining implementation line by line. For instance:

```java
/**
 * Writes report rows synchronously to a caller-supplied Writer.
 *
 * <p>Writes synchronously, and does not close, flush, or retain the Writer.
 * The caller manages the Writer lifecycle. If an IOException occurs,
 * partial output may have been written.</p>
 *
 * @param rows list of valid rows, containing no nulls
 * @param destination open Writer owned by the caller
 * @throws NullPointerException if any argument or element is null
 * @throws IOException if writing fails
 */
static void writeRows(
        List<ReportRow> rows, Writer destination) throws IOException {
    // ... implementation shown above
}
```

This is an **illustration of Javadoc writing**, not a second definition to copy into the same class. Documentation describes semantics and responsibilities, while the implementation must honor that exact text. If one day writing changes from synchronous to asynchronous, the change in **completion timing and `Writer` ownership** is a contract change, even if the method name stays the same.

Do not interpret `throws IOException` as a promise that **only** `IOException` can happen: Java still has unchecked exceptions, such as from null input or programming bugs. The contract should specify input errors and reactions to situations callers need to handle.

## 11. Checklist When Reviewing Resource-Handling APIs

Before accepting an API that receives or creates a resource, ask sequentially:

1. **What side effects does the API have?** Writing data, consuming input, network calls, mutating collections, logging, changing state, or starting background tasks?
2. **Who owns each resource?** Borrowed, locally created, transferred, or provided by a pool/container?
3. **Who closes it and when?** Is there `try-with-resources` or a clear closing boundary on success, error, and cancellation paths?
4. **Does it flush or retain references?** Are callers warned if the method writes after returning?
5. **What if the operation partially fails?** Can it resume, retry, overwrite, recover, or must results be discarded?
6. **Is calling it again safe?** Is there risk of duplicate notifications, double charges, or duplicate lines?
7. **Is the resource shared or used across multiple threads?** Do library contracts and design support that usage pattern?
8. **Do tests verify the contract?** Are I/O error paths tested, can callers still use borrowed resources, are owned resources closed, and do errors propagate properly?

When a reviewer writes "this method should not close `Writer`," they should include the reason: **the caller owns it and still needs to write more**. When a reviewer suggests "close the stream here," also check whether the method **actually owns the stream or transferred ownership to the caller**. That grounds reviews in the contract rather than mechanical rules.

## 12. Self-Check Questions

**Question 1.** `render(Writer writer)` receives a `Writer` from the caller to assemble multiple report sections. If the function calls `writer.close()` itself, what problem arises?

**Question 2.** A factory returns a `Stream<String>` obtained from `Files.lines`. Who must close the stream, and what bug occurs if the factory uses `try-with-resources` before returning?

**Question 3.** `writeFile` wrote 90% of the data and then hit an `IOException`. Can we conclude the file is complete just because `try-with-resources` ran?

**Question 4.** A payment-sending function may be retried after a timeout. What contract/information must be clarified before calling it again?

**Question 5.** A service receives a shared HTTP client created by the application. Should the service close the client after each request?

**Answer hints:** (1) It violates ownership, preventing the caller from writing further and potentially causing errors or premature output termination. (2) The caller receiving ownership must close it; if the factory closes it before returning, the stream can no longer be used properly. (3) No: closing does not undo earlier writes; a partial-data policy or suitable atomic replacement mechanism is needed. (4) You must know that the previous attempt may have succeeded, whether there is an idempotency key or lookup/reconciliation mechanism, and the consequences of repeating. (5) No, unless the lifecycle contract assigns that responsibility; shared resources should be closed by the owner at the appropriate layer.

## 13. Key Takeaways

**A reliable API contract must state results, side effects, and resource responsibilities.** Callers need to know whether a call merely borrows a resource, transfers ownership, or creates/closes a resource internally; as well as what happens when writing fails or an operation is incomplete. In Java, `try-with-resources` is an essential tool for closing resources in the right scope, yet it cannot replace an explicit lifecycle contract. When ownership and side effects are transparent, source code becomes **easier to understand, easier to verify, and safer to change**.
