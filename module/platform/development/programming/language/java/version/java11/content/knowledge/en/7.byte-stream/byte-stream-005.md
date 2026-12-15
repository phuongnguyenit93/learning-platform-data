# InputStream.nullInputStream and Always-Ended Sources in Java 11

**Parent topic:** Byte stream  
**Core competency:** Understand and use `InputStream.nullInputStream()` as a valid, empty byte source immediately at end-of-stream (EOF). Distinguish EOF from a `null` reference, zero-length reads, sources without ready data yet, I/O errors, and stream closing.

`InputStream.nullInputStream()` is a **static** method on `java.io.InputStream`, added in **Java 11** and still useful in modern Java. It returns **a new, open stream object containing no bytes**. Actual data reads from this object immediately hit EOF; there is no waiting for data to appear later. This is an explicit choice for processing paths where an **empty input source** is permitted, especially in tests, pipelines, and APIs accepting `InputStream`.

## 1. Learning Objectives

After this lesson, you can:

1. Explain EOF, `read() == -1`, and how to distinguish an empty stream from a byte of value `0` or a Java `null` reference.
2. Predict the outcomes of `read`, `readNBytes`, `readAllBytes`, `available`, `skip`, `transferTo`, and `mark/reset` on `nullInputStream`.
3. Understand how calling `close()` changes stream usability; write `try-with-resources` code and test errors after closing.
4. Use an immediate-EOF source in optional processing and tests while keeping "no source", "source present but empty", and "failed to open source" distinct.
5. Write byte-reading loops adhering to the `InputStream` contract, without using `available() == 0` as the condition for detecting EOF.
6. Choose between `nullInputStream()`, `ByteArrayInputStream`, `Reader.nullReader()`, and `OutputStream.nullOutputStream()` according to data type and transfer direction.

## 2. What Is EOF and Why Is an Empty Stream Still a Valid Stream?

`InputStream` abstracts **a source of bytes**. A `read()` call returns:

- An integer between **0 and 255**: a byte was read (for instance, a valid `0x00` byte yields `0`).
- **`-1`**: no bytes remain, i.e., **end-of-stream** (EOF).
- Throws `IOException`: the read operation could not complete due to an I/O error or disallowed stream state.

A stream that is empty from the very beginning can be a perfectly **valid data source**, provided the application contract accepts "no data". `InputStream.nullInputStream()` returns such an object. It differs from these cases:

| Case | Meaning | Example behavior |
|---|---|---|
| `InputStream.nullInputStream()` | An existing, open stream with no bytes | `read()` returns `-1` immediately |
| `InputStream` `null` reference | No object to invoke methods on | `stream.read()` throws `NullPointerException` |
| `new ByteArrayInputStream(new byte[0])` | Stream backed by a 0-length byte array | `read()` returns `-1` when open; closing behavior differs |
| Successfully opened 0-byte file | File exists, read source is open, no content | Reading hits EOF |
| Non-existent file or missing permission | Cannot construct a valid source | Opening the file may throw `IOException` or a subclass like `NoSuchFileException` |
| Stream waiting on network/pipe | May have no bytes **right now**, but source has not ended | `read()` may block or behave per source contract |
| Closed stream | Usage lifecycle has ended | Normal read operations may throw `IOException` |

The name `nullInputStream` refers to **a source with no data**, **not Java `null`**. This is a key point to avoid overusing `null` in APIs. When a component accepts an `InputStream`, it can proceed with normal stream handling without adding an `if (in == null)` branch, **if** empty input is valid under business rules.

An immediate-EOF source is also **not** an "unready" source. When it is known no bytes will ever arrive, looping repeatedly to wait for data is a flawed mental model.

## 3. Contract of `InputStream.nullInputStream()`

API declaration:

```java
public static InputStream nullInputStream()
```

The method is on `java.io.InputStream` and available from Java 11 onward. Each call creates **a new stream**, initially in the **open** state; `close()` closes it and calling `close()` again has no additional effect.

While in the **open** state, the table below describes typical behavior:

| Call | Value / state | Explanation |
|---|---|---|
| `in.read()` | `-1` | No first byte |
| `in.read(buffer)`, `buffer.length > 0` | `-1` | EOF on byte read request |
| `in.read(buffer, off, len)`, valid `len > 0` | `-1` | No bytes to provide |
| `in.read(new byte[0])` | `0` | Request to read **0 bytes**, not EOF detection |
| `in.readAllBytes()` | `new byte[0]` by content | Returns an empty byte array |
| `in.readNBytes(5)` | Byte array of length `0` | Requested up to 5 bytes, but no data remains |
| `in.readNBytes(buffer, off, len)` | `0` | Return type is **actual bytes read**, does not use `-1` for EOF |
| `in.available()` | `0` | No bytes immediately available to read |
| `in.skip(10)` | `0L` | No bytes to skip |
| `in.transferTo(out)` | `0L` | No bytes copied; `out` receives no data from this source |
| `in.markSupported()` | `false` | Marking/resetting position is not supported |
| `in.mark(limit)` | No-op | Does not save state |
| `in.reset()` | Throws `IOException` | Reset not supported |
| `in.close()` | Closes stream | Produces no bytes or special EOF event |

**Do not mix up return conventions:** `read()` and `read(buffer)` (with non-empty buffer) use `-1` to signal EOF; `readNBytes(buffer,off,len)` returns **`0`** at EOF; `readAllBytes()` and `readNBytes(int)` return a **0-length array**. These three forms express the same fact ("no bytes"), yet have **different return types and conventions**.

### 3.1 Why Does `read(new byte[0])` Return 0?

A call requesting 0 bytes needs no data, so `read(new byte[0])` can return `0` even if the stream is at EOF. This is an important rule of `read(byte[])` and `read(byte[],off,len)` for `len == 0`. When writing code to check EOF, use a **positive-capacity buffer** and stop on `-1`.

Specifically, do not write `if (in.read(new byte[0]) == 0)` and conclude "stream is empty" or "stream ended": the `0` here stems from **requesting 0 bytes**, not from the source's contents.

### 3.2 After Closing the Stream

For actual data reads like `read()`, after `close()`, `nullInputStream` no longer acts as an open source and throws `IOException`. `available()` and operations requiring data access are likewise documented to fail once closed. `close()` may be called multiple times.

Some zero-length overloads have code paths that validate arguments before accessing stream state and may return 0; **do not use a 0-byte operation to probe whether a stream is closed**. When testing lifecycle, pick a read call that requests data, such as `read()`.

`markSupported()` returns `false`; `mark()` does nothing and `reset()` throws `IOException`. EOF does not mean you can `reset()` to "reread" the source. A **new** call to `InputStream.nullInputStream()` creates a separate object, also empty and initially open.

## 4. Example 1 — Fully Observing an Immediate-EOF Source

Save the following program as **`NullInputStreamDemo.java`**. It uses APIs from Java 11 and clearly prints the results of different read methods.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;

public class NullInputStreamDemo {
    public static void main(String[] args) throws IOException {
        InputStream in = InputStream.nullInputStream();
        byte[] buffer = new byte[4];
        Arrays.fill(buffer, (byte) 7);
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        System.out.println("read()=" + in.read());
        System.out.println("read(buffer)=" + in.read(buffer));
        System.out.println("read(buffer, 1, 2)=" + in.read(buffer, 1, 2));
        System.out.println("read(empty buffer)=" + in.read(new byte[0]));
        System.out.println("readNBytes(buffer)=" + in.readNBytes(buffer, 0, 4));
        System.out.println("readNBytes(4).length=" + in.readNBytes(4).length);
        System.out.println("readAllBytes().length=" + in.readAllBytes().length);
        System.out.println("available()=" + in.available());
        System.out.println("skip(10)=" + in.skip(10));
        System.out.println("markSupported()=" + in.markSupported());
        System.out.println("transferTo(out)=" + in.transferTo(out));
        System.out.println("out.size()=" + out.size());
        System.out.println("buffer unchanged=" +
                Arrays.equals(buffer, new byte[]{7, 7, 7, 7}));

        in.mark(16);
        try {
            in.reset();
            System.out.println("reset(): unexpected success");
        } catch (IOException expected) {
            System.out.println("reset(): IOException");
        }

        in.close();
        in.close();
        try {
            in.read();
            System.out.println("read() after close: unexpected success");
        } catch (IOException expected) {
            System.out.println("read() after close: IOException");
        }
    }
}
```

Compile and run with JDK 11 or a newer JDK supporting target Java 11:

```bash
javac --release 11 -encoding UTF-8 NullInputStreamDemo.java
java NullInputStreamDemo
```

**Verified exact output:**

```text
read()=-1
read(buffer)=-1
read(buffer, 1, 2)=-1
read(empty buffer)=0
readNBytes(buffer)=0
readNBytes(4).length=0
readAllBytes().length=0
available()=0
skip(10)=0
markSupported()=false
transferTo(out)=0
out.size()=0
buffer unchanged=true
reset(): IOException
read() after close: IOException
```

Five conclusions from this example:

1. No read call supplies any bytes. All three `read` overloads requesting data hit EOF `-1`.
2. `read(new byte[0])` returns 0 due to the 0-length request; this **does not contradict** EOF.
3. `readNBytes`/`readAllBytes` represent empty output with length or count 0. The buffer initialized with four 7s stays untouched since nothing was written into it.
4. `transferTo(out)` writes zero bytes and returns 0. It does not close `out`.
5. `reset()` is unsupported; after closing, `read()` throws `IOException` even though the source previously only ever had EOF.

In real applications, use `try-with-resources` when the stream is owned by the method. The example calls `close()` explicitly only to demonstrate lifecycle state changes.

## 5. Writing Correct Byte-Reading Loops When the Source Is Already at EOF

Standard `InputStream` read pattern:

```java
byte[] buffer = new byte[8192];
int count;
while ((count = input.read(buffer)) != -1) {
    // Process buffer[0] through buffer[count - 1].
}
```

This is a **snippet** inside a method where `input` is an open `InputStream` and `IOException` is handled/declared. With `InputStream.nullInputStream()`, the first `read(buffer)` returns `-1`, so the loop body **does not execute**.

A self-closing version:

```java
static long countBytes(InputStream source) throws IOException {
    long total = 0L;
    byte[] buffer = new byte[8192];
    try (InputStream in = source) {
        int read;
        while ((read = in.read(buffer)) != -1) {
            total = Math.addExact(total, read);
        }
    }
    return total;
}
```

This illustrative method should be placed inside a class with `java.io.InputStream` and `java.io.IOException` imported. The function owns/closes `source`: choose this contract only if the caller transfers stream ownership. `Math.addExact` catches `long` counter overflow (though extremely rare in a small example).

**Points to note:**

- `read(byte[])` returns the number of newly received bytes, **not necessarily filling the buffer** for normal sources. When data arrives, process only the slice `0..count-1`.
- `read()` returns an `int` `0..255` when a byte exists. Value **0** can be a real `0x00` byte, not EOF.
- Use a positive-length buffer. Repeatedly requesting 0 bytes will not advance a source toward EOF.
- For special streams that may have different behaviors, respect their specific contracts; do not turn `0` into `-1` or throw an error simply because "no bytes were read yet".

### 5.1 Do Not Use `available()` as the Termination Condition

`available()` estimates bytes readable **without blocking**. `available() == 0` does not prove all data is exhausted on every `InputStream`. A valid source may return 0 and still produce bytes on a subsequent `read()`.

In `InputStream.nullInputStream()`, `available()` is always 0 while open, but that is specific to the **empty source**. Do not generalize this to `SocketInputStream`, pipes, or other stream types.

**Incorrect example:**

```java
while (input.available() > 0) {
    process(input.read());
}
```

The snippet above only illustrates the bug and is **not a standalone program**: it can miss data from a source whose `available() == 0` at check time. Use a `read() != -1` loop or an appropriate protocol-driven read mechanism.

### 5.2 Demo: Difference Between "`available` Equals 0" and EOF

Save as **`AvailableDoesNotMeanEof.java`**:

```java
import java.io.InputStream;

public class AvailableDoesNotMeanEof {
    public static void main(String[] args) throws Exception {
        try (InputStream source = new InputStream() {
            private boolean consumed = false;

            @Override
            public int read() {
                if (consumed) return -1;
                consumed = true;
                return 65; // byte for ASCII character 'A'
            }
        }) {
            System.out.println("available=" + source.available());
            System.out.println("first=" + source.read());
            System.out.println("second=" + source.read());
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 AvailableDoesNotMeanEof.java
java AvailableDoesNotMeanEof
```

```text
available=0
first=65
second=-1
```

The anonymous `InputStream` overrides only `read()`, while `available()` uses the default implementation returning 0. Yet the first read actually returns byte 65. This is a concise illustration of why `available()` is not a general EOF-detection API.

## 6. Practical Use: Default Source When No Data Exists

An API that already accepts an `InputStream` can avoid null checks if **having no payload** is defined as a valid state. For example:

- An **optional** file-processing step: when no file is requested, downstream logic is allowed to receive an empty source and succeed.
- Testing parsers or consumers that must handle a 0-byte input source.
- Pipelines feeding a copy, size-counting, or stream-parsing function when verifying immediate-EOF behavior.
- Serving as a default input for a component that always takes an `InputStream`, but only when business rules **do not need to distinguish** the reason a payload is missing.

**Never use an empty source to hide errors:** if a user requests reading a required file, a missing file or denied permission must be reported as a genuine error. Replacing every `IOException` with `InputStream.nullInputStream()` creates false success and can cause data loss or incorrect business outcomes.

### 6.1 Example 2 — Using an Empty Stream for Permitted Absent Payloads

The following example intentionally chooses the policy "an absent payload can be consumed as 0 bytes". It keeps `Optional<byte[]>` at the **input boundary** to express that the payload may be absent; inside the stream-creation method, `Optional.empty()` is converted to an immediate-EOF source.

Save as **`OptionalSourceDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Optional;

public class OptionalSourceDemo {
    static InputStream source(Optional<byte[]> payload) {
        return payload.<InputStream>map(ByteArrayInputStream::new)
                .orElseGet(InputStream::nullInputStream);
    }

    static String consume(Optional<byte[]> payload) throws IOException {
        try (InputStream in = source(payload);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            long bytes = in.transferTo(out);
            String text = new String(
                    out.toByteArray(), StandardCharsets.UTF_8);
            return "bytes=" + bytes + ", text=[" + text + "]";
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.println("missing: " + consume(Optional.empty()));
        System.out.println("present-empty: " + consume(Optional.of(new byte[0])));
        System.out.println("present-text: " + consume(
                Optional.of("Java".getBytes(StandardCharsets.UTF_8))));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 OptionalSourceDemo.java
java OptionalSourceDemo
```

**Exact output:**

```text
missing: bytes=0, text=[]
present-empty: bytes=0, text=[]
present-text: bytes=4, text=[Java]
```

Why do the first two lines look identical? Once passed into the `InputStream`-consuming layer and only byte count is measured, you **cannot reconstruct** whether the original payload was absent or present as a 0-length array. That distinction existed in `Optional<byte[]>` before conversion; if business logic needs to tell them apart, **preserve that state in the result or metadata**, rather than returning only an empty stream.

`transferTo(OutputStream)` is an API available since Java 9, still used in Java 11 and later. Here it reads the whole source and writes to `ByteArrayOutputStream`; with an empty source, it returns 0 immediately. `ByteArrayOutputStream` fits small examples; for large data, use real streaming so all contents are not held in memory.

### 6.2 Distinguishing a Valid Empty Source from a Source-Opening Error

Suppose a user supplies a required path; handling must expose file-open errors:

```java
try (InputStream in = Files.newInputStream(path)) {
    consumeRequiredFile(in);
}
```

This is a **snippet**, requiring `java.io.InputStream`, `java.nio.file.Files`, a `path` variable of type `Path`, and `consumeRequiredFile`. If `path` does not exist, `Files.newInputStream` may throw `NoSuchFileException`. Do not replace the error with an empty stream if the system needs to report "file not found".

If the business flow permits optional input, select the fallback at the point where **absence is known to be valid**:

```java
InputStream input = optionalPath.isPresent()
        ? Files.newInputStream(optionalPath.get())
        : InputStream.nullInputStream();
```

This is also a **snippet**, with `optionalPath` as `Optional<Path>`. The branch with a path **still preserves real errors** when opening the file. In production code, prefer orchestration/variable patterns that avoid casual `get()`, or handle `Optional` with `map`/`orElseGet` when no checked exceptions apply; the goal here is illustrating the behavioral boundary, not providing a complete utility API.

## 7. Testing Consumers of `InputStream`

An always-EOF source is great for proving a consumer handles having zero bytes without invoking parsers or assuming at least one byte is always present.

**A contract test suite should include:**

| Test case | Input | What to verify |
|---|---|---|
| Immediate EOF | `InputStream.nullInputStream()` | Consumer returns empty-data result, does not loop infinitely |
| Real 0 byte | `new ByteArrayInputStream(new byte[]{0})` | Does not confuse `0` with `-1` |
| Has data | `new ByteArrayInputStream(new byte[]{1, 2, 3})` | Reads all three bytes per contract |
| Array-backed empty source | `new ByteArrayInputStream(new byte[0])` | Empty data can arrive from sources other than null stream |
| EOF after data | Array with bytes then end | Stops precisely at `-1`, reads no further |
| Requesting only 0 bytes | `read(new byte[0])` | Distinguishes `0` from EOF `-1` |
| Closed stream | `nullInputStream` after `close()` | Actual read throws `IOException` |
| I/O error | Fake stream throwing `IOException` on `read` | Does not silently treat error as EOF |
| Shorter than expected | Source has fewer bytes than application requests | Per contract: report missing data or handle partial data |

**Do not use `nullInputStream()` to test all streaming behaviors**: it does not simulate partial reads, intermittent bytes, timeouts, network interruptions, half-filled buffers, or mid-stream failures. For those, use a mock stream simulating the specific behavior, a populated `ByteArrayInputStream`, or an appropriate test source.

### 7.1 Quick Self-Check of Key Results

The full program in section 4 tested many methods on the same object. When writing automated tests, separate each behavior into an independent test case and **create a fresh stream for each case** when closing/reading alters state.

JUnit Jupiter example (**test snippet**, requires JUnit on test classpath; not part of the Java standard library):

```java
@Test
void emptySourceImmediatelyReturnsEof() throws IOException {
    try (InputStream in = InputStream.nullInputStream()) {
        assertEquals(-1, in.read());
        assertEquals(0, in.readAllBytes().length);
    }
}
```

Requires importing `org.junit.jupiter.api.Test`, `org.junit.jupiter.api.Assertions.assertEquals`, `java.io.InputStream`, and `java.io.IOException`. Use a JUnit version compatible with your project's runtime/build. Without a test framework, the standalone Java 11 example in section 4 still provides verification output.

### 7.2 Distinguishing "Empty" vs. "Failed" Contracts

A parser may choose one of these upon hitting immediate EOF:

1. Return an empty collection or `Optional.empty()` if input data is **optional**.
2. Return a business-specified default value.
3. Throw a meaningful validation/parse error if input is **required to contain data**.

`InputStream.nullInputStream()` **does not decide** which business behavior is right. It simply provides **0 bytes** of input so the consumer enforces its own rules. Tests should verify the result matches the specification, rather than assuming "immediate EOF means success".

## 8. Comparison with Related Still-Current APIs

| API | Direction / data type | When to use | Main difference |
|---|---|---|---|
| `InputStream.nullInputStream()` | Byte input | Want an always-EOF source | `read()` returns `-1` while open |
| `new ByteArrayInputStream(new byte[0])` | Byte input from array | Want a stream from an existing array, including empty | Has buffer state; `close()` is a no-op unlike null stream |
| `new ByteArrayInputStream(bytes)` | Byte input from array | Test specific bytes, including `0x00` | Reads content before hitting EOF |
| `Reader.nullReader()` | **Character** input | API needs an always-EOF `Reader` | Reads chars instead of bytes; also since Java 11 |
| `OutputStream.nullOutputStream()` | Byte **output** | Want to discard written data without storing | `write(...)` accepts then drops bytes; cannot be used as a read source |
| `Files.newInputStream(path)` | Byte input from file | Read a real file | Real I/O, can fail to open/read and must be closed |
| `InputStreamReader(in, charset)` | Byte → character bridge | Need to decode a stream with a specific charset | Does not create a data source itself |

**An empty source and a discard sink are opposite directions.** `InputStream.nullInputStream()` gives the consumer **zero bytes**; `OutputStream.nullOutputStream()` lets the producer write bytes without keeping them. You can pair them to test a byte-transfer API, though it does not measure real file contents or prove a network connection will work.

`ByteArrayInputStream` can suffice when you need to test with an empty array or specific data. Still, `nullInputStream()` states intent clearly: "This is an always-ended byte source, with no need to allocate a backing array."

### 8.1 Reading Characters from an Empty Byte Source

Mechanism example:

```java
try (var reader = new InputStreamReader(
        InputStream.nullInputStream(), StandardCharsets.UTF_8)) {
    System.out.println(reader.read()); // -1
}
```

This is a **snippet** inside a method declaring/handling `IOException`, requiring `InputStream`, `InputStreamReader`, and `StandardCharsets`. When an API already accepts `Reader`, `Reader.nullReader()` expresses intent more directly. For an already-available empty string, `new StringReader("")` is also an appropriate choice.

## 9. Common Misconceptions and Errors

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| `nullInputStream()` returns Java `null` | It returns a new `InputStream` object | You can call methods on it while open |
| EOF is byte `0` | Byte `0x00` is valid data | For `read()`, EOF is **`-1`** |
| `read(buffer) == 0` always means EOF | A 0-byte request can return 0 | Use a positive buffer, stop at `-1` |
| `readNBytes(buffer,off,len) == -1` at EOF | This API returns **bytes read**, 0 at EOF | Check `count == 0` in context |
| `readAllBytes()` on null stream is `null` | Returns an empty byte array | Check `bytes.length == 0` |
| `available() == 0` means EOF on all streams | Only an estimate of non-blocking readable bytes | Rely on `read` results / protocol |
| Empty stream just has no bytes yet so "wait more" | `nullInputStream()` is always at EOF | Use an async source / real stream if data arrives later |
| `reset()` rewinds to start | `markSupported() == false` | Do not call reset; create a new source if needed |
| After `close()`, you can keep reading `-1` forever | Source is closed; actual read operations throw `IOException` | Manage lifecycle via `try-with-resources` |
| Turn every file-open error into a null stream | Hides file/permission errors, returns false success | Fall back only when absent input is allowed by contract |
| Null input stream and null output stream are equivalent | One reads EOF, the other discards writes | Use the right one: `nullInputStream`/`nullOutputStream` |
| Once read returns `-1`, you can reuse the source for new data | EOF on null stream is permanent | Create another source if new content exists |
| `transferTo` returning 0 is an error | For an empty source, transferring 0 bytes is valid | Combine with contract and minimum size checks if any |

## 10. Decision Scenarios

**Scenario A — an HTTP request with an optional body.** If a component accepts byte input and **no body** is a permitted state, an immediate-EOF source can be passed into processing. If the body is required by schema, validation must report missing input; never assume an empty source is always valid.

**Scenario B — testing stream copying.** Pass `InputStream.nullInputStream()` to a copy function and assert bytes copied is 0 and output is unchanged. Add tests with populated sources to ensure the function does not simply "return 0 for every input".

**Scenario C — opening a required config path.** `Files.newInputStream(path)` throws an error when missing; falling back to EOF makes the program behave as if it had an empty config. Prefer explicit error reporting and clear default policies.

**Scenario D — consumer processing a network byte stream.** When `available()` returns 0, do not conclude the connection is closed. Read per the network/timeout contract and detect EOF via `read() == -1` or protocol framing; a null stream simulates only **immediate EOF**, not latency or network connections.

**Scenario E — need to process Unicode text.** `InputStream` yields raw bytes, not characters; if logic needs characters, choose `Reader` or decode with an explicit charset. An empty byte source can still be decoded into an empty character source, though a single byte does not map to one Unicode character in every encoding.

## 11. Exercises with Answers

**Exercise 1 — predict values.** Given `InputStream in = InputStream.nullInputStream();`, what do `in.read()`, `in.read(new byte[8])`, `in.read(new byte[0])`, and `in.readNBytes(new byte[8],0,8)` return?  
**Answer:** `-1`, `-1`, `0`, `0`, respectively. The last returns the number of bytes read, not `-1` as a sentinel.

**Exercise 2 — byte 0 and EOF.** With `new ByteArrayInputStream(new byte[]{0})`, what do the first two `read()` calls return?  
**Answer:** `0` then `-1`. This is why `0` is never used to signal EOF when reading byte by byte.

**Exercise 3 — loop.** Why is `while (in.available() > 0)` not the way to read until EOF?  
**Answer:** `available()` is only an estimate of immediately readable bytes and can be 0 even while data remains; use `read() == -1` or protocol framing to determine the end.

**Exercise 4 — lifecycle.** After calling `close()` on a null stream, does `in.read()` return `-1` or throw an error?  
**Answer:** Throws `IOException` on a read request. The closed state differs from the EOF state of an open source.

**Exercise 5 — error routing.** The application must read a mandatory config file, yet `Files.newInputStream` throws `NoSuchFileException`. Should it return `InputStream.nullInputStream()` to keep running?  
**Answer:** No, if missing config is an error. Do so only when product requirements explicitly define "no file" as valid and downstream layers are designed for an empty source.

**Exercise 6 — lost information.** A function takes `Optional<byte[]>`, creating a null stream in the absent branch. A downstream layer only counts bytes and returns `0`. Can we conclude the payload was "absent"?  
**Answer:** No. A present payload of length 0 also yields `0`. To distinguish them, preserve the present/absent state separately in the result or API contract.

**Exercise 7 — data direction.** Which method provides a "source with no bytes", and which method discards written bytes?  
**Answer:** `InputStream.nullInputStream()` for the input source and `OutputStream.nullOutputStream()` for the output sink.

## 12. Official Documentation Still Worth Referencing

- [Java SE 11 — InputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html): contracts for `nullInputStream`, `read`, `readAllBytes`, `readNBytes`, `available`, `skip`, `transferTo`, `mark/reset`, and `close`.
- [Java SE 11 — ByteArrayInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/ByteArrayInputStream.html): byte-array-backed data source, including empty arrays.
- [Java SE 11 — OutputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/OutputStream.html): `nullOutputStream` for discarding written data.
- [Java SE 11 — Reader](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/Reader.html): `nullReader` for an empty character source.
- [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): opening real file sources and I/O errors to handle.
- [Java SE 11 — Optional](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Optional.html): representing potentially absent data without conflating it with an empty stream.

**Principle to apply:** `InputStream.nullInputStream()` represents an **open byte source that ends immediately**. Use it when 0 bytes is a valid and desired input. Read to EOF using each API's convention, keep the "absent" state separate if business logic needs it, and never use an empty stream to mask real errors.
