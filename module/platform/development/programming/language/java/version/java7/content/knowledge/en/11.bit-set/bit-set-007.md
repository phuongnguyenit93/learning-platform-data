# Index Bounds, Empty Sets, and Sharing `BitSet` Across Multiple Threads

## 1. Purpose and Scope

`java.util.BitSet` is a **mutable** data structure used to store binary flags at positions numbered by **non-negative integer indices**. Each bit has two states: `false` or `true`. `BitSet` grows its representational capacity automatically as needed, making it suitable for tracking processed positions, permissions/feature flags by integer ID, index sets, and bitwise operations.

This lesson focuses on three categories of commonly misunderstood bugs:

1. **Index bounds:** indices start at 0; range operations are start-inclusive, end-exclusive; negative indices are rejected; distinguish API-enforced bounds from application-enforced **business** bounds.
2. **Empty sets:** `isEmpty()`, `length()`, `cardinality()`, and `size()` **do not mean the same thing**. A `BitSet` with allocated capacity can still have no bits set.
3. **Sharing across multiple threads:** `BitSet` is **not thread-safe** under concurrent access without external synchronization. Do not rely on `volatile`, disjoint indices, or ad-hoc test runs to conclude reads/writes are safe. Manage ownership, a consistent synchronization policy, or independent read snapshots.

After this lesson, you will be able to:

- Accurately predict the results of `set`, `get`, `clear`, `flip`, `get(from,to)`, `nextSetBit`, and `previousSetBit` at key boundaries.
- Know when `IndexOutOfBoundsException` occurs and when `-1` is a **valid return value** rather than a bit index.
- Pick the right emptiness check and avoid confusing `size()` capacity with element count.
- Write loops iterating over set bits that do not fail when `nextSetBit` returns `-1` or approaches `Integer.MAX_VALUE`.
- Know how to synchronize **both reads and writes**, create copies via `clone()` under the same lock, and handle `stream()` safely when the source data can change.
- Write Java 17+ code with boundary tests; pick another data structure if frequent concurrent updates are needed without a shared lock.

**Version context:** `BitSet` is **not a new Java 7 class**; it has existed since early JDKs. However, `previousSetBit(int)`, `previousClearBit(int)`, and representation-conversion methods were added in Java 7. Core rules about indices, empty sets, and thread safety **still apply in current Java**. Examples in this lesson compile with Java 17+ and cross-check against the Java SE 26 API; where methods newer than Java 7 appear (such as `BitSet.stream()` from Java 8 and `Stream.toList()` from Java 16), the lesson notes the version.

Primary sources: [Oracle Java SE 26 — BitSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html) and [Oracle Java SE 7 — BitSet](https://docs.oracle.com/javase/7/docs/api/java.base/java/util/BitSet.html).

## 2. Data Model: Bit Positions Are Not a Fixed-Size Array

Picture a `BitSet` with bits set at positions 0, 3, and 8:

~~~text
Index:        0 1 2 3 4 5 6 7 8 9 ...
State:        1 0 0 1 0 0 0 0 1 0 ...
Set indices: {0, 3, 8}
~~~

This is a diagram, not Java source. Important points:

- Indices **start at 0**, not 1.
- Positions are represented by **non-negative integers**. `-1` is not a permitted index for `set(-1)` or `get(-1)`.
- A `BitSet` initially has all bits `false`. Calling `get(i)` on a non-negative index that has never been set returns `false`.
- `BitSet` does not acquire a fixed business limit simply because you pass `nbits` to the constructor. `new BitSet(16)` does not prevent calling `set(16)` or `set(100)`; it only hints initial capacity, and the BitSet can grow.
- `BitSet` represents **a set of enabled bit indices**, not `java.util.Set<Integer>`. It does not implement the `Set` interface and has no Collection API methods like `add(Integer)`/`contains(Integer)`.

With bits set at `{0, 3, 8}`:

| Method | Result | Meaning |
| --- | --- | --- |
| `isEmpty()` | `false` | At least one bit is set |
| `cardinality()` | `3` | Exactly three `true` bits |
| `length()` | `9` | Highest set index (8) plus 1 |
| `get(4)` | `false` | Bit 4 is not set |
| `get(8)` | `true` | Bit 8 is set |
| `nextSetBit(4)` | `8` | First set bit from index 4 onward |
| `nextSetBit(9)` | `-1` | No set bits remaining |
| `nextClearBit(0)` | `1` | First clear bit starting from 0 |
| `size()` | Not fixed | Representation capacity depends on implementation |

**Do not write tests asserting `size()==9`.** Internal memory may be allocated in *word* units rather than just the exact number of populated bits. The API specification also states that `size()` is implementation-dependent.

## 3. Three Easily Confused Numbers: `length()`, `cardinality()`, and `size()`

### 3.1. `length()` Is the Logical Length

`length()` returns **the index of the highest set bit plus 1**; if no bits are set, returns 0.

Example:

~~~java
BitSet bits = new BitSet();
bits.set(3);
bits.set(100);
System.out.println(bits.length()); // 101
~~~

This is an illustrative snippet inside a method that has imported `java.util.BitSet`.

A set with only **two** bits enabled at 3 and 100 has `length()==101`, **not** 2. `length()` is also not the mandatory number of positions to scan when iterating over `true` bits; when set bits are very sparse, `nextSetBit()` usually makes more sense than scanning every index.

### 3.2. `cardinality()` Is the Number of Set Bits

`cardinality()` counts the exact number of bits in state `true`. For `{3, 100}`, the result is `2`. It answers questions like "how many positions have been processed?" or "how many features are enabled?", provided the data is not being modified unsynchronized by another thread.

### 3.3. `size()` Is the Representation Capacity

`size()` does not count set bits; nor does it necessarily equal `length()`. It reports the number of bits of space the BitSet is currently using to represent bits per its implementation.

If `new BitSet(1000)` has no bits set yet:

- `isEmpty()` is `true`.
- `length()` is `0`.
- `cardinality()` is `0`.
- `size()` may still reflect capacity reserved for at least 1000 bits.

Do not use `size()==0` to check if a set is empty. And do not use `size()` to enforce business limits; BitSet grows automatically, so ID validity must be checked separately.

### 3.4. Complete Program: Across the 63/64 Boundary

Create the file `BitSetBasicsDemo.java`:

~~~java
import java.util.BitSet;

public class BitSetBasicsDemo {
    public static void main(String[] args) {
        BitSet bits = new BitSet(130);

        System.out.println("initialEmpty=" + bits.isEmpty());
        System.out.println("initialLength=" + bits.length());
        System.out.println("capacityEnough=" + (bits.size() >= 130));

        bits.set(0);
        bits.set(63);
        bits.set(64);
        bits.set(129);

        System.out.println("bits=" + bits);
        System.out.println("cardinality=" + bits.cardinality());
        System.out.println("length=" + bits.length());
        System.out.println("outOfCurrentRange=" + bits.get(130));

        bits.clear();
        System.out.println("afterClearEmpty=" + bits.isEmpty());
        System.out.println("afterClearLength=" + bits.length());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 BitSetBasicsDemo.java
java BitSetBasicsDemo
~~~

Verified stdout:

~~~text
initialEmpty=true
initialLength=0
capacityEnough=true
bits={0, 63, 64, 129}
cardinality=4
length=130
outOfCurrentRange=false
afterClearEmpty=true
afterClearLength=0
~~~

Explanation:

1. The constructor `new BitSet(130)` reserves suitable initial representation capacity, yet **does not pre-enable 130 bits**.
2. Positions 63 and 64 sit on opposite sides of a common boundary when storing bits in 64-bit words. At the API level, you do not have to manage word splitting; `set` and `get` operate by bit index.
3. `cardinality()==4` because four positions are enabled, while `length()==130` because the highest bit is at 129.
4. `get(130)` returns `false` rather than an array bounds error: index 130 is **non-negative**, and the bit is simply off. Do not assume `get(index)` is blocked by the initial allocation size.
5. After `clear()`, every bit returns to `false`, so `isEmpty()==true` and `length()==0`. Do not assume `clear()` forces `size()` back to 0.

The program's deterministic checks do not depend on whether `size()` is specifically 192 or 256 on a given JVM, because that is an implementation detail.

## 4. Range Bounds: `[fromIndex, toIndex)`

Two-index overloads such as `set(fromIndex, toIndex)`, `clear(fromIndex, toIndex)`, `flip(fromIndex, toIndex)`, and `get(fromIndex, toIndex)` use a **half-open interval**:

~~~text
[fromIndex, toIndex)
     ^ included
                     ^ excluded
~~~

Example:

~~~java
bits.set(2, 6);
~~~

This turns on **2, 3, 4, 5**, and **does not turn on** position 6. For the range operations:

- `set(from,to)`: sets bits from `from` up to before `to` to `true`.
- `clear(from,to)`: sets bits in the range to `false`.
- `flip(from,to)`: inverts each bit's state in the range.
- `get(from,to)`: returns **a new BitSet** containing the range's data, with **indices renumbered from 0** relative to the source's `from`.

The validity rule is `0 <= fromIndex <= toIndex`. If `from==to`, the range is **empty**: `set`/`clear`/`flip` affect no bits; `get(from,from)` returns an empty BitSet. If `from>to` or either is negative, the API throws `IndexOutOfBoundsException`.

### 4.1. Example Program on Ranges and Slices

Create the file `BitSetRangeDemo.java`:

~~~java
import java.util.BitSet;

public class BitSetRangeDemo {
    public static void main(String[] args) {
        BitSet bits = new BitSet();

        bits.set(2, 6);
        System.out.println("set=" + bits);

        bits.clear(3, 5);
        System.out.println("clear=" + bits);

        bits.flip(5, 7);
        System.out.println("flip=" + bits);

        BitSet slice = bits.get(2, 7);
        System.out.println("slice=" + slice);
        System.out.println("equalRangeEmpty=" +
                bits.get(4, 4).isEmpty());

        slice.set(1);
        System.out.println("originalAfterSliceChange=" + bits);
    }
}
~~~

~~~bash
javac --release 17 BitSetRangeDemo.java
java BitSetRangeDemo
~~~

Stdout:

~~~text
set={2, 3, 4, 5}
clear={2, 5}
flip={2, 6}
slice={0, 4}
equalRangeEmpty=true
originalAfterSliceChange={2, 6}
~~~

Interpretation:

1. `set(2,6)` sets 2, 3, 4, 5.
2. `clear(3,5)` clears 3, 4, leaving 2, 5.
3. `flip(5,7)` clears 5 and sets 6, yielding 2, 6.
4. `get(2,7)` extracts source positions 2 through 6; position 2 becomes **0**, and position 6 becomes **4** in the new BitSet.
5. `slice.set(1)` modifies only the copy; the source BitSet does not change.
6. `get(4,4)` is a valid empty range, not an error.

**Common boundary mistake:** to enable elements indexed `0` through `limit-1`, use `set(0, limit)`; do not use `set(0, limit-1)`, because the second parameter is **exclusive**.

### 4.2. Logical Scope Differs from Application Domain Bounds

BitSet does not know "your table has 16 records". `set(16)` is a **valid BitSet operation** on an object initially created with `new BitSet(16)`; however, it may be a **business bug** if valid IDs are only 0 through 15.

Proper handling: validate indices against application domain bounds **before** mutating, rather than expecting BitSet to throw for every index outside your intended range. A verification program appears in section 11.

## 5. Negative Index Boundaries and Exact Exception Types

Java disallows negative bit indices in `set(int)`, `get(int)`, `clear(int)`, `flip(int)`, `nextSetBit(int)`, and `nextClearBit(int)`. For negative indices in these methods, the API throws `IndexOutOfBoundsException`.

For **ranges**, `from<0`, `to<0`, or `from>to` also causes `IndexOutOfBoundsException`.

**Important exceptions to that rule:**

- `previousSetBit(-1)` **returns `-1`**, representing "no set bits remain before the start".
- `previousClearBit(-1)` also **returns `-1`**.
- Only indices **less than `-1`** in those two `previous...` methods throw `IndexOutOfBoundsException`.
- `new BitSet(-1)` throws **`NegativeArraySizeException`**, because the constructor argument is an initial reserved size, not a bit index.

Do not lump all negative arguments into a single rule. `-1` is a valid **sentinel** for backward-search operations, not a real storable bit.

| Expression | Result |
| --- | --- |
| `bits.set(-1)` | `IndexOutOfBoundsException` |
| `bits.get(-1)` | `IndexOutOfBoundsException` |
| `bits.set(7,3)` | `IndexOutOfBoundsException` |
| `bits.clear(0,-1)` | `IndexOutOfBoundsException` |
| `bits.nextSetBit(-1)` | `IndexOutOfBoundsException` |
| `bits.previousSetBit(-1)` | **`-1`** |
| `bits.previousSetBit(-2)` | `IndexOutOfBoundsException` |
| `new BitSet(-1)` | `NegativeArraySizeException` |
| `new BitSet().nextSetBit(0)` | **`-1`** because no bits are set |
| `new BitSet().nextClearBit(0)` | **`0`** because the first bit is already clear |

### 5.1. Program Testing Exceptions and Sentinels

Create the file `BitSetBoundsDemo.java`:

~~~java
import java.util.BitSet;

public class BitSetBoundsDemo {
    static void check(String label, Runnable operation) {
        try {
            operation.run();
            System.out.println(label + "=OK");
        } catch (IndexOutOfBoundsException
                 | NegativeArraySizeException ex) {
            System.out.println(label + "=" +
                    ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        BitSet bits = new BitSet();

        check("setNegative", () -> bits.set(-1));
        check("getNegative", () -> bits.get(-1));
        check("rangeReversed", () -> bits.set(7, 3));
        check("rangeToNegative", () -> bits.clear(0, -1));
        check("nextSetNegative", () -> bits.nextSetBit(-1));
        check("previousBelowMinusOne",
                () -> bits.previousSetBit(-2));
        check("negativeCapacity", () -> new BitSet(-1));

        System.out.println("previousAtMinusOne=" +
                bits.previousSetBit(-1));
        System.out.println("nextSetEmpty=" + bits.nextSetBit(0));
        System.out.println("nextClearEmpty=" + bits.nextClearBit(0));
    }
}
~~~

~~~bash
javac --release 17 BitSetBoundsDemo.java
java BitSetBoundsDemo
~~~

Stdout:

~~~text
setNegative=IndexOutOfBoundsException
getNegative=IndexOutOfBoundsException
rangeReversed=IndexOutOfBoundsException
rangeToNegative=IndexOutOfBoundsException
nextSetNegative=IndexOutOfBoundsException
previousBelowMinusOne=IndexOutOfBoundsException
negativeCapacity=NegativeArraySizeException
previousAtMinusOne=-1
nextSetEmpty=-1
nextClearEmpty=0
~~~

This program catches exceptions **solely to observe API rules**. In production code, do not use exceptions as normal control flow to detect bad IDs; it is generally better to validate indices and produce business error messages before operating.

### 5.2. Why Does `nextClearBit` on an Empty Set Not Return `-1`?

`nextSetBit(from)` searches for a **set** bit. If the set is empty, no bit is set, so it returns `-1`.

Conversely, `nextClearBit(from)` searches for a **clear** bit. In the BitSet model, bits never set still have value `false`, even outside the current logical length. Thus, for an empty set and `from=0`, bit 0 is already the first clear bit: the result is **0**, not `-1`.

If you only want clear bits **within the application's ID domain 0..limit-1**, check `nextClearBit(0) < limit`. Do not infer from a non-negative return value that it lies inside your valid domain.

## 6. "Empty Set" Does Not Mean "Never Allocated Memory"

A BitSet is considered empty when **there are no `true` bits**. Allocated capacity does not determine emptiness.

There are three ways to express the same property when there is no concurrent modification:

- `bits.isEmpty()` → method name clearly states intent and should be preferred.
- `bits.cardinality() == 0` → accurate in value, but counts set bits when you only need to know emptiness.
- `bits.length() == 0` → accurate because there is no highest set bit; expresses logical length.

Do not use `bits.size() == 0` as an emptiness condition.

### 6.1. Comparing Two Empty BitSets with Different Capacities

`BitSet.equals(Object)` compares **bit states**, not capacity. Two empty BitSets remain **equal** even when one requested a larger initial capacity than the other.

Create the file `BitSetEmptyDemo.java`:

~~~java
import java.util.BitSet;

public class BitSetEmptyDemo {
    public static void main(String[] args) {
        BitSet a = new BitSet();
        BitSet b = new BitSet(1000);

        System.out.println("a=" + a);
        System.out.println("aEqualsB=" + a.equals(b));
        System.out.println("bEmpty=" + b.isEmpty());
        System.out.println("bLength=" + b.length());
        System.out.println("bCount=" + b.cardinality());
        System.out.println("bHasCapacity=" + (b.size() >= 1000));

        b.set(15);
        b.clear(15);
        System.out.println("emptyAgain=" + b.isEmpty());
        System.out.println("equalsAgain=" + a.equals(b));
    }
}
~~~

~~~bash
javac --release 17 BitSetEmptyDemo.java
java BitSetEmptyDemo
~~~

Stdout:

~~~text
a={}
aEqualsB=true
bEmpty=true
bLength=0
bCount=0
bHasCapacity=true
emptyAgain=true
equalsAgain=true
~~~

**Explanation:**

1. `new BitSet(1000)` indicates desired initial capacity, **not** that 1000 bits are enabled.
2. `a.equals(b)` is true because both have all bits equal to `false`; `equals` ignores internal allocation size.
3. After setting and clearing bit 15, `b` is logically empty again. The internal capacity reported by `size()` **does not have to** shrink back to 0.
4. `{}` represents a set with no indices enabled, not a different data type.

**Note on using as a Map/Set key:** BitSet is mutable. Once a BitSet is placed as a key in a hash-based collection, mutating it alters its bit-based hash/equality and can break lookups. If a key is needed, use a copy **that is never modified while serving as a key** or choose an immutable representation.

### 6.2. Empty Sets After Logical Operations

A `BitSet` can become empty due to:

- `clear()`: clears all bits.
- `and(other)`: if no bits are simultaneously set in both BitSets.
- `andNot(other)`: if `other` removes all currently set bits.
- `xor(other)`: if both BitSets have identical states at all positions.

The operations `and`, `or`, `xor`, and `andNot` **mutate the target BitSet directly**, rather than returning an immutable result object. If `bits` is shared across threads, these operations must also be covered by the object's synchronization policy.

## 7. Iterating Set Bits and `-1` Boundary Cases

### 7.1. `nextSetBit(fromIndex)` Searches Forward

`nextSetBit(fromIndex)` returns the index of the first set bit **equal to or greater than** `fromIndex`. When no set bits remain, it returns `-1`.

Common loop idiom:

~~~java
for (int i = bits.nextSetBit(0);
     i >= 0;
     i = bits.nextSetBit(i + 1)) {
    process(i);
    if (i == Integer.MAX_VALUE) {
        break;
    }
}
~~~

This is an **illustrative snippet** in a method where `bits` and `process(int)` are declared. The guard `if (i == Integer.MAX_VALUE) break;` is critical when preparing code for the full `int` range: if `i` reaches `Integer.MAX_VALUE`, `i+1` will **overflow into a negative value**. The official JavaDoc illustrates this exact guard.

Do not rely on `-1` being a sentinel to skip `i>=0`; passing `nextSetBit(-1)` throws `IndexOutOfBoundsException`.

**Practical limit:** Setting a bit near `Integer.MAX_VALUE` can require a massive amount of memory because BitSet allocates representation up to the highest position. Examples do not try to allocate a giant BitSet just to demonstrate overflow; the loop guard is still the right practice when your API must support indices near the limit.

### 7.2. `previousSetBit(fromIndex)` Searches Backward

`previousSetBit(fromIndex)` returns the nearest set bit index **less than or equal to** `fromIndex`. If none matches or `-1` is passed, it returns `-1`. Unlike `nextSetBit`, **`previousSetBit(-1)` is valid**.

For a BitSet with `length()==0`, `length()-1` evaluates to `-1`, and `previousSetBit(-1)` safely returns `-1`.

### 7.3. Program Going Forward, Backward, and via Stream

Create the file `BitSetIterationDemo.java`:

~~~java
import java.util.BitSet;
import java.util.StringJoiner;

public class BitSetIterationDemo {
    public static void main(String[] args) {
        BitSet bits = new BitSet();
        bits.set(1);
        bits.set(3);
        bits.set(66);

        StringJoiner forward = new StringJoiner(",");

        for (int i = bits.nextSetBit(0);
             i >= 0;
             i = bits.nextSetBit(i + 1)) {
            forward.add(Integer.toString(i));
            if (i == Integer.MAX_VALUE) {
                break;
            }
        }

        StringJoiner backward = new StringJoiner(",");

        for (int i = bits.previousSetBit(bits.length() - 1);
             i >= 0;
             i = bits.previousSetBit(i - 1)) {
            backward.add(Integer.toString(i));
        }

        System.out.println("forward=" + forward);
        System.out.println("backward=" + backward);
        System.out.println("stream=" + bits.stream().boxed().toList());
        System.out.println("emptyPrevious=" +
                new BitSet().previousSetBit(-1));
    }
}
~~~

~~~bash
javac --release 17 BitSetIterationDemo.java
java BitSetIterationDemo
~~~

Stdout:

~~~text
forward=1,3,66
backward=66,3,1
stream=[1, 3, 66]
emptyPrevious=-1
~~~

Details to note:

- Forward and backward traversal visit the same set bits in opposite order.
- `nextSetBit` and `previousSetBit` are convenient when set bits are **sparse**, avoiding scanning every index from 0 to `length()-1`.
- `BitSet.stream()` returns an `IntStream` containing the **enabled indices in ascending order**, not individual boolean values.
- `BitSet.stream()` has existed since **Java 8**; `Stream.toList()` since **Java 16**. Thus the entire program is valid under `--release 17`, though these two APIs should not be mistaken for Java 7 features.
- Traversal code in this section assumes no other thread mutates the BitSet concurrently. If state is shared, lock or snapshot before iterating.

### 7.4. Do Not Use `nextClearBit` as an Unbounded Finite Traversal

Because BitSet has `false` bits outside its logical length, `nextClearBit(0)` can return a valid index even when the entire set is empty. If the application needs free positions within `[0,limit)`, **stop when the result >= limit** rather than treating every returned value as a usable slot.

## 8. Copies and Slices: Avoiding Unintended Sharing of Mutable Objects

`BitSet` is mutable. If two variables refer to **the same object**, changes through one variable are visible through the other:

~~~java
BitSet first = new BitSet();
BitSet second = first;
second.set(3);
// first.get(3) is also true.
~~~

This is an **illustrative snippet**. `second = first` **does not create a copy**.

When independent state is needed:

- `(BitSet) source.clone()` creates a copy with the same bit states at the moment of cloning.
- `source.get(from, to)` creates a new BitSet containing just a range of the source, **reindexed from 0**.
- If the source is accessed by multiple threads, **you must snapshot while holding the same lock protecting the source**. `clone()` does not automatically provide safety while another thread mutates internal data.

### 8.1. Example of Copy Independence

Create the file `BitSetSnapshotDemo.java`:

~~~java
import java.util.BitSet;

public class BitSetSnapshotDemo {
    public static void main(String[] args) {
        BitSet bits = new BitSet();
        bits.set(4);
        bits.set(9);

        BitSet copy = (BitSet) bits.clone();
        BitSet slice = bits.get(4, 10);

        bits.clear(4);

        System.out.println("original=" + bits);
        System.out.println("copy=" + copy);
        System.out.println("slice=" + slice);
        System.out.println("copyStillHas4=" + copy.get(4));
    }
}
~~~

~~~bash
javac --release 17 BitSetSnapshotDemo.java
java BitSetSnapshotDemo
~~~

Stdout:

~~~text
original={9}
copy={4, 9}
slice={0, 5}
copyStillHas4=true
~~~

`copy` still has bit 4 because it is a clone. `slice` contains positions 0 and 5 because at slice time the source had bits 4 and 9; slicing from 4 **shifted** both indices by 4 units.

A copy is itself a separate mutable object; if that copy is passed to multiple threads and mutated concurrently, it also needs its own synchronization policy. "Snapshot" here means **a capture isolated from the source at creation time**, not an immutable class.

## 9. `BitSet` Is Not Safe for Unsynchronized Multithreaded Access

The current JavaDoc states clearly: **"A BitSet is not safe for multithreaded use without external synchronization."** This means code cannot safely call `set`, `clear`, `flip`, `and`, `or`, `get`, `isEmpty`, `cardinality`, `stream`, or `clone` on the same mutating BitSet from multiple threads and expect consistent results.

### 9.1. Common Mistakes

**Mistake 1 — "Each thread modifies a different bit, so there's no race":**

~~~java
// Illustrating the hazard, NOT code to use.
BitSet shared = new BitSet();
threadA(() -> shared.set(1));
threadB(() -> shared.set(2));
~~~

`threadA/threadB` are placeholders representing two tasks, **not Java APIs**. Even though the bits differ, they can reside in the same internal storage word. Read-modify-write operations, capacity resizing, and internal state fields are not guaranteed by `BitSet` to be atomic or thread-safe. One "passing" run does not prove the absence of a data race.

**Mistake 2 — "Making the reference `volatile` is enough":**

~~~java
// Illustrating a mistake; for recognition only.
volatile BitSet shared = new BitSet();
~~~

This is a **field snippet in a class**. `volatile` provides certain guarantees for reading/writing the reference and corresponding ordering/visibility, **without making internal BitSet operations atomic** or multi-step updates safe.

**Mistake 3 — "Lock only the writer; readers don't need locks":**

~~~java
// Incomplete illustration, do not use:
synchronized (lock) {
    shared.set(5);
}
boolean active = shared.get(5); // Reading without holding the corresponding lock.
~~~

Here `shared` and `lock` are assumed to exist. If a reader runs concurrently with a writer without following the same synchronization policy, the program lacks consistency/visibility guarantees. **The lock must cover every access**, not just writes.

**Mistake 4 — "With `final BitSet`, it can't change":** `final` only prevents reassigning the **field reference**; it does not prevent `shared.set(...)` from mutating the contents.

**Mistake 5 — "Use `Collections.synchronizedSet`":** `BitSet` does not implement `Set`, so it cannot be passed directly to the `Collections.synchronizedSet` wrapper. If a concurrent Set API is needed, choose a data structure that actually implements `Set` and satisfies your update contract.

### 9.2. Proper Synchronization Principles

A single owning class can hold:

~~~java
private final Object lock = new Object();
private final BitSet bits = new BitSet();
~~~

These are two **fields in a class**. Every read or write method must:

1. Acquire **the same `lock`** before accessing `bits`.
2. Complete operations needing consistency while holding the lock.
3. Never return the mutable `bits` reference directly to callers that do not obey the lock.
4. If returning a snapshot, create `(BitSet) bits.clone()` **inside the lock**, then return the copy; callers use the copy independently.
5. If multiple updates must appear as a single logical transaction, execute them inside the **same synchronized block**, rather than separate set/get calls where another thread can interleave.

A private `new Object()` lock lets the API encapsulate its synchronization mechanism. You can synchronize on the `BitSet` itself if **all** participants consistently share that monitor, though doing so on a publicly exposed object risks losing lock discipline.

### 9.3. Safe Multithreaded Program: 2 Tasks, 1 BitSet, 1 Lock

Create the file `BitSetConcurrentDemo.java`:

~~~java
import java.util.BitSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BitSetConcurrentDemo {
    static final class SharedBits {
        private final Object lock = new Object();
        private final BitSet bits = new BitSet();

        void set(int index) {
            synchronized (lock) {
                bits.set(index);
            }
        }

        void clear(int index) {
            synchronized (lock) {
                bits.clear(index);
            }
        }

        boolean get(int index) {
            synchronized (lock) {
                return bits.get(index);
            }
        }

        int count() {
            synchronized (lock) {
                return bits.cardinality();
            }
        }

        BitSet snapshot() {
            synchronized (lock) {
                return (BitSet) bits.clone();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        SharedBits shared = new SharedBits();
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> evens = pool.submit(() -> {
                for (int i = 0; i < 1000; i += 2) {
                    shared.set(i);
                }
            });

            Future<?> odds = pool.submit(() -> {
                for (int i = 1; i < 1000; i += 2) {
                    shared.set(i);
                }
            });

            evens.get();
            odds.get();
        } finally {
            pool.shutdown();
        }

        System.out.println("sharedCount=" + shared.count());

        BitSet snapshot = shared.snapshot();
        shared.clear(0);

        System.out.println("sharedZero=" + shared.get(0));
        System.out.println("snapshotZero=" + snapshot.get(0));
        System.out.println("snapshotCount=" + snapshot.cardinality());
        System.out.println("snapshotStreamCount=" +
                snapshot.stream().count());
    }
}
~~~

~~~bash
javac --release 17 BitSetConcurrentDemo.java
java BitSetConcurrentDemo
~~~

Verified stdout:

~~~text
sharedCount=1000
sharedZero=false
snapshotZero=true
snapshotCount=1000
snapshotStreamCount=1000
~~~

**Why is the output deterministic even though thread scheduling is not?**

1. Two tasks write to even and odd indices in `0..999`. Every write passes through `SharedBits.set`, which synchronizes on the same `lock`. Thus no two threads modify BitSet internals without synchronization.
2. `Future.get()` waits for each task to finish; after both calls, all 1000 bits are set before printing counts.
3. `SharedBits.count` and `SharedBits.get` also acquire the same lock, not only write methods.
4. `SharedBits.snapshot` clones the source while holding the lock, creating a consistent copy at snapshot time.
5. After clearing bit 0 on the source, `sharedZero=false` while `snapshotZero=true` because they are independent objects. The snapshot still has 1000 set bits.
6. `snapshot.stream().count()` can run without locking the source, because the snapshot itself is not modified by any other thread in the example.

This is a **safe example with deterministic stdout**, not a performance benchmark. A shared lock can cause contention when many threads update frequently; if high throughput is needed, consider a concurrent data structure suited to the problem.

**Lifecycle note:** `ExecutorService.shutdown()` does not replace `Future.get()` in this example. `Future.get()` ensures both tasks have completed before reading results. In real systems, define policies for task failure handling, timeouts, interruption, and shutdown.

## 10. `BitSet.stream()` and Mutating During Traversal

Since Java 8, `BitSet.stream()` returns an `IntStream` of **enabled bit indices**. Per current Javadoc, the stream is **late-binding**: it binds to the BitSet when the terminal operation runs, and **if the BitSet is modified during the terminal operation, the result is undefined**.

Separate three cases:

1. **No thread writes during traversal:** `bits.stream()` can be used normally.
2. **Shared source with writers:** `synchronized(lock) { return bits.stream(); }` is insufficient, because the method returns the stream before the terminal operation executes; the lock has already been released.
3. **Wanting to read without holding the lock long:** clone the BitSet under the lock, then call `snapshot.stream()` **after** exiting the lock, provided no thread mutates the snapshot.

Pattern:

~~~java
BitSet snapshot;
synchronized (lock) {
    snapshot = (BitSet) bits.clone();
}

long selected = snapshot.stream().count();
~~~

This is an **illustrative snippet inside a method** with `lock` and `bits` already declared. `stream().count()` returns a `long` element count matching the number of set bits in the snapshot. Do not confuse it with `bits.size()` of the source.

If you need to traverse the source directly and guarantee a consistent view across a pipeline, you can hold the lock **throughout the entire terminal operation**, though that may mean a long lock hold. Cloning under the lock usually limits lock hold time more easily, trading off memory and copying cost.

**Do not call mutating operations on the source inside a stream lambda** expecting the stream to adapt; the Javadoc explicitly states the result of modifying during a terminal operation is undefined.

## 11. BitSet Bounds Are Not Application ID Bounds

Suppose an application's domain has exactly 16 slots, with valid IDs `0..15`. `BitSet` still allows `set(16)`, because index 16 is a **non-negative index**. Do not rely on `new BitSet(16)` for validation.

Reasonable pattern: store a separate `limit` and validate before `set`/`get` when business rules require it:

~~~java
static void setChecked(BitSet bits, int index, int limit) {
    if (index < 0 || index >= limit) {
        throw new IllegalArgumentException(
                "Outside [0," + limit + ")");
    }
    bits.set(index);
}
~~~

This is a **method inside a class** that has imported `BitSet`, not a standalone program. The logic permits index 0, permits `limit-1`, and rejects `limit`.

### 11.1. Java 17+ Example with a Fixed Domain

Create the file `BitSetDomainDemo.java`:

~~~java
import java.util.BitSet;

public class BitSetDomainDemo {
    static void setChecked(BitSet bits, int index, int limit) {
        if (index < 0 || index >= limit) {
            throw new IllegalArgumentException(
                    "Outside [0," + limit + ")");
        }
        bits.set(index);
    }

    public static void main(String[] args) {
        int limit = 16;
        BitSet bits = new BitSet(limit);

        setChecked(bits, 15, limit);
        System.out.println("lastValid=" + bits.get(15));

        try {
            setChecked(bits, 16, limit);
        } catch (IllegalArgumentException ex) {
            System.out.println("rejected=" + ex.getMessage());
        }

        System.out.println("beyondLogical=" + bits.get(16));
        System.out.println("bitsetLength=" + bits.length());
    }
}
~~~

~~~bash
javac --release 17 BitSetDomainDemo.java
java BitSetDomainDemo
~~~

Stdout:

~~~text
lastValid=true
rejected=Outside [0,16)
beyondLogical=false
bitsetLength=16
~~~

Here bit 15 was set, so `length()==16`. The request to set bit 16 was rejected by the **business helper**; BitSet itself did not throw for exceeding initial capacity.

### 11.2. Check Integers Before Computing an Upper Bound

If you want to operate up to **and including** index `last` using the half-open API `set(0, last+1)`, watch out for integer overflow at `last+1`. The safe approach in business code is to maintain an **explicit domain limit**, validate `last`, and only add when within `int` range.

Do not pass `Integer.MAX_VALUE + 1` into `set(from,to)`: that `int` expression overflows to a negative number. If you only want to set a single bit with a large index, the API has `set(index)`; however, extreme indices can demand unsuitable amounts of memory. Impose practical limits based on product design, not merely `int` range.

### 11.3. When IDs Are Non-Contiguous or Very Sparse

`BitSet` can be efficient for relatively dense, moderately sized index domains. However, if IDs only appear at a few positions such as 1, 10, and hundreds of millions, BitSet may have to retain large unused bit regions solely due to the largest index. In that case, consider `Set<Integer>` or an appropriate sparse structure, especially if concurrent updates are also needed.

## 12. Choosing a Data Structure with Multiple Threads

There is no one-size-fits-all solution. Base the choice on **index domain representation**, **read/write frequency**, **snapshot needs**, and **thread count**.

| Need | Option to consider | Notes |
| --- | --- | --- |
| One thread owns the BitSet; multiple places read finalized state | Publish only a copy/snapshot for reading; disallow mutating it | Ensure the snapshot is never mutated by another thread |
| Multiple threads read/write the same small/medium BitSet | Wrap `BitSet` in a class with one consistent lock | Synchronize **every operation** on the source, including clone and stream terminal ops if used directly |
| One writer thread, multiple threads needing snapshots | Clone under lock, use snapshot outside lock | Has copy overhead; snapshot may be stale relative to live state |
| Multiple threads updating flags over a **fixed** domain needing atomic ops | Consider `AtomicLongArray` with bit masks and proper CAS | Must map index → word/bit yourself; handle boundaries, memory ordering, and compound ops |
| Sparse ID set needing concurrent `Set<Integer>` | Consider `ConcurrentHashMap.newKeySet()` | Different overhead than BitSet; fits Set model better than bit-vector operations |
| Need immutable state shared across readers | Create a safe snapshot and publish without allowing edits | `BitSet` is not immutable; enforce conventions or a protective wrapper type |
| Need compressed/large-index structures | Evaluate specialized bitset/bitmap libraries per requirements | Verify correctness, thread safety, and real runtime cost |

**Do not claim `AtomicLongArray` is a direct drop-in "thread-safe BitSet".** It provides atomic operations on individual `long` elements; you must design bit updates via mask operations, index validation, and multi-word coordination if whole-set consistency is required. Likewise, `ConcurrentHashMap.newKeySet()` is a concurrent Set and lacks BitSet's bit-vector operations.

API references: [AtomicLongArray, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLongArray.html) and [ConcurrentHashMap, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html).

## 13. Common Mistakes and Misconceptions

| Mistake | Correct understanding |
| --- | --- |
| "BitSet numbers bits starting from 1." | Starts at **0**. |
| "`new BitSet(16)` only allows indices 0..15." | That is initial capacity; BitSet **can grow**; validate business bounds separately. |
| "`get(100000)` definitely throws if capacity hasn't been allocated." | For a **non-negative** index with an unset bit, `get` returns `false`. |
| "`set(2,6)` sets bit 6 too." | Range is **[2,6)**: only 2, 3, 4, 5. |
| "`set(5,5)` is an invalid range." | An empty range is valid and makes no state changes. |
| "All negative indices are valid as sentinels." | Only certain backward-search methods accept **-1**; `set(-1)`/`nextSetBit(-1)` throw. |
| "`new BitSet(-1)` throws the same exception as `set(-1)`." | Constructor throws `NegativeArraySizeException`; negative bit indices throw `IndexOutOfBoundsException`. |
| "Empty set means `size()==0`." | Use `isEmpty()`; `size()` is implementation capacity. |
| "`length()` is the number of set bits." | `length()` is highest set index + 1; number of set bits is `cardinality()`. |
| "Two empty BitSets with different capacities are not equal." | `equals` compares set bits, not `size()`. |
| "`nextSetBit(0)` on an empty set returns 0." | Returns **-1** because no bits are set. |
| "`nextClearBit(0)` on an empty set returns -1." | Returns **0** because bit 0 is clear. |
| "Looping `nextSetBit(i+1)` is always integer-safe." | Guard when `i` equals `Integer.MAX_VALUE` to avoid overflow. |
| "`get(from,to)` returns a view sharing storage with the source." | Returns a **new BitSet** with indices shifted to 0. |
| "`BitSet` is thread-safe because bit ops are simple." | JavaDoc requires **external synchronization** when shared across threads. |
| "Two threads writing different bits cannot race." | They can hit the same word/internal state; no atomicity guarantee exists. |
| "`final`/`volatile` is enough to make all BitSet operations safe." | Does not make mutable methods atomic or thread-safe. |
| "Lock only `set`; `get` can read freely." | All concurrent accesses must follow **one synchronization policy**. |
| "Calling `bits.stream()` inside a lock is enough." | The terminal operation can run **after the lock is released**; use a snapshot or hold the lock across the terminal op. |
| "Cloning a BitSet while another thread modifies it still yields a consistent snapshot." | Cloning requires the same lock or equivalent coordination with the writer. |
| "Put a `BitSet` in a HashMap as a key and keep editing bits." | Mutating state can alter hash/equality and break lookups. |
| "Use `Collections.synchronizedSet(bits)`." | `BitSet` does not implement `Set`; write a custom wrapper or pick another collection. |

## 14. Project Boundary and Concurrency Testing Checklist

1. **Define index scope**: 0-based or mapped from another ID? Does the application have its own `[0,limit)` bound?
2. **Test boundary positions**: 0, 1, `limit-1`, `limit`; for bit-vector operations, also include positions 63/64 if relevant.
3. **Test ranges**: `from==to`, `from<to`, `from>to`, and negative values.
4. **Test empty cases**: newly constructed, after `clear()`, after setting and clearing the last bit, after intersecting two disjoint sets.
5. **Do not assert bit counts using `size()`**; use `cardinality()` for counting and `length()` for highest index + 1.
6. **Check sentinels**: `nextSetBit(0)==-1` on empty set, `previousSetBit(-1)==-1`, `nextSetBit(-1)` must be rejected.
7. **Overflow-free traversal**: guard `Integer.MAX_VALUE` when advancing `i+1`.
8. **No concurrent modification during traversal**: fix ownership or capture a snapshot before creating/consuming a stream.
9. **Audit every read and write entry point**: `get`, `set`, `clear`, `flip`, `cardinality`, `equals`, `clone`, `stream`, and logical ops. Does any path bypass the lock?
10. **Manage task completion timing**: when reading after async updates, wait with `Future.get` or appropriate coordination.
11. **Do not leak the mutable BitSet out of its wrapper**: return controlled snapshots or lock-guarded access APIs.
12. **Consider performance and sparsity**: extreme indices can consume memory; a single lock can reduce parallelism. Measure on real workloads before switching structures.
13. **Set expectations for snapshots**: a snapshot captures one point in time and does not auto-update with the source; callers must not treat it as a "live view".
14. **Check compiler release**: examples using `BitSet.stream()` and `Stream.toList()` require Java 8+/16+; if the project targets Java 17+, they work normally.
15. **Do not rely on a single concurrency test run as sole proof**: races may not surface on every run. Prove correctness through the synchronization contract, and add multithreaded tests to catch regressions.

## 15. Self-Check Questions

**Question 1.** `BitSet bits = new BitSet(50);` has not called `set`. What are `bits.isEmpty()` and `bits.length()`?  
**Answer:** `true` and `0`. The 50 parameter specifies initial capacity, not 50 enabled bits.

**Question 2.** If `bits.set(3); bits.set(20);`, what are `cardinality()` and `length()`?  
**Answer:** `2` and `21`.

**Question 3.** Which indices does `bits.set(3,7)` turn on?  
**Answer:** 3, 4, 5, 6. Index 7 is excluded.

**Question 4.** Is `bits.set(7,3)` a valid empty range?  
**Answer:** No. Because `from>to`, it throws `IndexOutOfBoundsException`. A valid empty range has `from==to`.

**Question 5.** Do `bits.get(-1)` and `bits.previousSetBit(-1)` behave the same?  
**Answer:** No. `get(-1)` throws `IndexOutOfBoundsException`; `previousSetBit(-1)` returns `-1`.

**Question 6.** What do `nextSetBit(0)` and `nextClearBit(0)` return on an empty set?  
**Answer:** `-1` and `0`, respectively.

**Question 7.** Why is `size()` not used to find how many bits are set?  
**Answer:** It reports implementation-dependent representation capacity; `cardinality()` gives the number of `true` bits.

**Question 8.** Can two BitSets with initial capacities 64 and 1024 that are both empty be `equals`?  
**Answer:** Yes. `BitSet.equals` compares bit states, not `size()`.

**Question 9.** Does a BitSet created by `new BitSet(16)` automatically reject `set(16)`?  
**Answer:** No. Non-negative index 16 is valid for BitSet; to restrict to `0..15`, the application must check itself.

**Question 10.** Are two threads calling `set(2)` and `set(3)` on the same BitSet automatically safe because the indices differ?  
**Answer:** No. The JavaDoc does not guarantee thread safety; use external synchronization or an appropriate alternative data structure.

**Question 11.** Does declaring `volatile BitSet bits` and calling `bits.set` from multiple threads resolve the race?  
**Answer:** No. `volatile` on the reference does not make internal BitSet updates atomic.

**Question 12.** Is `synchronized(lock) { return bits.stream(); }` sufficient to protect traversal?  
**Answer:** Not necessarily. The stream binds to the source when the terminal operation runs, which may happen after the lock is released. Use a snapshot under the lock or hold the lock throughout the terminal operation.

**Question 13.** Does `(BitSet) bits.clone()` produce an independent snapshot?  
**Answer:** Yes, if created when the source state is consistent; if the source is being updated by another thread, you must clone while holding the same lock or equivalent coordination.

**Question 14.** Does `BitSet.stream()` return boolean values or indices of set bits?  
**Answer:** The **`int` indices** of set bits in ascending order.

**Question 15.** When iterating with `nextSetBit(i+1)`, why is the guard `i==Integer.MAX_VALUE` needed?  
**Answer:** Because `i+1` on `int` overflows to a negative number, making the subsequent `nextSetBit` call invalid.

**Question 16.** Why does assigning two variables to the same BitSet not create a snapshot?  
**Answer:** Because reference assignment does not clone the object. To isolate state, clone or use `get(from,to)` depending on scope.

## 16. Official Documentation

- [Oracle Java SE 26 — java.util.BitSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html): definition of non-negative indices, BitSet growing on demand, difference between `size()` and `length()`, initial state, and **not-thread-safe warning**.
- [Oracle Java SE 26 — BitSet.set/get/clear/flip](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html#set(int,int)): `[from,to)` interval and `IndexOutOfBoundsException` on invalid bounds.
- [Oracle Java SE 26 — BitSet.nextSetBit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html#nextSetBit(int)): `-1` sentinel, negative index error, and `Integer.MAX_VALUE` overflow guard.
- [Oracle Java SE 26 — BitSet.previousSetBit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html#previousSetBit(int)): special meaning of `fromIndex=-1` and exception when less than `-1`.
- [Oracle Java SE 26 — BitSet.isEmpty/cardinality/length/size](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html): four metrics with distinct meanings.
- [Oracle Java SE 26 — BitSet.stream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html#stream()): stream of set indices, *late-binding*, and undefined result if the BitSet is modified during a terminal operation.
- [Oracle Java SE 26 — BitSet.equals/clone](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html): comparison by set bits, copying values into a new BitSet object.
- [Oracle Java SE 7 — java.util.BitSet](https://docs.oracle.com/javase/7/docs/api/java.base/java/util/BitSet.html): historical source for methods introduced in Java 7, including `previousSetBit`/`previousClearBit`.
- [Oracle Java SE 26 — java.util.concurrent.atomic.AtomicLongArray](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLongArray.html): long elements with atomic operations, usable as a foundation for custom-designed concurrent flag sets.
- [Oracle Java SE 26 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent Set API option via `newKeySet()` when the data model is a sparse index set.
- [Oracle Java SE 26 — java.util.concurrent.Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): `get()` waits for task completion, important when checking updated results from an executor.

**Key takeaway:** `BitSet` accepts **non-negative** bit indices and **[from,to)** ranges; a BitSet with large capacity can still be **empty**; `cardinality` counts set bits while `length` indicates highest set position + 1. When sharing the same BitSet across threads, **do not rely on luck**: protect every operation with a consistent synchronization policy or pass safely created independent copies.