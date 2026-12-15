# Distinguishing Logical Length and Storage Capacity in Java BitSet

**Topic:** Java 7 — `BitSet`  
**Lesson:** Distinguishing logical length from storage capacity  
**Practice version:** Java 17+; uses `java.util.BitSet` and current APIs, avoiding reliance on memory details of a specific JDK build.

## 1. Why Does BitSet Have Both length() and size()?

`BitSet` is a collection of Boolean bits indexed **from 0**. You can think of each position as a switch: `true` if the bit is on, `false` if it has not been set or has been cleared. Unlike a fixed-length `boolean[]`, `BitSet` **can grow as needed**.

This is a common point of confusion for beginners: **internally reserved storage space** is not **the logical length of set bits**, and neither is synonymous with **the number of true bits**.

Three methods must be distinguished:

- **`length()`:** logical length, equal to **the highest set bit index plus 1**. If no bits are set, returns `0`.
- **`size()`:** the number of **bit positions that the current storage space can represent**. It reflects how the implementation reserves/stores bits, **not** the actual number of elements, nor a fixed business-data limit.
- **`cardinality()`:** the number of bits **currently set (true)**. This is the actual "count of how many flags are selected".

For example, if bit `2` and bit `9` are set:

```text
index:      9 8 7 6 5 4 3 2 1 0
value:      1 0 0 0 0 0 0 1 0 0

length()      = 10    (highest bit is 9)
cardinality() = 2     (only two bits are true)
size()        = currently available storage capacity;
                not necessarily equal to 10 or 2
```

`BitSet` **does not remember** that the business model intended "10 option slots" just because bit `9` was once set. If bit `9` is cleared, `length()` immediately drops to `3` when bit `2` is the highest remaining set bit. If bit `2` is also cleared, `length()` returns to `0`.

**Core takeaway:** If you need to represent exactly 10, 12, or 365 positions, you must store the **business domain width** separately. Do not use `BitSet.length()` or `BitSet.size()` in its place.

## 2. API Comparison Table

| Method | Measures | When set is empty | When setting a high bit | When clearing the highest bit |
| --- | --- | --- | --- | --- |
| `length()` | Highest true bit index + 1 | `0` | Increases to `index + 1` if index is new maximum | Can drop sharply |
| `size()` | Number of bits of current storage space | Depends on initialization/implementation | May grow to hold the new index | **Not a logical length measurement**; do not assume how space is reclaimed |
| `cardinality()` | Total number of true bits | `0` | Increases by 1 if the bit was previously false | Decreases by 1 if the bit was previously true |
| `isEmpty()` | Whether there are no true bits | `true` | `false` if any bit is set | `true` when all are cleared |
| `get(index)` | Value of a bit position | `false` for non-negative index | Does not change state | Does not change state |

For any `BitSet` in normal state:

```text
0 <= cardinality() <= length() <= size()
```

This is a useful relation for **understanding meaning**, not a conversion formula between metrics. Two `BitSet` instances with the same `length()` can have different numbers of true bits. Two `BitSet` instances with the same `cardinality()` can also have bits set at completely different positions.

### 2.1. Why Is size() Not a Stable Number to Put in a Protocol?

The JavaDoc describes `size()` as the number of bits of **space actually in use to represent bit values** and explicitly states that it is **implementation-dependent**. Common implementations store bits in machine words; expansion typically occurs in groups of words, so `size()` can be noticeably larger than `length()`.

**Do not rely on the following assumptions:**

- `size()` always equals `length()`.
- `size()` is always the number of bits the user is allowed to select.
- `size()` is always a fixed number across all JDK versions.
- `size() / 8` is the exact bytes of RAM used by the object (there is also object overhead, metadata, array headers, alignment, and allocation strategy).
- `clear()` will immediately return all allocated memory back to the system.

`size()` is useful when **observing relative capacity** and studying performance, not as a reliable value for defining business data sizes.

## 3. Constructor Only Gives Initial Capacity, Not a Logical Limit

Two common ways to create one:

```java
BitSet a = new BitSet();
BitSet b = new BitSet(128);
```

This is an **illustrative snippet inside a method** with `import java.util.BitSet;`. The constructor taking `int nbits` requests initial space large enough to **represent** bits at indices `0..nbits-1`. It **does not turn on** any bits and **does not forbid** calling `set` at an index greater than `nbits - 1`.

Immediately after `new BitSet(128)`:

- `length() == 0` because no bits are true.
- `cardinality() == 0`.
- `isEmpty() == true`.
- `size() >= 128` per the initial storage request.
- `get(127) == false`, even though storage has space for that position.

To turn bits on, you must call `set`; to enforce a **maximum limit**, application code must validate indices itself.

### 3.1. Runnable Example: Three Different Numbers

Create the file `BitSetDimensionsDemo.java`:

```java
import java.util.BitSet;

public class BitSetDimensionsDemo {
    public static void main(String[] args) {
        BitSet bits = new BitSet(128);

        System.out.println("new-length=" + bits.length());
        System.out.println("new-count=" + bits.cardinality());
        System.out.println(
                "reserved-space=" + (bits.size() >= 128));

        bits.set(3);
        bits.set(130);
        System.out.println(
                "after-set-length=" + bits.length());
        System.out.println(
                "after-set-count=" + bits.cardinality());
        System.out.println(
                "space-covers-length="
                + (bits.size() >= bits.length()));

        bits.clear(130);
        System.out.println(
                "after-clear-high-length=" + bits.length());
        System.out.println(
                "after-clear-high-count=" + bits.cardinality());

        bits.clear();
        System.out.println(
                "after-clear-all-length=" + bits.length());
        System.out.println(
                "after-clear-all-count=" + bits.cardinality());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 -Xlint:all BitSetDimensionsDemo.java
java BitSetDimensionsDemo
```

**Exact stdout:**

```text
new-length=0
new-count=0
reserved-space=true
after-set-length=131
after-set-count=2
space-covers-length=true
after-clear-high-length=4
after-clear-high-count=1
after-clear-all-length=0
after-clear-all-count=0
```

**Analysis:**

1. The constructor requests space for at least 128 positions, yet `length` and `cardinality` remain `0`. **Available capacity does not create true bits**.
2. `bits.set(3)` sets bit `3`; `bits.set(130)` sets bit `130`. Hence `length() == 131` and `cardinality() == 2`. This also proves `128` **is not an index ceiling**.
3. `bits.clear(130)` clears the highest bit. Bit `3` remains true, so `length() == 4`, even though bit 130 was previously set.
4. `bits.clear()` clears everything, bringing `length` and `cardinality` back to `0`. This lesson does not claim that Java must immediately reclaim a specific amount of memory on clear.

**Why not print a fixed `size()` in stdout?** The exact number can be affected by allocation strategy and JDK version. The example only checks **semantically meaningful invariants**; to observe your own machine, try adding `System.out.println(bits.size())` and note that it is a measurement **of that environment**, not a value for code to rely on.

## 4. Length Is the Highest Bit Position, Not Element Count

Suppose the true bits are at `{2, 1000}`:

- `length() == 1001`.
- `cardinality() == 2`.
- `size()` must be enough to represent index `1000`, and may be greater than `1001`.

An extremely sparse structure can have a huge `length` even when `cardinality` is just 1. Do not treat `length()` as a count of used elements.

### 4.1. Clearing the Highest Bit Reduces length()

`BitSet` does not store a "highest length ever reached" in `length()`. It reflects **the current bit state**.

If the set contains `{7, 63}`, `length() == 64`. After `clear(63)`, the highest remaining true bit is `7`, so `length() == 8`. If you `flip(7)` to clear the last bit, `length() == 0`.

Conversely, clearing a bit **below** the highest true bit only reduces `cardinality`, without necessarily reducing `length`.

### 4.2. Ranges Use an Exclusive Endpoint

`set(fromIndex, toIndex)`, `clear(fromIndex, toIndex)`, and `flip(fromIndex, toIndex)` operate on **[fromIndex, toIndex)**:

```java
bits.set(4, 8);    // Sets 4, 5, 6, 7; does not set 8.
bits.clear(6, 8);  // Clears 6, 7.
bits.flip(0, 4);   // Flips 0, 1, 2, 3.
```

This is **illustrative code** inside a method. A range like `set(0, 10)` sets 10 bits and makes `length() == 10` if no higher bit is already set. However, if you set the whole range and then clear bit `9`, `length()` drops to `9` (bit `8` is highest), rather than preserving the original width of 10.

### 4.3. Runnable Example on set, clear, and flip

Create the file `BitSetMutationsDemo.java`:

```java
import java.util.BitSet;

public class BitSetMutationsDemo {
    static void show(String event, BitSet bits) {
        System.out.println(
                event + "=" + bits
                + " length=" + bits.length()
                + " count=" + bits.cardinality());
    }

    public static void main(String[] args) {
        BitSet bits = new BitSet();
        bits.set(7);
        bits.set(63);
        show("initial", bits);

        bits.clear(63);
        show("clear-last", bits);

        bits.flip(7);
        show("flip-last", bits);

        bits.set(100, false);
        show("clear-false", bits);

        bits.flip(4, 8);
        show("flip-range", bits);

        bits.flip(4, 8);
        show("flip-again", bits);

        bits.set(0, 4);
        show("set-range", bits);

        bits.clear(1, 4);
        show("remove-range", bits);
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BitSetMutationsDemo.java
java BitSetMutationsDemo
```

```text
initial={7, 63} length=64 count=2
clear-last={7} length=8 count=1
flip-last={} length=0 count=0
clear-false={} length=0 count=0
flip-range={4, 5, 6, 7} length=8 count=4
flip-again={} length=0 count=0
set-range={0, 1, 2, 3} length=4 count=4
remove-range={0} length=1 count=1
```

**Additional notes:** `set(100, false)` is equivalent to clearing bit `100`. It does not increase the logical length to `101`, because no new true bit exists. `flip(4,8)` sets or clears each bit in the range: after the second flip, the bits are false again and `length()` returns to `0`.

`BitSet.toString()` prints **the list of set bit indices** such as `{4, 5, 6, 7}`, not a binary string `0000...`, and does not expose storage capacity.

## 5. The Most Important Case: Fixed Business Width

Suppose you design a flag set for **12 months**. Bit `0` represents January, bit `11` represents December. In practice, when most months are unselected, `BitSet.length()` can be `0`, `1`, `7`, or `12`. Nothing other than a separate domain variable guarantees that **exactly 12 positions belong to the business model**.

You must keep two independent concepts:

- `DOMAIN_WIDTH = 12`: the model has exactly 12 valid options.
- `BitSet`: only stores which months are currently selected; `length()` is merely a property of the highest currently set bit.

Do not write:

```java
// Wrong if you want to loop over all 12 months:
// for (int i = 0; i < months.length(); i++) {
//     render(months.get(i));
// }
```

If November and December are false, the loop above skips them, even though the UI still needs to display them.

Instead, loop up to `DOMAIN_WIDTH` and validate the index before calling `get`/`set`. This is especially important for bitsets representing permissions, schedules, fixed-slot states, days of the month, schema-defined flags, or protocols with an agreed-upon length.

### 5.1. Runnable Example: Wrapper That Properly Preserves Width

Create the file `FixedWidthBitSetDemo.java`:

```java
import java.util.BitSet;
import java.util.List;

public class FixedWidthBitSetDemo {
    static final class Months {
        static final int WIDTH = 12;
        private final BitSet enabled = new BitSet(WIDTH);

        void enable(int month, boolean value) {
            checkMonth(month);
            enabled.set(month - 1, value);
        }

        boolean contains(int month) {
            checkMonth(month);
            return enabled.get(month - 1);
        }

        List<Integer> selectedMonths() {
            return enabled.stream()
                    .map(index -> index + 1)
                    .boxed()
                    .toList();
        }

        String bits() {
            StringBuilder result = new StringBuilder(WIDTH);
            for (int index = WIDTH - 1; index >= 0; index--) {
                result.append(enabled.get(index) ? '1' : '0');
            }
            return result.toString();
        }

        int logicalLength() {
            return enabled.length();
        }

        int selectedCount() {
            return enabled.cardinality();
        }

        private static void checkMonth(int month) {
            if (month < 1 || month > WIDTH) {
                throw new IllegalArgumentException(
                        "month out of range: " + month);
            }
        }
    }

    static void print(String label, Months months) {
        System.out.println(
                label + " width=" + Months.WIDTH
                + " length=" + months.logicalLength()
                + " count=" + months.selectedCount()
                + " bits=" + months.bits()
                + " months=" + months.selectedMonths());
    }

    public static void main(String[] args) {
        Months months = new Months();
        print("initial", months);

        months.enable(1, true);
        months.enable(12, true);
        print("enabled", months);

        months.enable(12, false);
        print("disable-high", months);

        try {
            months.enable(13, true);
        } catch (IllegalArgumentException ex) {
            System.out.println("reject=" + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FixedWidthBitSetDemo.java
java FixedWidthBitSetDemo
```

```text
initial width=12 length=0 count=0 bits=000000000000 months=[]
enabled width=12 length=12 count=2 bits=100000000001 months=[1, 12]
disable-high width=12 length=1 count=1 bits=000000000001 months=[1]
reject=month out of range: 13
```

**Design analysis:**

1. `WIDTH` is a domain constant stored **separately** and does not change when bits are toggled. `bits()` always produces an exact 12-digit binary string, even when `length() == 0`.
2. The mapping between month and bit is always `index = month - 1`. If month 13 is passed, `checkMonth` rejects it; without this check, `BitSet` would **grow automatically**, silently accepting an out-of-model state.
3. `selectedMonths()` uses `BitSet.stream()` to traverse **only the true bits**, rather than using `size()` or a bit-by-bit counting loop. `IntStream.map` and `Stream.toList()` in the example are suitable for Java 17+.
4. After disabling month 12, `logicalLength()` drops back to `1` because month 1 is bit `0`; yet **the domain is still 12 months**.
5. If the class needs to let callers receive a copy of the `BitSet`, use `(BitSet) enabled.clone()`; do not return the internal mutable reference directly if that would allow breaking the width invariant.

**Reminder:** `new BitSet(WIDTH)` only configures initial space to reduce expansions in some implementations; **range validation** is what actually guarantees valid values.

## 6. When Do You Need length(), size(), or cardinality()?

Choose based on the question:

| Question | Right measurement |
| --- | --- |
| Are there any true bits? | `isEmpty()` or `cardinality() == 0` |
| How many true bits are there? | `cardinality()` |
| Where is the highest true bit? | If not empty, `length() - 1` |
| Need to represent all bits up to the highest true position? | `length()` |
| Does the object already have storage for enough bits? | `size()` as implementation capacity information |
| How many valid slots does this configuration have per schema? | **Separate `width`/`domainSize` variable** |
| How many bytes are needed to store the currently significant bits? | `toByteArray().length`, based on highest true bit |
| How many positions are set when there are large gaps? | `cardinality()`, not `length()` |
| Want to iterate over all true bits? | `stream()` or `nextSetBit()` |
| Want to iterate over all n positions for a form? | Loop with `domainSize`, using `get(index)` |

**Be careful with `length() - 1`:** when there are no true bits, `length() == 0` and subtracting yields `-1`. `-1` is not a valid index to pass to `get`/`set`. Check `isEmpty()` before using the highest bit.

## 7. Iterating Over BitSet: Set Bits vs. All Possible Positions

These are two distinct problems:

**A. Iterating over set bits** — for example, retrieving IDs of selected flags:

```java
for (int index = bits.nextSetBit(0);
        index >= 0;
        index = bits.nextSetBit(index + 1)) {
    process(index);
}
```

This is an **illustrative snippet**; `bits` and `process` belong to the application. `nextSetBit` finds the next true bit and returns `-1` if none remain. In modern code, `bits.stream()` is often more concise.

**B. Iterating over the entire valid domain** — for example, rendering 12 checkboxes:

```java
for (int index = 0; index < domainWidth; index++) {
    render(index, bits.get(index));
}
```

This is an **illustrative snippet**; `domainWidth` is defined by business logic. Do not replace `domainWidth` with `length()`, because trailing false bits in the domain would be skipped.

**Warning:** `nextClearBit(fromIndex)` finds the next false bit, including **beyond the last true bit**. It does not automatically stop at `length()` or `size()`. If the application iterates over unselected bits within a domain, you must bound the index by the domain width:

```java
for (int index = bits.nextClearBit(0);
        index < domainWidth;
        index = bits.nextClearBit(index + 1)) {
    renderMissing(index);
}
```

This is illustrative code; `index` is non-negative and `domainWidth` is the number of valid positions. In general-purpose code with very large indices, add `int` boundary checks before incrementing `index` to avoid overflow; do not design infinite loops over unbounded indices.

### 7.1. Runnable Example: Iterating Indices and Observing Clear Bits

Create the file `BitSetIterationDemo.java`:

```java
import java.util.ArrayList;
import java.util.BitSet;
import java.util.List;

public class BitSetIterationDemo {
    public static void main(String[] args) {
        BitSet bits = new BitSet();
        bits.set(1);
        bits.set(5);
        bits.set(20);

        System.out.println(
                "stream-indices="
                + bits.stream().boxed().toList());

        List<Integer> viaNext = new ArrayList<>();
        for (int index = bits.nextSetBit(0);
                index >= 0;
                index = bits.nextSetBit(index + 1)) {
            viaNext.add(index);
        }
        System.out.println("next-indices=" + viaNext);

        System.out.println(
                "next-clear-from-10=" + bits.nextClearBit(10));
        System.out.println("count=" + bits.cardinality());

        bits.clear();
        System.out.println(
                "empty-next-set=" + bits.nextSetBit(0));
        System.out.println(
                "empty-next-clear=" + bits.nextClearBit(0));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BitSetIterationDemo.java
java BitSetIterationDemo
```

```text
stream-indices=[1, 5, 20]
next-indices=[1, 5, 20]
next-clear-from-10=10
count=3
empty-next-set=-1
empty-next-clear=0
```

`BitSet.stream()` returns **the indices of true bits**, not a stream of Boolean values. `nextClearBit(10)` returns `10` because that bit is false; conceptually, false bits exist even if no "dedicated cell" has been allocated for that index.

**In extreme cases:** the `index + 1` increment pattern can overflow if handling position `Integer.MAX_VALUE`; teaching examples and most applications cannot allocate such a massive structure, but general-purpose APIs should still use explicit bounds and choose an appropriate traversal approach.

## 8. Logical Length and byte[] / long[] Representations

`BitSet` supports `toByteArray()` and `toLongArray()`, but the output is a **minimal compact representation of the significant bits**, not a full copy of the `size()` storage area.

By API contract:

- `toByteArray()` returns a `byte[]` of length `(length() + 7) / 8`, rounded up to bytes.
- `toLongArray()` returns a `long[]` of length `(length() + 63) / 64`, rounded up to 64-bit words.
- If no bits are true, both return a **zero-length array**.
- Trailing false bits **are not preserved as a fixed byte count**.
- `BitSet.valueOf(byte[])` and `BitSet.valueOf(long[])` construct a `BitSet` from the corresponding representation. For `byte[]`, bit numbering uses **little-endian bit numbering** within each byte (bit index `0` is the least significant bit of the first byte).

Thus, `new BitSet(256).toByteArray().length == 0` for a set with no bits enabled, even though the constructor requested storage space for at least 256 positions.

### 8.1. Runnable Example: Compact Payload vs. Domain Width

Create the file `BitSetWireFormatDemo.java`:

```java
import java.util.Arrays;
import java.util.BitSet;

public class BitSetWireFormatDemo {
    public static void main(String[] args) {
        BitSet flags = new BitSet(256);

        System.out.println(
                "reserved-length=" + flags.length()
                + " bytes=" + flags.toByteArray().length
                + " space-enough=" + (flags.size() >= 256));

        flags.set(0);
        flags.set(9);
        System.out.println(
                "value=" + Arrays.toString(flags.toByteArray()));
        System.out.println(
                "logical=" + flags.length()
                + " words=" + flags.toLongArray().length);

        flags.clear(9);
        byte[] compact = flags.toByteArray();
        System.out.println(
                "after-clear=" + Arrays.toString(compact)
                + " length=" + flags.length());

        byte[] fixed = Arrays.copyOf(compact, 4);
        System.out.println(
                "fixed=" + Arrays.toString(fixed));
        System.out.println(
                "roundtrip=" + BitSet.valueOf(fixed).equals(flags));

        flags.clear();
        System.out.println(
                "empty-bytes=" + flags.toByteArray().length
                + " logical=" + flags.length());
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BitSetWireFormatDemo.java
java BitSetWireFormatDemo
```

```text
reserved-length=0 bytes=0 space-enough=true
value=[1, 2]
logical=10 words=1
after-clear=[1] length=1
fixed=[1, 0, 0, 0]
roundtrip=true
empty-bytes=0 logical=0
```

**Interpreting each state:**

1. `new BitSet(256)` has no true bits yet, so **the compact payload is empty**. The number `256` is not written into the exported array.
2. Setting bit `0` and bit `9` produces a two-byte array `[1, 2]`: the first byte carries bit `0`, the second byte carries bit `9`. `length()==10`, which requires two bytes.
3. `toLongArray().length == 1` because the current true bits all fit within the first 64-bit group.
4. After clearing bit `9`, only bit `0` remains set: `length()==1` and the compact payload shrinks to `[1]`.
5. `Arrays.copyOf(compact, 4)` creates an **application-chosen 4-byte fixed representation**. `BitSet.valueOf(fixed)` restores the exact true bits, but does not automatically store "width=32" as a domain property. If a protocol truly needs a fixed width, specify the width, endianness, and padding rules explicitly.
6. Clearing everything makes `toByteArray()` return an empty array. The existence of internal storage does not have to be serialized.

**Important when writing protocols:** The JavaDoc for `valueOf(byte[])` specifies a particular bit order; non-Java receivers may use different numbering. Do not use `BitSet.toString()` as a formal wire format when stable binary data and a domain width are needed.

### 8.2. A Round-Trip Can Lose the "Intended Width"

Suppose two `BitSet` configurations both have no bits set: one application treats it as an 8-bit mask, while another treats it as 1024 bits. Both produce `byte[0]` when calling `toByteArray()`. If you transmit only this array, the receiver **cannot know the original width**.

Solutions:

- Send `domainWidth` as a separate metadata field in the message or schema.
- Or agree on a fixed mask length in the API/protocol.
- Or encode into a fixed byte count with padding, while **still specifying bit order and index meanings**.

`length()` is suitable for compacting up to the **highest true bit**, not for reconstructing an original width containing many trailing false bits.

## 9. BitSet Equality Is Based on Set Bits, Not Capacity

Two `BitSet` instances can be initialized with different `nbits` values while having **the same set of indices** enabled. They represent the same Boolean state and are considered equal by `BitSet.equals`; differences in `size()` do not determine equality.

Create the file `BitSetEqualityDemo.java`:

```java
import java.util.BitSet;

public class BitSetEqualityDemo {
    public static void main(String[] args) {
        BitSet small = new BitSet(8);
        BitSet large = new BitSet(4096);

        small.set(2);
        small.set(7);
        large.set(2);
        large.set(7);

        System.out.println(
                "same-bits=" + small.equals(large));
        System.out.println(
                "same-hash="
                + (small.hashCode() == large.hashCode()));
        System.out.println(
                "same-length="
                + (small.length() == large.length()));
        System.out.println(
                "counts=" + small.cardinality()
                + "," + large.cardinality());
        System.out.println(
                "large-space=" + (large.size() >= 4096));

        small.clear(7);
        System.out.println(
                "after-clear-length=" + small.length()
                + " equals=" + small.equals(large));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BitSetEqualityDemo.java
java BitSetEqualityDemo
```

```text
same-bits=true
same-hash=true
same-length=true
counts=2,2
large-space=true
after-clear-length=3 equals=false
```

This demonstrates:

- `equals` does not treat "initialized with 8 vs. 4096 bits of space" as a value difference.
- Two equal bitsets also have equal `hashCode` values per contract.
- When `small.clear(7)` runs, the set of true bits differs from `large`; `small.length()` becomes `3`, and the two bitsets are no longer equal.

**Consequence:** If two masks have the same true bits but belong to two different domains, `BitSet.equals` can still return true. **Domain width must participate in comparison at the enclosing data wrapper layer** if the business model requires width to be part of identity.

Semantic example: a mask `{1, 3}` for 8 permissions and a mask `{1, 3}` for 64 permissions have the same `BitSet` value, yet are not necessarily equivalent as business configurations if different positions have distinct meanings.

## 10. How Do Bitwise Operations Affect length()?

`BitSet` supports `and`, `or`, `xor`, `andNot`, and `flip`. They **modify the set of true bits**, so `length()` and `cardinality()` can also change.

| Operation | Meaning | Typical effect |
| --- | --- | --- |
| `a.or(b)` | Union of true bits | Can increase `length` if `b` has a higher bit |
| `a.and(b)` | Keeps only common true bits | Can lower `length` when the highest bit is cleared |
| `a.xor(b)` | Bits true on exactly one side | Can set or clear the highest bit |
| `a.andNot(b)` | Clears from `a` the true bits present in `b` | Can decrease `cardinality` and `length` |
| `a.flip(from,to)` | Inverts bits within a finite domain | Can increase or decrease `length` |

There is no unbounded "NOT all bits in the universe" operation, because logically `BitSet` has **infinitely many false bits** at unset indices; flipping infinitely many bits does not yield a finite result. When a complement is needed, you must **choose a valid width** and call `flip(0, domainWidth)`.

Illustrative example:

```java
BitSet selected = new BitSet();
selected.set(1);
selected.set(3);

BitSet complement = (BitSet) selected.clone();
complement.flip(0, 8);  // Complement within domain [0, 8).
```

This is a **snippet inside a method** with `BitSet` imported. `complement` sets `{0, 2, 4, 5, 6, 7}`. **Do not use `selected.length()` as `domainWidth`** if you want the complement across all 8 positions: since `selected.length() == 4`, `flip(0,4)` would miss the four positions `4..7`.

### 10.1. Cloning and Mutating the Right Object

Operations like `and`/`or`/`xor`/`flip` **mutate the receiver directly**. If inputs must remain immutable per business contract, create a `BitSet` copy first:

```java
BitSet result = (BitSet) original.clone();
result.and(filter);
```

This is a **snippet** where `original` and `filter` are `BitSet`s. `clone()` creates an independent copy of the bit set, though it does not make the original object immutable. Do not make decisions based on differences in `size()` of the clone; what matters is preserving **the true bits**.

## 11. get() Beyond Logical Length and Index Validation

An important behavior of `BitSet.get(int)`: for a **non-negative index** beyond the highest currently set bit, the normal result is `false`. That does not mean the index is valid in the business domain.

Example:

```java
BitSet flags = new BitSet();
flags.set(3);

boolean inUse = flags.get(1000);  // false, not "domain has 1001 slots".
```

This is a snippet. `get(1000)` returns false because that bit has not been set; simply reading does not expand the logical length.

Distinguish these error categories:

- `get(-1)`/`set(-1)`: invalid negative index, throws `IndexOutOfBoundsException`.
- `set(9999)`: **can be valid for BitSet** and request space expansion, even if the application only allows 12 slots.
- `get(9999)`: normally returns false because the bit is unset; does not indicate whether the index belongs to the domain.
- `clear(9999)`: does not guarantee shrinking/growing domain width; it simply clears the bit at that position.
- `set(from,to)` with `from > to`: range index error per API contract; do not use negative or inverted ranges.

Therefore, a wrapper such as `Months` in section 5 **must validate** indices itself before calling BitSet if a strict valid range is required.

## 12. Common Mistakes When Confusing length and size

| Mistake | Consequence | Replacement |
| --- | --- | --- |
| Using `bits.size()` as the number of business options | Displays extra "phantom" slots due to storage rounding | Use a separate `domainWidth` |
| Using `bits.length()` to render all checkboxes of a fixed form | Skips trailing false slots on the form | Loop up to `domainWidth` |
| Using `bits.length()` to count enabled options | Counts false gaps between set bits | Use `cardinality()` |
| Assuming `new BitSet(100)` has 100 true bits | In reality all bits start as false | Enable via `set` as needed |
| Assuming `new BitSet(100)` forbids `set(100)` | BitSet grows automatically, potentially breaking schema | Validate indices in a wrapper |
| Assuming `clear()` makes `size()==0` | `size()` is a storage-space property | Only assert `length()==0`, `cardinality()==0` |
| Serializing with `toByteArray()` and expecting width to remain | Trailing zero bytes are stripped | Store width in metadata/schema or pad by rule |
| Treating `size()/8` as RAM usage | Ignores overhead and implementation details | Use a profiler/measurement; do not treat as an invariant |
| Computing complement via `flip(0, bits.length())` | Fails to flip trailing false bits in the domain | `flip(0, domainWidth)` |
| Iterating false bits with `nextClearBit` without a range bound | Can iterate past the domain | Check `index < domainWidth` |
| Using `get(index) == false` to conclude an index is valid | BitSet does not know schema bounds | Validate bounds beforehand |
| Treating two bitsets with different capacities as unequal | `BitSet.equals` only inspects true bits | Compare `BitSet` and separate width metadata if needed |

## 13. When Is BitSet Appropriate, and When Do You Need Another Structure?

**BitSet makes sense when:**

- Each non-negative index corresponds to a Boolean flag.
- There are many bitwise or membership operations on a relatively compact index domain.
- You need to iterate over set indices using `nextSetBit()`/`stream()`.
- Domain width/bounds can be managed in application logic if fixed-size semantics are needed.

**Consider another option when:**

- You want **fixed length** as an object invariant: use `boolean[]` or a wrapper storing `width` and `BitSet`.
- Flags are a set of named constants: `EnumSet<E>` is usually more readable, gives type safety, and avoids off-by-one errors when mapping indices.
- Only a few very large indices are set: `BitSet` still needs representation space up to the high index region, so `Set<Integer>` or a dedicated sparse structure may be better.
- You need a serialized format with a strict schema: define encoding, version, width, and bit ordering yourself; do not treat `BitSet`'s internal layout as a wire protocol.

**On performance:** do not infer from `cardinality()==1` that memory usage is always tiny. If the single true bit has a very large index, `BitSet` may need a large storage area to hold it. Conversely, a large `length()` does not by itself tell you how many true bits exist. Measure with real data and pick the right structure.

**On thread safety:** `BitSet` is mutable and does not guarantee thread safety if multiple threads access/modify it concurrently without proper synchronization. Even a single `size()` or `length()` call does not produce an atomic snapshot of state undergoing modification. When sharing across threads, use clear synchronization/ownership or copy the data before analyzing it.

## 14. Checklist When Reviewing Code Using BitSet

1. **Define the domain:** are all non-negative indices valid, or only `0..width-1`?
2. **Clarify the question:** do you need the highest bit, the count of true bits, or the business size?
3. **Check `length()` call sites:** is it mistaken for fixed width or the count of set bits?
4. **Check `size()` call sites:** is an implementation property accidentally treated as an API or protocol contract?
5. **Check `cardinality()`:** if counting true bits, this is usually the right choice.
6. **Check indices/ranges:** zero-based mapping, index bounds, end-exclusive ranges, and negative cases.
7. **Check clear/flip paths:** clearing the highest bit can drop `length` unexpectedly; is the empty-bitset case tested?
8. **Check serialization/deserialization:** are domain width, endianness, and trailing-zero semantics preserved?
9. **Check equality:** if domain is part of value semantics, is width metadata compared alongside `BitSet.equals`?
10. **Check bit traversal:** do you intend to loop over true bits or all slots? Is `nextClearBit` bounded by width?
11. **Check memory:** can untrusted input supply indices that trigger huge allocations?
12. **Check concurrency:** are multiple threads mutating the same BitSet without a lock or snapshot?

## 15. Hands-On Exercises

**Exercise 1 — Three metrics:** run `BitSetDimensionsDemo`. Predict `length`, `cardinality`, and the condition `size() >= length()` at each step. Try `set(10000)` on an empty set and explain why the count is 1 while the logical length is large.

**Exercise 2 — Changing the highest bit:** run `BitSetMutationsDemo`, replacing `clear(63)` with `clear(7)`. Why does `cardinality` decrease while `length` stays `64`? Try clearing both and then setting a low bit.

**Exercise 3 — Fixed width:** run `FixedWidthBitSetDemo`. Add a `clearAll()` method that preserves `WIDTH=12`; try formatting 12 characters even when all bits are false. Write tests verifying that months 0 and 13 are both rejected.

**Exercise 4 — Byte format:** run `BitSetWireFormatDemo`, try `set(16)` and observe the byte count. Explain why clearing bit 16 shrinks the payload and why a receiver cannot automatically know how many trailing zero slots are needed.

**Exercise 5 — Equality:** run `BitSetEqualityDemo`. Try creating two bitsets with the same true bits but different initial capacities; check `equals` and `hashCode`. Design a `Mask(int width, BitSet bits)` record with defensive copying and an equality policy that includes width.

**Exercise 6 — Traversing indices:** run `BitSetIterationDemo`; compare `stream()` with `nextSetBit()`. For a 12-slot domain, write a method listing all slots that are still false without going past `11`.

**Exercise 7 — Choosing a structure:** an application has 3 million IDs, but only 100 very large IDs are selected. Compare the space required up to the highest true bit against the number of selected IDs to decide whether to use `BitSet` or a sparse structure.

**Exercise 8 — Bug review:** find and fix code that uses `for (int i=0; i<flags.size(); i++)` to display 24 permissions. Add tests for when the last permission is not enabled and when the BitSet was initialized with more space than 24.

## 16. Key Takeaways

- **`length()`** = highest true bit position + 1; 0 if there are no true bits.
- **`cardinality()`** = number of true bits; this is how you count enabled flags.
- **`size()`** = storage space currently held by the implementation to represent bits; **not** logical length, element count, or fixed domain capacity.
- **`new BitSet(nbits)`** reserves space; it **does not turn bits on** and sets no index ceiling.
- **Clearing the highest bit** can lower `length()`, yet says nothing certain about reclaiming all storage space.
- **If the domain is fixed**, store `width`/`domainSize` separately, validate indices yourself, and use width when formatting, iterating slots, or transmitting data.
- **`toByteArray()/toLongArray()`** produce a compact representation of significant bits; they do not automatically keep trailing zero slots or domain width.
- **`BitSet.equals`** compares the set of true bits, not the capacity requested in the constructor.
- **`nextSetBit()/stream()`** traverse true bits; traversing false bits or all slots requires an explicit finite domain.
- All principles above **still apply on Java 17+**; do not rely on internal word layout details, guess RAM usage, or assume cleanup behaviors not guaranteed by the API.

## Official Documentation

- [BitSet — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/BitSet.html): `length()`, `size()`, `cardinality()`, constructors, `set`/`clear`/`flip`, stream, byte/long arrays, and equality.
- [Arrays — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html): `copyOf` when padding payloads to an application-defined format.
- [EnumSet — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/EnumSet.html): suitable choice for flag sets based on named enums.