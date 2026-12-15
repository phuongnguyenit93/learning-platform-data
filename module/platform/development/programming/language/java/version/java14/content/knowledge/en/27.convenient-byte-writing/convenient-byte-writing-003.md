# Relationship Between `ByteArrayOutputStream.writeBytes(byte[])` and `write(byte[], int, int)`

## 1. Key Point: One Writes Everything, One Writes a Slice

When working with `java.io.ByteArrayOutputStream`, developers commonly encounter two ways to write from a byte array:

~~~java
out.writeBytes(data);
out.write(data, 0, data.length);
~~~

**For `ByteArrayOutputStream`, these two statements have an equivalent effect when executed separately from the same initial state.** This is not merely an inference about the result: the Javadoc for Java SE 14, 17, and 26 explicitly notes in the **API Note** of `writeBytes(byte[])` that this method is equivalent to `write(b, 0, b.length)`.

Meanwhile:

~~~java
out.write(data, offset, length);
~~~

writes **only `length` bytes**, starting at position **`offset` in the input array**. `offset` is not a position in the destination buffer; `ByteArrayOutputStream` always **appends** written bytes to the end of the data it already holds.

Thus:

- **Write an entire byte array:** use `writeBytes(data)` when the variable `out` has type `ByteArrayOutputStream`.
- **Write a slice:** use `write(data, offset, length)`.
- **Want to write everything while working only through the general `OutputStream` type:** use `write(data)` or `write(data, 0, data.length)`; do not call `writeBytes(data)` on an `OutputStream` variable because that method is **not declared on `OutputStream`**.

**Version and currency:** `ByteArrayOutputStream.writeBytes(byte[])` was added in **Java 11**, not as a new API exclusive to Java 14. It remains present in Java 26 documentation and is usable in Java 17+ projects. This lesson uses only still-valid APIs; no legacy mechanisms or deprecated techniques are needed.

## 2. Right Class, Right Method Signature

Three declarations often cause confusion:

~~~java
// java.io.ByteArrayOutputStream, since Java 11
public void writeBytes(byte[] b);

// java.io.ByteArrayOutputStream, overridden from OutputStream
public synchronized void write(byte[] b, int off, int len);

// java.io.OutputStream
public void write(byte[] b) throws IOException;
~~~

These are **illustrative signatures**, not a standalone compilable Java file. Javadoc is the authoritative source for the API contract; the `synchronized` modifier shows how `ByteArrayOutputStream` provides `write(byte[], int, int)` in OpenJDK. When writing application code, simply call the methods on an instance rather than copying signatures.

### A Comparison Table

| Method | Declaring Class | Bytes Written | Offset/Length | Checked `IOException` at Call Site |
| --- | --- | --- | --- | --- |
| `ByteArrayOutputStream.writeBytes(b)` | `ByteArrayOutputStream` | Entire `b[0..b.length-1]` | Not passed | **No** |
| `ByteArrayOutputStream.write(b, off, len)` | Overridden in `ByteArrayOutputStream` | `b[off]` through `b[off+len-1]` | Yes | **No** |
| `OutputStream.write(b)` | `OutputStream` | Entire array | Not passed | **Yes** per `OutputStream` signature |
| `OutputStream.write(b, off, len)` | `OutputStream`, may be overridden | A slice | Yes | **Yes** per `OutputStream` signature |

**Distinguishing compile time and runtime:** a `ByteArrayOutputStream` does not use files or sockets for writing; its `writeBytes(b)` and `write(b,off,len)` methods do not declare `IOException`. However, if you hold the same object in a variable of type **`OutputStream`**, the compiler checks against **`OutputStream`'s signature**, which declares `throws IOException` for the `write` overloads. This is a matter of **the variable's static type**, not the real object suddenly starting to write to disk.

### Exact Meaning of `off` and `len`

Given an array:

~~~text
index:   0   1   2   3   4
value:   A   B   C   D   E
~~~

Calling:

~~~java
out.write(data, 1, 3);
~~~

takes **B, C, D** because `off=1` and `len=3`. The byte at position `off+len` (E, index 4) **is not part of the slice**.

Picture the half-open interval:

~~~text
[off, off + len)
~~~

For an array of length `n`, the valid range must satisfy:

~~~text
0 <= off <= n
0 <= len
len <= n - off
~~~

Writing the condition `len <= n-off` instead of simply adding `off+len` in custom validation code helps avoid integer overflow bugs on large inputs. The JDK itself already defines exceptions for invalid cases; application code usually does not need to reimplement this check logic.

## 3. Equivalence Is in the Appended Data, Not in Calling Both Twice

The two approaches below are **two alternatives**:

~~~java
// Option A:
ByteArrayOutputStream a = new ByteArrayOutputStream();
a.writeBytes(data);

// Option B:
ByteArrayOutputStream b = new ByteArrayOutputStream();
b.write(data, 0, data.length);
~~~

When `data` contains the same content and both output streams start in the same state, `a.toByteArray()` and `b.toByteArray()` hold identical byte data.

However, **if you execute both statements on the same stream**, the bytes will be appended **twice**:

~~~java
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.writeBytes(data);
out.write(data, 0, data.length);
~~~

The result after both statements is **`data` concatenated with `data`**, not a write automatically deduplicated by the JDK. `ByteArrayOutputStream` is a stateful buffer; each write changes the number of bytes it holds.

**API rule:** `writeBytes(b)` writes **the entire** passed array. It does not look for a terminating byte, a `'\0'` character, a newline, a packet delimiter, or a supposedly "valid" portion of the array. If you only want a portion, you must use the three-parameter overload or create a new byte slice as needed.

## 4. Java 17+ Example #1: Same Content for Whole Write, Different Content for Slice Write

Create the file **`WriteBytesRelationDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;

public class WriteBytesRelationDemo {
    static class TracingOutput extends ByteArrayOutputStream {
        int sliceCalls;
        int lastOffset;
        int lastLength;

        @Override
        public synchronized void write(byte[] b, int off, int len) {
            sliceCalls++;
            lastOffset = off;
            lastLength = len;
            super.write(b, off, len);
        }
    }

    public static void main(String[] args) {
        byte[] source = "ABCDE".getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream complete = new ByteArrayOutputStream();
        ByteArrayOutputStream rangeEquivalent = new ByteArrayOutputStream();
        ByteArrayOutputStream sliced = new ByteArrayOutputStream();

        complete.writeBytes(source);
        rangeEquivalent.write(source, 0, source.length);
        sliced.write(source, 1, 3);

        System.out.println("equivalent="
                + Arrays.equals(complete.toByteArray(),
                        rangeEquivalent.toByteArray()));
        System.out.println("whole="
                + complete.toString(StandardCharsets.UTF_8));
        System.out.println("slice="
                + sliced.toString(StandardCharsets.UTF_8));

        int before = complete.size();
        complete.writeBytes(new byte[0]);
        System.out.println("emptyKeepsSize=" + (before == complete.size()));

        source[0] = 'Z';
        System.out.println("inputMutationDoesNotChangeStoredBytes="
                + (complete.toByteArray()[0] == (byte) 'A'));

        complete.writeBytes(new byte[] {(byte) 0xff, 0});
        System.out.println("binaryHex="
                + HexFormat.of().formatHex(complete.toByteArray()));

        sliced.write(source, 0, 1);
        System.out.println("sliceThenAppend="
                + sliced.toString(StandardCharsets.UTF_8));

        TracingOutput tracing = new TracingOutput();
        tracing.writeBytes(new byte[] {1, 2, 3});
        System.out.println("writeBytesDelegatedToSlice="
                + (tracing.sliceCalls == 1));
        System.out.println("delegatedOffset=" + tracing.lastOffset);
        System.out.println("delegatedLength=" + tracing.lastLength);
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 WriteBytesRelationDemo.java
java WriteBytesRelationDemo
~~~

**Verified stdout with `javac --release 17`:**

~~~text
equivalent=true
whole=ABCDE
slice=BCD
emptyKeepsSize=true
inputMutationDoesNotChangeStoredBytes=true
binaryHex=4142434445ff00
sliceThenAppend=BCDZ
writeBytesDelegatedToSlice=true
delegatedOffset=0
delegatedLength=3
~~~

### Why Do Those Results Occur?

**`equivalent=true`:** `writeBytes(source)` appends five bytes `A B C D E`; `write(source, 0, source.length)` also appends those exact five bytes. `Arrays.equals` confirms the two resulting arrays match at every position.

**`whole=ABCDE` and `slice=BCD`:** `write(source,1,3)` starts at index 1 in source and takes three consecutive bytes. It **does not** write byte A or E.

**`emptyKeepsSize=true`:** a zero-length array contributes no bytes. This is still a valid call; `ByteArrayOutputStream` keeps its existing valid byte count unchanged.

**`inputMutationDoesNotChangeStoredBytes=true`:** after writing, the code mutates `source[0]` to Z. The data copied into `complete` still starts with A. `ByteArrayOutputStream` **copies** written bytes into an internal buffer; it does not keep a view pointing directly into the input array just because you called `writeBytes`. This is an important check to avoid memory-ownership misconceptions.

**`binaryHex=4142434445ff00`:** after writing ABCDE, the code appends binary bytes `FF 00`. `writeBytes` **does not interpret** data as text and **does not stop at byte `00`**. The hex result is accurately `41 42 43 44 45 FF 00`.

**`sliceThenAppend=BCDZ`:** the `sliced` variable previously held BCD. After source is modified to ZBCDE, `sliced.write(source,0,1)` appends byte Z to the **end** of the buffer. The parameter `off=0` selects the byte at index 0 of **the source array**, rather than overwriting index 0 of the destination buffer.

**Three `TracingOutput` lines:** the subclass overrides `write(byte[],off,len)`. When calling `writeBytes(new byte[]{1,2,3})`, the method routes through `write(b,0,b.length)` as described by Javadoc, so the subclass records **one slice call** with `off=0`, `len=3`. This is a way to observe the relationship between the two methods without guessing about performance.

**Note on `HexFormat`:** this class was introduced in Java 17, so the program intentionally targets `--release 17`. However, `ByteArrayOutputStream.writeBytes` itself has existed since Java 11; do not infer that it only exists in Java 17.

## 5. Valid Boundaries and Exceptions

When calling `write(byte[], int, int)`, the conditions to remember are:

| Case | Result with `ByteArrayOutputStream` |
| --- | --- |
| `b` non-`null`, `off=0`, `len=b.length` | Writes all bytes |
| `b` non-`null`, `off>0`, valid `len` | Writes the selected subrange |
| `b.length=0`, calling `writeBytes(b)` | Valid, adds no bytes |
| `off=b.length`, `len=0` | Valid, adds no bytes |
| `off<0` | `IndexOutOfBoundsException` |
| `len<0` | `IndexOutOfBoundsException` |
| `len>b.length-off` | `IndexOutOfBoundsException` |
| `b==null`, calling `writeBytes(b)` | `NullPointerException` |
| `b==null`, calling `write(b,off,len)` | `NullPointerException` |

Two easily confused points:

- **`off=b.length, len=0` is allowed:** an empty slice right at the end of the array is valid. By contrast, `off=b.length, len=1` is out of bounds.
- **`len` is not the ending index:** for example, `write(b,2,2)` takes indices 2 and 3. If you want range `[2,5)`, you must pass `write(b,2,3)`, not `write(b,2,5)`.

With `writeBytes(b)`, you **have no offset/length arguments** to get wrong. However, it still throws `NullPointerException` when `b==null` and may require additional memory if the buffer has to grow to hold the data.

Do not catch `IndexOutOfBoundsException` and silently "write whatever portion is possible." Compute the slice accurately upfront or validate the input data to avoid writing malformed packets/files.

## 6. Java 17+ Example #2: Exceptions, Binary Bytes, and Unicode Encoding

Create the file **`WriteBytesBoundaryDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public class WriteBytesBoundaryDemo {
    static String errorName(Runnable code) {
        try {
            code.run();
            return "none";
        } catch (RuntimeException failure) {
            return failure.getClass().getSimpleName();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] source = {10, 20, 30, 40};
        ByteArrayOutputStream output = new ByteArrayOutputStream();

        output.write(source, source.length, 0);
        System.out.println("zeroLengthAtEnd=" + output.size());
        output.write(source, 2, 2);
        output.writeBytes(source);
        System.out.println("rangeThenWholeHex="
                + HexFormat.of().formatHex(output.toByteArray()));

        System.out.println("nullWhole="
                + errorName(() -> output.writeBytes(null)));
        System.out.println("nullSlice="
                + errorName(() -> output.write(null, 0, 0)));
        System.out.println("negativeOffset="
                + errorName(() -> output.write(source, -1, 1)));
        System.out.println("negativeLength="
                + errorName(() -> output.write(source, 0, -1)));
        System.out.println("pastEnd="
                + errorName(() -> output.write(source, 3, 2)));

        String text = "đ";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream encoded = new ByteArrayOutputStream();
        encoded.writeBytes(utf8);
        System.out.println("charCount=" + text.length());
        System.out.println("utf8ByteCount=" + encoded.size());
        System.out.println("decoded="
                + encoded.toString(StandardCharsets.UTF_8));

        ByteArrayOutputStream receiver = new ByteArrayOutputStream();
        encoded.writeTo(receiver);
        System.out.println("writeToPreservesBytes="
                + java.util.Arrays.equals(encoded.toByteArray(),
                        receiver.toByteArray()));
        encoded.reset();
        System.out.println("sizeAfterReset=" + encoded.size());
    }
}
~~~

Compile/run:

~~~bash
javac --release 17 -encoding UTF-8 WriteBytesBoundaryDemo.java
java WriteBytesBoundaryDemo
~~~

**Tested stdout:**

~~~text
zeroLengthAtEnd=0
rangeThenWholeHex=1e280a141e28
nullWhole=NullPointerException
nullSlice=NullPointerException
negativeOffset=IndexOutOfBoundsException
negativeLength=IndexOutOfBoundsException
pastEnd=IndexOutOfBoundsException
charCount=1
utf8ByteCount=2
decoded=đ
writeToPreservesBytes=true
sizeAfterReset=0
~~~

### Boundary Analysis

- `output.write(source,source.length,0)` writes **0 bytes**, so `size()` remains 0. `off` equal to the array length is valid **when `len=0`**.
- `output.write(source,2,2)` appends decimal bytes 30, 40, corresponding to hex `1E 28`.
- `output.writeBytes(source)` appends all four bytes 10, 20, 30, 40, corresponding to hex `0A 14 1E 28`. Because they are appended in order, the combined result is **`1E 28 0A 14 1E 28`**.
- `nullWhole` and `nullSlice` demonstrate **the same `NullPointerException`** when the array is `null`. Do not treat `len=0` as a way to bypass the `b==null` check.
- `negativeOffset`, `negativeLength`, and `pastEnd` show three invalid range conditions. The `errorName` helper is just for printing readable exception names in the lesson; real application code must validate/design input data appropriately rather than using exceptions for normal control flow.
- `String "đ"` has **1 UTF-16 code unit** but requires **2 bytes** in UTF-8. `ByteArrayOutputStream.writeBytes` operates on **bytes** and does not encode characters automatically. The code calls `getBytes(StandardCharsets.UTF_8)` first to specify the charset.
- `writeTo(receiver)` is a **different** method: it copies **the data currently held in the source `ByteArrayOutputStream`** out to a destination `OutputStream`. Conversely, `writeBytes(sourceArray)` **feeds bytes from an array into the receiving `ByteArrayOutputStream`**. The two names look similar, but their data directions differ.
- `reset()` sets `size()` back to 0 and allows reusing the buffer. It does not undo the bytes already written to `receiver` in the example.

## 7. `write(byte[])` from `OutputStream`: Same Meaning, Different API Owner

Besides `writeBytes(b)` and `write(b,off,len)`, there is another overload easily confused with them:

~~~java
OutputStream destination = new ByteArrayOutputStream();
destination.write(bytes);
~~~

The snippet above is **illustrative code inside a method permitting `IOException`** (and requires importing `OutputStream`, `ByteArrayOutputStream`). `OutputStream.write(byte[])` has the contract of writing **the entire** byte array, equivalent to `write(b,0,b.length)`. Thus on a `ByteArrayOutputStream` object, the data result will match `writeBytes(b)` given the same input state.

However, they differ in **the declared variable type**:

~~~java
ByteArrayOutputStream specific = new ByteArrayOutputStream();
specific.writeBytes(bytes);       // Available: ByteArrayOutputStream's own method
specific.write(bytes, 0, bytes.length);

OutputStream generic = specific;
generic.write(bytes);            // Available: OutputStream's method
generic.write(bytes, 0, bytes.length);
// generic.writeBytes(bytes);    // DOES NOT compile: OutputStream does not have this method
~~~

The snippet above is **illustrative**, using a `bytes` variable prepared by the caller, and requires handling `IOException` for calls through `generic`. The last statement is intentionally commented out so it does not cause a compile error in a Java file.

The differences:

1. **`ByteArrayOutputStream.writeBytes(byte[])`** returns `void` and **does not declare `throws IOException`**.
2. **`ByteArrayOutputStream.write(byte[],off,len)`** returns `void` and also **does not declare checked `IOException`**.
3. **`OutputStream.write(byte[])`** and **`OutputStream.write(byte[],off,len)`** in `OutputStream`'s API interface declare `throws IOException`; if a variable has static type `OutputStream`, the caller must handle/declare the appropriate exception even when the runtime object is a BAOS.
4. **There is no `OutputStream.writeBytes(byte[])`** in Java SE. Do not assume every stream subclass has this BAOS convenience method.

If writing a library that handles **many types of `OutputStream`**, accept `OutputStream` and use `write(byte[])` or `write(byte[],off,len)`. If building data **in memory** and using `ByteArrayOutputStream` directly, `writeBytes` is a concise, clear choice.

### When Should You Cast?

You can cast `OutputStream` to `ByteArrayOutputStream` if you **know for certain the actual object** is a BAOS. However, casting just to call `writeBytes` is usually not worthwhile because `OutputStream.write(bytes)` already has the whole-array write contract. Do not write library code that relies on `instanceof ByteArrayOutputStream` just to avoid a standard overload unless there is a clear design reason.

## 8. Polymorphism: Why `writeBytes` Can Call an Overridden `write(..., off, len)`

The `ByteArrayOutputStream.writeBytes(byte[])` Javadoc specifies its equivalence to `write(b,0,b.length)`. In the OpenJDK implementation, `writeBytes(b)` calls `write(b,0,b.length)`.

Because `write(byte[],int,int)` is an overridable instance method, a subclass can observe this call. In `WriteBytesRelationDemo`, `TracingOutput` did exactly that:

~~~java
static class TracingOutput extends ByteArrayOutputStream {
    int calls;

    @Override
    public synchronized void write(byte[] b, int off, int len) {
        calls++;
        super.write(b, off, len);
    }
}
~~~

This is an **excerpt** from the full program in section 4, not a class with `main`. When `tracing.writeBytes(byte[])` is called, the `calls` variable increments once in the tested implementation.

**Design point:** if extending `ByteArrayOutputStream` and overriding the slice-write method, you must respect the contract regarding ordering, contents, bounds checking, and state; do not alter semantics on your own, as other code may rely on `writeBytes`. `writeBytes` **is not a write method that bypasses validations defined by a subclass**.

**Overriding** itself should not be used as an excuse to optimize without measuring. Standard BAOS methods already support efficient whole-array writes by copying into the buffer, rather than relying on the one-byte-at-a-time loop of `OutputStream`'s default implementation.

## 9. Writing Binary Data and UTF-8: Bytes Are Not Characters

`writeBytes(byte[])` writes **bytes exactly as they are**. It does not automatically:

- choose a charset;
- append a 0 terminator byte;
- append a newline;
- insert a length-prefix;
- escape special characters;
- convert negative Java `byte` numbers into a text format;
- distinguish headers from payloads.

Example:

~~~java
byte[] frame = {(byte) 0xFF, 0x00, 0x7F};
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.writeBytes(frame);
~~~

The data contains the exact three bytes **`FF 00 7F`**. When represented in Java's `byte` type, `(byte)0xFF` has signed value -1, but the stored bits remain `0xFF`. Do not use `toString()` as a hex dump for arbitrary data.

### If the Data Is Text

Choose an explicit charset, such as UTF-8:

~~~java
String text = "Xin chào";
byte[] payload = text.getBytes(StandardCharsets.UTF_8);
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.writeBytes(payload);
String restored = out.toString(StandardCharsets.UTF_8);
~~~

This is an illustrative snippet requiring imports for `StandardCharsets` and `ByteArrayOutputStream`; `text` and `restored` hold identical character content.

**Point to remember:** `String.length()` counts UTF-16 code units; `payload.length` counts bytes of the UTF-8 representation. For Vietnamese, emoji, or non-ASCII characters, these two numbers **are not necessarily equal**. A call to `write(payload,off,len)` must compute `off`/`len` in **byte indices**; slicing in the middle of a multi-byte UTF-8 character may cause decoding the slice to produce replacement characters or fail depending on the decoder.

**Do not confuse with `DataOutputStream.writeBytes(String)`:** the name is similar, but it is a different method that takes a **String** and extracts the low byte of each `char`, **without encoding text as UTF-8**. For modern Unicode data, do not use that method as a shortcut for `text.getBytes(StandardCharsets.UTF_8)`. Using `ByteArrayOutputStream.writeBytes(byte[])` with UTF-8 encoded output is the clear path.

## 10. Copying, Sizing, and Memory Cost

A `ByteArrayOutputStream` maintains an internal buffer and a current valid byte count:

- `size()` returns the number of accumulated bytes.
- `writeBytes(b)` and `write(b,off,len)` **append bytes** and increase size by the number of bytes written.
- When capacity is insufficient, the internal buffer may be **expanded**, incurring allocation/copy cost.
- `toByteArray()` creates **a new byte array** containing a copy of the current data, rather than returning a direct view of the internal buffer.
- `reset()` resets the valid byte count to 0, allowing buffer reuse; it does not alter previous copies returned by `toByteArray()`.
- `close()` on **`ByteArrayOutputStream`** has no effect that disables writing; this is specific to this in-memory class and **does not** apply generally to file/network streams.

### Do Not Equate "Convenient" with "Zero-Copy"

`writeBytes(b)` is a concise way to write a full range. It does not create a direct view into array `b` and does not guarantee zero-copy. The example in section 4 proved that modifying `source[0]` after writing does not change the data stored in BAOS.

In applications handling large payloads, consider:

1. If you already have an array to write completely, use `writeBytes(b)` directly.
2. If you only need a portion, use `write(b,off,len)` to **avoid creating a temporary subarray** via `Arrays.copyOfRange(...)`.
3. If an estimated capacity is known, you can create `new ByteArrayOutputStream(initialCapacity)` with a reasonable size to reduce buffer resizes.
4. Do not hold unnecessary copies: `toByteArray()` allocates a copy; combining multiple large byte arrays can increase transient memory usage.
5. Do not dump binary contents with unknown charsets directly into text logs.
6. If payloads are very large or can stream straight to file/network, consider using an appropriate `OutputStream` rather than buffering everything in a `ByteArrayOutputStream` before writing out.

There is no general evidence that `writeBytes(b)` is always faster than `write(b,0,b.length)`. Both statements share an equivalent contract and typically go through the same write logic in BAOS; if performance matters, measure your specific workload with a reliable benchmark, avoiding microbenchmarks without proper warmup.

## 11. Practical Scenario: Combining Header and Payload

Suppose a simple data packet has:

~~~text
[1 byte version][2 byte flags][N byte payload]
~~~

You can write the header separately and copy the payload by slice:

~~~java
byte[] packet = new byte[] {
        0x01, 0x11, 0x22, 0x41, 0x42, 0x43, 0x44
};
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.write(packet, 0, 3); // version + flags
out.write(packet, 3, 4); // payload ABCD
~~~

This is **illustrative code**; the final bytes sequentially form the hex data `01 11 22 41 42 43 44`. If you already have **the entire packet** in an array, a single `out.writeBytes(packet)` produces the exact same output as the two slice statements, though it may be **less clear** when headers/payloads must be processed separately or when input data contains trailing unused bytes.

A more typical design when a buffer holds data that should not all be written:

~~~java
byte[] receiveBuffer = new byte[4096];
int bytesReceived = 120;          // Suppose exactly 120 valid bytes were read.
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.write(receiveBuffer, 0, bytesReceived);
~~~

If you called `writeBytes(receiveBuffer)` in this situation, you would write **all 4096 bytes**, including the portion of the buffer not filled with valid data by the reader. That is a logic bug especially prone to appearing when working with sockets, binary protocols, or results read from `InputStream.read(byte[])`.

**Practical rule:** choose `writeBytes` only when **the entire array is the payload**. If an array has a **capacity larger than the number of valid bytes**, you must use `write(b,off,len)` with `len` equal to the actual number of bytes holding data. This distinction is more important than memorizing method names.

## 12. Common Mistakes and Fixes

**Mistake 1 — "`writeBytes(b)` writes part of `b` when only a few bytes are valid."**  
False. It writes all `b.length` bytes; use `write(b,0,bytesValid)` when a receive buffer has unused space.

**Mistake 2 — "`write(b,2,5)` writes from index 2 to index 5."**  
False. It writes **5 bytes starting at index 2**, i.e., range `[2,7)`, if long enough. If you want `[2,5)`, pass `len=3`.

**Mistake 3 — "`off` is the overwrite position in `ByteArrayOutputStream`."**  
False. `off` is the starting position in **the source array**. BAOS **appends** data to the end.

**Mistake 4 — "You can use `out.writeBytes(b)` with any `OutputStream`."**  
False. `writeBytes(byte[])` is a method **of `ByteArrayOutputStream`**, not part of the standard `OutputStream` API.

**Mistake 5 — "`writeBytes(null)` is equivalent to writing an empty array."**  
False. `null` causes `NullPointerException`; to write zero bytes, pass `new byte[0]` or skip the operation intentionally.

**Mistake 6 — "`off=b.length, len=0` is always wrong."**  
False. An empty slice at the end of the array is valid and adds no bytes.

**Mistake 7 — "`writeBytes` will automatically encode a `String` or assume UTF-8."**  
False. It only accepts `byte[]`; to encode characters, call `text.getBytes(StandardCharsets.UTF_8)` beforehand.

**Mistake 8 — "`writeBytes` adds a 0-terminator byte like a C string."**  
False. Every byte in the array, including `0x00`, is written as data.

**Mistake 9 — "Calling both `writeBytes(b)` and `write(b,0,b.length)` won't duplicate data."**  
False. Two calls on the same stream **append the same data twice**.

**Mistake 10 — "`ByteArrayOutputStream` holds a reference to the source array, so modifying `b` changes old output."**  
False. BAOS copies the bytes. The example in section 4 explicitly checks that earlier contents do not change.

**Mistake 11 — "`writeBytes` is faster because it does not copy."**  
Incorrect per the API. A convenience method carries no zero-copy guarantee; performance comparisons require measurement, not inferring from the name.

**Mistake 12 — "`DataOutputStream.writeBytes(String)` and `ByteArrayOutputStream.writeBytes(byte[])` are the same API."**  
False. One accepts a `String` and processes `char`s by its own rule; the other accepts an already encoded/selected `byte[]`.

**Mistake 13 — "Both methods throw checked `IOException` like `FileOutputStream.write`."**  
Not for the direct signatures of `ByteArrayOutputStream.writeBytes` and `ByteArrayOutputStream.write(b,off,len)`. However, `OutputStream.write(...)` signatures **do** declare `IOException`; the compiler checks the static type.

**Mistake 14 — "`toByteArray()` returns the internal buffer directly to avoid copying."**  
False. The method returns a new array containing a copy of the valid bytes.

**Mistake 15 — "Once BAOS has written a payload, you must call `reset()` before every next write."**  
Not required; call `reset()` only when you **want to discard current data** and start accumulating again. If you want to append more, do not reset.

**Mistake 16 — "`ByteArrayOutputStream.writeBytes` is a Java 14-only API."**  
False. It has existed **since Java 11** and continues in Java 14/17/26. Only use it when targeting at least Java 11; the examples here run on Java 17+.

## 13. Checklist for Choosing the Right Overload

Before writing bytes to a BAOS, answer:

1. **What type is my variable?** `ByteArrayOutputStream` or generic `OutputStream`?
2. **How many valid bytes does array `b` contain?** Is it completely filled up to `b.length`, or only `bytesRead` bytes?
3. **Need the whole array or a slice?** Whole → `writeBytes(b)`; slice → `write(b,off,len)`.
4. **Is there any risk of `null`?** Both paths require a non-null array.
5. **Are `off`/`len` measured in bytes?** Do not use UTF-16 character counts in place of UTF-8 byte counts.
6. **Are you unintentionally appending data?** Every write appends; if starting fresh, explicitly create a new stream or `reset()`.
7. **Need to extract the result?** `toByteArray()` gets a copy; `writeTo(out)` transfers BAOS contents to a destination stream.
8. **Is it appropriate for the data size?** BAOS keeps bytes in RAM; consider streaming to file/network for very large payloads.
9. **Are there binary bytes that cannot display as text?** For QA, compare `byte[]` with `Arrays.equals` or inspect hex instead of calling `toString()` without a charset.
10. **Have you tested `off`/`len=0`, `null`, and out-of-bounds?** These boundaries prevent bugs when receive buffers are reused.

## 14. Self-Check Questions

**Q1.** How does `ByteArrayOutputStream.writeBytes(b)` relate to `write(b,0,b.length)`?  
**Answer:** Both are equivalent in whole-array writing behavior, according to the `ByteArrayOutputStream` Javadoc.

**Q2.** Given byte array `{10,20,30,40}`, what does `write(b,1,2)` write?  
**Answer:** Two bytes **20, 30** (indices 1 and 2).

**Q3.** Does `write(b,1,2)` overwrite two bytes in the stream starting at offset 1?  
**Answer:** No. Offset specifies a position in **the source array**; bytes are appended to the end of the stream.

**Q4.** An array has length 4096, but only 120 bytes were received; what should you use?  
**Answer:** `write(b,0,120)`. `writeBytes(b)` would write all 4096 bytes.

**Q5.** Is calling `write(b,b.length,0)` valid?  
**Answer:** Yes, it writes 0 bytes.

**Q6.** Does calling `writeBytes(null)` leave the stream unchanged?  
**Answer:** It throws `NullPointerException`; it is not a valid empty write.

**Q7.** Is calling `write(b,3,2)` when `b.length=4` valid?  
**Answer:** No, because it needs indices 3 and 4 while the array only goes up to 3; throws `IndexOutOfBoundsException`.

**Q8.** Why doesn't `OutputStream s = new ByteArrayOutputStream(); s.writeBytes(b);` compile?  
**Answer:** The static type `OutputStream` does not declare method `writeBytes(byte[])`. Use `s.write(b)` or the three-parameter version.

**Q9.** Should you use `writeBytes(text.getBytes())` without specifying a charset in a protocol requiring consistency?  
**Answer:** No. Use `text.getBytes(StandardCharsets.UTF_8)` to specify the encoding explicitly.

**Q10.** Does `toByteArray()` create a copy?  
**Answer:** Yes. It creates a new byte array containing the accumulated bytes.

**Q11.** Is `writeBytes` guaranteed to be faster than `write(b,0,b.length)`?  
**Answer:** No. It is a convenience method with the same whole-write contract, without a higher performance guarantee.

**Q12.** When is `writeTo(OutputStream)` more appropriate than `writeBytes(byte[])`?  
**Answer:** When data is already **inside the BAOS** and you want to transfer it to a **destination** stream. Conversely, `writeBytes` takes an external byte array to add into the BAOS.

## Official Documentation

- **Oracle Java SE 14 — ByteArrayOutputStream:** `writeBytes(byte[])` exists since Java 11 and is equivalent to `write(b,0,b.length)`; `write(b,off,len)` checks offset/length, `reset`, `toByteArray`, and `writeTo`: https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/io/ByteArrayOutputStream.html
- **Oracle Java SE 17 — ByteArrayOutputStream:** the same contract supported in Java 17+, including `writeBytes`, `write`, and `toString(Charset)`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ByteArrayOutputStream.html
- **Oracle Java SE 26 — ByteArrayOutputStream:** API Note still states equivalence, demonstrating the method remains applicable in modern Java: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ByteArrayOutputStream.html
- **Oracle Java SE 17 — OutputStream:** `write(byte[])` / `write(byte[],off,len)` overloads and equivalent contract when writing the full array; distinguishing checked `IOException`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/OutputStream.html
- **Oracle Java SE 17 — StandardCharsets:** defines UTF-8 used in examples, avoiding dependence on the environment's default charset: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html
- **Oracle Java SE 17 — HexFormat:** accurately formats binary bytes in hex: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html
- **Oracle Java SE 17 — DataOutputStream:** distinguishing `writeBytes(String)` from `ByteArrayOutputStream.writeBytes(byte[])`, avoiding Unicode text encoding bugs: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/DataOutputStream.html
