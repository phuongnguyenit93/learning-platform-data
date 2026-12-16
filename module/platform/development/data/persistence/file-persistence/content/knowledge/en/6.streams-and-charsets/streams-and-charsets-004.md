# Handling Short Reads and End-of-Stream Markers

## Lesson Objectives

When reading data from a file in Java, an application must never assume that a single read call will return the full number of bytes or characters requested. A single read may return only part of the data. When no more data remains to be read, the API typically signals the end of stream (EOF). Both behaviors must be handled correctly to avoid dropping records, parsing incomplete data, or mistaking a truncated file for a valid one.

In the DATA_PERSISTENCE_FILE_PERSISTENCE module, input streams are commonly used to load records, read journals, recover state, or verify stored data. Detecting EOF must align with the record format and the data's commit point. EOF only indicates that the stream has no more bytes or characters to return; it does not prove that the last record is complete.

The Java examples in this lesson use Java 11 or later.

This lesson focuses on:

- The meaning of return values from Java read APIs.
- Why partial reads in a single call are normal behavior.
- How to read a complete header, payload, or fixed-length record.
- How to distinguish a clean EOF from a truncated record.
- How to read text, lines, and UTF-8 across buffer boundaries.
- How to recover logs or files when a process stops mid-write.
- How to test short-read and EOF scenarios.

## 1. Data streams and EOF

A **Stream** represents a sequence of data read or written sequentially. For files, data is typically read from the first byte to the last byte. A stream can deliver data incrementally; the application reads progressively until it encounters EOF or finishes its business requirement.

In Java, two common API groups are:

| API | Read unit | End marker |
|---|---|---|
| InputStream | Byte | Value -1 |
| Reader | Character | Value -1 |
| ReadableByteChannel / FileChannel | Bytes via ByteBuffer | Value -1 |
| BufferedReader.readLine() | One line of text | null when no lines remain |

EOF is not a special character stored inside every file. For InputStream and Reader, EOF is the return value of the read method. For regular files, it occurs when the read position reaches the end of the currently available data.

An empty file can return EOF on the very first read. A non-empty file returns its bytes or characters first, and then returns EOF. Never use a 0 byte or NUL character as a substitute for EOF: both can be valid data in some formats.

### Stream-level EOF vs. record completion point

Distinguish between two concepts:

- **Stream EOF:** no more data remains to be read from the current source.
- **Record boundary:** the point at which the data format defines a record as complete.

If a file holds a single JSON document, EOF can mark the end of the document once the parser verifies valid structure. If a file holds a sequence of records, EOF is only valid when it occurs right at the boundary between two records. If EOF occurs in the middle of a header or payload, that record is incomplete.

## 2. A single read may return less data than requested

Suppose an application needs to read 100 bytes. It calls InputStream.read(buffer, 0, 100). The result could be 12, 40, or 100 bytes. The return value indicates the number of bytes actually read in that invocation.

Never assume the returned byte count always equals the requested count. A stream can split data into multiple parts due to buffering, the operating system, the device, or how the data source supplies bytes.

Basic InputStream contract when the requested length is greater than 0:

- Returns the number of bytes read, from 1 up to the requested length.
- Returns -1 if EOF was reached before any bytes could be read.
- If the requested length is 0, the method returns 0.

Reader follows the same rule, counting characters instead of bytes.

### Incorrect read example

~~~java
byte[] header = new byte[8];

int count = input.read(header);

if (count != 8) {
    throw new IOException("Failed to read complete header");
}
~~~

The code above may fail even when the source still has data. If the read returns only 3 bytes, the application must continue reading the remaining 5 bytes. Only when the stream actually ends before 8 bytes are available can you conclude the header is missing bytes.

### Reading in a loop

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;

static void readFully(InputStream input, byte[] target)
        throws IOException {
    int offset = 0;

    while (offset < target.length) {
        int count = input.read(target, offset, target.length - offset);

        if (count == -1) {
            throw new EOFException("Source ended before enough data was read");
        }

        offset += count;
    }
}
~~~

The loop resumes from the offset already read. Once enough bytes are read, offset equals the array length. If EOF occurs earlier, the method throws EOFException to signal incomplete data.

In practice, you can use DataInputStream.readFully or InputStream.readNBytes depending on the Java version and desired error handling. Regardless of which API you use, the application must still verify that the received byte count matches the record length.

## 3. Read APIs and how to interpret return values

### InputStream.read()

This method reads one byte and returns an integer from 0 to 255. It returns -1 on EOF. Using int allows distinguishing all 256 byte values from -1.

~~~java
int value;

while ((value = input.read()) != -1) {
    int unsignedByte = value;
    // Process unsignedByte.
}
~~~

Do not cast to byte before checking for EOF. Converting -1 to byte makes it indistinguishable from a data byte whose highest bit is 1.

### InputStream.read(byte[], off, len)

This method reads up to len bytes into the array starting at offset off. The return value is the number of bytes read, or -1 if EOF was reached before any byte was read.

~~~java
byte[] buffer = new byte[4096];
int count;

while ((count = input.read(buffer, 0, buffer.length)) != -1) {
    process(buffer, 0, count);
}
~~~

The process function must handle only count bytes. Do not process the full buffer.length when a read delivers only partial data, because the remainder may contain stale values or uninitialized slots.

### InputStream.readNBytes()

Since Java 9, readNBytes can read up to the requested number of bytes and return an array containing the bytes actually received. If EOF arrives early, the returned array is shorter.

~~~java
byte[] payload = input.readNBytes(expectedLength);

if (payload.length != expectedLength) {
    throw new EOFException("Payload was truncated");
}
~~~

This method is convenient when you need an array sized exactly to the received data. For large payloads or sizes controlled by untrusted input, validate expectedLength against a cap before allocating memory.

### DataInputStream.readFully()

DataInputStream provides readFully to read the exact requested number of bytes. If EOF arrives before enough bytes are read, the method throws EOFException.

~~~java
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;

static byte[] readPayload(DataInputStream input, int length)
        throws IOException {
    if (length < 0 || length > 4 * 1024 * 1024) {
        throw new IOException("Invalid payload length");
    }

    byte[] payload = new byte[length];
    input.readFully(payload);
    return payload;
}
~~~

The 4 MiB limit in the example is an illustrative policy. Applications should choose limits based on maximum record size, memory budget, and business requirements.

### Reader.read()

Reader returns a char value widened to int, or -1 on EOF. When reading one character at a time, keep the result in an int until after checking the end marker.

~~~java
int character;

while ((character = reader.read()) != -1) {
    char value = (char) character;
    // Process value.
}
~~~

### Reader.read(char[], off, len)

The return value is the number of characters actually read or -1 on EOF. Just like with byte reads, process only the actual character count received.

~~~java
char[] buffer = new char[2048];
int count;

while ((count = reader.read(buffer, 0, buffer.length)) != -1) {
    processCharacters(buffer, 0, count);
}
~~~

## 4. Distinguishing clean EOF from truncated data

This is the most critical distinction when reading persistent data.

Suppose a binary record has the layout:

~~~text
+------------------+-------------------+------------------+
| Length (4 bytes) | Payload (N bytes) | Checksum (4 bytes)|
+------------------+-------------------+------------------+
~~~

If EOF occurs before reading the first byte of a new header, the stream ended cleanly at a record boundary. If part of a header was read and then EOF occurred, the header is truncated. If the header is complete but the payload is short, the record is truncated. If the payload is complete but the checksum is short, the record is also incomplete.

| Position where EOF occurs | Interpretation |
|---|---|
| Before the first byte of a new header | Clean EOF between two records |
| Mid-header | Truncated header |
| After header, mid-payload | Truncated payload |
| After payload, mid-checksum | Truncated integrity check |
| After an entire valid record | Clean EOF after a complete record |

Do not catch every EOFException and return null. Doing so can turn a partially written record into a "no more data" case, causing the application to ignore the error and accept an incomplete state.

### Why not use readInt() to detect a clean EOF?

DataInputStream.readInt() reads four bytes. If EOF occurs before four bytes are available, it throws EOFException. That exception does not tell the caller whether EOF happened before the first byte or after reading part of the header.

To distinguish the two cases, read the first byte separately:

1. Call read() to read the first byte of the header.
2. If the result is -1, return the status indicating no more records.
3. If the first byte is present, use readFully to read the remaining header bytes.
4. If the remaining bytes are incomplete, let EOFException propagate to report a truncated record.

## 5. Reading length-prefixed records with checksums

The following example uses a 4-byte big-endian header representing payload length, followed by the payload and a 4-byte CRC32 checksum. Null is returned only when EOF occurs before the first byte of the header.

~~~java
import java.io.DataInputStream;
import java.io.IOException;
import java.util.zip.CRC32;

static final int MAX_RECORD_BYTES = 4 * 1024 * 1024;

static byte[] readFrame(DataInputStream input) throws IOException {
    int first = input.read();

    if (first == -1) {
        return null; // Clean EOF between two records.
    }

    byte[] header = new byte[4];
    header[0] = (byte) first;

    // If the header is incomplete, readFully throws EOFException.
    input.readFully(header, 1, 3);

    int length =
        ((header[0] & 0xff) << 24)
        | ((header[1] & 0xff) << 16)
        | ((header[2] & 0xff) << 8)
        | (header[3] & 0xff);

    if (length < 0 || length > MAX_RECORD_BYTES) {
        throw new IOException("Invalid record length: " + length);
    }

    byte[] payload = new byte[length];
    input.readFully(payload);

    byte[] checksumBytes = new byte[4];
    input.readFully(checksumBytes);

    long expectedChecksum =
        ((long) (checksumBytes[0] & 0xff) << 24)
        | ((long) (checksumBytes[1] & 0xff) << 16)
        | ((long) (checksumBytes[2] & 0xff) << 8)
        | (long) (checksumBytes[3] & 0xff);

    CRC32 crc = new CRC32();
    crc.update(payload, 0, payload.length);

    if (crc.getValue() != expectedChecksum) {
        throw new IOException("Record checksum mismatch");
    }

    return payload;
}
~~~

The caller can read records sequentially:

~~~java
byte[] frame;

while ((frame = readFrame(input)) != null) {
    processRecord(frame);
}
~~~

This example uses CRC32 to detect accidental data corruption; CRC is not an authentication mechanism against intentional tampering. If source authentication is needed, use a MAC or digital signature appropriate to the application's security model.

Real-world formats must clearly specify byte order, version, size limits, which bytes the checksum covers, and how invalid records are handled. Never take a length directly from a file and allocate an array without bounds checking.

## 6. EOF and line-oriented text records

For line-oriented data, the newline character usually serves as the record delimiter. JSON Lines is one example: each line holds one JSON object.

~~~text
{"id":"u-001","active":true}
{"id":"u-002","active":false}
{"id":"u-003","active":true}
~~~

BufferedReader.readLine() returns:

- A String if a line was read.
- null if EOF occurs and no characters remain to form a line.

An important detail: if a file ends with content but has no trailing newline character, readLine() still returns that final line. For example:

~~~text
{"id":"u-001"}
{"id":"u-002"}
~~~

If the last byte of the file is the closing brace rather than a newline, readLine() still returns the second line before the next call returns null.

This means "missing trailing newline" does not automatically mean a truncated record. For formats that allow the final line without a newline, the application can accept it if the parser confirms the record is valid. If the format requires every record to end with a newline, the application must verify that condition itself rather than relying on readLine().

### Reading line by line and validating

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void readJsonLines(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;

            if (line.isBlank()) {
                continue; // Only skip blank lines if the format allows it.
            }

            validateJsonRecord(line, lineNumber);
        }
    }
}
~~~

validateJsonRecord represents the application's parser and schema validation step. Do not silently ignore every invalid line and continue without an explicit policy; doing so can mask corrupted data in the middle of a file.

### Limiting line length

A very long line can cause the application to allocate excessive memory. For data that is not completely trusted, enforce a record-length limit. BufferedReader.readLine() does not provide a direct length limit; you can read manually using a buffer and reject lines exceeding the threshold, or use a streaming parser that supports limits.

## 7. Reading UTF-8 across buffer boundaries

A Unicode character can occupy multiple bytes in UTF-8. For example, a Vietnamese character with diacritics is typically encoded as multiple bytes. A single byte read may end in the middle of a character's byte sequence.

Do not construct a new String from each read byte array and concatenate strings if each array might end mid-UTF-8 character:

~~~java
// Unsafe when chunks can split a UTF-8 character.
String part = new String(bytes, StandardCharsets.UTF_8);
~~~

If a chunk ends in the middle of a byte sequence, the decoder in that call may replace the incomplete sequence with a replacement character. When the next chunk supplies the remaining bytes, the application no longer has enough information to reassemble the original character.

### Using InputStreamReader

InputStreamReader maintains decoding state across reads, so it can handle UTF-8 characters spanning buffer boundaries.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void readUtf8Text(Path file) throws IOException {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                Files.newInputStream(file),
                StandardCharsets.UTF_8))) {

        char[] buffer = new char[1024];
        int count;

        while ((count = reader.read(buffer)) != -1) {
            processCharacters(buffer, 0, count);
        }
    }
}
~~~

If the application needs to reject invalid UTF-8 data rather than replacing erroneous characters, configure CharsetDecoder with CodingErrorAction.REPORT.

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(input, decoder))) {
    // Read and validate content.
}
~~~

With a strict decoder, an incomplete UTF-8 byte sequence at the end of the stream triggers an error when the decoder finishes decoding. This detects text data truncated in the middle of a character.

## 8. Charsets and bytes are not synonymous with characters

Files are stored as bytes. A Reader converts bytes to characters according to the selected charset. Therefore, the application must know whether the format uses UTF-8, UTF-16, or another charset; do not rely on the machine's default charset.

Key points to remember:

- Byte length does not equal character count.
- A single Unicode character may consist of multiple code units in a Java String.
- A single UTF-8 code point may span multiple byte reads.
- Line endings may be represented as LF or CRLF depending on the format.
- A BOM may appear at the start of some text files; the application must specify whether to accept or strip it.
- When data is invalid, decide whether to reject, quarantine, or recover according to policy.

For binary records, do not convert bytes to a String unless there is a textual field format. For text records, use an explicit charset and an appropriate parser.

## 9. Do not use available() to check EOF or file size

InputStream.available() returns an estimate of how many bytes can be read without blocking. It is not the total remaining bytes and not a reliable way to check for EOF.

Incorrect example:

~~~java
while (input.available() > 0) {
    int value = input.read();
    process(value);
}
~~~

This code can stop early even when more data remains, especially with stream implementations that do not make all data available immediately.

Read until read() returns -1 or use an API that reads the exact known length.

If reading a regular file and you need its initial size, you can use Files.size(path). However, the size may change if another process is writing to the file. File size also does not replace checking record boundaries and checksums.

## 10. skip() may also skip fewer bytes than requested

InputStream.skip(n) attempts to skip up to n bytes, but may skip fewer. If the format requires skipping an exact byte region, loop until enough bytes are skipped or EOF is reached.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;

static void skipFully(InputStream input, long bytesToSkip)
        throws IOException {
    if (bytesToSkip < 0) {
        throw new IllegalArgumentException("Number of bytes to skip must not be negative");
    }

    long remaining = bytesToSkip;

    while (remaining > 0) {
        long skipped = input.skip(remaining);

        if (skipped > 0) {
            remaining -= skipped;
            continue;
        }

        // Some streams cannot skip even when data remains.
        if (input.read() == -1) {
            throw new EOFException("EOF while skipping data");
        }

        remaining--;
    }
}
~~~

If skip returns 0, the example above reads and discards one byte to ensure the loop makes progress. Use this approach when skipping sequentially; if random access in a file is needed, FileChannel.position() may be more suitable.

## 11. Reading with FileChannel and ByteBuffer

FileChannel reads bytes into a ByteBuffer. The return value is the number of bytes read or -1 at EOF. A single read may not fill the buffer.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readChannelFully(FileChannel channel, ByteBuffer target)
        throws IOException {
    while (target.hasRemaining()) {
        int count = channel.read(target);

        if (count == -1) {
            throw new EOFException("File ended before enough data was read");
        }

        if (count == 0) {
            throw new IOException("Read made no progress");
        }
    }
}
~~~

With a normal FileChannel reading a local file, operations are blocking. If using a non-blocking channel, a 0 return can be a transient state; in that case, avoid busy looping and use a Selector or suitable wait mechanism.

After reading, the ByteBuffer is in write mode with position at the end of the newly read data. To read the bytes out of the buffer, call flip() to switch to read mode:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);
readChannelFully(channel, buffer);

buffer.flip();

while (buffer.hasRemaining()) {
    byte value = buffer.get();
    // Process byte.
}
~~~

If a format requires an exact number of bytes, allocate a buffer of the corresponding size or read each field according to its defined length. If EOF occurs mid-field, report an incomplete record rather than processing a partially filled buffer as complete data.

### Writes can also write less than the full buffer in one call

FileChannel.write(ByteBuffer) may write only part of the buffer. When writing records or temporary files, loop until the buffer is consumed:

~~~java
import java.io.IOException;

while (buffer.hasRemaining()) {
    int written = channel.write(buffer);

    if (written == 0) {
        throw new IOException("Write made no progress");
    }
}
~~~

For critical files, after writing the full content you can call force(true) per durability requirements. Writing the entire buffer only proves that all bytes were passed through the write API; it does not by itself prove the data is durable across power loss.

## 12. Recovering when the last record is truncated

With an append-only log, a process may stop while writing a record. On restart, the application must determine the last validated boundary.

A record might contain:

~~~text
[length][sequence][payload][checksum]
~~~

During scanning:

1. Record the starting offset of the record.
2. Read the complete header bytes.
3. Verify that length is within bounds.
4. Read the complete payload and checksum.
5. Validate the sequence, format, and checksum.
6. Only after all steps succeed, update the last valid offset.

If EOF occurs in the middle of the final header or payload, that may be an incomplete write at the tail of the file. The application can retain a copy for investigation and truncate the incomplete tail according to the defined recovery policy.

If a checksum fails or a record in the middle of the file is invalid, do not automatically treat it as a clean EOF and discard all subsequent data. This could indicate data corruption, an improper overwrite, or a hardware fault. Distinguish an incomplete tail error from an integrity error in a record that already had all its bytes.

### Valid offset illustration

~~~text
| Valid Record 1  | Valid Record 2  | Truncated Record 3 |
0                 ^                 ^
                  lastValidOffset  EOF
~~~

If the format and policy allow recovery by dropping an incomplete tail, lastValidOffset is the boundary where cleanup begins. Before truncating, ensure no other process is currently writing and keep a copy if auditing or incident investigation is required.

### Not every trailing EOF can be automatically ignored

- A truncated JSON document file is usually not a valid document.
- A final JSON Lines line without a trailing newline may still be valid if the parser confirms complete content.
- A binary record with length and checksum must have all fields complete to be accepted.
- A configuration file may need to retain the previous version if the new one fails to parse.
- An append-only log may permit discarding an uncommitted tail under explicit rules.

The data format itself dictates at which positions EOF is valid.

## 13. Combining EOF handling with atomic writes and commit points

For files storing full state, a safe workflow typically follows:

1. Build the complete new content.
2. Write to a temporary file.
3. Verify the number of bytes written.
4. Synchronize data as required.
5. Publish the new file via atomic move if the filesystem supports it.
6. When reading, validate format and content before applying to application state.

If the process stops before publishing, the old primary file remains the active version by design. Leftover temporary files may remain and need cleanup on startup.

With an append-only log, a single write may not write an entire record. Therefore, the format requires length, checksum, or record terminators so the application can detect an incomplete tail. If commit confirmation is needed, explicitly define the commit point and corresponding data synchronization level.

Atomic move, force, and EOF address different concerns:

| Mechanism | Role |
|---|---|
| Read fully | Ensures the application received enough bytes for a field or record |
| EOF | Signals no more data remains in the current stream |
| Length / delimiter | Defines record boundaries |
| Checksum | Detects missing or unexpectedly altered content |
| Atomic move | Publishes a new file as an atomic operation when supported by the platform |
| force(true) | Requests synchronization of file content and metadata within system capabilities |

No single mechanism replaces all the others.

## 14. Managing resources and read errors

Always close streams, readers, and channels after use. Use try-with-resources to avoid leaking file handles:

~~~java
try (var input = Files.newInputStream(path)) {
    // Read and validate data.
}
~~~

When reading persistent data, distinguish error types:

- NoSuchFileException: path does not exist.
- AccessDeniedException: insufficient access permissions.
- EOFException: insufficient bytes for a requested field or record.
- MalformedInputException: text data is invalid according to the charset.
- IOException: other I/O failures.
- Parse or validation error: enough bytes were read, but content violates format or business rules.

Never catch a broad IOException and return empty data. That loses information about the actual error and can cause the application to overwrite good data with a default state.

If reading fails, preserve context about the file, offset or record number being processed, error type, and chosen recovery action. Avoid logging sensitive data.

## 15. Test matrix for short reads and EOF

| Test group | Scenario | Expected result |
|---|---|---|
| Empty file | Open a 0-byte file | Immediate EOF; application follows empty-data rules |
| Partial reads | Stream returns only a few bytes per call | Read-fully loop still receives accurate data |
| Clean EOF | EOF before a new header | Normal end of record list |
| Incomplete header | File ends mid-header | Reports a truncated record |
| Incomplete payload | Valid header, but payload shorter than length | Throws EOFException |
| Incomplete checksum | Full payload, but checksum is short | Does not accept incomplete record |
| Bad checksum | Enough bytes, but checksum mismatch | Reports integrity error |
| Abnormal length | Negative length or exceeds limit | Rejects before allocating memory |
| Final line without newline | Text ends after final line content | Handled per format policy and parse result |
| Split UTF-8 chunk | Character bytes split across two reads | Streaming decoder produces accurate character |
| Invalid UTF-8 | Trailing bytes form an incomplete encoding sequence | REPORT decoder signals an error |
| FileChannel short read | One read does not fill ByteBuffer | Loop continues until full or EOF |
| FileChannel short write | One write does not consume entire buffer | Loop writes until buffer is empty |
| Log recovery | Tail contains an incomplete record | Keeps prior valid records and handles tail per policy |
| Mid-file corruption | Invalid record before EOF | Does not automatically skip and trust subsequent data |

Create test files with exact byte lengths: 0 bytes, one byte shorter than the header, exact header, one byte shorter than payload, missing checksum bytes, and one complete record. For UTF-8, build data with multi-byte characters and use a mock stream that delivers one byte or small groups of bytes per read.

## 16. Processing sequence for a record file

When implementing a reader for a data store, follow this sequence:

1. Open the file with the appropriate API and specify a charset if it is text.
2. Identify the format: single document, delimited lines, fixed-length records, or length-prefixed records.
3. Read the header or delimiter according to the format.
4. Check lengths before allocating memory.
5. Read the full payload using a loop or a readFully API.
6. Verify checksum, version, and structure.
7. Validate business rules before using the data.
8. Consider a record complete only when its entire structure has been read and verified.
9. When EOF occurs, determine whether it falls on a record boundary or mid-record.
10. Route failures to an appropriate recovery workflow rather than silently substituting corrupted data with empty values.

## Design checklist

Before putting a reader into production, verify:

- Does the read API return -1 or null to indicate EOF?
- Can a single read return fewer bytes than requested?
- Are record boundaries defined by length, delimiter, or self-describing structure?
- At which boundaries is EOF considered valid?
- How are truncated headers, payloads, or checksums detected?
- Is maximum length validated before memory allocation?
- Is the charset explicitly specified?
- Should the decoder reject malformed UTF-8 bytes?
- Are line and record size limits enforced?
- Is any code using available() or assuming skip() always skips enough?
- Do append-only files have a procedure to find the last valid offset?
- Is mid-file corruption distinguished from an incomplete tail?
- Are empty files, partial reads, and boundary failures tested?
- Are resources closed using try-with-resources?

## Conclusion

Short reads in a single call are normal stream behavior. An application must keep reading until all field data is received or EOF is reached. EOF only indicates that the current source has no more data; where it occurs determines whether the data is valid or truncated.

For file persistence, design clear record boundaries using lengths, delimiters, or document structure. Read full headers and payloads, bound sizes, verify checksums, and use stateful decoders for UTF-8 text. During recovery, accept only complete records and distinguish an unfinished tail from integrity errors occurring mid-data.

These practices help applications read stored data reliably, detect partial records, and recover controlled state after process failures.
