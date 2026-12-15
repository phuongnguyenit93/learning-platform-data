# Mismatch on Character and Numeric Buffers (Java 11+)

## Objective

Within the **Buffers and Compression** topic, we sometimes need to compare two data regions already loaded into `java.nio`: decoded characters, a sequence of measurements, coordinates, signal samples, or input/output bytes of a compression step. When you only need to know **where the first differing element is**, Java 11 adds `mismatch(...)` directly onto primitive buffers.

After this lesson, you will be able to:

- Explain accurately the meaning of `bufferA.mismatch(bufferB)` and its return values: `-1`, the differing index, or the common prefix length.
- Distinguish **an index relative to `position`** from an absolute index within the buffer.
- Use `CharBuffer` and numeric buffers `ShortBuffer`, `IntBuffer`, `LongBuffer`, `FloatBuffer`, `DoubleBuffer`; know that `ByteBuffer` has the corresponding API as well.
- Properly handle the `position..limit` region, cases where one buffer is a prefix of another, `NaN`, positive/negative zero, and Unicode characters.
- Choose the appropriate buffer type for the data being compared, especially when data originates from binary or compressed formats.

**Version:** the buffer `mismatch` methods below were introduced in **Java 11** and continue to be supported in modern JDKs. The examples use Java 11 APIs and can run on newer compatible Java versions.

## 1. Which Classes Have `mismatch`?

Buffer types in `java.nio` operate on different primitive elements:

| Buffer type | Each element is | Method | Unit of returned index |
| --- | --- | --- | --- |
| `ByteBuffer` | `byte` | `mismatch(ByteBuffer that)` | Bytes |
| `CharBuffer` | `char` | `mismatch(CharBuffer that)` | UTF-16 code units (`char`) |
| `ShortBuffer` | `short` | `mismatch(ShortBuffer that)` | `short` elements |
| `IntBuffer` | `int` | `mismatch(IntBuffer that)` | `int` elements |
| `LongBuffer` | `long` | `mismatch(LongBuffer that)` | `long` elements |
| `FloatBuffer` | `float` | `mismatch(FloatBuffer that)` | `float` elements |
| `DoubleBuffer` | `double` | `mismatch(DoubleBuffer that)` | `double` elements |

Basic syntax:

```java
int index = first.mismatch(second);
```

This is an **illustrative snippet**, requiring `first` and `second` to be two buffers of the **same type**. For example, `CharBuffer.mismatch(CharBuffer)` accepts a `CharBuffer`, not an `IntBuffer` directly. The base class `Buffer` does not provide a single generic `mismatch(Buffer)` method for all types.

Buffer types store sequences of primitive elements; use `mismatch` to compare the **logical content of the remaining region** without writing your own element-by-element comparison loop.

## 2. The Contract of `mismatch`: Comparing the Remaining Region

Each buffer has:

- `capacity()`: maximum capacity of the buffer, measured in elements of that buffer type.
- `position()`: starting index of the region to be read or written next.
- `limit()`: **exclusive** boundary at the end of the currently accessible region.
- `remaining()`: number of elements from `position` up to before `limit`, equal to `limit - position`.

Given two buffers `a` and `b`, `a.mismatch(b)` examines only the sequences:

```text
a[position(a) .. limit(a) - 1]
b[position(b) .. limit(b) - 1]
```

**The two sequences are compared starting from the first element of their remaining regions, even if their positions differ.** The resulting index is an element offset counted from **each buffer's own position**.

### Three return cases

| Comparison state | Return value |
| --- | --- |
| Both remaining sequences have equal length and all corresponding elements match | `-1` |
| First differing element at relative index `i`, before either sequence ends | `i`, starting from `0` |
| Every element of the shorter sequence matches the prefix of the longer sequence, but lengths differ | `min(a.remaining(), b.remaining())` |

If both sequences are empty, the result is `-1`. If one sequence is empty and the other is non-empty, the result is `0`: this indicates a **length difference**, not that "the element at index 0 of the empty sequence is wrong".

You can visualize it as:

```text
a remaining: [10, 20, 30]
b remaining: [10, 20, 31]
relative:      0   1   2
mismatch = 2

a remaining: [10, 20]
b remaining: [10, 20, 31]
relative:      0   1  [end of a]
mismatch = 2

a remaining: [10, 20]
b remaining: [10, 20]
mismatch = -1
```

Key point: the returned index is **not necessarily an absolute array index**, and in the prefix case, it **cannot be used to read an element from the shorter sequence**.

### Safely retrieving the differing elements

Suppose `a` and `b` are two `IntBuffer`s:

```java
int diff = a.mismatch(b);
if (diff == -1) {
    System.out.println("Equal remaining sequences");
} else if (diff < a.remaining() && diff < b.remaining()) {
    int leftValue = a.get(a.position() + diff);
    int rightValue = b.get(b.position() + diff);
    System.out.println(leftValue + " vs " + rightValue);
} else {
    System.out.println("One remaining sequence is a proper prefix");
}
```

This is an **illustrative snippet** using two existing `IntBuffer` variables `a` and `b`. `get(int)` is an **absolute** read method that does not move `position`. Only read this way if `diff` falls within both remaining regions. The snippet assumes the buffers are not concurrently modified between the comparison and the reads.

## 3. Complete Example for Characters and Numeric Types

The program below demonstrates:

- `CharBuffer`: finding the first differing character in two regions starting at `position = 4`.
- `IntBuffer`: finding a difference between two numeric sequences after skipping the first element.
- `ShortBuffer`: returning the prefix index when two regions have different lengths.
- `FloatBuffer` and `DoubleBuffer`: special comparison rules for `NaN` and `+0.0/-0.0`.
- `LongBuffer` and `ByteBuffer`: the same principle on their respective element types.
- `CharBuffer` with emoji: indices are counted in **UTF-16 code units**, not Unicode code points.

**File: `BufferMismatchDemo.java`** — Java 11+

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.DoubleBuffer;
import java.nio.FloatBuffer;
import java.nio.IntBuffer;
import java.nio.LongBuffer;
import java.nio.ShortBuffer;

public class BufferMismatchDemo {
    public static void main(String[] args) {
        CharBuffer charsA = CharBuffer.wrap("key:abc");
        CharBuffer charsB = CharBuffer.wrap("tag:abd");
        charsA.position(4);
        charsB.position(4);
        int diff = charsA.mismatch(charsB);
        System.out.println("char mismatch=" + diff);
        System.out.println("char values=" +
                charsA.get(charsA.position() + diff) + "/" +
                charsB.get(charsB.position() + diff));
        System.out.println("positions=" +
                charsA.position() + "," + charsB.position());

        IntBuffer intsA = IntBuffer.wrap(new int[] {99, 10, 20, 30});
        IntBuffer intsB = IntBuffer.wrap(new int[] {88, 10, 20, 31});
        intsA.position(1);
        intsB.position(1);
        System.out.println("int mismatch=" + intsA.mismatch(intsB));

        ShortBuffer shortsA = ShortBuffer.wrap(new short[] {1, 2});
        ShortBuffer shortsB = ShortBuffer.wrap(new short[] {1, 2, 3});
        System.out.println("short prefix=" + shortsA.mismatch(shortsB));

        FloatBuffer floatsA =
                FloatBuffer.wrap(new float[] {Float.NaN, +0.0f});
        FloatBuffer floatsB =
                FloatBuffer.wrap(new float[] {Float.NaN, -0.0f});
        System.out.println("float equal=" + floatsA.mismatch(floatsB));

        DoubleBuffer doublesA =
                DoubleBuffer.wrap(new double[] {Double.NaN, +0.0d});
        DoubleBuffer doublesB =
                DoubleBuffer.wrap(new double[] {Double.NaN, -0.0d});
        System.out.println("double equal=" + doublesA.mismatch(doublesB));

        LongBuffer longsA = LongBuffer.wrap(new long[] {4L, 5L});
        LongBuffer longsB = LongBuffer.wrap(new long[] {4L, 6L});
        System.out.println("long mismatch=" + longsA.mismatch(longsB));

        ByteBuffer bytesA = ByteBuffer.wrap(new byte[] {1, 2, 3});
        ByteBuffer bytesB = ByteBuffer.wrap(new byte[] {1, 2, 3});
        System.out.println("bytes equal=" + bytesA.mismatch(bytesB));

        CharBuffer emojiA = CharBuffer.wrap("a🙂b");
        CharBuffer emojiB = CharBuffer.wrap("a🙂c");
        System.out.println("emoji char mismatch=" +
                emojiA.mismatch(emojiB));
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 BufferMismatchDemo.java
java BufferMismatchDemo
```

If you want to verify Java 11 compatibility when using a newer JDK that supports target 11:

```bash
javac --release 11 -encoding UTF-8 BufferMismatchDemo.java
java BufferMismatchDemo
```

**Exact stdout:**

```text
char mismatch=2
char values=c/d
positions=4,4
int mismatch=2
short prefix=2
float equal=-1
double equal=-1
long mismatch=1
bytes equal=-1
emoji char mismatch=3
```

The example was **actually compiled with `javac --release 11 -encoding UTF-8`** and executed to verify every output line.

### Interpretation of each case

1. `charsA` and `charsB` have different four-character prefixes, but both are set to `position(4)`. The compared regions are `"abc"` and `"abd"`, so the first differing character has **relative index 2**. Calling `get(position + 2)` reads `c` and `d`.
2. After `mismatch`, the `position` of both `CharBuffer`s remains `4`. The comparison **does not consume** buffer elements like relative `get()` does.
3. Both `IntBuffer`s skip their initial elements `99` and `88` via `position(1)`; the remaining sequences are `[10, 20, 30]` and `[10, 20, 31]`, differing at relative index `2`.
4. `[1, 2]` is a prefix of `[1, 2, 3]`. `shortsA.mismatch(shortsB)` returns `2` because their remaining lengths differ, even though **there is no element `shortsA[2]`** to read.
5. `FloatBuffer` and `DoubleBuffer` treat two `NaN` values as equivalent, and likewise treat `+0.0` and `-0.0` as equivalent in buffer comparisons. Hence both examples return `-1`.
6. `LongBuffer` differs at relative element `1`, while the two `ByteBuffer`s have identical elements throughout and return `-1`.
7. The string `"a🙂b"` consists of `a` at UTF-16 index `0`, the emoji occupying **two** positions `1, 2`, and `b` at `3`. Replacing `b` with `c` makes `CharBuffer.mismatch` return **3**.

## 4. Do Not Confuse the `mismatch` Index with `position/limit/capacity`

Suppose the data looks like this:

```text
Buffer A:
absolute index:   0   1   2   3   4
data:           [ 9, 10, 20, 30, 99 ]
position = 1, limit = 4
compared region:    [10, 20, 30]

Buffer B:
absolute index:   0   1   2   3
data:           [ 8, 10, 20, 31 ]
position = 1, limit = 4
compared region:    [10, 20, 31]

mismatch = 2
absolute index in each buffer = position + 2 = 3
```

Elements beyond `limit` do not participate in the comparison, even if they lie within capacity. For instance, element `99` in Buffer A has no effect because `limit = 4`.

**Notes when constructing buffers:**

- `wrap(array)`: normally has `position = 0`, `limit = array.length`.
- `wrap(array, offset, length)`: sets `position = offset`, `limit = offset + length`. It does not automatically create a buffer with `position = 0` whose sequence consists solely of the slice.
- `slice()`: creates a view of the remaining region with `position = 0` and `limit` equal to the remaining element count; it shares underlying data with the original buffer but has its own position/limit.
- `duplicate()`: creates a view sharing the underlying content but with independent position/limit/mark.
- `asReadOnlyBuffer()`: can be read and compared with `mismatch`, but cannot be written to via `put(...)`.

If a buffer was just written using `put(...)`, remember to transition its state appropriately before reading or comparing, typically with `flip()`. Do not call `clear()` as a data-erasing operation: `clear()` only resets position/limit to prepare the buffer for writing and can cause a region containing stale data to be treated as "remaining".

### Practical example with `flip`

```java
CharBuffer first = CharBuffer.allocate(6);
first.put("ABC");
first.flip(); // position = 0, limit = 3

CharBuffer second = CharBuffer.wrap("ABD");
int index = first.mismatch(second); // 2
```

This snippet assumes `java.nio.CharBuffer` is imported. If `flip()` is forgotten, `first` has `position = 3` and `limit = 6`; the comparison will inspect a region other than the three characters just written, producing an unintended result.

## 5. How Character Buffers Differ from Numeric Buffers

### `CharBuffer` compares `char`, without understanding user-perceived Unicode characters

`CharBuffer` represents UTF-16 code units. Therefore:

- Comparison is **case-sensitive**; `'A'` and `'a'` differ.
- No automatic Unicode normalization is performed: two visually identical strings may have different code point sequences.
- Supplementary characters outside the BMP (such as many emojis) usually consist of **two `char` units** (a surrogate pair), so the mismatch position may differ from a count by Unicode code points or grapheme clusters.
- It does not automatically decode UTF-8: before comparing characters stored in bytes, you must use a decoder with the proper `Charset`, such as `StandardCharsets.UTF_8`.

If you need to compare by **Unicode code point**, you can convert to an `int` sequence first and use `IntBuffer`:

```java
IntBuffer pointsA =
        IntBuffer.wrap("a🙂b".codePoints().toArray());
IntBuffer pointsB =
        IntBuffer.wrap("a🙂c".codePoints().toArray());

System.out.println(pointsA.mismatch(pointsB)); // 2
```

This illustrative snippet requires `import java.nio.IntBuffer;`. At the code point level, `a` is at index `0`, `🙂` is at index `1`, and `b/c` is at index `2`. However, code points are also not synonymous with grapheme clusters and do not perform Unicode normalization automatically.

### `ShortBuffer`, `IntBuffer`, `LongBuffer`

Integer buffers compare **element values of the same type**. The mismatch index is measured in primitive elements, not bytes. For example, an `IntBuffer` mismatch at `2` means the third `int` element in the remaining region differs; you must not conclude that "the third byte differs".

When the original data is a byte stream from a binary format, you must know the **endianness (byte order)** and how bytes decode into numbers before comparing values. When creating a numeric view of a `ByteBuffer`, `ByteOrder` can change the numeric values read from the exact same bytes. Only use `mismatch` after confirming both sequences carry the same data-type semantics.

### `FloatBuffer`, `DoubleBuffer`: special cases

Element comparison in `FloatBuffer.mismatch` and `DoubleBuffer.mismatch` follows the comparison conventions of floating-point buffers:

- Two `NaN` values are considered **equivalent** for mismatch purposes, even if their internal bit representations differ.
- `+0.0` and `-0.0` are considered **equivalent**.
- Ordinary differing numeric values are still detected at the first differing element.

**Do not use `mismatch` on float/double to verify two bit sequences are bit-identical.** When you need a byte-for-byte check in a binary format, compare the raw bytes of that format (e.g., `ByteBuffer` over the same data region) or inspect bit representations according to the format contract. If you need to distinguish `NaN` payloads, `Float.floatToRawIntBits`/`Double.doubleToRawLongBits` can be useful in specialized algorithms; bit-conversion functions must also be applied intentionally according to the exact representation.

If an application requires *approximate* floating-point comparison with a tolerance, `mismatch` does not replace a tolerance check, such as checking `Math.abs(a - b) <= epsilon` according to defined business rules and `NaN`/infinity handling.

## 6. Comparison with `equals`, `compareTo`, and `Arrays.mismatch`

| Method | Question answered | Result |
| --- | --- | --- |
| `a.mismatch(b)` | "Where is the first differing element in the remaining region?" | Relative index, or `-1` |
| `a.equals(b)` | "Are the two remaining element sequences equivalent?" | `boolean` |
| `a.compareTo(b)` | "How do the two remaining element sequences compare lexicographically?" | Negative, 0, or positive |
| `Arrays.mismatch(arrayA, arrayB)` | "At what position do two **arrays** differ?" | Array index (or selected subrange via overload), or `-1` |

For **two buffers of the same type that remain stable during comparison**, `a.mismatch(b) == -1` means the two **remaining** sequences are equivalent, aligning logically with `a.equals(b)`. `compareTo` serves a different purpose and does not return the differing position.

`Arrays.mismatch` operates on arrays and array-range overloads; it **is unaware of a buffer's `position/limit`**. To compare data already in a `CharBuffer`/`IntBuffer`, using the buffer method avoids copying everything into an array and respects the remaining region.

## 7. Applications with Compressed Data and Block Comparisons

Compressed data often appears before or after a conversion step between bytes, characters, and numeric types:

1. **Need to know whether two compressed byte sequences are byte-for-byte identical:** use `ByteBuffer.mismatch` on the byte region to check. The result is a **relative byte** offset; two compressed outputs with different bytes may still decompress to the same content depending on format and metadata.
2. **Need to compare text after decompression:** decompress according to the format, decode using the right charset, then compare `CharBuffer` or the appropriate Unicode level. `CharBuffer.mismatch` does not decompress or decode UTF-8 automatically.
3. **Need to compare recovered numeric sequences:** establish the type, endianness, length, and record boundaries first, then compare the numeric buffers.
4. **Need to find the first difference between two data chunks:** `mismatch` returns a useful position to report where they diverge. It **does not verify cryptographic integrity** and does not replace hashes/digital signatures when security is required.

When data is processed across **multiple blocks**, each `mismatch` call compares only the remaining regions of the two buffers at the time of the call. To determine a global file/stream offset, the program must add the **count of elements processed in prior blocks**, while ensuring block splitting does not cut across record or character boundaries.

Do not claim a global byte offset solely from a `CharBuffer` or `IntBuffer` index: the index is in element units, whereas byte offsets depend on the charset/element size and data layout.

## 8. Correctness, Performance, and Memory

**Benefits:** `mismatch` expresses intent clearly, returns the first difference without requiring a manual loop, and avoids copying all data into a new collection. Where applicable, the JDK implementation can use platform-optimized intrinsics; however, you should not promise a fixed speedup factor.

**Complexity:** logically, it checks up to the first difference or the end of the shorter sequence. In the worst case, the amount of data inspected scales with `min(a.remaining(), b.remaining())`. The result does not return a full list of all differences; finding subsequent differences requires designing an appropriate traversal mechanism.

**State:** `mismatch` is a **comparison, not a buffer-consuming operation**; position and limit are not moved by the call. Views such as `slice()`/`duplicate()` maintain their own position/limit, though they may share underlying data.

**Concurrency:** if another thread is writing to shared buffer memory during the comparison, there is no reason to expect the result to reflect a consistent snapshot. You must synchronize or take snapshots as required by the application; `mismatch` does not guarantee atomicity across the whole sequence.

**Memory:** *direct* buffers and heap buffers can be compared if they are of compatible types. A read-only buffer can still be read for comparison. You do not need to copy to an array just to call `mismatch`, but you must respect data lifetimes when off-heap or memory-mapped file resources are involved.

## 9. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Treating the mismatch index as an absolute index | Reads the wrong element when `position != 0` | Use `position() + mismatch`, if the index is still valid |
| Calling `get(position + diff)` even when `diff == remaining()` | Accesses out of bounds on the shorter buffer | Check the prefix case first |
| Comparing the full capacity instead of the remaining region | Stale or out-of-bounds data enters the comparison | Set `position/limit` properly and remember `flip()` after writing |
| Thinking `mismatch == 0` means "completely different" | Misses the meaning "first element differs right at the start" or "one sequence is empty" | Interpret the three result categories properly: `-1`, differing element, differing length |
| Assuming `CharBuffer` returns indices in Unicode code points | Wrong positions for surrogate pairs/emojis | Distinguish UTF-16 `char` from code points |
| Using `FloatBuffer.mismatch` for exact bit comparison | Does not distinguish `NaN` payloads and sign of zero like raw data | Compare bytes/bits per format contract if needed |
| Comparing `IntBuffer`s without consistent endianness | The two sides may decode the same bytes into different values | Standardize byte order and input format |
| Comparing buffers of different types directly | Method signatures do not match | Convert to the same logical type under explicit rules |
| Using `mismatch` as a checksum or secure hash comparison | Does not address integrity/security | Use verification mechanisms suited to the requirement |
| Letting underlying data mutate concurrently | Results may be inconsistent | Synchronize or process stable snapshots |
| Using generic `Buffer` and calling `mismatch` | `Buffer.mismatch(Buffer)` does not exist | Use a concrete type such as `CharBuffer`, `IntBuffer` |

## 10. Exercises and Knowledge Check

**Exercise 1 — Relative position.** Given two `IntBuffer`s containing `[99, 1, 2, 3]` and `[88, 1, 2, 4]`, both with `position(1)`. Predict `mismatch`. **Answer:** `2`; the differing elements are `3` and `4` at absolute index `3`.

**Exercise 2 — Prefix.** Given `CharBuffer.wrap("cat")` and `CharBuffer.wrap("cater")`, both at position 0. **Answer:** `3`, indicating the shorter sequence has ended; do not access `get(3)` on the `"cat"` buffer.

**Exercise 3 — State.** After `first.put("ABC")` into `CharBuffer.allocate(8)`, you want to compare with `CharBuffer.wrap("ABC")`. What must you do? **Answer:** call `flip()` on the buffer you just wrote to set position to 0 and limit to 3 before calling `mismatch`.

**Exercise 4 — Unicode.** Compare `"a🙂b"` with `"a🙂c"` using `CharBuffer.mismatch` and using `IntBuffer.wrap(str.codePoints().toArray()).mismatch(...)`. **Answer:** UTF-16 `CharBuffer` returns 3; code point `IntBuffer` returns 2.

**Exercise 5 — Floating point.** Compare `FloatBuffer.wrap(new float[]{Float.NaN, -0.0f})` with a buffer containing `{Float.NaN, +0.0f}`. **Answer:** `-1`; if bit-level checks are required, a separate mechanism must be used.

**Exercise 6 — Remaining region.** Create two `LongBuffer`s with the same last two elements but different elements before `position`. What is the `mismatch` result? **Answer:** `-1` if **all remaining elements** on both sides are equal; content before `position` is not compared.

### Review checklist

Before writing a `mismatch` call, ask yourself: (1) Do both buffers have **the same element type and data semantics**? (2) Have `position/limit` properly framed the region to compare? (3) If a non-negative index is returned, is it a **differing element** or a **length difference**? (4) Is the index measured in bytes, UTF-16 units, or numeric elements? (5) For float/double, is bit-exactness required or is buffer equivalence sufficient? (6) Could anything be mutating the underlying data during the comparison?

## Official References

- [Oracle Java SE 11 — CharBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/CharBuffer.html): `mismatch(CharBuffer)` since Java 11, remaining region, position, and return values.
- [Oracle Java SE 11 — IntBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/IntBuffer.html): `mismatch` method and `int` element comparison rules.
- [Oracle Java SE 11 — ShortBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ShortBuffer.html), [LongBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/LongBuffer.html): the remaining integer buffers.
- [Oracle Java SE 11 — FloatBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/FloatBuffer.html), [DoubleBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/DoubleBuffer.html): floating-point comparison rules, `NaN`, and sign of zero.
- [Oracle Java SE 11 — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): comparing raw bytes in a buffer.
- [Oracle Java SE 25 — java.nio](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/package-summary.html): buffers and APIs still present in modern JDKs.

**Core principle:** `mismatch` answers **"at what relative index does the first differing element in the two remaining regions appear?"**. Properly understanding the **data type**, **index unit**, and **`position/limit` boundaries** matters far more than memorizing a one-line call.
