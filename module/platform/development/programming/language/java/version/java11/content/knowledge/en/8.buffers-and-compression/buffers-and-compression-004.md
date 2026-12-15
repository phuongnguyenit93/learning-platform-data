# Empty Buffers, Prefixes, and Differing Lengths When Comparing with `ByteBuffer.mismatch()` (Java 11)

## 1. Purpose and Scenarios

In applications handling files, network packets, binary data, or compressed output, you sometimes need to find **the first position where two byte sequences differ**. Starting in Java 11, `java.nio.ByteBuffer` provides:

```java
int mismatch(ByteBuffer that)
```

The method returns **the relative index of the first differing point**, or **`-1` when the two compared byte sequences are completely identical**. Three cases are most easily confused:

1. **Empty buffer**: no bytes left to read, even if memory has been allocated.
2. **Prefix**: all bytes of the shorter buffer match the beginning of the longer buffer, yet extra bytes remain.
3. **Differing lengths**: differing lengths do not necessarily return the shorter buffer's length immediately; if a byte differs earlier, the result is the earliest differing position.

This lesson focuses on `ByteBuffer.mismatch(ByteBuffer)` and the `position`, `limit`, and `remaining` states that determine the comparison range. These rules remain supported in modern JDKs. Similar methods exist on primitive buffer types such as `CharBuffer`, `IntBuffer`, and `LongBuffer`; examples here use bytes because they fit binary and compressed data.

After this lesson, you will be able to explain the exact result for every empty/prefix/length-mismatch case, convert a relative index to an absolute index to read bytes safely, work with buffers that have a non-zero `position`, and distinguish byte comparison from post-decompression content comparison.

## 2. What Does "Empty" Mean for `ByteBuffer`?

A `ByteBuffer` has these properties:

| Property | Meaning |
| --- | --- |
| `capacity()` | Maximum element capacity of the buffer, typically fixed after creation |
| `position()` | Index of the next element to be read or written by relative operations |
| `limit()` | Upper bound on positions permitted to be accessed |
| `remaining()` | Number of remaining elements: `limit() - position()` |
| `hasRemaining()` | `remaining() > 0` |

In the context of `mismatch()`, **an empty buffer means `remaining() == 0`**. Its `capacity()` does not have to be 0.

Example:

```java
ByteBuffer zeroCapacity = ByteBuffer.allocate(0);  // remaining = 0
ByteBuffer exhausted = ByteBuffer.wrap(new byte[] {1, 2});
exhausted.position(2);                              // remaining = 0

ByteBuffer fresh = ByteBuffer.allocate(2);          // remaining = 2
ByteBuffer emptyReadView = ByteBuffer.allocate(2);
emptyReadView.flip();                                // remaining = 0
```

These lines are a **snippet** placed inside a method, requiring `import java.nio.ByteBuffer;`.

Key distinctions:

- A freshly created `ByteBuffer.allocate(2)` has `position = 0`, `limit = 2`, and `remaining = 2`. Even though no bytes have been written, **it is not empty according to `remaining()`**; the newly allocated elements are initialized to 0.
- When you write data with `put(...)` and want to read back the written region, you normally call `flip()`: `limit` becomes the previous `position` and `position` resets to 0. If nothing was written before calling `flip()`, the read window has `remaining = 0`.
- `clear()` prepares the buffer for writing again and **does not erase old byte content**. After `clear()`, `remaining` may be greater than 0 even though the bytes in that region are not valid data to compare.
- `rewind()` resets `position` to 0 while keeping the current `limit`. You must know what data region `limit` previously represented.

**Conclusion:** compare **valid data regions already prepared for read mode**. If a buffer is still in write mode or `limit` is set wrongly, `mismatch()` may return a result that is technically accurate for the state yet wrong for your business intent.

## 3. Exact Rules of `mismatch()`

Given two buffers `a` and `b`:

```java
int index = a.mismatch(b);
```

The method examines the two sequences of **remaining bytes** in order:

- `a`: elements from `a.position()` up to before `a.limit()`.
- `b`: elements from `b.position()` up to before `b.limit()`.

Returns:

1. **`i >= 0`** if the elements at the first differing offset `i` differ, with `0 <= i < min(a.remaining(), b.remaining())`.
2. If all elements of the shorter region match **but the remaining lengths differ**, returns `min(a.remaining(), b.remaining())`. This is the case where one region is a **proper prefix** of the other.
3. If all comparable elements match **and the remaining lengths are equal**, returns **`-1`**.

The logic can be expressed as pseudocode:

```text
n = min(a.remaining(), b.remaining())
for i from 0 to n - 1:
    if a[positionA + i] != b[positionB + i]:
        return i
if a.remaining() != b.remaining():
    return n
return -1
```

The pseudocode illustrates **semantics**, not the JDK's internal implementation, and you do not need to reimplement this method in normal applications.

In particular, **`0` means "differs at the first position" or "only one side has data"**—never treat it as indicating two equal buffers. **Only `-1` indicates no mismatch**.

## 4. Matrix of Empty, Prefix, and Differing-Length Cases

The strings `"AB"`, `"ABC"` below represent **ASCII bytes**, not `String`s compared directly. Each string is placed into `ByteBuffer.wrap(bytes)` with `position = 0` and `limit = bytes.length`.

| Remaining bytes in `a` | Remaining bytes in `b` | `a.mismatch(b)` | Explanation |
| --- | --- | --- | --- |
| `""` | `""` | `-1` | Both empty, equal |
| `""` | `"A"` | `0` | No first byte in `a` |
| `"A"` | `""` | `0` | No first byte in `b` |
| `"ABC"` | `"ABC"` | `-1` | All bytes and lengths match |
| `"ABC"` | `"XBC"` | `0` | Differs at first byte |
| `"ABC"` | `"AXC"` | `1` | Differs at second byte |
| `"ABC"` | `"ABX"` | `2` | Differs at third byte |
| `"AB"` | `"ABC"` | `2` | `"AB"` is a prefix of `"ABC"`; missing byte at offset 2 |
| `"ABC"` | `"AB"` | `2` | Prefix in the reverse direction |
| `"ABC"` | `"AXYZ"` | `1` | Differs at index 1, **before** length difference is reached |
| `"AB"` | `"AB"` | `-1` | Common prefix is also the entire content of both |

**Three takeaways from the table:**

- Two empty buffers are considered identical, so the result is **`-1`**.
- One empty buffer and one buffer with bytes return **`0`**, because the maximum comparable common length is 0 while total lengths differ.
- If `a` has 2 bytes and `b` has 3 bytes, both starting with `"AB"`, `mismatch` is **`2`**. `2` is the index immediately after the common bytes and **does not exist in the shorter buffer**.

That last example is critical: when the result is the length of the shorter prefix, you cannot call `get(position + index)` on **both buffers** without a bounds check; one side will access at `limit` and throw `IndexOutOfBoundsException`.

## 5. Complete Java 11 Example, Compilation, and Output Verification

Create the file **`BufferMismatchEdgesDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public class BufferMismatchEdgesDemo {

    private static ByteBuffer ascii(String s) {
        return ByteBuffer.wrap(
                s.getBytes(StandardCharsets.US_ASCII));
    }

    private static void check(
            String label, ByteBuffer a, ByteBuffer b) {
        int difference = a.mismatch(b);
        System.out.println(label
                + ": remaining=" + a.remaining() + "/" + b.remaining()
                + ", mismatch=" + difference
                + ", equals=" + a.equals(b)
                + ", positions=" + a.position() + "/" + b.position());
    }

    public static void main(String[] args) {
        check("both-empty", ascii(""), ascii(""));
        check("left-empty", ascii(""), ascii("ABC"));
        check("right-empty", ascii("ABC"), ascii(""));
        check("identical", ascii("ABC"), ascii("ABC"));
        check("first-diff", ascii("ABC"), ascii("XBC"));
        check("middle-diff", ascii("ABC"), ascii("AXC"));
        check("short-prefix", ascii("AB"), ascii("ABC"));
        check("long-prefix", ascii("ABC"), ascii("AB"));
        check("diff-before-end", ascii("ABC"), ascii("AXYZ"));

        ByteBuffer window = ascii("!ABC?");
        window.position(1);
        window.limit(4);
        ByteBuffer expected = ascii("ABX");

        check("window", window, expected);
        int relativeIndex = window.mismatch(expected);
        int absoluteA = window.position() + relativeIndex;
        int absoluteB = expected.position() + relativeIndex;

        System.out.println("window first differing bytes: "
                + (char) (window.get(absoluteA) & 0xff)
                + "/"
                + (char) (expected.get(absoluteB) & 0xff));
        System.out.println("window indexes: relative="
                + relativeIndex + ", absolute="
                + absoluteA + "/" + absoluteB);

        ByteBuffer exhausted = ascii("Z");
        exhausted.position(exhausted.limit());
        check("exhausted", exhausted, ascii(""));

        ByteBuffer fresh = ByteBuffer.allocate(2);
        check("allocated", fresh, ascii(""));

        ByteBuffer flippedEmpty = ByteBuffer.allocate(2);
        flippedEmpty.flip();
        check("flipped-empty", flippedEmpty, ascii(""));
    }
}
```

Run with JDK 11 (or a newer JDK supporting `--release 11`):

```bash
javac --release 11 -encoding UTF-8 BufferMismatchEdgesDemo.java
java BufferMismatchEdgesDemo
```

**Exact output:**

```text
both-empty: remaining=0/0, mismatch=-1, equals=true, positions=0/0
left-empty: remaining=0/3, mismatch=0, equals=false, positions=0/0
right-empty: remaining=3/0, mismatch=0, equals=false, positions=0/0
identical: remaining=3/3, mismatch=-1, equals=true, positions=0/0
first-diff: remaining=3/3, mismatch=0, equals=false, positions=0/0
middle-diff: remaining=3/3, mismatch=1, equals=false, positions=0/0
short-prefix: remaining=2/3, mismatch=2, equals=false, positions=0/0
long-prefix: remaining=3/2, mismatch=2, equals=false, positions=0/0
diff-before-end: remaining=3/4, mismatch=1, equals=false, positions=0/0
window: remaining=3/3, mismatch=2, equals=false, positions=1/0
window first differing bytes: C/X
window indexes: relative=2, absolute=3/2
exhausted: remaining=0/0, mismatch=-1, equals=true, positions=1/0
allocated: remaining=2/0, mismatch=0, equals=false, positions=0/0
flipped-empty: remaining=0/0, mismatch=-1, equals=true, positions=0/0
```

**Explanation of each output group:**

1. `both-empty`, `exhausted`, and `flipped-empty` all have two empty remaining byte sequences, so `mismatch = -1` and `equals = true` even though `position` or `capacity` need not match.
2. `left-empty` and `right-empty` return `0`. Do not try to read byte 0 of an empty buffer; interpret this simply as **differing lengths at the initial boundary**.
3. `identical` has three bytes with no differing position, so `-1`.
4. `first-diff` and `middle-diff` show zero-based indexing. `diff-before-end` has lengths 3 and 4, but a differing byte already appears at offset 1, so the result is **1 rather than 3**.
5. `short-prefix` and `long-prefix` both return **2**, which is the remaining byte count of the shorter buffer, since the two bytes `A` and `B` match.
6. `window` has capacity 5, yet `position = 1`, `limit = 4`; only `"ABC"` is compared against `"ABX"`. The first differing byte is `C`/`X` at relative offset 2, corresponding to absolute indices 3/2.
7. `positions=1/0` after `mismatch` shows the call **does not consume bytes or change `position`**. This contrasts with relative `get()`, which advances `position`.
8. `allocated` shows that right after `allocate(2)`, `remaining = 2`, so it is not an empty buffer. `flipped-empty` shows that calling `flip()` when nothing was written makes the read window empty.

ASCII data was chosen so each character corresponds to one easily inspected byte. If you convert a Vietnamese `String` to UTF-8, a character can span multiple bytes; `mismatch` on `ByteBuffer` finds the **byte position**, not the Unicode character position.

## 6. Safely Accessing Bytes at the Mismatch Position

Given `index = a.mismatch(b)`, distinguish **three branches**:

```java
static String describe(ByteBuffer a, ByteBuffer b) {
    int index = a.mismatch(b);

    if (index == -1) {
        return "Identical remaining bytes";
    }

    if (index >= a.remaining() || index >= b.remaining()) {
        return "One buffer is a proper prefix of the other";
    }

    int aByte = Byte.toUnsignedInt(
            a.get(a.position() + index));
    int bByte = Byte.toUnsignedInt(
            b.get(b.position() + index));

    return "Different bytes at relative index "
            + index + ": " + aByte + " vs " + bByte;
}
```

This is an **illustrative method placed inside a class**, requiring `import java.nio.ByteBuffer`. It does not modify `position` because it uses absolute `get(int)`.

With `a = "AB"` and `b = "ABC"`, `index = 2` equals `a.remaining()`, so the method returns the prefix message **before calling `get`**. If you still called `a.get(a.position() + 2)`, it would access at `a`'s limit and throw `IndexOutOfBoundsException`.

`Byte.toUnsignedInt` converts a byte into an integer 0–255 for readable binary value printing. `ByteBuffer.get(int)` returns a signed `byte`; `mismatch()` itself compares byte values and does not need this conversion.

If `index >= 0` and is smaller than both `remaining()`, there are genuinely differing bytes at that position. The absolute index in each buffer is:

```text
absoluteIndexA = a.position() + index
absoluteIndexB = b.position() + index
```

Never treat `index` directly as an absolute index when a buffer has a non-zero `position`. Never use `a.array()[index]` as a general-purpose approach: direct or read-only buffers may not expose an accessible backing array, and a sliced buffer may also have a non-zero offset.

## 7. Prefix Is Not Synonymous with Full Equality

**Prefix** is a directional relation. The byte sequence `"AB"` is a prefix of `"ABC"`; conversely, `"ABC"` is not a prefix of `"AB"`. Meanwhile, the `mismatch` index when swapping the two buffers is still 2 because the first differing point is the boundary after the common prefix.

If business logic needs to ask "is `a` a prefix of `b`?", combine `remaining` and `mismatch`:

```java
static boolean isPrefix(ByteBuffer a, ByteBuffer b) {
    int aLength = a.remaining();
    int bLength = b.remaining();
    if (aLength > bLength) {
        return false;
    }
    int difference = a.mismatch(b);
    return difference == -1 || difference == aLength;
}
```

This is an **illustrative method** answering "is `a` a prefix of `b`", **including the case where both sequences are equal**. It returns:

| `a` | `b` | `isPrefix(a,b)` |
| --- | --- | --- |
| `""` | `""` | `true` |
| `""` | `"ABC"` | `true` |
| `"AB"` | `"ABC"` | `true` |
| `"ABC"` | `"AB"` | `false` |
| `"ABC"` | `"ABC"` | `true` |
| `"AX"` | `"ABC"` | `false` |

**Pay attention:** the formula has a subtle edge case. If `a` and `b` have the **same length, but their last byte differs**, `mismatch` is `aLength - 1`, so it returns `false`; do not confuse this with `aLength`, which can only occur when `a` is a proper prefix of a longer `b`. When both sequences are completely equal, `mismatch = -1`.

If a **strict/proper prefix** (strictly shorter) is required, add the condition `aLength < bLength`. An empty sequence is a prefix under the standard mathematical definition, though an application may forbid empty prefixes depending on its contract. In that case, add `aLength > 0`.

**Do not use `mismatch == a.remaining()` alone to test a directional prefix while omitting the size check.** For instance, if `a` is longer than `b` and `b` is a prefix of `a`, `mismatch` equals `b.remaining()`; that does not prove `a` is a prefix of `b`.

## 8. Position, Limit, and Data Windows

A physical buffer can hold headers, payloads, and trailers together. `mismatch()` uses only the active window, so it does not necessarily compare the entire storage region.

Example (Java 11 snippet):

```java
ByteBuffer packet = ByteBuffer.wrap(new byte[] {
        9, 10, 11, 12, 99
});
packet.position(1);
packet.limit(4); // Remaining sequence: [10, 11, 12]

ByteBuffer payload = ByteBuffer.wrap(new byte[] {
        10, 11, 12
});

System.out.println(packet.mismatch(payload)); // -1
System.out.println(packet.remaining());        // 3
```

Here `packet.capacity() == 5`, yet the compared slice is only three bytes. After calling `mismatch`, `packet.position()` is still 1.

Some ways to prepare the range:

- **`duplicate()`** creates a view whose `position/limit` state is initially independent while sharing the byte content. It can be used to adjust the comparison region without altering the caller's read state.
- **`slice()`** creates a view corresponding to the remaining region, with `position = 0` and `limit = remaining`, also sharing memory with the original buffer. When working with a slice's relative indices, remember they are measured from the start of the slice.
- **`asReadOnlyBuffer()`** gives a view that cannot be written through that reference, useful to prevent accidental edits; however, the data can still be modified via other references sharing the same backing storage.
- **`flip()`** is used when switching from write mode to read mode. `clear()` does not empty the data; it resets state for writing from the beginning.

You do not need to copy data just to run `mismatch`, but if the content could be modified concurrently or during comparison, the result may not reflect a consistent snapshot. Manage ownership, immutability, or snapshots when accuracy requires it.

## 9. Comparing `mismatch()`, `equals()`, and `compareTo()`

These three methods serve distinct purposes:

| Method | Returns | When to use |
| --- | --- | --- |
| `a.mismatch(b)` | `-1` if identical; otherwise first differing position | Need to know **where they differ**, including prefix/length differences |
| `a.equals(b)` | `true` if both remaining byte sequences match and have the same length | Only need to check **whether they are equal** |
| `a.compareTo(b)` | Negative / 0 / positive lexicographical order on remaining bytes | Need **sort order**, not the first differing position |

For `ByteBuffer`, two buffers with different `position` or `capacity` can still yield `equals == true` if their byte sequences from `position` to `limit` are identical. Absent concurrent modification, `a.mismatch(b) == -1` aligns with `a.equals(b)`.

For `ByteBuffer.compareTo`, a negative or positive value indicates **ordering** only, not the differing byte index. Do not use `compareTo` to locate a difference offset. Conversely, do not use `mismatch()` to infer greater/less ordering, because the return value is an **index**, not a comparison sign.

`Arrays.mismatch(byte[], byte[])` is a separate API directly for arrays. When you already have two `ByteBuffer`s (with `position/limit`), `ByteBuffer.mismatch` is generally cleaner than copying whole arrays. When you have two standalone `byte[]` arrays and want to compare from the start, `Arrays.mismatch` can be the right choice.

## 10. Relevance to Buffer Processing and Compressed Data

`ByteBuffer.mismatch` only compares **the bytes currently present in the two views**. It **does not decompress**, does not validate compressed data, does not understand record framing, and does not guarantee two inputs share the same business meaning.

Practical scenarios:

- **Checking magic bytes/headers:** read the leading bytes of a file or frame into a `ByteBuffer`, and use `mismatch` or a directional check against the expected prefix. If the data is shorter than the header, handle it as **insufficient data**, rather than trying to read a byte at the `mismatch` index.
- **Comparing two payloads:** if the requirement is **byte-for-byte** equality across two selected regions, `mismatch == -1` confirms they match. If you only need to check whether records share a prefix, use directional prefix logic.
- **Comparing two compressed byte streams:** two compressed streams may produce different bytes due to compression level, packaging, metadata, or implementation differences; differing bytes alone is not enough to conclude the original content differs. If you need to check **actual content**, decompress through a valid pipeline and compare the decompressed data as required.
- **Processing multiple chunks:** a final chunk may be shorter than previous ones. When calling `mismatch` per chunk, the result pertains only to the **current region**; maintain a global offset and handle chunk/EOF boundaries before concluding two files are identical.

Do not use `mismatch` as a cryptographic verification mechanism or signature/HMAC check. Finding the first differing position has data-dependent timing characteristics and provides no security guarantee when comparing secret tokens. For security-sensitive data, use proper cryptographic verification workflows and APIs instead of reasoning from mismatch positions.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `0` as equal | Misinterprets mismatch at first byte or one empty buffer | `-1` is the "no mismatch" value |
| Treating only `capacity() == 0` as empty | Misses buffers with `position == limit` | Check `remaining() == 0` |
| Treating `allocate(10)` as an empty buffer for comparison | Compares 10 zero-initialized bytes as if valid payload | Write data and prepare the read window with `flip()` |
| On a prefix result, calling `get(position + mismatch)` on both buffers | Accesses `limit` of the shorter buffer, throwing `IndexOutOfBoundsException` | Compare `index` against both `remaining()` counts first |
| Assuming differing lengths always return the shorter length | Misses earlier byte differences inside the prefix | `mismatch` prioritizes the first differing byte |
| Using relative index as absolute index | Reads the wrong byte when `position != 0` | Compute `position + index` per buffer |
| Using `array()[index]` on any `ByteBuffer` | Direct/read-only/slice buffers may lack array access or have an offset | Use `get(int)` on a valid view |
| Using `clear()` to erase data | Old bytes remain; `remaining` window expands | Remember `clear` only resets state for writing |
| Thinking `mismatch` changes `position` | Breaks downstream packet processing | `mismatch` only compares without consuming bytes |
| Comparing two data slices from wrong position or limit | Result does not reflect intended payload | Set `position/limit` or `slice` explicitly |
| Assuming differing compressed bytes mean differing original content | False conclusions about logical data | Compare decompressed data if content equality is required |
| Using `mismatch` to verify secret tokens | Lacks constant-time comparison guarantees | Use cryptographic verification primitives designed for this purpose |

## 12. Edge-Case Testing Checklist

When writing tests for buffer comparison logic, include at least:

1. **Empty/empty:** both have `remaining = 0` with potentially different `capacity/position`; expect `-1`.
2. **Empty/non-empty in both directions:** expect `0`.
3. **Equal and same length:** expect `-1`.
4. **Difference at first, middle, and last byte:** expect index 0, middle index, and last index respectively.
5. **Proper prefix in both directions:** expect the remaining length of the shorter buffer.
6. **Different lengths with an earlier differing byte:** expect the earlier differing index, not the full prefix length.
7. **Non-zero `position`:** expect exact relative index; after the call, `position` remains unchanged.
8. **Freshly allocated buffer, buffer after `flip`, exhausted buffer:** verify exact `remaining`.
9. **Slice/direct/read-only:** test on the remaining region instead of relying on `array()`.
10. **Business-level checks:** if comparing files or compressed streams, also test chunk boundaries, EOF, and decompressed content where required.

## 13. Practice Exercises

**Exercise 1.** `a` has remaining sequence `"CAT"`, `b` has `"CATER"`. What is `a.mismatch(b)`?

**Answer:** **`3`**. The first three bytes match; at offset 3, `a` has ended while `b` still has byte `E`.

**Exercise 2.** `a` has `"CAT"`, `b` has `"CXR"`. Result?

**Answer:** **`1`**. Differs at the second byte `A`/`X`.

**Exercise 3.** `a` has `position = limit = 5`, `b` has `position = limit = 0`. Buffer capacities may differ. Result?

**Answer:** **`-1`**, because both have 0 remaining bytes; `mismatch` ignores data outside the remaining window.

**Exercise 4.** `a` has 0 remaining bytes, `b` has 7 remaining bytes. May you call `a.get(a.position() + a.mismatch(b))`?

**Answer:** **No**. `mismatch` returns 0, yet `a.position() == a.limit()`, so no byte exists at that index.

**Exercise 5.** `a` has remaining `"ABCD"` with `position = 2`; `b` has remaining `"ABXD"` with `position = 5`. If the first differing byte is at offset 2 in both windows, what are the absolute indices to read in each buffer?

**Answer:** **4 for `a` and 7 for `b`**. `mismatch` returns relative index 2; absolute access must add each buffer's `position`.

**Exercise 6.** A buffer has `capacity = 100`, `position = 40`, `limit = 40`. Is it considered empty in `mismatch`?

**Answer:** **Yes**, because `remaining = 0`; the 100 bytes the buffer is capable of holding are not examined.

## 14. Key Takeaways and References

- In Java 11, `ByteBuffer.mismatch` compares **two remaining byte sequences** between `position` and `limit`.
- `-1` means **completely equal**, including empty/empty; `0` means difference at the first byte or one side is empty.
- If one side is a **proper prefix**, the result equals `min(remainingA, remainingB)`; this index is **invalid on the shorter buffer**.
- If a byte differs earlier, the method returns the first differing index, **not** automatically the shorter buffer's length.
- The returned index is **relative**; to read bytes, use `get(position + index)` after confirming `index < remaining` on both sides.
- `capacity` does not define the comparison region; `position/limit/remaining` is the state that matters.
- Byte comparison results do not prove that data is decompressed, structurally valid, or cryptographically authenticated.

Official API documentation, still applicable:

- [`ByteBuffer` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): `mismatch` (Since: 11), `equals`, `compareTo`, `slice`, `duplicate`, and buffer state.
- [`Buffer` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/Buffer.html): `position`, `limit`, `remaining`, `clear`, `flip`, and `rewind`.
- [`CharBuffer` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/CharBuffer.html): example of another buffer type providing `mismatch` since Java 11.
- [`ByteBuffer` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): confirms continued support of the API in modern JDKs.
