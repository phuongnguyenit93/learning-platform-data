# Searching Bits Backward with `BitSet.previousSetBit` and `previousClearBit` in Java

## 1. Problem and Desired Outcome

`java.util.BitSet` represents a set of bits with **non-negative** indices: each bit is in state `true` (*set*, equal to 1) or `false` (*clear*, equal to 0). Bit positions often represent occupied slots, enabled permissions, completion status, or a discrete set of indices. When you want to find the nearest state **to the left of** a mark, iterating index by index with `get(i)` is not always the clearest approach.

The two methods designed for backward search are:

~~~java
int setIndex = bits.previousSetBit(fromIndex);
int clearIndex = bits.previousClearBit(fromIndex);
~~~

This is a syntax illustration snippet, assuming `bits` is an initialized `BitSet` and `fromIndex` is the starting search index.

- `previousSetBit(fromIndex)`: finds the **largest index less than or equal to `fromIndex`** whose bit is `true`; returns `-1` if none is found.
- `previousClearBit(fromIndex)`: finds the **largest index less than or equal to `fromIndex`** whose bit is `false`; returns `-1` if none is found in the examined prefix.

Both search **backward in descending index order** and **include `fromIndex` itself**; they only query and **do not modify bits**.

**Learning objectives:** accurately determine return values, distinguish set/clear bits from the application's logical bounds, write safe backward traversal loops, handle `-1`/negative inputs, and use the search to find free positions in a finite domain.

**Version:** `previousSetBit` and `previousClearBit` were introduced in Java 7 and remain standard `BitSet` APIs on modern JDKs. The example is **compiled and run with Java 21**, requiring no old JDK or legacy techniques.

## 2. Exact Semantics and How to Read the Method Names

| Method | Bit sought | Search direction | Is the input mark checked? | When not found |
| --- | --- | --- | --- | --- |
| `previousSetBit(k)` | `true` / 1 | From `k` down to 0 | **Yes** | `-1` |
| `previousClearBit(k)` | `false` / 0 | From `k` down to 0 | **Yes** | `-1` |
| `nextSetBit(k)` (for comparison) | `true` / 1 | From `k` upward | **Yes** | `-1` |
| `nextClearBit(k)` (for comparison) | `false` / 0 | From `k` upward | **Yes** | For valid marks, can find a higher position because unset bits default to false |

In this lesson, the two **`previous...`** methods are the focus; the two `next...` methods are only used to contrast search direction. The argument is the **starting position**, not an element count, length, or start-end range.

For `k >= 0`, you can think of them as:

~~~text
previousSetBit(k)   = largest index i in [0, k] such that bits.get(i) == true
previousClearBit(k) = largest index i in [0, k] such that bits.get(i) == false
~~~

This is a **mathematical description**, not runnable Java code. Both searches return an **index**, not a boolean. If you want to check the bit at a single position, use `bits.get(index)`.

### 2.1. Visual Example

Suppose only indices `0, 3, 7, 10` are currently set:

~~~text
Index:  0  1  2  3  4  5  6  7  8  9 10 11
State:  1  0  0  1  0  0  0  1  0  0  1  0
                                   ^    ^
                      previous... from 10
~~~

- `previousSetBit(10) == 10`: the bit at mark 10 is set; returns **10 itself**.
- `previousClearBit(10) == 9`: the bit at mark 10 is set; the nearest clear bit to the left is at 9.
- `previousSetBit(9) == 7`: the nearest set bit not exceeding 9 is at 7.
- `previousClearBit(3) == 2`: mark 3 is set, so search continues to 2.
- `previousSetBit(2) == 0`: skips the clear bits at 2 and 1.
- `previousClearBit(1) == 1`: the bit at mark 1 is **already clear**, immediately returns 1.
- `previousClearBit(0) == -1`: the only bit 0 in `[0,0]` is set, so there are no clear bits in that range.

The most helpful mental model is: **start right at the mark, search backward, stop at the first matching bit**.

## 3. An Important Distinction: Clear Bits Exist Beyond the Set Portion

`BitSet` is not a fixed-length boolean array pre-allocated by the application. By the `BitSet` contract, any index not set to `true` defaults to **`false`**. Therefore:

~~~java
BitSet bits = new BitSet();
bits.set(10);

// Bit 100 is clear even though it is far past the highest set bit.
int result = bits.previousClearBit(100); // 100
~~~

This is an illustrative Java snippet (requires `import java.util.BitSet`). Mark 100 is valid, and bit 100 is clear; `previousClearBit(100)` returns **100**—it does **not** automatically restrict results to `[0, bits.length())`.

Conversely, `previousSetBit(100)` on this data returns **10**, because the highest set bit is 10. If a `BitSet` has no set bits at all:

~~~java
BitSet empty = new BitSet();

int lastSet = empty.previousSetBit(6);     // -1
int lastClear = empty.previousClearBit(6); // 6
~~~

There are no set bits, so searching for set returns `-1`. Meanwhile bit 6 itself is clear, so searching for clear returns `6`.

**Important consequence:** `previousClearBit(k)` does not return "the largest free position in my task list" unless **you explicitly specify `k` as the upper bound of that list**. If valid slots are `0..9`, search from `9`; if you search from `100`, Java can return 100 even though the application only has 10 slots.

### 3.1. `length()` and `size()` Are Not Business Bounds

- `bits.length()` is **the highest set bit index plus 1**; returns 0 if no bits are set. It does not represent how many slots the application has registered.
- `bits.cardinality()` is **the number of set bits**, not the last set bit's position. For set bits `{0,3,7,10}`, `cardinality() == 4` whereas `length() == 11`.
- `bits.size()` reflects **internal storage capacity in bits** at the time of the call, not an upper bound of business data; `BitSet` can grow capacity on demand.
- Conceptually, `BitSet` has clear bits at every unset non-negative position. Do not treat memory not yet allocated as "non-existent" just because `size()` is small.

To find a free slot in `[0, count - 1]`, you must know `count` from business logic, not guess it from `length()`/`size()`.

## 4. Complete Java 21 Program — Compile, Run, and Observe

Create the file `src/main/java/demo/ReverseBitSetExample.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.BitSet;
import java.util.List;

public final class ReverseBitSetExample {
    private ReverseBitSetExample() {}

    static List<Integer> collectSetDescending(BitSet bits) {
        List<Integer> indexes = new ArrayList<>();
        for (int i = bits.previousSetBit(bits.length() - 1);
                i >= 0;
                i = bits.previousSetBit(i - 1)) {
            indexes.add(i);
        }
        return indexes;
    }

    static List<Integer> collectClearDescending(BitSet bits, int upperInclusive) {
        if (upperInclusive < 0) {
            throw new IllegalArgumentException("upperInclusive must be >= 0");
        }
        List<Integer> indexes = new ArrayList<>();
        for (int i = bits.previousClearBit(upperInclusive);
                i >= 0;
                i = bits.previousClearBit(i - 1)) {
            indexes.add(i);
        }
        return indexes;
    }

    public static void main(String[] args) {
        BitSet bits = new BitSet();
        bits.set(0);
        bits.set(3);
        bits.set(7);
        bits.set(10);

        System.out.println("bits=" + bits);
        System.out.println("previousSetBit(9)=" + bits.previousSetBit(9));
        System.out.println("previousSetBit(10)=" + bits.previousSetBit(10));
        System.out.println("previousSetBit(2)=" + bits.previousSetBit(2));
        System.out.println("previousSetBit(100)=" + bits.previousSetBit(100));
        System.out.println("previousSetBit(-1)=" + bits.previousSetBit(-1));

        System.out.println("previousClearBit(10)=" + bits.previousClearBit(10));
        System.out.println("previousClearBit(3)=" + bits.previousClearBit(3));
        System.out.println("previousClearBit(1)=" + bits.previousClearBit(1));
        System.out.println("previousClearBit(0)=" + bits.previousClearBit(0));
        System.out.println("previousClearBit(11)=" + bits.previousClearBit(11));
        System.out.println("previousClearBit(100)=" + bits.previousClearBit(100));
        System.out.println("previousClearBit(-1)=" + bits.previousClearBit(-1));

        System.out.println("setDescending=" + collectSetDescending(bits));
        System.out.println("clearDescending(10)="
                + collectClearDescending(bits, 10));

        BitSet fullPrefix = new BitSet();
        fullPrefix.set(0, 5);
        System.out.println("fullPrefix=" + fullPrefix);
        System.out.println("fullPreviousClear(4)="
                + fullPrefix.previousClearBit(4));
        System.out.println("fullPreviousClear(5)="
                + fullPrefix.previousClearBit(5));

        BitSet empty = new BitSet();
        System.out.println("emptySet(6)=" + empty.previousSetBit(6));
        System.out.println("emptyClear(6)=" + empty.previousClearBit(6));
        System.out.println("maxClear="
                + bits.previousClearBit(Integer.MAX_VALUE));

        try {
            bits.previousSetBit(-2);
        } catch (IndexOutOfBoundsException ex) {
            System.out.println("previousSetBit(-2)=IndexOutOfBoundsException");
        }
        try {
            bits.previousClearBit(-2);
        } catch (IndexOutOfBoundsException ex) {
            System.out.println("previousClearBit(-2)=IndexOutOfBoundsException");
        }
    }
}
~~~

In the directory containing `src/`, use a JDK supporting Java 21 compilation:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/ReverseBitSetExample.java
java -cp out demo.ReverseBitSetExample
~~~

**Exact stdout** (tested):

~~~text
bits={0, 3, 7, 10}
previousSetBit(9)=7
previousSetBit(10)=10
previousSetBit(2)=0
previousSetBit(100)=10
previousSetBit(-1)=-1
previousClearBit(10)=9
previousClearBit(3)=2
previousClearBit(1)=1
previousClearBit(0)=-1
previousClearBit(11)=11
previousClearBit(100)=100
previousClearBit(-1)=-1
setDescending=[10, 7, 3, 0]
clearDescending(10)=[9, 8, 6, 5, 4, 2, 1]
fullPrefix={0, 1, 2, 3, 4}
fullPreviousClear(4)=-1
fullPreviousClear(5)=5
emptySet(6)=-1
emptyClear(6)=6
maxClear=2147483647
previousSetBit(-2)=IndexOutOfBoundsException
previousClearBit(-2)=IndexOutOfBoundsException
~~~

### Reading the Results by Group

**Set-bit search group.** For `{0,3,7,10}`, searching from 9 finds 7; from 10 finds 10; from 2 finds 0. Searching from 100 still finds 10, because no higher bit is set. Searching from `-1` returns `-1` — this is a sentinel case intentionally supported by Java.

**Clear-bit search group.** `previousClearBit(10)` returns 9 because mark 10 is set; `previousClearBit(1)` returns 1 immediately; `previousClearBit(0)` returns `-1` because bit 0 is set and there is no valid index below 0. Searching from 11 or 100 returns the mark itself because those bits are unset.

**Backward traversal.** `collectSetDescending` visits only set bits and produces `[10, 7, 3, 0]`. `collectClearDescending(bits, 10)` scans clear bits in 0..10 and returns `[9, 8, 6, 5, 4, 2, 1]`. Neither method modifies the input data.

**Fully set prefix.** `fullPrefix.set(0, 5)` sets bits **0, 1, 2, 3, 4** to true because the end argument of `set(fromIndex, toIndex)` is **exclusive**. Searching clear from 4 returns `-1`, while searching clear from 5 returns 5: bit 5 lies outside the set prefix and defaults to clear.

**Empty BitSet and maximum index.** There are no set bits, yet a clear bit still exists at 6. `previousClearBit(Integer.MAX_VALUE)` returns `2147483647` itself because that position is clear. The example only **queries once** rather than trying to enumerate every clear position down to 0.

**Negative arguments.** `-1` is a valid sentinel for both methods. `-2` throws `IndexOutOfBoundsException`. This differs from `BitSet.get(-1)`, `set(-1)`, or `clear(-1)`, which do not accept `-1` as a sentinel value.

## 5. Safely Traversing Set Bits Backward

A common traversal pattern:

~~~java
for (int i = bits.previousSetBit(bits.length() - 1);
        i >= 0;
        i = bits.previousSetBit(i - 1)) {
    System.out.println(i);
}
~~~

This is an **illustrative snippet in a context with variable `BitSet bits`**.

**Why is this pattern safe?**

1. `bits.length() - 1` is the highest set bit, if the BitSet is non-empty.
2. If the BitSet is empty, `bits.length() == 0`, so the search starts at `-1` and returns `-1`; the loop body never runs.
3. The condition `i >= 0` prevents treating the sentinel as a valid index.
4. Each iteration uses `i - 1` so it **does not pick up the same bit again**. If you wrote `previousSetBit(i)`, since the search includes the starting mark, the loop would make no progress and spin infinitely.
5. When `i == 0`, `i - 1 == -1`. `previousSetBit(-1)` returns `-1`, cleanly ending the loop without needing a special branch.

**Note:** this loop pattern assumes `bits` **is not modified during traversal**. `BitSet` is mutable and does not synchronize concurrent operations. When handling multithreaded data, use a snapshot or proper synchronization; do not assume the bit set stays unchanged if another thread can call `set`/`clear`.

### 5.1. Starting from a Specific Upper Bound

You do not always want to search from the highest set bit. If the problem only considers bits `0..maxIndex`:

~~~java
for (int i = bits.previousSetBit(maxIndex);
        i >= 0;
        i = bits.previousSetBit(i - 1)) {
    consume(i);
}
~~~

This illustrative snippet requires `maxIndex >= 0`, `bits`, and `consume` to be defined. It ignores any set bits with indices higher than `maxIndex` without needing to clear them.

If you only want the range `[lowerInclusive, upperInclusive]`, add a stopping condition:

~~~java
for (int i = bits.previousSetBit(upperInclusive);
        i >= lowerInclusive;
        i = bits.previousSetBit(i - 1)) {
    consume(i);
}
~~~

Validate `0 <= lowerInclusive <= upperInclusive` before iterating. The loop stops when the result falls below the lower bound or equals `-1`. Both upper and lower bounds here are **inclusive** by problem design.

## 6. Traversing Clear Bits Backward: You Must Choose a **Finite Range**

A loop finding free positions has the form:

~~~java
for (int i = bits.previousClearBit(upperInclusive);
        i >= 0;
        i = bits.previousClearBit(i - 1)) {
    System.out.println(i);
}
~~~

This illustrative snippet requires `upperInclusive >= 0`. Unlike traversing set bits using `bits.length() - 1`, traversing clear bits must rely on a **business-provided upper bound**, such as `slotCount - 1`.

If you write `previousClearBit(Integer.MAX_VALUE)` to "find the nearest free slot" without a bound, the method can return an index **far too large and completely outside the business domain**. The loop then continues decrementing through a pointlessly vast bit space, consuming significant time and resources.

### 6.1. Finding the Last Free Position in a Slot List

Suppose `occupied` marks used slots, and there are `slotCount` valid slots numbered 0..`slotCount - 1`. We want the free slot **closest to the end**:

~~~java
static int lastFreeSlot(BitSet occupied, int slotCount) {
    if (slotCount < 0) {
        throw new IllegalArgumentException("slotCount must be >= 0");
    }
    if (slotCount == 0) {
        return -1;
    }
    return occupied.previousClearBit(slotCount - 1);
}
~~~

This is a **compilable method when placed inside a class with `import java.util.BitSet`**. Results:

- If all slots `0..slotCount-1` are occupied, returns `-1`.
- If the last slot is free, returns `slotCount - 1`.
- If the last slot is used, searches backward for the nearest free slot.
- If `slotCount == 0`, returns `-1` instead of searching an empty domain.
- If `slotCount < 0`, throws an input error rather than silently treating it as an empty domain.
- Set bits with indices **outside the slot range** do not affect the result because the search mark is bounded.

This is a more practical application example than calling `previousClearBit(bits.length() - 1)`: the logical length of the slot domain and the highest set bit position are two concepts that can differ.

### 6.2. Searching Within an Arbitrary Interval

If you may only pick positions from `lowerInclusive` to `upperInclusive`:

~~~java
static int lastClearInRange(
        BitSet bits, int lowerInclusive, int upperInclusive) {
    if (lowerInclusive < 0 || upperInclusive < lowerInclusive) {
        throw new IllegalArgumentException("invalid range");
    }
    int found = bits.previousClearBit(upperInclusive);
    return found >= lowerInclusive ? found : -1;
}
~~~

This is an **illustrative method**. Returning `found >= lowerInclusive ? found : -1` prevents results to the left of the allowed range. For `previousSetBit`, simply swap in the corresponding call to find a set bit:

~~~java
int found = bits.previousSetBit(upperInclusive);
return found >= lowerInclusive ? found : -1;
~~~

Those last two lines are an **illustrative snippet inside the corresponding helper**, not a full second method. If `-1` denotes "not found", document it clearly since 0 is a completely valid index.

## 7. Distinguishing `-1` as Search Result vs. Valid Input

Both `previousSetBit` and `previousClearBit` have special handling for negative arguments:

| `fromIndex` value | Behavior |
| --- | --- |
| `>= 0` | Searches from this index, inclusive |
| `-1` | Immediately returns `-1` |
| `< -1` | Throws `IndexOutOfBoundsException` |

This differs from many index-based `BitSet` methods such as `get`, `set`, and `clear`, which require non-negative indices. Distinguish each API's rules rather than assuming all of `BitSet` permits `-1`.

Why is `-1` useful? When a loop is at index 0, `i - 1` evaluates to `-1`. The method returns the sentinel and the loop terminates naturally.

However, if the starting index is computed from untrusted data, **do not turn every negative number into "not found"**. `-2`, `-3`, and smaller values can indicate logic bugs; validate input bounds if they are computed from sizes, offsets, or user-supplied positions.

**Index-subtraction pitfall:** when a helper takes `slotCount` and calls `previousClearBit(slotCount - 1)`, handle `slotCount == 0` separately since there are no valid slots. For negative slot counts, reject them instead of relying on sentinel handling.

## 8. Comparison with a `get(i)` Loop and Other Traversal APIs

You could write a backward search index by index yourself:

~~~java
int found = -1;
for (int i = fromIndex; i >= 0; i--) {
    if (bits.get(i)) {
        found = i;
        break;
    }
}
~~~

This is an illustrative snippet finding a **set bit** with `fromIndex >= 0`. It inspects every index, potentially stepping through many consecutive clear positions.

By contrast:

~~~java
int found = bits.previousSetBit(fromIndex);
~~~

expresses the search intent directly and lets `BitSet` handle the internal bit representation. For sparse bit sets, traversing with position-search methods avoids application code checking every index. **Do not promise a specific complexity not guaranteed by the Javadoc**; benchmark if you need to optimize a particular workload.

### 8.1. When to Use `nextSetBit`, `nextClearBit`?

- Traversing **forward**, searching toward larger indices: use `nextSetBit` or `nextClearBit`.
- Traversing **backward**, searching toward smaller indices: use `previousSetBit` or `previousClearBit`.
- If you need all set indices, you can use `BitSet.stream()` in modern Java, but `stream()` yields set bits in **ascending order** and does not directly replace a backward loop when you need early exit from an upper bound.
- To check the state of **one** index, use `get(i)`; no backward search is needed.

Do not use `previousClearBit` to "set" or "clear" bits. It only searches. When you need to modify state, call `set`, `clear`, or `flip` at the appropriate position after validating business bounds.

## 9. Situations to Watch Out for When Data Changes

### 9.1. BitSet Does Not Carry the Problem's Index Limit

In an application managing 16 slots, `BitSet` may have storage capacity larger than 16 and clear bits at far-out positions. Store `slotCount` or `upperInclusive` separately when searching for free slots. Do not use `size()` instead of slot count, and do not assume `previousClearBit(999)` automatically stays within 16 slots.

### 9.2. Empty BitSet

An empty `BitSet` has `length() == 0` and `previousSetBit(k) == -1` for all `k >= 0`. Meanwhile, `previousClearBit(k) == k` for `k >= 0`. Whether the application treats this as "no slots exist" or "all slots are unused" is a decision **outside BitSet**.

### 9.3. Data Full in a Prefix

If all bits `0..4` are set, `previousClearBit(4) == -1`; yet `previousClearBit(5) == 5`. The method does not say "there are no clear bits anywhere"; it says **there are no clear bits in the range from the starting mark downward**.

### 9.4. Multiple Threads and Consistent State

`BitSet` is mutable; search methods do not automatically turn "find then mark" into an **atomic transaction**. For example, if two threads both run:

~~~java
int free = occupied.previousClearBit(lastSlot);
if (free >= 0) {
    occupied.set(free);
}
~~~

This is an **unsynchronized illustrative snippet**. Two threads can see the same free slot before either sets the bit. If unique slot allocation is needed, protect the find-and-mark operation with a lock, appropriate synchronization, or another concurrency-safe design. Do not rely on `BitSet` as a thread-safe slot allocator by default.

### 9.5. Overly Large Inputs

`previousSetBit(Integer.MAX_VALUE)` can find the nearest set bit if one exists; `previousClearBit(Integer.MAX_VALUE)` can return `Integer.MAX_VALUE` itself when that bit is clear. However, using an extremely large index to **initialize or set a bit at that position** can create huge memory demands. Querying clear bits and allocating new bits are two different operations.

Never feed an unexpectedly high result into `set(...)` without validating business bounds and resource budgets.

## 10. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Thinking `previousSetBit(k)` always starts at `k-1` | Misses a bit that is set right at the mark | Remember **it includes `k`** |
| Thinking `previousClearBit(k)` only searches inside `length()` | Can return an index past the highest set region | Use an upper bound **defined by the application** |
| Incrementing or keeping the mark unchanged after a match | Repeats the same bit just found | Use `i - 1` when traversing leftward |
| Writing `while (i > 0)` | Skips bit at position 0 | Use `i >= 0` and sentinel `-1` |
| Using `size()` to determine slot count | Confuses internal capacity with data domain | Keep `slotCount` separate |
| Using `cardinality()` as the last bit's index | Wrong when set bits are sparse | Use `length()-1` for last set bit, or business bound |
| Assuming `-1` is always an input error | Misunderstands valid backward loop termination | `-1` returns `-1`; only values below `-1` are rejected |
| Calling `previousClearBit` without bounding the valid free range | Picks far-away indices or runs pointless loops | Validate `upperInclusive`/`slotCount` |
| Forgetting that searching does not set/clear bits | Same free slot can be chosen twice | For allocation, call `set` inside proper synchronization |
| Assuming the return value is boolean | Uses wrong found condition | Check `index >= 0` before using |
| Using `BitSet` concurrently from multiple threads without protection | Risks inconsistency or duplicate allocations | Use synchronization or another suitable structure |

## 11. Self-Check Exercises

**Exercise 1.** A `BitSet` has bits set at `{2, 5, 9}`. What does `previousSetBit(8)` return? What does `previousSetBit(9)` return?

**Answer:** From 8, the nearest set bit is 5, so it returns `5`. From 9, bit 9 is set, so it returns `9`.

**Exercise 2.** With the same `{2, 5, 9}`, what do `previousClearBit(9)` and `previousClearBit(6)` return?

**Answer:** From 9, bit 9 is set and bit 8 is clear, so it returns `8`. From 6, bit 6 is clear, so it returns `6`.

**Exercise 3.** If all bits from 0 to 7 are set, does `previousClearBit(7)` return 8 because 8 is clear?

**Answer:** **No.** The method searches **backward** and does not go past mark 7; the result is `-1`. Only if you search from 8 is the result `8`.

**Exercise 4.** On an empty `BitSet`, what does `previousClearBit(500)` return? Does that confirm the application has at least 501 slots?

**Answer:** Returns `500` because that bit defaults to clear. It says **nothing** about how many valid slots the application has; that limit is managed by the application itself.

**Exercise 5.** Why is the loop `for (i = bits.previousSetBit(k); i >= 0; i = bits.previousSetBit(i))` dangerous?

**Answer:** `previousSetBit(i)` includes index `i` which is set, so it returns `i` again, causing an infinite loop. You must use `previousSetBit(i - 1)` after processing the current position.

**Exercise 6.** When `i == 0`, does calling `previousSetBit(i - 1)` fail? What about `previousSetBit(-2)`?

**Answer:** `previousSetBit(-1)` validly returns `-1` to terminate. `previousSetBit(-2)` throws `IndexOutOfBoundsException`.

**Exercise 7.** A system has `slotCount=5`; `occupied` has `{0,1,3,4}` set. What does `lastFreeSlot(occupied, 5)` return?

**Answer:** Returns `2`, because 4 and 3 are set while 2 is clear; it does not search positions outside 0..4.

**Exercise 8.** If `lastFreeSlot(occupied, 0)` is called, what is the proper result and why should `size()` not be used instead of 0?

**Answer:** Returns `-1` because the valid slot domain is empty. `BitSet.size()` is only storage capacity and cannot turn a 0-slot system into one with dozens of slots.

**Exercise 9.** Two threads concurrently call `previousClearBit(lastSlot)` and then `set(index)`. Can they pick the same slot?

**Answer:** Yes. Searching and setting are two separate operations, not atomic together. Synchronization is required if unique slot allocation is required.

## 12. Application Checklist

- [ ] Use `previousSetBit(k)` when searching for the nearest **1** bit from `k` down to 0.
- [ ] Use `previousClearBit(k)` when searching for the nearest **0** bit from `k` down to 0.
- [ ] Remember both inspect **`k` itself**, without automatically skipping the mark bit.
- [ ] Check `>= 0` before using a search result as a valid index.
- [ ] When iterating backward across multiple elements, continue from `i - 1` so you do not repeat the element just seen.
- [ ] Understand that `-1` is a supported sentinel; inputs `< -1` cause errors.
- [ ] For clear bits, always specify a business upper bound; do not infer bounds from `length()` or `size()`.
- [ ] Distinguish `length()` (highest set bit + 1), `cardinality()` (count of set bits), and `size()` (storage capacity).
- [ ] If a `[low, high]` range is needed, verify `low >= 0`, `high >= low`, and that the result is not less than `low`.
- [ ] Remember `previous...` only queries; it does not mutate the BitSet or synchronize allocation.
- [ ] Test all of: empty BitSet, bit 0, fully set prefix, mark above the last bit, `-1`, and `-2`.
- [ ] Use modern APIs and verify assumptions on the supported JDK.

## 13. Official Documentation

- [Java SE 21 Javadoc — BitSet.previousSetBit(int)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/BitSet.html#previousSetBit(int)): definition of backward set-bit search, `-1` return, and overly negative input errors.
- [Java SE 21 Javadoc — BitSet.previousClearBit(int)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/BitSet.html#previousClearBit(int)): definition of backward clear-bit search and boundaries.
- [Java SE 21 Javadoc — BitSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/BitSet.html): default clear-bit property, `length()`, `cardinality()`, `size()`, `set`, and `get` methods.
- [Java SE 21 Javadoc — BitSet.stream()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/BitSet.html#stream()): stream of set bit indices, suitable when ascending traversal is needed.

**Conclusion:** `previousSetBit` and `previousClearBit` are tools for finding bit positions in descending order, returning an **index** and including the starting point. The most important distinction is not syntax, but **how the bit domain is understood**: clear bits exist by default even beyond the set region, so finding free slots requires an explicit upper bound. Combining the `-1` sentinel with the `i - 1` step lets you write correct, concise backward loops without outdated APIs.