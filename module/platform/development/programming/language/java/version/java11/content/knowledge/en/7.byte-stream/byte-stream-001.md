# InputStream.readNBytes(int) and Limiting the Amount of Data to Read (Java 11)

When reading data from a file, network connection, or any binary source, an application sometimes needs only **a finite number of bytes**. Starting in **Java 11**, `java.io.InputStream` provides:

```java
public byte[] readNBytes(int len) throws IOException
```

This method reads **at most `len` remaining bytes** from the stream and returns a `byte[]` array containing the **exact number of bytes actually read**. It is useful for reading a file header, a small binary message, or limiting the amount of data loaded into memory. However, **limiting the number of bytes read** and **verifying that the source does not exceed a limit** are two different requirements; appropriate logic must be written for each situation.

This lesson belongs to the **Byte stream** group of Java 11. All APIs covered here remain valid on modern JDKs. You can use a **supported and up-to-date JDK** for practice, such as JDK 25 LTS; when the compiler allows, use `javac --release 11` to verify that examples do not depend on APIs added after Java 11.

## 1. Learning Objectives

After this lesson, you will:

1. Understand the contract of `InputStream.readNBytes(int)`: maximum bytes, end of stream, blocking behavior, and exceptions.
2. Distinguish `readNBytes(int)` from `read(byte[])`, `readNBytes(byte[], int, int)`, and `readAllBytes()`.
3. Write programs that read a finite portion from an `InputStream` and handle short-data cases.
4. Distinguish **reading a bounded preview** from **rejecting data exceeding a limit** using the `limit + 1` bytes read technique.
5. Apply memory caps, `try-with-resources`, `IOException` handling, and timeout requirements for slow sources.
6. Recognize that **bytes** differ from **characters**: UTF-8 size limits must be based on actual bytes.
7. Know when to process a stream in chunks instead of collecting all data into a single array.

## 2. Mental Model: A Stream Is a Sequentially Consumed Byte Sequence

`InputStream` represents an **ordered stream of bytes**. Each successful read consumes a portion of the data and advances the read position forward. The source can be a file, memory, a socket connection, or decompression output.

Suppose the stream contains five ASCII bytes:

```text
Initial source: A B C D E
                ^
                read position

readNBytes(2)  -> [A, B]
Remaining:          C D E
                    ^

readNBytes(10) -> [C, D, E]
Remaining:            (EOF)

readNBytes(1)  -> [] (empty array)
```

In this scenario:

- The first call requests 2 bytes and receives exactly 2 bytes.
- The second call requests 10 bytes, but only 3 bytes remain before **end of stream (EOF)**, so it returns an array of length 3.
- The third call at EOF returns an empty array; **no** dummy bytes or `-1` markers are inserted into the array.

A stream does not necessarily know its total byte count in advance or how long it will take to end. You must not assume that "a single `read` call will return all requested data" when working with streams in general.

### Exact Contract of `readNBytes(int len)`

| Condition | Result |
| --- | --- |
| `len > 0` and sufficient data exists | Attempts to read up to `len` bytes, then returns an array of `len` elements |
| `len > 0` but EOF occurs early | Returns an array containing **fewer than `len` bytes** |
| `len == 0` | Returns `new byte[0]` by value, **consumes no bytes** |
| Stream is already at EOF | Returns an empty array on subsequent read requests |
| `len < 0` | Throws `IllegalArgumentException` |
| I/O error during reading | Throws `IOException`; the stream may have been partially consumed |
| Insufficient memory to allocate | May throw `OutOfMemoryError` |
| Source lacks enough bytes and has not signaled EOF | May **block** until enough bytes, EOF, or an error occurs |

**Note:** `readNBytes(int)` **does not close the stream**. Code that creates or owns the stream typically needs `try-with-resources` to close it. If a caller-managed stream is passed into a utility method, it must be clearly agreed which party is responsible for `close()`.

## 3. Example 1 — Partial Reads, Recognizing EOF, and Length 0

Create the file **`ReadNBytesDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class ReadNBytesDemo {
    public static void main(String[] args) throws IOException {
        byte[] source = "ABCDE".getBytes(StandardCharsets.US_ASCII);

        try (InputStream in = new ByteArrayInputStream(source)) {
            byte[] first = in.readNBytes(2);
            byte[] second = in.readNBytes(10);
            byte[] atEnd = in.readNBytes(1);
            byte[] zero = in.readNBytes(0);

            System.out.println("First: " +
                    new String(first, StandardCharsets.US_ASCII));
            System.out.println("Second: " +
                    new String(second, StandardCharsets.US_ASCII));
            System.out.println("At EOF length: " + atEnd.length);
            System.out.println("Zero request length: " + zero.length);
        }

        try (InputStream in = new ByteArrayInputStream(source)) {
            try {
                in.readNBytes(-1);
            } catch (IllegalArgumentException expected) {
                System.out.println("Negative length rejected");
            }
        }
    }
}
```

Open a terminal in the directory containing the file. Use a JDK that supports compiling for target Java 11:

```sh
javac --release 11 -encoding UTF-8 ReadNBytesDemo.java
java ReadNBytesDemo
```

**Exact expected stdout:**

```text
First: AB
Second: CDE
At EOF length: 0
Zero request length: 0
Negative length rejected
```

**Key points to understand:**

1. `"ABCDE"` is converted into **5 ASCII bytes**, independent of the machine's default encoding.
2. `first.length == 2` because the full requested amount was read.
3. `second.length == 3` because after the first read, only three bytes remained before EOF.
4. `readNBytes(1)` at EOF returns an empty array.
5. `readNBytes(0)` also returns an empty array but **does not read any bytes**; simply observing an empty array from a `len == 0` call cannot tell you that the stream is exhausted.
6. Calling with a negative length causes `IllegalArgumentException`. This differs from `IOException` caused by a failing read source.
7. `try-with-resources` closes the stream after the block, even if an exception occurs.

In this example, `ByteArrayInputStream` provides fixed data so the output can be verified accurately; on a file or socket, the API principles remain the same, though read timing and I/O errors depend on the source.

## 4. Comparing Commonly Used Byte-Reading APIs

| API | Return value | Key points to remember | Use when |
| --- | --- | --- | --- |
| `read()` | `int`: byte `0..255` or `-1` at EOF | Reads only one byte per call | Reading markers or simple protocols |
| `read(byte[])` | `int`: bytes read or `-1` at EOF | May return fewer bytes than buffer size even before EOF | Reading in chunks and writing incrementally elsewhere |
| `read(byte[], off, len)` | `int`: bytes read or `-1` at EOF | Controls offset and the buffer slice used | Read loops with a reusable buffer |
| **`readNBytes(int len)`** | **`byte[]`**, length `0..len` | Attempts to read up to `len` bytes or EOF; **since Java 11** | You want at most N bytes in a new array |
| `readNBytes(byte[], off, len)` | `int`: bytes read `0..len` | Writes into caller's buffer, tries for `len` bytes or EOF; since Java 9 | Reading fixed records while reusing a buffer |
| `readAllBytes()` | `byte[]` containing all remaining bytes | No application-level cap; be cautious with large/untrusted sources | Small sources of known, controlled size |
| `transferTo(OutputStream)` | `long`: number of bytes transferred | Transfers all data to output; does not impose a limit automatically | Copying streams when source/destination are controlled |

`readNBytes(int)` was introduced in Java 11; `readNBytes(byte[], int, int)` and `readAllBytes()` appeared in Java 9 and **remain current APIs**. Knowing which version introduced each helps set `--release 11` accurately and avoids thinking of them as new methods replacing every way of reading.

### Why can `read(byte[])` return fewer bytes than requested?

`read(byte[])` usually only guarantees that some data is read (or EOF/error), not that the buffer is filled. A network source may deliver small chunks at a time. Conversely, `readNBytes(len)` attempts to read the full `len` bytes or wait until EOF. Therefore, an **array shorter than `len`** returned after `readNBytes(len)` completes normally indicates that **EOF was encountered before reading enough bytes**, whereas a single short `read(byte[])` does not prove EOF.

In return, `readNBytes(len)` may **wait longer** on an open socket where data arrives slowly. Limiting the byte count does not imply limiting the wait time.

### Overload Using Caller's Buffer

Standalone example program **`BufferReadDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;

public class BufferReadDemo {
    public static void main(String[] args) throws IOException {
        byte[] destination = new byte[5];

        try (InputStream in = new ByteArrayInputStream(
                new byte[] {10, 20})) {
            int count = in.readNBytes(destination, 1, 3);

            System.out.println("Count: " + count);
            System.out.println("Buffer: " +
                    Arrays.toString(destination));
            System.out.println("At EOF count: " +
                    in.readNBytes(destination, 0, 1));
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 BufferReadDemo.java
java BufferReadDemo
```

**Exact stdout:**

```text
Count: 2
Buffer: [0, 10, 20, 0, 0]
At EOF count: 0
```

Here, `readNBytes(destination, 1, 3)` modifies only the buffer region starting at **offset 1**. It attempts to read up to 3 bytes, but the source only has 2, so it returns `2`. The two written elements are `destination[1]` and `destination[2]`, while unused slots keep their initial value `0`.

**Important difference:** the `byte[]` overload returns the **number of bytes read** (`int`), whereas `readNBytes(int)` directly returns a **new byte array**.

## 5. Two Different Requirements: Previewing N Bytes vs. Rejecting Sources Exceeding N Bytes

This is the most common source of confusion when building APIs that receive payloads, upload files, or process user-submitted data.

### Requirement A: Only Need the First N Bytes

```java
byte[] preview = input.readNBytes(4096);
```

This is an **illustrative snippet inside a method** that already has an `InputStream input` variable and `IOException` handling. It returns at most 4096 remaining bytes, suitable for grabbing the beginning of the data.

If `preview.length == 4096`, we **do not know** whether the stream ended at byte 4096 or has millions more bytes following. The API simply stops once the requested count is reached without checking whether another byte exists.

**Do not** conclude that "the file is valid because `readNBytes(4096)` returned exactly 4096 bytes"; that only limits what was fetched, not the source size.

### Requirement B: Accept the Entire Payload Only Up to N Bytes

Read **N + 1 bytes**. When calling `readNBytes(N + 1)`:

- Returns an array **of length at most N**: the stream reached EOF within the allowed limit; the entire content can be accepted.
- Returns an array **of length N + 1**: the source definitely has at least one byte exceeding the cap; it must be rejected.

```text
maxBytes = 4

Input: A B C D       -> readNBytes(5) returns 4 bytes -> accept
Input: A B           -> readNBytes(5) returns 2 bytes -> accept
Input: A B C D E     -> readNBytes(5) returns 5 bytes -> reject
Input: A B C D E F G -> readNBytes(5) returns 5 bytes -> reject
```

**Why add exactly 1?** If you only read N bytes, receiving N does not prove the stream has ended. One byte over the threshold is sufficient proof to reject; there is no need to download the rest.

When using `N + 1`, ensure no integer overflow occurs: `N` cannot be `Integer.MAX_VALUE`. In real systems, set a **finite and reasonable configurable cap**, typically much smaller than that limit, while keeping memory under control.

## 6. Example 2 — Function Checking That Payload Does Not Exceed a Limit

This is a standalone program illustrating a common algorithm for small inputs, such as a message up to 1 MiB. The 1 MiB limit is **only an example policy in this lesson**, not a general Java limit.

Create the file **`BoundedReadDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public class BoundedReadDemo {
    private static final int HARD_LIMIT = 1024 * 1024;

    static byte[] readAtMost(InputStream in, int maxBytes)
            throws IOException {
        Objects.requireNonNull(in, "in");

        if (maxBytes < 0 || maxBytes > HARD_LIMIT) {
            throw new IllegalArgumentException(
                    "maxBytes outside permitted range");
        }

        byte[] data = in.readNBytes(maxBytes + 1);

        if (data.length > maxBytes) {
            throw new IllegalArgumentException(
                    "Input exceeds maxBytes");
        }

        return data;
    }

    private static void check(String label, byte[] source,
                              int maxBytes) throws IOException {
        try (InputStream in = new ByteArrayInputStream(source)) {
            try {
                byte[] data = readAtMost(in, maxBytes);
                System.out.println(label + ": accepted "
                        + data.length + " bytes");
            } catch (IllegalArgumentException rejected) {
                System.out.println(label + ": rejected");
            }
        }
    }

    public static void main(String[] args) throws IOException {
        check("Exactly four",
                "ABCD".getBytes(StandardCharsets.US_ASCII), 4);
        check("Two",
                "AB".getBytes(StandardCharsets.US_ASCII), 4);
        check("Oversized",
                "ABCDE".getBytes(StandardCharsets.US_ASCII), 4);
        check("Empty", new byte[0], 0);
        check("UTF-8 accent",
                "é".getBytes(StandardCharsets.UTF_8), 1);
    }
}
```

Compile and run:

```sh
javac --release 11 -encoding UTF-8 BoundedReadDemo.java
java BoundedReadDemo
```

**Exact stdout:**

```text
Exactly four: accepted 4 bytes
Two: accepted 2 bytes
Oversized: rejected
Empty: accepted 0 bytes
UTF-8 accent: rejected
```

**Explanation:**

1. `HARD_LIMIT` caps the allowed allocation per **application policy**; the code rejects negative `maxBytes` or values greater than 1 MiB **before reading**.
2. `readNBytes(maxBytes + 1)` guarantees the returned array has **no more than N + 1 bytes**. For valid N, the expression `N + 1` also cannot overflow `int`.
3. When the returned array is longer than `maxBytes`, the input exceeded the limit; the code throws an exception that can be turned into an error response for the sender.
4. When the array has at most `maxBytes` bytes, the call reached EOF and returned the **complete remaining data** within the allowed range.
5. `maxBytes == 0` is meaningful: only an empty stream is accepted. The method reads **one byte to verify**, which is completely different from `readNBytes(0)`.
6. The character `é` in UTF-8 consists of **2 bytes**, so it is rejected when the limit is **1 byte**. This is a byte-size check, not a character count.
7. `readAtMost` **does not close `in` itself**; the owner of the stream uses `try-with-resources` to close it afterward.

**Limitation of this solution:** if an externally controlled source keeps the connection open and sends fewer than `maxBytes + 1` bytes, the read call may wait for EOF or further data. To protect network endpoints, add a **read timeout, overall deadline, or cancellation mechanism appropriate to the connection library**. Size limits **do not automatically provide timeouts**.

### Checking Within Limit Differs from Truncating Data

There are two different business policies:

- **Preview/truncate:** take only the first N bytes; a source longer than N may be acceptable.
- **Reject oversize:** the entire data must not exceed N; use `N + 1` to detect at least one excess byte.

Do not substitute a "reject" policy with "truncate" without authorization: if the data is a configuration file, JSON, signed payload, financial record, or integrity-sensitive content, silently dropping the tail can turn original data into different data.

## 7. Example 3 — Reading the First Few Bytes from a Real File

An `InputStream` can be obtained from `Files.newInputStream(Path)`. After reading N bytes, the remaining bytes can still be read sequentially from the **same stream**.

Create the file **`FilePrefixDemo.java`**:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class FilePrefixDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("read-nbytes-", ".bin");

        try {
            Files.write(file, new byte[] {10, 20, 30, 40});

            try (InputStream in = Files.newInputStream(file)) {
                byte[] firstThree = in.readNBytes(3);

                System.out.println("Prefix: " +
                        Arrays.toString(firstThree));
                System.out.println("Next byte: " + in.read());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 FilePrefixDemo.java
java FilePrefixDemo
```

**Exact stdout:**

```text
Prefix: [10, 20, 30]
Next byte: 40
```

This example shows:

- `Files.write` creates a 4-byte binary file so testing does not depend on a pre-prepared file.
- `in.readNBytes(3)` reads only the first three bytes.
- `in.read()` immediately afterward reads the fourth byte as integer value `40` (in the range `0..255`); at EOF, `read()` returns `-1`.
- `try-with-resources` closes the input stream, while `finally` deletes the temporary file even if an error occurs.
- If a real file can be concurrently modified by another actor, its size or contents may change between checks; checking `Files.size(file)` before reading is only a **hint**, not a replacement for actual checks while reading.

In real projects, the input is usually a `Path` chosen according to access permissions and business requirements; path validation is a separate responsibility of the application.

## 8. Bytes Differ from Characters: Do Not Cut in the Middle of an Encoded Sequence

`InputStream` operates on **bytes**, without inherent understanding of Unicode or UTF-8. For text data:

```java
byte[] raw = "é".getBytes(StandardCharsets.UTF_8);
System.out.println(raw.length); // 2
```

This is an **illustrative snippet inside a method**, requiring `import java.nio.charset.StandardCharsets;`.

A single Unicode character can require multiple bytes in UTF-8. If you call `readNBytes(1)` on the two UTF-8 bytes representing `é`, you receive only **half of the encoded sequence**, which is insufficient to decode back to the original character. Using `new String(truncated, StandardCharsets.UTF_8)` is also not a way to validate text: the default decoder may **replace invalid bytes with a replacement character**.

**The right approach depends on your goal:**

- If the goal is **limiting payload size**, check the byte count on the stream against the cap first, then decode the text.
- If the goal is **reading exactly N characters**, use character-processing APIs and appropriate Unicode rules; character count does not equal byte count, and code points do not equal grapheme clusters.
- If the goal is **previewing N bytes**, clearly note that the preview may end mid-UTF-8 character. Do not treat this preview as complete text.
- If strict UTF-8 validation is required, use a `CharsetDecoder` configured with `CodingErrorAction.REPORT` after receiving all bytes, rather than silently replacing malformed data by default.

Example snippet **inside a method that has `byte[] bytes`** to report an error on invalid UTF-8 data:

```java
String text = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
```

This snippet requires importing `java.nio.ByteBuffer`, `java.nio.charset.StandardCharsets`, and `java.nio.charset.CodingErrorAction`, as well as handling or declaring `CharacterCodingException`. This is an **illustrative snippet**, not a standalone program. You must separate the two steps: **checking the byte count** and **validating text encoding**.

## 9. Memory, I/O, and Resource Safety

### A Read Limit Does Not Mean the Source Is "Completely Safe"

`readNBytes(len)` returns at most `len` bytes, yet it still must **allocate memory corresponding to the data read**. If code allows users to specify an arbitrarily large `len`, a single request can consume memory beyond budget or even cause `OutOfMemoryError`. Never pass `Integer.MAX_VALUE` or a huge value without a resource policy. Choose a cap suited to the endpoint and actual memory budget.

When using `readNBytes(limit + 1)` to reject oversized sources, it stops reading **as soon as the excess byte is seen**; it does not need to read the entire source to decide. However, the application must **close or handle the remaining stream according to the protocol**; do not assume every socket or HTTP body can be left intact for connection reuse after intentionally aborting a read.

### Do Not Use `available()` as Total Content Size

`InputStream.available()` only provides an **estimate of bytes that can be read immediately without blocking**, with no guarantee that it represents total remaining bytes or complete data size. On a network stream, `available() == 0` can occur even while the connection is open and more data is arriving later.

Therefore, idioms like:

```java
byte[] data = new byte[in.available()];
in.read(data);
```

are **examples of incorrect practice** if the goal is reading an entire arbitrary stream: the buffer may be smaller or larger than expected, and a single `read` may not fill the buffer. Follow the API contracts: `readNBytes` for finite caps, or a buffered loop when streaming.

### Timeouts and I/O Errors

`readNBytes(len)` **may block** until enough bytes arrive, EOF is reached, or an error occurs. For sockets/requests, configure a **read timeout or overall deadline** at the appropriate connection/protocol layer depending on your server and library. Passing `len = 1024` does not mean the method will finish within a fixed time.

If an `IOException` occurs after reading some bytes, the stream's state may have changed. Do not assume you can retry with the same parameters and receive the old data. APIs recommend closing the stream promptly after an I/O error unless the protocol and implementation define clear recovery semantics.

### Decompressed Data Cases

A small compressed payload can decompress into a very large amount of data. When limiting the size of **decompressed content**, apply the cap **to the decompressed byte stream**, not just the initial compressed file. You should also limit compression ratios, CPU time, and created resources if uncontrolled decompression is a risk.

## 10. When Data Is Large: Read in Chunks and Track Total Bytes

If the payload is not small, **there is no need to collect it all into one `byte[]` array**. Instead, call `read(byte[])` repeatedly and track the accumulated byte count. The example below is an **illustrative method** copying data from `InputStream in` to `OutputStream out`, with an input size cap:

```java
static long copyWithLimit(InputStream in, OutputStream out,
                          long maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes < 0");
    }

    byte[] buffer = new byte[8192];
    long total = 0;

    int count;
    while ((count = in.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Input too large");
        }
        out.write(buffer, 0, count);
        total += count;
    }
    return total;
}
```

This method requires importing `java.io.InputStream`, `java.io.OutputStream`, and `java.io.IOException`; it is called from code managing the lifecycle of both streams. **This is not a standalone class** because it has no `main`.

How it works:

1. Fixed 8192-byte buffer, so buffer memory does not grow with total data size.
2. Each `read(buffer)` returns the actual bytes received or `-1` at EOF. Write exactly `count` bytes with `out.write(buffer, 0, count)`.
3. Checking `count > maxBytes - total` before incrementing the counter prevents exceeding the cap. As long as `total` stays within `0..maxBytes`, `maxBytes - total` is non-negative.
4. When an oversized source is detected, the method may have already written **earlier partial data** to `out`. If the destination is a file or transaction requiring **all-or-nothing**, use a temporary/staging area and commit only after verifying the entire payload.
5. For huge data, also add timeouts, destination resource checks, I/O error handling, and temporary data cleanup policies.

`readNBytes(int)` fits when you want **a small, clearly bounded byte array**. A chunked loop fits when you want to **process or copy many bytes without holding everything in RAM**. These two techniques complement each other.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `readAllBytes()` on untrusted input | Can exhaust memory or wait indefinitely for EOF | Enforce a policy limit; consider `readNBytes(limit + 1)` or chunked processing |
| Believing `readNBytes(limit)` verifies file does not exceed limit | Reading `limit` bytes does not prove EOF | Read one extra byte with `limit + 1` if rejecting oversized sources |
| Not checking `data.length` | Mistakes truncated data for complete data on early EOF | For protocols requiring exact N bytes, verify `data.length == N` |
| Confusing `read(byte[])` with `readNBytes(int)` | A single `read` can return short even before EOF | Use `readNBytes` or loop until enough bytes are read |
| Treating empty array from `readNBytes(0)` as proof of EOF | Reads zero bytes, so cannot conclude EOF | Check with a positive read request when testing for remaining data |
| Using `available()` to size the full buffer | This estimate is not the total stream size | Rely on application-defined caps and actual read results |
| Not bounding the `len` parameter | Attackers/callers could trigger huge array allocations beyond RAM budget | Validate the value before reading; account for concurrent requests |
| Slicing bytes and immediately decoding UTF-8 | Can cut mid-character or produce replacement text | Validate payload size and decode after receiving complete content |
| Forgetting `close()` | Leaks file handles/connections/resources | Use `try-with-resources` where the stream is owned |
| Setting byte limits without timeouts | Slow connections can hold tasks waiting indefinitely | Set timeouts/deadlines at the appropriate network layer |
| Retrying the same stream after `IOException` | Can repeat or miss bytes since stream was partially consumed | Close and handle per I/O policy; only retry when reopening the source |
| Using `limit + 1` when `limit == Integer.MAX_VALUE` | Integer overflow making the argument negative | Enforce a small, reasonable `HARD_LIMIT` before adding |
| Applying compressed file limit to decompressed data | Misses decompression bomb expansion | Enforce the limit on the decompressed data stream |

## 12. Self-Check Exercises

**Exercise 1 — Predict byte counts.** Given a stream containing `"HELLO"`, call `readNBytes(2)`, `readNBytes(2)`, `readNBytes(2)`, `readNBytes(2)` in sequence. The results are `"HE"`, `"LL"`, `"O"`, and an empty array. Explain when EOF is detected.

**Exercise 2 — Reading a fixed-length record.** Write a function requiring the exact first 4 bytes of a record. Use `byte[] magic = in.readNBytes(4)` and check `magic.length == 4`. If fewer bytes are read, throw `EOFException` with a meaningful message; do not continue processing a truncated record.

**Exercise 3 — Max size policy.** Run `BoundedReadDemo.java`. Change the limit `4` to `3` and predict which inputs are rejected. Test the limit `0` case with a non-empty stream. Explain why you must read `N + 1`.

**Exercise 4 — Distinguishing bytes from characters.** Use `"é"` and an emoji in UTF-8. Print `text.length()`, `text.codePointCount(0, text.length())`, and `text.getBytes(StandardCharsets.UTF_8).length`; explain why the three numbers can differ.

**Exercise 5 — Describe an upload endpoint.** Outline how to cap payload size, set timeouts, close streams, handle oversize errors, cap decompressed data (if applicable), and validate data before committing a file write. Distinguish "preview" from "accept entire payload".

### Completion Checklist

- [ ] Know that `InputStream.readNBytes(int)` exists since Java 11 and **returns a `byte[]` of length at most `len`**.
- [ ] Accurately predict behavior when `len == 0`, `len < 0`, and EOF arrives early.
- [ ] Distinguish `read(byte[])` from `readNBytes`, and the buffer-accepting overload.
- [ ] Understand that `readNBytes(N)` **does not** prove the source is at most N bytes long.
- [ ] Able to write an oversize check using `readNBytes(N + 1)` with a safe, finite N.
- [ ] Do not use `available()` as content length and do not assume `readAllBytes()` is safe by default.
- [ ] Use `try-with-resources`, handle `IOException`, and apply timeouts appropriate to the data source.
- [ ] Choose chunked processing when the task does not require holding the entire payload in memory.

## 13. Official References

1. [Java SE 11 — InputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html): contracts of `readNBytes(int)` (Since 11), `readNBytes(byte[], int, int)`, `readAllBytes()`, `read(byte[])`, `available()`, and `transferTo`.
2. [Java SE 25 — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html): confirms these byte stream APIs remain present in newer LTS JDKs.
3. [Java SE 11 — ByteArrayInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/ByteArrayInputStream.html): in-memory stream used for environment-independent testing.
4. [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `Files.newInputStream` and creating/writing/deleting sample files.
5. [Java SE 11 — StandardCharsets](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html): ASCII and UTF-8 charsets used in the examples.

**Principle to apply:** `readNBytes(int)` is a clear way to **read at most N bytes into an array**. To **reject any entire source exceeding N bytes**, check **N + 1** within allowed resource limits. Combine memory limits with timeouts, stream management, and byte/encoding checks to avoid confusing "bounded read" with "safe data validation".
