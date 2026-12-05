# Checking Underlying Read Errors with ioException

## 1. Why Must Read Errors Be Checked After Scanner Finishes?

`Scanner` provides a convenient way to read tokens and convert data, yet the way it reports read errors differs from many other I/O APIs. When the underlying `Readable` throws an `IOException`, Scanner treats that situation as having reached the end of input and saves the exception for the caller to query via `ioException()`.

This means a read loop can appear to finish normally on the surface even though the source encountered an error midway. Relying solely on `hasNext()` returning `false` can cause a program to mistake a failed read for true EOF and process incomplete data as a complete file.

Separate these situations:

- **Normal EOF:** the source has exhausted its data; `ioException()` is usually `null`.
- **I/O error while reading:** Scanner stops reading as if input ended; `ioException()` returns the recorded `IOException`.
- **Token conversion error:** e.g., `nextInt()` encounters a non-numeric token; this is `InputMismatchException`, not an I/O error.
- **Lifecycle or configuration error:** e.g., calling methods after `close()` or passing an invalid charset; these have their own exceptions.

This lesson belongs to the **Scanner** chapter of module `JAVA_VERSION_JAVA5`, focusing on the `ioException()` contract, detecting partially read data, handling source errors, and protecting integrity when reading files or streams. `Scanner` and `ioException()` are standard APIs since Java 5 and remain maintained in modern Java.

## 2. Contract of Scanner.ioException()

The method:

```java
IOException failure = scanner.ioException();
```

returns the last `IOException` thrown by Scanner's underlying `Readable`, or `null` if no IOException was recorded.

Scanner handles IOException during reading in a distinctive way:

1. Scanner calls `read()` on the `Readable` source.
2. The source may return the number of characters read, return `-1` to signal EOF, or throw `IOException`.
3. When the source throws `IOException`, Scanner records the exception.
4. Scanner treats input as ended and does not continue reading the source normally.
5. The caller checks `ioException()` to determine whether termination was caused by an I/O error.

Therefore, `ioException()` is a necessary check after completing the scan loop if the application must distinguish EOF from read errors.

### 2.1. ioException() Does Not Replace Other Exceptions

| Situation | How to detect |
| --- | --- |
| Read error from `Readable` during scanning | Check `scanner.ioException()` |
| Token cannot be converted to a number | `InputMismatchException` or `hasNextInt()` returns `false` |
| No token remains to call `next()` | `NoSuchElementException` |
| Scanner is already closed | `IllegalStateException` |
| File cannot be opened when creating Scanner | Constructor may throw `FileNotFoundException` |
| Invalid/unsupported charset name | Constructor may throw `IllegalArgumentException` |

Do not catch `InputMismatchException` expecting to find the same error in `ioException()`. The two errors occur at two different layers: one belongs to token parsing, the other to reading the source.

### 2.2. hasNext() Returning false Is Not Enough to Conclude a Successful Read

`hasNext()` returns `false` when Scanner has no tokens left to supply. That may be due to normal EOF or due to an IOException causing Scanner to treat the source as ended.

Checking pattern:

```java
while (scanner.hasNext()) {
    String token = scanner.next();
    process(token);
}

IOException readFailure = scanner.ioException();

if (readFailure != null) {
    reportReadFailure(readFailure);
} else {
    reportInputCompleted();
}
```

If `ioException()` is not checked, the final branch may report completion even though the file was only partially read.

## 3. Source-Opening Errors and Source-Reading Errors Differ

Errors can occur at multiple stages:

| Stage | Example | How to handle |
| --- | --- | --- |
| Creating Scanner / opening source | File does not exist, no open permission | Handle exceptions from the constructor |
| Reading source | Stream interrupted, device or filesystem reports error | Check `ioException()` after scanning |
| Parsing token | Token `abc` requested to be read via `nextInt()` | Handle `InputMismatchException` |
| Reading after closing | Calling `next()` after `close()` | Fix lifecycle, avoid using a closed Scanner |

Example file-reading constructor:

```java
Scanner scanner = new Scanner(
        new File("events.log"),
        "UTF-8"
);
```

The constructor above can throw `FileNotFoundException` if the file cannot be opened. This is a source-opening error occurring before the read loop; do not wait for `ioException()` to detect it.

After opening succeeds, errors arising while Scanner reads data from the source are recorded and can be queried via `ioException()`.

### 3.1. Do Not Collapse All Errors into One EOF Branch

EOF is a valid termination condition under the data protocol. File-open errors, mid-read errors, and bad tokens must be reported separately so callers can decide whether to retry, quarantine data, or stop the pipeline.

Especially for data imports, do not commit an "all imported" status merely because the `hasNext()` loop finished. Only confirm completion after checking read errors and data validation rules.

## 4. Reading Files and Checking ioException()

The following example reads tokens from a file. Numeric tokens are processed as integers; non-numeric tokens are recorded separately. After the scan loop, the program checks for I/O errors.

```java
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.Scanner;

public class ScanFileWithIoCheck {

    public static void main(String[] args) {
        Scanner scanner = null;

        try {
            scanner = new Scanner(
                    new File("measurements.txt"),
                    "UTF-8"
            );

            while (scanner.hasNext()) {
                if (scanner.hasNextInt()) {
                    int value = scanner.nextInt();
                    processValue(value);
                } else {
                    String invalid = scanner.next();
                    reportInvalidToken(invalid);
                }
            }

            IOException readFailure = scanner.ioException();

            if (readFailure != null) {
                reportIncompleteRead(readFailure);
            } else {
                reportSuccessfulRead();
            }

        } catch (FileNotFoundException ex) {
            reportOpenFailure(ex);
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }

    private static void processValue(int value) {
        System.out.println("value=" + value);
    }

    private static void reportInvalidToken(String token) {
        System.err.println("invalid token=" + token);
    }

    private static void reportOpenFailure(Exception ex) {
        System.err.println("cannot open input: " + ex);
    }

    private static void reportIncompleteRead(IOException ex) {
        System.err.println("input ended because of I/O failure: " + ex);
    }

    private static void reportSuccessfulRead() {
        System.out.println("input reached normal end");
    }
}
```

The example uses `try/finally` for Java 5 compatibility. `try-with-resources` only appeared in Java 7. Scanner is closed in `finally` so the file is released even if token processing throws an exception.

### 4.1. Why Check for Errors Before Closing?

Check `ioException()` after the scan loop and before `close()` to determine the reading outcome. Closing Scanner belongs to source lifecycle management and should not replace confirming that data was read completely.

If you need to report resource-closing errors separately, manage the closeable source object directly and define how closing errors are recorded. Do not infer a successful read merely because `close()` threw no exception.

### 4.2. Invalid Tokens Do Not Cause ioException to Appear

For input `12 abc 34`, `hasNextInt()` returns `false` on token `abc`, yet `ioException()` can still be `null`. This is schema-noncompliant data, not a source read error.

You can handle the invalid token and continue:

```java
while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        processValue(scanner.nextInt());
    } else {
        String invalid = scanner.next();
        reportInvalidToken(invalid);
    }
}

IOException failure = scanner.ioException();
```

The loop must consume the invalid token or terminate intentionally. If it only calls `hasNextInt()` repeatedly on the same token, the program makes no progress.

## 5. Illustrating a Readable Source Raising IOException

You can test Scanner's behavior with a custom `Readable` implementation. The example below supplies a few characters and then throws IOException on the next read.

```java
import java.io.IOException;
import java.nio.CharBuffer;

final class FailingReadable implements Readable {

    private final String data = "10 20 ";
    private int offset;

    public int read(CharBuffer target) throws IOException {
        if (offset == data.length()) {
            throw new IOException("simulated source failure");
        }

        int count = 0;

        while (offset < data.length() && target.hasRemaining()) {
            target.put(data.charAt(offset));
            offset++;
            count++;
        }

        return count;
    }
}
```

Running Scanner on this source:

```java
import java.io.IOException;
import java.util.Scanner;

public class ScannerIoFailureDemo {

    public static void main(String[] args) {
        Scanner scanner = new Scanner(new FailingReadable());

        while (scanner.hasNextInt()) {
            System.out.println(scanner.nextInt());
        }

        IOException failure = scanner.ioException();

        if (failure != null) {
            System.err.println("read failed: " + failure.getMessage());
        } else {
            System.out.println("normal end of input");
        }

        scanner.close();
    }
}
```

The source returns data `10 20 ` on the first read and throws IOException when Scanner requests more data. Scanner can supply the tokens already received and then stop scanning. `ioException()` distinguishes source-error termination from normal EOF.

This is a behavioral test example, not how errors are created in real applications. In production, the source is usually a file, socket, pipe, or stream managed by another library.

## 6. Read Errors Can Cause Data to Be Partially Missing

Suppose a file contains one million records, but a read error occurs after record 600,000. Scanner may end the loop at that point and return the tokens read before the error. If the caller does not check `ioException()`, the 600,000 records can be mistaken for the entire file.

A reliable import pipeline should separate states:

- `OPEN_FAILED`: failed to open source.
- `READING`: reading and processing data.
- `COMPLETED`: reached normal EOF and no IOException was recorded.
- `READ_FAILED`: source threw IOException.
- `VALIDATION_FAILED`: a token or record violated data rules.
- `PROCESSING_FAILED`: business processing of a record failed.

These are illustrative business states. Both `READ_FAILED` and `VALIDATION_FAILED` can occur in the same import run if bad data appeared before the source failed.

### 6.1. Only Commit After Confirming Completion

If importing data into a database:

1. Read and validate each record.
2. Write to staging or an appropriate transaction.
3. After the scan loop ends, check `ioException()`.
4. Only mark the import complete when there is no read error and all mandatory validation rules have passed.
5. If there is an error, preserve the failed state or handle partial data according to an explicit policy.

Not every system needs to roll back all processed data. For very large files, batch staging and checkpoints may be more suitable. What must be avoided is publishing data as a complete import when the source was cut off midway.

### 6.2. Retrying Requires Checkpoints and Idempotency

After a read error, do not blindly create a new Scanner, re-read from the start, and perform side effects again. That can create duplicate records.

If retrying is needed:

- Determine whether the source can be re-read.
- Save checkpoints by offset or stable record key if the format supports it.
- Design idempotent processing or a deduplication mechanism.
- Decide whether to discard partially written data or resume from a checkpoint.
- Bound retries and record the root cause.

Scanner does not provide a general-purpose checkpoint for every source type. If exact resumption is required, you may have to use lower-level reading APIs or a parser supporting offsets/records.

## 7. IOException, Charset, and Byte Data

Scanner typically parses characters through `Readable`. When creating Scanner directly from an `InputStream` or `File`, Scanner must decode bytes into characters according to a charset.

Example:

```java
Scanner scanner = new Scanner(
        new File("events.txt"),
        "UTF-8"
);
```

Specifying an explicit charset avoids depending on the environment's default charset.

However, `ioException()` is not a tool for detecting all invalid byte data. How a decoder handles malformed or unmappable byte sequences depends on the decoder's configuration. If invalid byte sequences must be detected and rejected, create a `CharsetDecoder` with the `REPORT` action, wrap it in an `InputStreamReader`, and pass the reader to Scanner.

```java
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.util.Scanner;

CharsetDecoder decoder = Charset.forName("UTF-8").newDecoder();
decoder.onMalformedInput(CodingErrorAction.REPORT);
decoder.onUnmappableCharacter(CodingErrorAction.REPORT);

InputStreamReader reader = new InputStreamReader(
        new FileInputStream("events.txt"),
        decoder
);

Scanner scanner = new Scanner(reader);
```

With this configuration, decoding errors are reported via IOException from the reader; Scanner records it and the caller can check `ioException()` after scanning. The Reader and Scanner need a clear lifecycle owner; closing Scanner closes the underlying reader because reader implements `Closeable`.

### 7.1. Charset Is Not the Same as Locale

- **Charset** defines how bytes are decoded into characters.
- **Locale** defines how region-dependent representations are interpreted, such as decimal separators or number grouping.
- **Radix** defines the base when parsing integers.

Changing locale does not fix UTF-8 errors. Changing charset does not make a decimal comma be understood under the desired locale either. Configure each layer properly.

## 8. Error Sources and Handling Strategies by Source Type

| Source | Potential errors | Handling approach |
| --- | --- | --- |
| Local file | Cannot open, access permissions, mid-read error | Catch constructor errors; check `ioException()` after scanning |
| `InputStream` | Stream closed, device or network reports error | Determine who owns the stream; check read errors |
| Socket/pipe | Connection closed or transmission error | Use timeouts and retry protocols at the network layer; check source errors |
| `String` | Usually no I/O error when reading an in-memory string | Focus on validation and format errors |
| Custom `Readable` | Implementation may throw IOException | Uphold `read()` contract and check `ioException()` |
| `Reader` with decoder | I/O error or decoding error if decoder configured with REPORT | Specify charset and malformed-input policy |

For sockets or network streams, Scanner does not itself provide network timeouts, connection retries, or SLA disconnect detection. Those policies belong to the external socket/client/protocol. `ioException()` only indicates that Scanner recorded an IOException from the read source.

## 9. Managing Ownership and Closing Sources

Scanner implements `Closeable`. When `close()` is called, Scanner closes the underlying source if that source also implements `Closeable`.

Practical rules:

- If Scanner opens a file for a dedicated task, close Scanner when finished.
- If Scanner wraps shared `System.in`, do not close it inside a utility function that may be called repeatedly.
- If Scanner wraps a socket or reader owned by another component, clarify who has the right to close it.
- Do not share one Scanner across multiple threads; Scanner is not thread-safe.
- Do not call reading methods after Scanner has been closed.

In Java 5, use `try/finally` to close resources. Do not put `try-with-resources` in code that must compile with Java 5 because that syntax was added in Java 7.

```java
Scanner scanner = null;

try {
    scanner = new Scanner(
            new File("events.txt"),
            "UTF-8"
    );

    readAndProcess(scanner);

    IOException failure = scanner.ioException();
    if (failure != null) {
        reportReadFailure(failure);
    }
} catch (FileNotFoundException ex) {
    reportOpenFailure(ex);
} finally {
    if (scanner != null) {
        scanner.close();
    }
}
```

The snippet illustrates Scanner ownership. If `readAndProcess()` throws a business exception, control flows to `finally`; the policy for recording processing errors should be designed separately from source-read errors.

## 10. Logging and Observing Read Errors

When recording errors, store enough information to identify the source and stage:

- Logical source or file identifier; avoid logging sensitive paths if policy forbids it.
- Read start and end timestamps.
- Number of records or tokens processed.
- Charset and locale used.
- Error type and exception cause.
- Final status: completed, open error, read error, or validation error.
- Last checkpoint if supported.

Do not log full token or record contents when they may contain personal data, secrets, or credentials. Logs should describe location and cause, not copy sensitive data.

You can create custom metrics:

| Metric | Purpose |
| --- | --- |
| `scanner_read_success_total` | Count of reads ending normally |
| `scanner_read_failure_total` | Count of reads with a recorded IOException |
| `scanner_open_failure_total` | Count of failures to open source |
| `scanner_invalid_token_total` | Count of tokens failing type checks |
| `scanner_records_processed` | Count of records processed before ending |
| `scanner_read_duration` | Time spent reading the source |

These are suggested application metric names, not built-in Scanner metrics. Limit high-cardinality labels; do not use full file paths or tokens as labels.

## 11. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Relying only on `hasNext()` returning `false` to conclude normal EOF | Misses IOException and treats partial data as complete | Check `ioException()` after the scan loop |
| Waiting for `ioException()` to report file-open failure | Open errors occur in the constructor | Catch `FileNotFoundException` where Scanner is created |
| Treating `InputMismatchException` as IOException | Mixes schema errors with source errors | Handle token-conversion errors separately |
| Catching IOException at `nextInt()` call sites | Scanner usually stores source errors rather than throwing them directly from scan calls | Check `ioException()` |
| Checking `ioException()` before reading all needed input | Error may not have occurred yet, so `null` does not prove success | Only confirm after the scan loop ends |
| Treating partial data as a completed import | Data is missing yet system status reports success | Only commit completed state after checking errors |
| Retrying from start without idempotency | Re-writes already processed records | Use checkpoints or deduplication |
| Thinking `ioException()` detects every bad byte sequence | Decoder may replace malformed input depending on configuration | Use `CharsetDecoder` with `REPORT` when needed |
| Closing shared `System.in` Scanner | Other components lose input source | Manage ownership centrally |
| Using Scanner from multiple threads | Inconsistent tokens and read positions | One thread owns Scanner |
| Logging full data at the error point | May leak sensitive data | Log metadata and location, redact data |
| Using Scanner as a socket timeout layer | Scanner does not manage network timeouts | Configure timeouts on socket/client |

## 12. Read Result Verification Checklist

Before marking a scan as complete, check:

1. Was Scanner created successfully?
2. Was an explicit charset specified when reading a byte stream?
3. Did the scan loop end due to EOF or a source error?
4. Does `ioException()` return an exception?
5. Were invalid tokens handled separately?
6. Is `InputMismatchException` distinguished from IOException?
7. Does the count of read records match expectations or source metadata?
8. Is partial data clearly marked?
9. Is rollback, staging, or checkpointing needed?
10. Are retries idempotent and bounded?
11. Is Scanner closed properly according to ownership?
12. Do logs/metrics contain enough information without exposing data?

## 13. Self-Check Exercises

1. What type of data does `Scanner.ioException()` return?
2. When no IOException occurred from the source, what does `ioException()` return?
3. How does Scanner handle `Readable.read()` throwing IOException?
4. Why is `hasNext()` returning `false` not enough to prove normal EOF was reached?
5. How do file-open errors differ from mid-read errors?
6. Is `InputMismatchException` stored in `ioException()`?
7. When should `ioException()` be checked?
8. Why should an import not be confirmed successful as soon as the `hasNext()` loop finishes?
9. How can you test a `Readable` source that fails midway?
10. How do charset and locale differ?
11. When must `CharsetDecoder` be configured with `CodingErrorAction.REPORT`?
12. Why can retrying from the start create duplicate data?
13. Who should close a Scanner wrapping `System.in`?
14. Does Scanner itself provide timeouts and retries for sockets?
15. Which metrics should be recorded to distinguish open errors, read errors, and bad tokens?

**Suggested answers:**

1. The last `IOException` thrown by the `Readable` source, if any.
2. `null`.
3. Records the exception and treats input as ended.
4. Because both normal EOF and IOException can leave Scanner with no tokens.
5. Open errors arise in the constructor; read errors occur after the source has been opened.
6. No. That is a token-conversion error.
7. After the scan loop has finished reading the target input.
8. Because the source may have failed midway and only partial data was read.
9. Write a `Readable` that returns a chunk of characters and then throws IOException on a subsequent read.
10. Charset decodes bytes into characters; locale defines how numbers and regional conventions are interpreted.
11. When malformed byte data must be rejected rather than replaced by the decoder.
12. Because records already processed before the error may be written again.
13. The component owning the application's standard input lifecycle.
14. No. Timeouts/retries belong to the socket or client/protocol.
15. Open failure, read failure, invalid token, records processed, and read duration.

## 14. References

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): behavior when the source throws IOException, `ioException()`, closing the source, and scanning methods.
- [Java SE API — Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html): contract for reading characters via `CharBuffer`.
- [Java SE API — IOException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/IOException.html): I/O error checked exception.
- [Java SE API — InputStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): converting a byte stream to a character stream using a charset or decoder.
- [Java SE API — CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): configuring behavior when encountering malformed/unmappable input.
- [Java SE API — CodingErrorAction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, and `IGNORE`.

**Key takeaway:** Scanner can treat an IOException from the source as end of input and store the error to be read via `ioException()`. Check this value after the scan loop before confirming data is complete. Source-opening errors, read errors, token-conversion errors, and charset errors are distinct situations; handle each separately, manage resource ownership, and only commit data after confirming the read outcome.
