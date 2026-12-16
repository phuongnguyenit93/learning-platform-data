# Streaming Reads and Writes Instead of Loading Entire Files into Memory

When working with small files, calling **Files.readAllBytes**, **Files.readString**, or loading the entire content into a list can be very convenient. However, with large data files, that approach causes memory consumption to grow proportionally with file size. A multi-gigabyte file cannot be safely loaded into the heap of a Java application with a much smaller memory limit.

Streaming reads and writes process data incrementally: the program reads a chunk of bytes or a portion of text, processes that portion, and then moves on to the next one. When writing, the program produces content piece by piece and sends it directly to the file. This bounds memory usage, supports large files, and allows work to begin before all data has been read.

In Java, byte streams use **InputStream** and **OutputStream**; character streams use **Reader** and **Writer**. APIs in **Files** open these streams directly from a **Path**. Choosing the right stream type, buffer, and character encoding is foundational for building reliable import, export, backup, and data-processing features.

## 1. Why shouldn't you always read the entire file?

Suppose an application needs to copy a 3 GB backup file. If it uses:

~~~java
byte[] content = Files.readAllBytes(source);
Files.write(target, content);
~~~

The application must hold a byte array roughly the size of the source file on the heap, and may simultaneously hold other objects or copies of the data. This can trigger OutOfMemoryError, increase garbage collection overhead, and cause concurrent requests to compete for memory.

Streaming changes the memory profile. The program holds only a fixed-size buffer, such as 64 KiB, and reuses that buffer until all data is processed:

~~~text
Large source file
     |
     v
+------------------+
| InputStream      |
+------------------+
     |
     v
+------------------+       Process chunk by chunk
| 64 KiB Buffer    | ---------------------------+
+------------------+                            |
     |                                          |
     +------------------------------------------+
     |
     v
+------------------+
| OutputStream     |
+------------------+
     |
     v
Target file
~~~

With a fixed buffer, the memory used for copying does not scale with total file size. However, if each record is converted into a large object or the program retains all results in a list, memory can still grow with the data. Streaming bounds memory only when the entire pipeline also processes and releases data incrementally.

## 2. Choosing a byte stream or a character stream

Before opening a file, determine whether the data to process is bytes or text.

| Data type | Primary API | Examples |
|---|---|---|
| Binary bytes | InputStream, OutputStream | images, PDF, ZIP, backup files, encrypted data |
| Text | Reader, Writer | TXT, CSV, JSON, XML, logs |
| Buffered text | BufferedReader, BufferedWriter | line-by-line reading, line-by-line writing |
| Buffered bytes | BufferedInputStream, BufferedOutputStream | sequential reading/writing of many small chunks |

Byte streams do not interpret content using a charset. They preserve the input bytes and suit binary data or cases where the application controls encoding itself. Character streams convert bytes to characters on read and characters to bytes on write; therefore, an appropriate Charset must be selected.

Do not use a Reader to copy a ZIP file or an image. Decoding binary bytes into characters can alter the data or cause decoding errors. Conversely, when processing CSV or JSON, using Reader/Writer with an explicit charset avoids inconsistent manual byte-to-character conversions.

## 3. Opening byte streams with Files

**Files.newInputStream** opens an InputStream to read bytes from a file. **Files.newOutputStream** opens an OutputStream to write bytes to a file.

Example of reading a file in byte chunks:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectBytes(Path file) throws IOException {
    byte[] buffer = new byte[64 * 1024];
    long totalBytes = 0;

    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            totalBytes += count;

            // Process only buffer[0..count); never assume the buffer is full.
            processChunk(buffer, count);
        }
    }

    System.out.println("Read " + totalBytes + " bytes");
}

static void processChunk(byte[] buffer, int length) {
    // Process up to length bytes in buffer.
}
~~~

The return value of read(buffer) is the number of bytes actually read. It may be smaller than the buffer size; only -1 signals end of stream. Therefore, process only indices 0 through count - 1. Never process the entire array if the remaining slots still hold bytes from a previous read.

Chunked reading is also useful when computing checksums, decoding frame by frame, or streaming data to another service. If a processor must handle a record spanning multiple chunks, it must maintain state across reads and recognize record boundaries.

## 4. Copying large files with InputStream and OutputStream

A manual copy operation can use a single buffer to transfer bytes from source to target:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long copyLargeFile(Path source, Path target)
        throws IOException {
    byte[] buffer = new byte[64 * 1024];
    long total = 0;

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(
                 target,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.TRUNCATE_EXISTING,
                 StandardOpenOption.WRITE)) {

        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
            total += count;
        }
    }

    return total;
}
~~~

try-with-resources closes both input and output streams even if an exception occurs. Closing OutputStream flushes any bytes remaining in the stream's internal buffer according to the stream's contract. If durability across power loss is required, closing the stream alone does not replace synchronizing data to the storage device; in that case, combine appropriate design using FileChannel.force and a file-publishing workflow.

The code above overwrites the target file. If you need to preserve existing content and append to the end, choose APPEND together with CREATE:

~~~java
try (OutputStream output = Files.newOutputStream(
        target,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    output.write(nextChunk);
}
~~~

Do not use APPEND when the intent is to replace the entire file. Conversely, do not use TRUNCATE_EXISTING on a journal that must retain its history. File open options explicitly govern behavior when the file already exists.

For ordinary copy needs, **Files.copy(source, target, StandardCopyOption.REPLACE_EXISTING)** is usually more concise and allows the provider to optimize the operation. Use manual streams when you need chunk-by-chunk processing, checksum calculation, rate limiting, progress reporting, or in-flight data transformation during copying.

## 5. Using buffers to reduce system calls

Reading or writing one byte per call can produce huge call counts and increase I/O overhead. BufferedInputStream and BufferedOutputStream batch many small operations into a single buffer:

~~~java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void copyWithBufferedStreams(Path source, Path target)
        throws IOException {
    try (BufferedInputStream input = new BufferedInputStream(
                 Files.newInputStream(source));
         BufferedOutputStream output = new BufferedOutputStream(
                 Files.newOutputStream(target))) {
        byte[] buffer = new byte[32 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
    }
}
~~~

When you already use a large buffer and array-based read/write calls as in the example above, wrapping in buffered streams may not make a major difference. Buffering is particularly beneficial when application code reads byte by byte or writes many small slices. Choose buffer sizes based on measurements and workload characteristics; overly large buffers can inflate memory usage when many streams run concurrently.

For instance, if 100 tasks run concurrently and each allocates a 1 MiB buffer, those buffers alone occupy around 100 MiB. Therefore, factor in concurrency when picking buffer sizes, not just single-task speed.

## 6. Reading text line by line with BufferedReader

For CSV, logs, or line-structured text files, **Files.newBufferedReader** lets you read one line at a time without loading the entire file into a single String:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void processTextFile(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            file, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;
            processLine(lineNumber, line);
        }
    }
}

static void processLine(long lineNumber, String line) {
    // Parse and process the current line.
}
~~~

readLine() returns null at end of file and strips line-ending characters. If you need to write lines back out, use BufferedWriter.newLine() to produce an OS-appropriate line break, or specify the output format explicitly if a protocol requires LF or CRLF.

Line-by-line reading bounds memory by the size of the largest line currently being processed, not strictly by the reader's buffer. A single line hundreds of megabytes long will still produce a huge String. For formats that allow arbitrarily long records, use a chunked parser or enforce record-length limits.

Do not parse CSV by calling split(",") if fields can contain commas, quotes, or embedded newlines per CSV rules. Streaming solves how data enters memory; the parser must still conform to the record format.

## 7. Iterating text files with Files.lines

**Files.lines** returns a lazily read Stream<String> from a file. It is convenient when you want to filter, count, or transform lines:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonEmptyLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(
            file, StandardCharsets.UTF_8)) {
        return lines
                .filter(line -> !line.isBlank())
                .count();
    }
}
~~~

This Stream holds an open file resource and must be closed. Use try-with-resources to guarantee closure even if the pipeline throws an exception. Do not collect all elements with collect(toList()) if the goal is to process a large file, because doing so loads every line back into memory.

In the example, String.isBlank() is available starting in Java 11. On Java 8, you can replace it with an appropriate check such as !line.trim().isEmpty(), depending on the application's whitespace rules.

Files.lines fits simple pipelines well. When you need to report offending line numbers, stop conditionally, maintain parser state, or perform multi-step processing, a BufferedReader.readLine() loop is usually easier to control.

## 8. Writing text incrementally with BufferedWriter

**Files.newBufferedWriter** creates a BufferedWriter for incremental character output. Specify an explicit charset, typically UTF-8 for interchange data:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeReport(Path target, Iterable<String> rows)
        throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            target,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write("id,name,status");
        writer.newLine();

        for (String row : rows) {
            writer.write(row);
            writer.newLine();
        }
    }
}
~~~

This example writes row by row without building a single String containing the entire report. However, Iterable<String> can still hold the whole list in memory if the caller pre-populates a large list. To keep memory bounded, the data source should also yield records on demand, such as via an iterator reading from another file or a bounded cursor.

If you want to append to a text log:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        logFile,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    writer.write("Processed one record");
    writer.newLine();
}
~~~

Multiple processes appending to the same text file still require a coordination protocol if records must not interleave or must follow a deterministic order. BufferedWriter does not provide inter-process locking on its own.

## 9. Choosing an explicit charset

Text is stored as bytes. A charset defines how character sequences map to byte sequences. The same string can have different byte representations in UTF-8, UTF-16, or a single-byte encoding.

Do not rely on the environment's default charset. Two machines may have different default charsets, causing a file written on one machine to display incorrectly on another. Specify it explicitly:

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        inputFile, StandardCharsets.UTF_8)) {
    // Read UTF-8 text.
}

try (BufferedWriter writer = Files.newBufferedWriter(
        outputFile, StandardCharsets.UTF_8)) {
    // Write UTF-8 text.
}
~~~

UTF-8 suits most modern interchange text and can represent all of Unicode. However, if a source system mandates a different charset, the application must use the exact charset specified by that protocol. You cannot fix mojibake by arbitrarily switching charsets after bytes have already been decoded incorrectly.

Because UTF-8 represents a character using multiple bytes, a character boundary can fall between two byte reads. Use InputStreamReader or Files.newBufferedReader so the decoder manages decoding state across buffers; do not convert individual byte chunks into independent Strings unless you handle characters split across chunk boundaries.

For untrusted data or when malformed text must be detected, configure CharsetDecoder and CharsetEncoder with CodingErrorAction.REPORT to fail on invalid byte sequences or unmappable characters. Replacing erroneous characters with a question mark or replacement character can lose information; choose the policy according to data requirements.

## 10. Processing large files without retaining all records

Streaming is most effective when each record is processed and released before reading the next record. For example, reading a JSON Lines file where each line is an independent JSON document:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void importJsonLines(Path source) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            source, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;
            if (line.isBlank()) {
                continue;
            }

            try {
                importOneRecord(line);
            } catch (IllegalArgumentException e) {
                reportInvalidRecord(lineNumber, e);
            }
        }
    }
}
~~~

Here, importOneRecord must process and persist each record before the loop continues. If it appends every record to a global list, the bounded-memory benefit is lost.

For a very large CSV file, a similar workflow can read the header, map columns, parse each record, and write results in bounded batches. Consider transactions or checkpoints if an import can stop mid-way. Streaming does not automatically make an entire import atomic: some records may already be saved before a later error occurs.

With structured binary data, do not assume record boundaries align with buffer boundaries. A header or payload can be split across two reads. The parser must retain incomplete bytes for the current record, read the next chunk, validate lengths before allocating memory, and handle end-of-file mid-record.

## 11. File open options and write behavior

Files.newOutputStream and Files.newBufferedWriter accept StandardOpenOption values matching the desired write mode. Common open options:

| Option | Meaning |
|---|---|
| CREATE | Creates the file if it does not exist |
| CREATE_NEW | Creates a new file; fails if it already exists |
| TRUNCATE_EXISTING | Clears existing content when opened for writing |
| APPEND | Writes to the end of the file |
| WRITE | Opens for writing |
| READ | Opens for reading with read-capable APIs such as FileChannel; not used for newOutputStream/newBufferedWriter |

If no options are passed, Files.newOutputStream opens for writing and creates the file if missing; if the file already exists, its content is truncated to 0 bytes. Specifying options explicitly in code makes intent clear and prevents accidental deletion of existing data.

CREATE_NEW is useful when export filenames must be unique:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        exportPath,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    writer.write("report");
}
~~~

If two processes attempt to create the same filename, only one succeeds; the other fails because the file already exists. This avoids checking exists and creating the file in separate operations, which creates a race condition.

## 12. Writing output files more safely

When exporting critical data, prevent other readers from opening the destination file while the application is halfway through writing. A common pattern is to stream into a temporary file, close the stream once writing finishes, and rename the temporary file to the published name:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishReport(Path target, Iterable<String> rows)
        throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target path has no parent directory");
    }
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "report-", ".pending");
    boolean moved = false;
    try {
        try (BufferedWriter writer = Files.newBufferedWriter(
                temp,
                StandardCharsets.UTF_8,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE)) {
            for (String row : rows) {
                writer.write(row);
                writer.newLine();
            }
        }

        Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The temporary file resides in the same directory to increase the likelihood of renaming within the same filesystem. ATOMIC_MOVE asks the provider to perform an atomic rename; if unsupported, the operation throws AtomicMoveNotSupportedException. Behavior when the target already exists can depend on the provider, so test on the deployment filesystem. This pattern avoids publishing a partially written file, though closing the writer and renaming do not by themselves replace FileChannel.force or any synchronization steps needed for durability across power loss.

The code assumes target has a parent directory. In shared code, check parent != null before creating directories or temporary files. Also ensure rows is streamed incrementally; if it holds the entire report in memory, the write path remains bounded by the input data.

## 13. Closing resources and handling errors

Streams are tied to file descriptors or operating system resources. Forgetting to close a stream can cause the application to hold file descriptors too long, fail to flush buffers, and prevent files from being renamed or deleted on some platforms.

Use try-with-resources:

~~~java
try (InputStream input = Files.newInputStream(source)) {
    // Read data.
}
~~~

If both a reader and a writer are opened together, declare both in the same try-with-resources statement. Java closes resources in reverse order of declaration. If an exception occurs during processing, any exception thrown during closing is attached as a suppressed exception.

Never catch IOException and ignore it. For data imports, you must know which records were processed and whether the task can resume. For backups, mark incomplete copies as invalid and never publish them as valid backups. For report exports, delete the temporary file on failure and propagate the error to the caller.

## 14. Choosing buffer size and measuring performance

There is no single optimal buffer size for every application. Small buffers reduce per-task memory but can increase read/write call frequency. Large buffers reduce call frequency but consume more heap when many tasks run concurrently.

A practical approach:

1. Start with a moderate size, such as 16 KiB or 64 KiB.
2. Measure processing time, throughput, and heap usage on representative file sizes.
3. Test with a concurrency level close to expected production load.
4. Test on both local drives and actual deployment storage if production uses a network filesystem or mounted volume.
5. Choose a size that meets both throughput targets and memory limits rather than optimizing for a single isolated run.

For large data, total memory also depends on buffer count, record sizes, parsers, queues between pipeline stages, and concurrent task counts. If a producer reads faster than a consumer processes, an unbounded queue can accumulate data and exhaust memory. Use bounded queues or backpressure to keep the pipeline stable.

## 15. Common mistakes

- **Using readAllBytes for files of unbounded size:** can grow the heap proportionally to file size. Use InputStream with a fixed-size buffer.
- **Using readString or collecting Files.lines(...) into a list for very large text files:** holds the entire content or all lines in memory. Read with BufferedReader and process line by line.
- **Ignoring the actual byte count read:** processing the full buffer array instead of buffer[0..count), causing stale trailing bytes from a previous read to be reprocessed or written.
- **Using character streams for binary data:** bytes may be decoded and altered. Use InputStream/OutputStream.
- **Using the default charset:** behavior depends on the runtime environment. Specify UTF-8 or the protocol's charset.
- **Failing to close Files.lines:** leaks file resources. Put the Stream inside try-with-resources.
- **Assuming line-by-line reading always has constant memory:** an enormous single line still produces a huge String. Enforce length limits or use a chunked parser.
- **Assuming one write call handles all data:** with channels and buffers, loop until the buffer is exhausted; with InputStream, handle the actual byte count read.
- **Writing directly to an output file being read by others:** readers may see partial content. Consider temporary files and a publishing step.
- **Treating streaming as a transaction:** mid-stream failures can leave partial output. Use checkpoints, rollback, journals, or temporary files as required.

## 16. Testing streaming processing

To verify that a feature truly bounds memory and processes data accurately, test:

- Empty files, files smaller than the buffer, files equal to the buffer size, and files many times larger than the buffer.
- Files whose trailing bytes do not form a complete record.
- UTF-8 text with Vietnamese diacritics, non-ASCII characters, emoji, and combining characters.
- Text with LF, CRLF, and a final line without a trailing newline.
- Very long lines, malformed records mid-file, and records exceeding size limits.
- Source file deleted, losing read permission, or modified mid-processing.
- Target running out of disk space, lacking write permission, or already existing when using CREATE_NEW.
- Errors occurring midway through copying/exporting; verify resources are closed and partial output is not published as complete.
- Multiple concurrent tasks; verify total memory and queue sizes do not grow without bound.

For binary files, compare source and target checksums after copying. For text, verify record counts, content re-read with the same charset, and invalid-character handling. Checking only that the target file exists is not sufficient to prove data was written accurately.

## Conclusion

Streaming reads and writes allow processing large files without holding the entire content on the heap. Use InputStream/OutputStream for bytes, Reader/Writer for text, buffers to cut I/O overhead, and explicit charsets to preserve content. Process chunk by chunk or record by record, close resources with try-with-resources, bound queues, and define clear error behavior. For critical data, combine streaming with checksums, checkpoints, temporary files, locks, and appropriate synchronization so outputs can be verified and recovered after failures.
