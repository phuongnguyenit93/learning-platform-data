# `ByteArrayOutputStream.writeBytes(byte[])` and Writing Byte Arrays in Java 11+

## 1. What Is `ByteArrayOutputStream` Used For?

`java.io.ByteArrayOutputStream` is an `OutputStream` that accumulates data **directly in memory**, inside a byte buffer that automatically expands. Each write **appends** new data after the bytes already present. You can retrieve the result via `toByteArray()`, check the stored byte count with `size()`, or call `reset()` to start accumulating again.

Starting in **Java 11**, this class adds the method:

```java
public void writeBytes(byte[] b)
```

The method takes **a `byte[]` array** and writes **all bytes** of the array to the end of the buffer. This API still exists and is supported on modern JDKs.

Short example:

```java
ByteArrayOutputStream output = new ByteArrayOutputStream();
output.writeBytes(new byte[] {1, 2, 3});
output.writeBytes(new byte[] {4, 5});
// output.toByteArray() contains [1, 2, 3, 4, 5].
```

The snippet illustrates the API and needs `import java.io.ByteArrayOutputStream;` in a complete program. `writeBytes` **does not insert separators**, **does not convert bytes to characters**, **does not create files**, and **does not send data over a network**: it only accumulates the supplied bytes into an in-RAM buffer.

## 2. How Does `writeBytes` Work?

By API contract, the call:

```java
output.writeBytes(data);
```

is equivalent in write behavior to:

```java
output.write(data, 0, data.length);
```

Where:

- `data` is a non-`null` source array.
- Index `0` is the first byte to take from the array.
- `data.length` is the **number of bytes** to write. The entire array is appended to the end of already-accumulated data.
- `writeBytes` returns `void`. It **does not declare checked exception `IOException`**; however, it can still throw runtime exceptions, such as `NullPointerException` when passed `null`.

Important point: `writeBytes` **copies the bytes** into the buffer. Mutating the input array **after writing** does not change the written bytes. `toByteArray()` likewise creates a **new array** containing a copy of the valid data; modifying the returned array does not alter the internal buffer.

Because the buffer grows automatically as needed, you do not have to pre-allocate an exact-sized array. However, memory used by the buffer and its copies still grows with total accumulated data.

## 3. Distinguishing Ways to Write Bytes

| Call on a `ByteArrayOutputStream` variable | Meaning | Checked `IOException` in called method signature |
| --- | --- | --- |
| `out.writeBytes(byte[] bytes)` | Writes the **entire** byte array; API since Java 11 | **No** |
| `out.write(byte[] bytes, int offset, int length)` | Writes `length` bytes starting at `offset` | **No**, because `ByteArrayOutputStream` overrides this method |
| `out.write(int value)` | Writes one byte, taking the **low 8 bits** of `value` | **No**, because `ByteArrayOutputStream` overrides this method |
| `out.write(byte[] bytes)` | Writes the entire array via the method inherited from `OutputStream` | **Yes**: `OutputStream.write(byte[])` declares `throws IOException` |

The last row is a Java detail that often surprises developers: `ByteArrayOutputStream` **does not override** `write(byte[])` itself, so this single-argument call still uses the inherited signature with `throws IOException`, even though the actual destination is an in-RAM buffer. If you write:

```java
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.write(new byte[] {1, 2, 3});
```

the enclosing method must **handle or declare `IOException`**. Conversely, the following two forms do not require handling checked `IOException` when the variable is declared as `ByteArrayOutputStream`:

```java
out.writeBytes(new byte[] {1, 2, 3});   // Java 11+
out.write(new byte[] {1, 2, 3}, 0, 3);  // Modern Java versions
```

If the variable is declared only as the supertype `OutputStream`, visible methods and checked exceptions depend on that **static type**; `writeBytes` is not a method of `OutputStream`. You cannot call `writeBytes` on a variable typed only as `OutputStream` without changing the design or performing an appropriate check/cast.

## 4. Complete Java Example and Exact Output

Create the file **`WriteBytesDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class WriteBytesDemo {
    public static void main(String[] args) {
        byte[] first = "Java".getBytes(StandardCharsets.UTF_8);
        byte[] second = " 11".getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream out = new ByteArrayOutputStream();
        out.writeBytes(first);
        out.writeBytes(second);

        System.out.println("text=" + out.toString(StandardCharsets.UTF_8));
        System.out.println("size=" + out.size());

        first[0] = (byte) 'X';
        System.out.println("afterInputChange=" +
                out.toString(StandardCharsets.UTF_8));

        byte[] snapshot = out.toByteArray();
        snapshot[0] = (byte) 'Y';
        System.out.println("snapshot=" +
                new String(snapshot, StandardCharsets.UTF_8));
        System.out.println("original=" +
                out.toString(StandardCharsets.UTF_8));

        byte[] numbers = {10, 20, 30, 40};
        out.write(numbers, 1, 2);
        System.out.println("bytes=" + Arrays.toString(out.toByteArray()));
        System.out.println("afterRangeSize=" + out.size());

        out.reset();
        out.writeBytes("Chào".getBytes(StandardCharsets.UTF_8));
        System.out.println("afterReset=" +
                out.toString(StandardCharsets.UTF_8));
        System.out.println("utf8ByteCount=" + out.size());
    }
}
```

Command to run with **JDK 17+** (the program also works from Java 11):

```bash
javac WriteBytesDemo.java
java WriteBytesDemo
```

**Exact stdout**:

```text
text=Java 11
size=7
afterInputChange=Java 11
snapshot=Yava 11
original=Java 11
bytes=[74, 97, 118, 97, 32, 49, 49, 20, 30]
afterRangeSize=9
afterReset=Chào
utf8ByteCount=5
```

How to read the output:

1. `first` has 4 UTF-8 bytes (`Java`) and `second` has 3 bytes (` 11`), so after two `writeBytes` calls, the decoded string is `Java 11` and `size() == 7`.
2. When `first[0]` is changed to `'X'`, the buffer still holds `Java 11`: the input data was **copied** during the write.
3. `toByteArray()` returns a copy. Changing `snapshot[0]` to `'Y'` only makes the copy display `Yava 11`, while `out` remains `Java 11`.
4. `out.write(numbers, 1, 2)` appends only `20, 30` (two elements starting from index 1), increasing total length from 7 to 9 bytes. The numbers `74, 97, 118, 97, 32, 49, 49` are the ASCII/UTF-8 byte codes of `Java 11`.
5. `reset()` resets the valid data size back to 0 to reuse the buffer. Then `writeBytes` writes `Chào` in UTF-8. The string has **4 Java characters** (`char`) but is represented by **5 UTF-8 bytes**, so `utf8ByteCount=5`.

## 5. Writing the Whole Array or Only a Slice?

Suppose a protocol has a `payload` array of 5 bytes, but only wants the middle 3 bytes:

```java
byte[] payload = {10, 20, 30, 40, 50};
ByteArrayOutputStream out = new ByteArrayOutputStream();

out.writeBytes(payload);       // Result: [10, 20, 30, 40, 50].
out.reset();

out.write(payload, 1, 3);      // Result: [20, 30, 40].
```

This is an **illustrative snippet** in a program importing `java.io.ByteArrayOutputStream`. There is no `writeBytes(byte[], offset, length)` overload in the `ByteArrayOutputStream` API. To write only a slice, use `write(byte[], int, int)`.

For `write(payload, off, len)`:

- `off` is the 0-based start index.
- `len` is the **byte count**, not the end index.
- `off` and `len` must be non-negative, and `len` must not exceed `payload.length - off`. Violations throw `IndexOutOfBoundsException`.
- `payload == null` throws `NullPointerException`. If `len == 0` with a valid array and valid `off`, no bytes are written.

Because of this distinction, a shared buffer array can contain unused regions; the developer writes only the meaningful bytes rather than accidentally emitting blank space to the output.

## 6. Strings and Bytes: Specify the Encoding Explicitly

`writeBytes` **does not accept `String`** and does not encode text. To accumulate text, choose a charset and convert it to bytes before writing:

```java
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.writeBytes("Xin chào".getBytes(StandardCharsets.UTF_8));

byte[] encoded = out.toByteArray();
String decoded = out.toString(StandardCharsets.UTF_8);
```

This snippet illustrates the API and requires importing `ByteArrayOutputStream` and `StandardCharsets`. Here `encoded` holds UTF-8 bytes; `decoded` is the string `"Xin chào"`.

Use `StandardCharsets.UTF_8` consistently on both ends when representing Vietnamese text or exchanging across systems. **Never infer byte counts from `String.length()`**: a single Unicode character can take multiple UTF-8 bytes, and the `byte[]` element count is the actual byte count. If the data is an image, ZIP file, binary encoding, or network protocol, keep it as `byte[]`; do not try to turn it into a `String` for writing.

Note on method naming: `ByteArrayOutputStream.writeBytes(byte[])` **differs** from `DataOutputStream.writeBytes(String)`. They belong to two different classes, accept different types, and have different write semantics. Do not pick an API merely because the name `writeBytes` matches.

## 7. Edge Cases and Exceptions

**Empty array:** `out.writeBytes(new byte[0])` is valid and adds no bytes. `size()` stays unchanged.

**`null` array:**

```java
out.writeBytes(null); // Compiles, but throws NullPointerException at runtime.
```

This is a runtime error due to invalid input; `null` is never treated as an empty array.

**Memory errors on write:** `ByteArrayOutputStream` stores all data in RAM; with very large data, the internal buffer and `toByteArray()` copies can cause memory pressure or `OutOfMemoryError`. If data is too large or continuous, prefer chunked processing to a real `OutputStream` (file, network, etc.) or an appropriate streaming API instead of always collecting everything in RAM.

**Closing the buffer:** `close()` on `ByteArrayOutputStream` has no effect on its contents, and methods remain usable after calling `close()`. You do not need `close()` to "flush" data to a file; to send contents to another `OutputStream`, use `writeTo(target)` or `target.write(out.toByteArray())`. When the destination is a file/socket, the real operation can throw `IOException` and requires managing the **destination's** resources.

**`toByteArray()` creates a copy:** calling it repeatedly on a large buffer can cost time and memory. When you only need the byte count, use `size()`; when transferring contents to another `OutputStream`, consider `writeTo(target)` to avoid creating an unnecessary intermediate copy.

## 8. Common Confusions

| Confusion | Correct understanding |
| --- | --- |
| `writeBytes` writes to a file | It appends data to a `ByteArrayOutputStream` in memory. To write a file, use an appropriate stream/file API. |
| `writeBytes` automatically converts `String` to bytes | The method accepts `byte[]`; encode `String` with an explicit charset beforehand. |
| `writeBytes` replaces all previous bytes | The method **appends**. Use `reset()` if you actually want to start over. |
| `writeBytes` and `write(b, off, len)` behave identically in all cases | `writeBytes` always writes the **entire** array; three-arg `write` writes **a slice**. |
| `toByteArray()` returns an internal array you can edit directly | It returns a **new copy**; modifying the copy does not affect the buffer. |
| `size()` gives the character count | `size()` counts **bytes**, not Unicode characters. |
| `out.write(byte[])` on `ByteArrayOutputStream` needs no checked exception handling | The single-arg `write(byte[])` is inherited from `OutputStream`, so its signature still has `throws IOException`. Use `writeBytes(byte[])` for the Java 11+ dedicated API. |

## 9. Self-Check Exercises

Suppose:

```java
ByteArrayOutputStream out = new ByteArrayOutputStream();
out.writeBytes(new byte[] {1, 2});
out.writeBytes(new byte[] {3});
out.write(new byte[] {4, 5, 6}, 1, 2);
```

**Question 1.** What is `Arrays.toString(out.toByteArray())`?

**Answer:** `[1, 2, 3, 5, 6]`: two `writeBytes` calls append 1, 2, 3; the final `write` takes only 5, 6.

**Question 2.** What is `out.size()`?

**Answer:** `5` bytes.

**Question 3.** If you execute `out.reset(); out.writeBytes(new byte[] {9});`, what is the result?

**Answer:** `[9]` and `size() == 1`.

**Question 4.** Which method should be used to put a small slice of an array into the stream?

**Answer:** `out.write(array, offset, length)`. If writing the whole array, use `out.writeBytes(array)`.

**Takeaway:** `ByteArrayOutputStream.writeBytes(byte[])` (Java 11+) **appends an entire byte array** to an in-RAM buffer, equivalent to `write(b, 0, b.length)`, without declaring checked `IOException`. Use `write(byte[], off, len)` to write a slice; use `toByteArray()` to obtain a data copy; use `StandardCharsets.UTF_8` whenever converting text.

**Official API references:** [Oracle Java SE 11 — `ByteArrayOutputStream`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/ByteArrayOutputStream.html) and [Oracle Java SE 25 — `ByteArrayOutputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ByteArrayOutputStream.html).
