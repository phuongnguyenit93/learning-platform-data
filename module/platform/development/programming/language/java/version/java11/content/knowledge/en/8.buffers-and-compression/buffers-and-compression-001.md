# ByteBuffer.mismatch and the First Differing Index in Java 11+

## 1. Purpose and Scope

When working with **byte buffers** in Java NIO, especially binary data read from files, transmitted over a network, or produced by compression algorithms, we often need to know whether two data regions are identical and, if not, **where the first differing byte is**.

Since **Java 11**, `ByteBuffer` provides the method:

```java
int index = first.mismatch(second);
```

`ByteBuffer.mismatch(ByteBuffer that)` returns the **relative index** of the first differing byte between **the two remaining byte sequences**. This method remains supported in modern JDKs; it can be used with heap-backed buffers, direct buffers (`direct buffer`), and read-only buffers.

Minimal example:

```java
ByteBuffer a = ByteBuffer.wrap(new byte[] {10, 20, 30, 40});
ByteBuffer b = ByteBuffer.wrap(new byte[] {10, 20, 99, 40});

System.out.println(a.mismatch(b)); // 2
```

The first two bytes are equal; the byte at relative index `2` differs: `30` versus `99`. Therefore, the method returns **`2`**, not the count of differing bytes.

The scope of `mismatch` is the **actual byte content**; it does not automatically decode Unicode, decompress data, or compute a full-file offset.

## 2. Understanding Three ByteBuffer Concepts: position, limit, and remaining

`ByteBuffer` is a stateful region of bytes:

- **`capacity()`:** total capacity of the buffer.
- **`position()`:** current position, i.e., the start of the data region to operate on.
- **`limit()`:** ending boundary (exclusive of the limit position).
- **`remaining()`:** number of remaining bytes, equal to `limit() - position()`.

Example:

```text
ByteBuffer: [A, B, C, D, E, F]
Index:       0  1  2  3  4  5
                   ^           ^
              position=2     limit=6

Remaining: [C, D, E, F]
Relative index: 0, 1, 2, 3
```

Only the bytes from **`position` up to before `limit`** participate in the comparison. Bytes before `position` or after `limit` are not examined. Two buffers with different capacities can still compare equal if **their remaining sequences are identical**.

The `mismatch` method **does not advance `position`, does not change `limit`, and does not consume bytes**. If you change `position` or `limit` before the next call, the **data region being compared** itself will change.

## 3. Return Contract of mismatch

API signature:

```java
public int mismatch(ByteBuffer that)
```

Let `n = Math.min(a.remaining(), b.remaining())`. The return value means:

| Return value | Meaning |
| --- | --- |
| `-1` | The two remaining regions have the **same length** and all corresponding bytes are equal |
| `0 <= i < n` | The corresponding bytes at relative index `i` are the first differing pair of bytes |
| `n` (when remaining lengths differ) | The common `n`-byte prefix is identical; one buffer is a **proper prefix** of the other |

Note that if `n = 0` and one side has data while the other is empty, the result is **`0`**. If both remaining sequences are empty, the result is **`-1`**.

Examples:

| Remaining Buffer A | Remaining Buffer B | `a.mismatch(b)` | Why |
| --- | --- | --- | --- |
| `[1, 2, 3]` | `[1, 2, 9]` | `2` | Third byte differs |
| `[1, 2, 3]` | `[1, 2, 3]` | `-1` | Equal in both bytes and length |
| `[7, 8]` | `[7, 8, 9]` | `2` | B is longer, A is a prefix |
| `[]` | `[4]` | `0` | Empty prefix, lengths differ |
| `[]` | `[]` | `-1` | Two empty sequences are equal |

**Important:** when the result is `n` due to differing lengths, **there is no differing pair of bytes at index `n` in both buffers**. The shorter side has run out of data.

## 4. Mechanism for Finding the First Differing Byte

To understand how the result is determined, you can picture the following algorithm:

1. Start from `a.position()` and `b.position()`.
2. Inspect each relative offset `i = 0, 1, ...` less than the remaining byte count of **both** buffers.
3. If `a.get(a.position() + i) != b.get(b.position() + i)`, return `i`.
4. If the entire common region is identical but one side is longer, return the number of common bytes.
5. If lengths are equal and all bytes match, return `-1`.

This is a **conceptual model explaining the result contract**; the JDK may use an optimized implementation rather than looping byte-by-byte in this literal way.

Data is compared **byte-by-byte**, not as multi-byte integer values. `ByteOrder.BIG_ENDIAN` or `LITTLE_ENDIAN` affects how values are read/written with methods like `getInt()`, whereas `mismatch` examines the stored bytes directly; identical byte sequences compare equal even if byte orders differ.

## 5. Complete Runnable Program on Java 11+

Create the file **`ByteBufferMismatchDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public class ByteBufferMismatchDemo {
    private static void show(String label, ByteBuffer left, ByteBuffer right) {
        int lp = left.position();
        int rp = right.position();
        int ll = left.limit();
        int rl = right.limit();

        int index = left.mismatch(right);
        System.out.println(label + " = " + index);

        if (index >= 0) {
            if (index < left.remaining() && index < right.remaining()) {
                int a = Byte.toUnsignedInt(left.get(lp + index));
                int b = Byte.toUnsignedInt(right.get(rp + index));
                System.out.println("  values = " + a + "/" + b
                        + ", absolute = " + (lp + index) + "/" + (rp + index));
            } else {
                System.out.println("  common prefix; lengths differ");
            }
        }
        System.out.println("  position stable = "
                + (left.position() == lp && right.position() == rp)
                + ", limit stable = "
                + (left.limit() == ll && right.limit() == rl));
    }

    public static void main(String[] args) {
        show("first difference",
                ByteBuffer.wrap(new byte[] {10, 20, 30, 40}),
                ByteBuffer.wrap(new byte[] {10, 20, 99, 40}));

        show("equal remaining",
                ByteBuffer.wrap(new byte[] {1, 2, 3}),
                ByteBuffer.wrap(new byte[] {0, 1, 2, 3, 9})
                        .position(1).limit(4));

        show("proper prefix",
                ByteBuffer.wrap(new byte[] {7, 8}),
                ByteBuffer.wrap(new byte[] {7, 8, 9}));

        ByteBuffer a = ByteBuffer.wrap(new byte[] {99, 1, 2, 3, 4});
        ByteBuffer b = ByteBuffer.wrap(new byte[] {77, 55, 1, 2, 8, 4});
        a.position(1).limit(4);
        b.position(2).limit(5);
        show("different positions", a, b);

        ByteBuffer direct = ByteBuffer.allocateDirect(3);
        direct.put(new byte[] {1, 2, 3}).flip();
        ByteBuffer heap = ByteBuffer.wrap(new byte[] {1, 2, 3});
        show("direct vs heap", direct, heap.asReadOnlyBuffer());

        ByteBuffer big = ByteBuffer.wrap(new byte[] {1, 2, 3});
        ByteBuffer little = ByteBuffer.wrap(new byte[] {1, 2, 3});
        big.order(ByteOrder.BIG_ENDIAN);
        little.order(ByteOrder.LITTLE_ENDIAN);
        show("different byte orders", big, little);

        ByteBuffer empty = ByteBuffer.allocate(0);
        show("empty vs nonempty", empty, ByteBuffer.wrap(new byte[] {4}));
    }
}
```

Compile and run in the directory containing the file with JDK 11 or later:

```bash
javac --release 11 ByteBufferMismatchDemo.java
java ByteBufferMismatchDemo
```

**Output verified by running the actual program:**

```text
first difference = 2
  values = 30/99, absolute = 2/2
  position stable = true, limit stable = true
equal remaining = -1
  position stable = true, limit stable = true
proper prefix = 2
  common prefix; lengths differ
  position stable = true, limit stable = true
different positions = 2
  values = 3/8, absolute = 3/4
  position stable = true, limit stable = true
direct vs heap = -1
  position stable = true, limit stable = true
different byte orders = -1
  position stable = true, limit stable = true
empty vs nonempty = 0
  common prefix; lengths differ
  position stable = true, limit stable = true
```

Meaning of each case:

- **`first difference`:** the first difference is at offset `2`, with bytes `30` and `99` respectively.
- **`equal remaining`:** although the right buffer has a longer underlying array, `position(1).limit(4)` leaves only `[1,2,3]`, matching the left buffer, so it returns `-1`.
- **`proper prefix`:** `[7,8]` is a prefix of `[7,8,9]`, so it returns `2`. The `show` method intentionally does not call `get` at index `2` on the shorter buffer.
- **`different positions`:** the compared sequences are `[1,2,3]` and `[1,2,8]`; relative offset `2` translates to absolute positions `3` and `4`.
- **`direct vs heap`:** `mismatch` works regardless of memory allocation strategy, even when one view is read-only.
- **`different byte orders`:** the two byte sequences are identical so it returns `-1`; differing byte orders do not change byte-by-byte comparison.
- **`empty vs nonempty`:** one empty sequence and one sequence with a first byte ⇒ length difference right at offset `0`.
- The `position stable / limit stable` lines prove that `mismatch` and the absolute reads in the example do not alter the comparison bounds themselves.

## 6. Relative Index vs. Absolute Index

Consider:

```java
ByteBuffer left = ByteBuffer.wrap(new byte[] {99, 1, 2, 3, 4});
ByteBuffer right = ByteBuffer.wrap(new byte[] {77, 55, 1, 2, 8, 4});

left.position(1).limit(4);  // Remaining = [1, 2, 3]
right.position(2).limit(5); // Remaining = [1, 2, 8]

int index = left.mismatch(right); // 2
```

`index == 2` does **not** mean the differing bytes are both at absolute position `2`. The correct calculation is:

```java
int absoluteLeft = left.position() + index;   // 3
int absoluteRight = right.position() + index; // 4
byte leftByte = left.get(absoluteLeft);       // 3
byte rightByte = right.get(absoluteRight);    // 8
```

Each buffer can have a different `position`, so their absolute offsets differ. When working with a block from a large file, a file-wide offset also needs **the block start position added**; `mismatch` has no awareness of file offsets.

To safely read the first differing pair of bytes:

```java
int i = left.mismatch(right);
int minRemaining = Math.min(left.remaining(), right.remaining());

if (i == -1) {
    System.out.println("Both remaining regions are identical");
} else if (i == minRemaining) {
    System.out.println("Common prefix matches, lengths differ");
} else {
    byte x = left.get(left.position() + i);
    byte y = right.get(right.position() + i);
    System.out.println("Differing bytes: " + Byte.toUnsignedInt(x)
            + " vs " + Byte.toUnsignedInt(y));
}
```

This is a **code snippet meant to be placed inside a method that has `left`/`right` variables**, not a standalone program. `Byte.toUnsignedInt` only converts the value for display as `0..255`; it does not alter how differing bytes are determined.

## 7. How flip, slice, and duplicate Affect Comparisons

### `flip()` after writing

When writing to a buffer with `put`, `position` advances according to the newly written data. Before switching to read or compare the newly written content, you need to reset the boundaries:

```java
ByteBuffer data = ByteBuffer.allocate(3);
data.put(new byte[] {1, 2, 3});
data.flip(); // position=0, limit=3

ByteBuffer expected = ByteBuffer.wrap(new byte[] {1, 2, 3});
System.out.println(data.mismatch(expected)); // -1
```

If `flip()` is omitted, `position` usually sits at the end of the written section; `remaining` may be `0`. The result will reflect an **empty region**, causing the comparison against `expected` to behave unintentionally.

`flip()` switches the state to reading without erasing data. `clear()` only restores position/limit to prepare for writing; **it does not erase old bytes residing in memory**.

### `duplicate()` to select a region without touching the original state

```java
ByteBuffer source = ByteBuffer.wrap(new byte[] {9, 1, 2, 3, 9});
ByteBuffer view = source.duplicate();
view.position(1).limit(4); // Compare region [1,2,3]

ByteBuffer expected = ByteBuffer.wrap(new byte[] {1, 2, 3});
System.out.println(view.mismatch(expected)); // -1
System.out.println(source.position());       // 0
```

The view has independent `position`/`limit` from the original buffer. However, **the underlying byte content is shared**, because `duplicate()` does not copy the actual data.

### `slice()` creates a view whose relative index starts back at 0

After setting `view.position(1).limit(4)`, use:

```java
ByteBuffer sub = view.slice(); // position=0, remaining=3
System.out.println(sub.mismatch(expected)); // -1
```

The new `sub` view represents the exact remaining region, has `position=0`, and shares bytes with the source buffer. The `mismatch` method does not require two buffers to share the same capacity, allocation method, or backing array.

## 8. Comparison with Other APIs

| Method | Return type | Meaning |
| --- | --- | --- |
| `a.mismatch(b)` | `int` | First differing relative offset, or `-1` |
| `a.equals(b)` | `boolean` | Whether two `ByteBuffer`s have the same remaining byte sequence |
| `a.compareTo(b)` | negative/`0`/positive `int` | Compares **lexicographical order** of the two remaining regions |
| `Arrays.mismatch(byte[], byte[])` | `int` | First differing offset of **two byte arrays** |

When `a` and `b` are both `ByteBuffer`s, `a.mismatch(b) == -1` means the remaining sequences are identical, which is consistent with `a.equals(b)`. However, `equals` only returns true/false, whereas `mismatch` gives the offset.

`compareTo` does not return an offset. It compares lexicographical order based on signed `byte` values and lengths, thus returning negative/`0`/positive rather than the differing position.

Example:

```java
ByteBuffer a = ByteBuffer.wrap(new byte[] {1, 2, 3});
ByteBuffer b = ByteBuffer.wrap(new byte[] {1, 2, 8});

System.out.println(a.mismatch(b));     // 2
System.out.println(a.equals(b));       // false
System.out.println(a.compareTo(b) < 0); // true
```

`Arrays.mismatch` operates on byte arrays and has no awareness of a buffer view's `position`/`limit`. In particular, direct buffers and some read-only buffers do not expose an accessible backing array via `array()`. When you already have a `ByteBuffer`, use `mismatch` directly to preserve the exact bounds and avoid depending on how the buffer was allocated.

## 9. Applications with Binary Data and Compressed Data

**Detecting differences after data transmission:** if `expected` and `actual` contain aligned corresponding bytes, `mismatch` helps locate the first corrupted byte:

```java
ByteBuffer expected = ByteBuffer.wrap(new byte[] {5, 10, 15, 20});
ByteBuffer actual   = ByteBuffer.wrap(new byte[] {5, 10, 99, 20});

int offset = expected.mismatch(actual); // 2
```

**Comparing compression outputs:** `mismatch` can check whether two **compressed byte sequences** are byte-identical. However, identical data **after decompression** can have different compressed byte representations due to metadata, compression level, or container format. `mismatch` does not decompress automatically and does not prove whether two compressed files contain the same logical content.

**Large data streams:** when reading in blocks, remember to `flip()`, set `position/limit` properly, and track processed offsets. The `mismatch` index is an index **within the current block's remaining region**; to report a stream-wide offset, add the block's starting position. If the two sides chunk data differently, align the blocks to avoid false conclusions.

**Integrity and security:** `mismatch == -1` only proves that the two compared byte regions are equal; it does not authenticate origin or detect intentional tampering without another verification mechanism. The API does not guarantee data-independent comparison timing (constant-time); do not use it as a defense against timing attacks when comparing secret values.

## 10. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Treating `mismatch` as an absolute offset | Reads the wrong byte when the two `position`s differ | Add `position() + index` for **each buffer** |
| Reading a byte when the result equals `minRemaining` | Accesses past the shorter buffer in prefix cases | Only read if `index < remaining()` on **both sides** |
| Assuming `-1` means the entire capacity is identical | Ignores that bytes before position and after limit are not compared | Remember the API only compares **remaining** |
| Forgetting `flip()` after `put` | Compares an empty or unintended region | `flip` before switching to read/compare |
| Thinking `mismatch` advances `position` | Uses wrong buffer state in subsequent operations | Adjust `position` yourself if the program needs to consume bytes |
| Using `compareTo` as the first differing index | `compareTo` only returns ordering sign | Use `mismatch` |
| Calling `array()` on direct/read-only buffers | May lack an accessible backing array | Use `ByteBuffer.mismatch` directly |
| Assuming differing compressed bytes ⇒ decompressed content must differ | Confuses data representation layers | Decompress and compare logical data when that is the goal |

## 11. Self-Check Questions

**1.** What is the result for remaining sequences `[10, 20, 30]` and `[10, 20, 99]`?  
**Answer:** `2`, the third byte differs.

**2.** What is the result for remaining sequences `[7, 8]` and `[7, 8, 9]`? Can you read the byte at offset `2` of the shorter buffer?  
**Answer:** `2`; **no**, because the shorter side has run out of data—they only differ in length.

**3.** Buffer A starts at `position=3`, B at `position=10`. If `mismatch` returns `2` (and both remaining regions are longer than `2`), at which absolute indices is the first differing byte located?  
**Answer:** A at `3+2=5` and B at `10+2=12`.

**4.** Two buffers have different capacities, but their remaining regions are completely identical. What does `mismatch` return?  
**Answer:** `-1`; capacity does not determine equality of the remaining regions.

**5.** After calling `put(new byte[]{1,2,3})` on a newly allocated buffer, why do you need `flip()` before `mismatch`?  
**Answer:** Because `put` advances position; `flip` resets position to 0 and limit to the end of the written data so that those exact three bytes are compared.

## 12. Key Takeaways

`ByteBuffer.mismatch(ByteBuffer)` has been available since Java 11 and remains useful today:

- **`-1`:** the two remaining regions match in both bytes and length.
- **`i < minRemaining`:** relative offset of the first differing pair of bytes.
- **`i == minRemaining`:** one region is a prefix of the other, differing in length.

The returned value is a **relative index from each buffer's position**. To get an absolute offset, add `position()`; to read the bytes at the mismatch point, check that the index is within `remaining()` on **both buffers**. The method does not mutate position/limit state and does not decode or decompress data.

### Official Documentation

- [Java SE 11 — ByteBuffer.mismatch, Since: 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java SE 26 — Current ByteBuffer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java SE 26 — Buffer.position, limit, and remaining](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/Buffer.html)
- [Java SE 26 — Arrays.mismatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
