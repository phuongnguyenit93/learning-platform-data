# Java 7 — BitSet: Representing Index Sets and Flag Arrays with Bits

## 1. What Is BitSet and When Should You Use It?

`java.util.BitSet` represents **a sequence of boolean values using bits**. Each position has a **non-negative integer index**; the bit at that position is `true` (set / in the set) or `false` (clear / not in the set). When you need to mark many indices, instead of storing individual `Integer` objects in a `Set<Integer>`, a program can use a `BitSet` as an **index set**:

- Bit 1 being set means index 1 is selected.
- Bit 4 being set means index 4 is selected.
- Bit 6 being clear means index 6 is not selected.

If each index is treated as a **status flag**, the program can define index 0 as `CAN_READ`, index 1 as `CAN_WRITE`, and index 2 as `CAN_EXPORT`. Setting or clearing a bit then corresponds to granting or revoking a flag. However, `BitSet` itself **does not store flag names or business meanings**; the index mapping is defined by the application.

`BitSet` is a long-standing class in the Java standard library, **not a new class introduced in Java 7**. Modern usage still works well on Java 17+. Several bit packing/restoring APIs such as `toByteArray()`, `toLongArray()`, and `valueOf(...)` were added in Java 7; `stream()` appeared in Java 8. Therefore, this lesson in the Java 7 module remains relevant, while the main examples use widely supported JDK 17+.

### 1.1. The Index Model

Consider the set of currently set positions: **{1, 4}**. Within the first group of eight low bits, this can be illustrated as:

```text
Index: 7 6 5 4 3 2 1 0
Value: 0 0 0 1 0 0 1 0
       └───────────────┘
Equivalent: 0b00010010 = 18 (in one low byte/word)
Set bits: 1 and 4.
```

This is only an eight-bit diagram for learning, **not a size limit of BitSet**. Indexing starts at **0**, not 1. By default, every bit is `false`, and `BitSet` can grow its internal capacity when a higher index is used.

### 1.2. Initialization

```java
import java.util.BitSet;

BitSet selected = new BitSet();       // Empty: no true bits yet.
BitSet expected = new BitSet(1_000);  // Reserve capacity for indices 0..999.
```

The lines above are a **snippet placed inside a method or JShell**, not a standalone Java file. The `1_000` argument is the **expected capacity**, not 1,000 set bits; `expected.cardinality()` is still 0. `BitSet` does not have a "fixed size" in the sense that every access must stay within 0..999. If the application needs a bounded index domain, **validate the valid range yourself**.

## 2. Basic Operations on a Single Bit

| Command | Meaning | Notes |
| --- | --- | --- |
| `bits.set(i)` | Sets bit `i` to `true` | If already set, its state does not change. |
| `bits.set(i, value)` | Sets bit `i` to `boolean value` | Convenient when the flag comes from a condition. |
| `bits.get(i)` | Reads the boolean value at `i` | A bit that was never set returns `false`. |
| `bits.clear(i)` | Clears bit `i` to `false` | Clearing a bit that is already false does not cause an error. |
| `bits.flip(i)` | Inverts the state at `i` | True becomes false, false becomes true. |
| `bits.clear()` | Clears all bits | No need to manually iterate over every index. |
| `bits.isEmpty()` | Are there no true bits remaining? | Different from the internal buffer size. |

Illustrative example:

```java
BitSet flags = new BitSet();
flags.set(1);                 // {1}
flags.set(4);                 // {1, 4}
System.out.println(flags);    // {1, 4}
System.out.println(flags.get(3)); // false
flags.flip(1);                // {4}
flags.clear(4);               // {}
System.out.println(flags.isEmpty()); // true
```

This is a **code snippet inside a method** after importing `java.util.BitSet`. `BitSet.toString()` displays **the indices of true bits** in curly braces in ascending order; it does not display a long string of 0s and 1s. The `System.out.println(flags)` statement above prints the index-set representation, not hex or binary.

### 2.1. Working with an Index Range

The range overloads use **left-inclusive, right-exclusive bounds** (*half-open interval*), like many Java APIs:

```java
BitSet flags = new BitSet();
flags.set(2, 6);   // Sets 2, 3, 4, 5. Does not set 6.
flags.clear(3, 5); // Clears 3, 4. Remaining: 2, 5.
flags.flip(5, 7);  // Flips 5, 6. Remaining: 2, 6.
System.out.println(flags); // {2, 6}
```

This is an illustrative snippet to be placed inside a method. Ranges such as `set(from, to)`, `clear(from, to)`, and `flip(from, to)` all use `from` inclusive and `to` exclusive. If `from == to`, the range is empty. If an index is negative or `from > to`, the corresponding APIs throw `IndexOutOfBoundsException`; do not treat this as a "nothing to do" case.

### 2.2. Do Not Confuse `flip` with `set`

`set(i)` sets a bit to true, which is suitable for marking a task as completed. `flip(i)` **inverts** the state, which fits toggle operations. If a message can be processed repeatedly, using `flip(i)` can accidentally **undo** an already marked state. For idempotent commands like "mark as completed", use `set(i)`.

## 3. Three Measurements: cardinality, length, and size Are Not the Same

This is an important distinction when using `BitSet` as an index set.

| API | Exact meaning | Example with set bits {1, 4} |
| --- | --- | --- |
| `cardinality()` | **Number of true bits** | `2` |
| `length()` | **Highest true bit index + 1**; 0 if there are no true bits | `5` |
| `size()` | **Number of bit positions currently allocated by the internal structure to represent bits**, implementation-dependent | Do not assume it is always 5 or 2 |
| `isEmpty()` | Are there no true bits? | `false` |

Example:

```java
BitSet b = new BitSet();
b.set(1);
b.set(4);
System.out.println(b.cardinality()); // 2
System.out.println(b.length());      // 5
System.out.println(b.isEmpty());     // false
```

Illustrative snippet. **Do not use `size()` to count the number of elements** in the set, and do not use `length()` to count the number of set bits. Although `size()` typically reflects allocated capacity in machine-word units, the Javadoc notes that this value depends on implementation details; do not expose it as a business element count.

For a newly created `new BitSet(100)` with no bits set, `cardinality() == 0`, `length() == 0`, and `isEmpty() == true`, even though storage for 100 positions may have been reserved.

### 3.1. Example Requiring Domain Width Preservation

Suppose you are storing the state of 100 questions, and the last set bit is 12. Then `length() == 13`, **not 100**. If you only store the `BitSet`, you cannot deduce the total number of questions from `length()`. Store the question count 100 or the data schema separately.

## 4. Complete Java 17+ Program: Index Sets, Bit Flags, and Set Operations

Create the file **`BitSetIndexDemo.java`**:

```java
import java.util.Arrays;
import java.util.BitSet;

public class BitSetIndexDemo {
    static BitSet fromIndices(int... indices) {
        BitSet bits = new BitSet();
        for (int index : indices) {
            bits.set(index);
        }
        return bits;
    }

    public static void main(String[] args) {
        BitSet active = fromIndices(1, 3, 6);
        System.out.println("active = " + active);
        System.out.println("get(3) = " + active.get(3));
        System.out.println("get(4) = " + active.get(4));
        System.out.println("count = " + active.cardinality());
        System.out.println("length = " + active.length());

        active.flip(3);
        active.set(4);
        active.clear(6);
        System.out.println("updated = " + active);

        BitSet other = fromIndices(0, 4, 5);
        BitSet union = (BitSet) active.clone();
        union.or(other);
        System.out.println("union = " + union);

        BitSet intersection = (BitSet) active.clone();
        intersection.and(other);
        System.out.println("intersection = " + intersection);

        BitSet difference = (BitSet) active.clone();
        difference.andNot(other);
        System.out.println("difference = " + difference);

        BitSet symmetricDifference = (BitSet) active.clone();
        symmetricDifference.xor(other);
        System.out.println("xor = " + symmetricDifference);

        System.out.println("indices = " + Arrays.toString(active.stream().toArray()));
        System.out.println("nextSetBit(2) = " + active.nextSetBit(2));
        System.out.println("nextClearBit(0) = " + active.nextClearBit(0));
        System.out.println("slice [2, 6) = " + active.get(2, 6));
        System.out.println("packed longs = " + Arrays.toString(active.toLongArray()));
        System.out.println("restored = " + BitSet.valueOf(active.toLongArray()));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 BitSetIndexDemo.java
java BitSetIndexDemo
```

**Exact stdout:**

```text
active = {1, 3, 6}
get(3) = true
get(4) = false
count = 3
length = 7
updated = {1, 4}
union = {0, 1, 4, 5}
intersection = {4}
difference = {1}
xor = {0, 1, 5}
indices = [1, 4]
nextSetBit(2) = 4
nextClearBit(0) = 0
slice [2, 6) = {2}
packed longs = [18]
restored = {1, 4}
```

**Program breakdown:**

1. `fromIndices(1, 3, 6)` creates a set with three set positions. `get(3)` is true; `get(4)` is false.
2. `cardinality()` is 3. `length()` is 7 because the highest set bit has index 6.
3. `flip(3)` clears bit 3; `set(4)` sets bit 4; `clear(6)` clears bit 6. The set becomes **{1, 4}**.
4. Before set operations, the program calls `clone()` so it **does not mutate `active`**. As a result, all operations are compared against the same original set.
5. `union` is the union {1,4} ∪ {0,4,5} = {0,1,4,5}; `intersection` is {4}; `difference` is {1}; `xor` is {0,1,5}.
6. `stream().toArray()` returns an array of set indices in ascending order. The `indices` line prints `[1, 4]`.
7. `get(2, 6)` creates a new BitSet for the range [2,6). **Indices in the result are shifted down**, so the original bit at 4 becomes bit 2; the output is `{2}`.
8. `toLongArray()` packs {1,4} into one 64-bit word with value `2 + 16 = 18`; `valueOf(...)` restores the exact set {1,4}.

This example does not depend on a database, files, or network, so its output is consistently reproducible. All APIs used in the program are available on Java 17.

## 5. BitSet as an Index Set: Union, Intersection, Difference, and Symmetric Difference

If you view `BitSet` as a set of non-negative integers, logical operations have direct set semantics:

| Set operation | Java API | Effect on receiver |
| --- | --- | --- |
| Union `A ∪ B` | `A.or(B)` | Sets bits present in A or B. **Mutates A**. |
| Intersection `A ∩ B` | `A.and(B)` | Keeps bits set in both A and B. **Mutates A**. |
| Difference `A \ B` | `A.andNot(B)` | Removes from A bits present in B. **Mutates A**. |
| Symmetric difference `A △ B` | `A.xor(B)` | Sets bits appearing in exactly one of the two sets. **Mutates A**. |
| Intersects? | `A.intersects(B)` | Returns boolean, **does not modify A or B**. |
| Equality comparison | `A.equals(B)` | Compares true positions; does not require equal capacity. |

A common pitfall is that `and/or/xor/andNot` return **`void`**, not a new BitSet. Example:

```java
BitSet a = new BitSet();
a.set(1);
BitSet b = new BitSet();
b.set(2);

// Correct if you want to preserve a:
BitSet combined = (BitSet) a.clone();
combined.or(b);
System.out.println(a);        // {1}
System.out.println(combined); // {1, 2}
```

This is a snippet inside a method that has imported `BitSet`. If you call `a.or(b)` directly, the object `a` will be modified. Being mutable also means multiple variables pointing to the same object will all observe the change.

### 5.1. Checking for Subset

You can determine whether **A is a subset of B** by subtracting B from a copy of A and checking if the result is empty:

```java
static boolean isSubsetOf(BitSet a, BitSet b) {
    BitSet remainder = (BitSet) a.clone();
    remainder.andNot(b);
    return remainder.isEmpty();
}
```

This is an illustrative method inside a class that has imported `BitSet`. It does not modify either argument. `a.intersects(b)` only checks for **at least one common element**, not whether one is a subset of the other.

For example, if A={1,4} and B={1,4,8}, `isSubsetOf(A,B)` is true. If A={1,7}, it is false.

## 6. Iterating Over Set Indices Instead of Scanning the Entire Domain

For a `BitSet` with many false positions, you usually want to iterate over **only the true bits**.

### 6.1. Using nextSetBit

```java
for (int i = bits.nextSetBit(0);
     i >= 0;
     i = bits.nextSetBit(i + 1)) {
    System.out.println("selected index = " + i);
    if (i == Integer.MAX_VALUE) {
        break; // Avoid i+1 overflow.
    }
}
```

This is illustrative code inside a method with `BitSet bits`. `nextSetBit(fromIndex)` finds the first true index from `fromIndex` upward and returns `-1` if none remain. This avoids calling `get(i)` sequentially across all false positions, especially when the result contains only a few set bits.

The `Integer.MAX_VALUE` overflow guard is mentioned in the Javadoc when describing the standard loop idiom. For data with a known smaller index domain, you can use domain bounds to simplify the code. Do not use negative indices; standard bit-access APIs reject negative indices.

### 6.2. Using IntStream on Java 17+

```java
int[] selectedIndices = bits.stream().toArray();
long count = bits.stream().count();
```

This is a snippet inside a method that already has `BitSet bits`. `stream()` returns an `IntStream` containing the **indices of true bits** in ascending order. It does not produce a boolean stream for every bit from 0 to `size()`. `stream()` has existed since Java 8; using it on JDK 17+ is completely standard.

**Do not modify the BitSet while a stream terminal operation is traversing it**: the Javadoc leaves the result undefined if the set is modified concurrently during traversal. If you need an independent snapshot for longer processing, copy the indices into an `int[]` or clone the object first.

### 6.3. Finding False Bits, Searching Forward or Backward

- `nextClearBit(i)`: the first `false` position from `i` upward, useful when looking for a free slot.
- `nextSetBit(i)`: the first `true` position from `i` upward.
- `previousSetBit(i)`: the nearest `true` position less than or equal to `i`.
- `previousClearBit(i)`: the nearest `false` position less than or equal to `i`.

For flags within a bounded domain [0, N), check that the result of `nextClearBit` is **less than N** before allocating a slot. Because outside the used region bits also have value `false`; a BitSet does not automatically limit "valid slots".

## 7. Slicing a Range with get(from, to): Indices Are Shifted to 0

`get(int fromIndex, int toIndex)` returns a **new BitSet**, not a view preserving absolute indices. The element at index `fromIndex` of the original set becomes bit **0** of the resulting set.

Example:

```java
BitSet original = new BitSet();
original.set(4);
original.set(7);
BitSet window = original.get(3, 8);
System.out.println(window); // {1, 4}
```

This is a snippet inside a method. The original bit 4 becomes 4−3=1 and bit 7 becomes 7−3=4. If you are storing **global IDs** and need to preserve the original IDs, consider copying positions or keeping a separate offset rather than assuming `get(range)` preserves indices.

Similarly, `set(from,to)` and `clear(from,to)` operate on the range of the **current object**; they do not return a new sub-BitSet.

## 8. Using BitSet as a Named Flag Array: Maintain a Stable Index Mapping

A practical approach is to define flag positions with constants:

```java
static final int CAN_READ = 0;
static final int CAN_WRITE = 1;
static final int CAN_EXPORT = 2;

static BitSet examplePermissions() {
    BitSet permissions = new BitSet(3);
    permissions.set(CAN_READ);
    permissions.set(CAN_EXPORT);

    if (!permissions.get(CAN_WRITE)) {
        System.out.println("Write permission is disabled");
    }
    return permissions;
}
```

This is an illustrative snippet inside a class that has imported `java.util.BitSet`, not a standalone file. After calling it, `permissions` contains bits {0,2}. `BitSet` does not automatically know that bit 0 is named `CAN_READ`; if written to/read from files or across system versions, the index mapping table must be **stable**.

### 8.1. Be Careful with Enum.ordinal()

For long-lived persisted data, you should not casually use `enum.ordinal()` as a durable index. Enum declaration order can change when constants are added or reordered, causing the same bit index to mean something different in a later version. When serialization is needed, use **explicitly assigned stable flag IDs** or a versioned mapping schema.

If the entire object to represent is **a set of enum values** with no external bit-index requirement, `EnumSet<Feature>` is usually more readable, type-safe, and appropriate. `BitSet` is advantageous when the primary domain is **integer indices** or when a data format requires specific bit positions.

### 8.2. Do Not Use BitSet as a Complete Authorization System

`BitSet` only stores flag state. Permission checks require authentication, policies, scopes, ownership, and synchronized updates. An in-memory local `BitSet` **does not replace** an authorization system or server-side checks. Never assume flag data arriving from a client is trustworthy, because a client can send arbitrary bits turned on.

## 9. Representing Domain-Bounded Index Sets

A common scenario is marking processed rows or tasks in a batch of `N` elements:

```java
static void markProcessed(BitSet processed, int rowIndex, int totalRows) {
    if (rowIndex < 0 || rowIndex >= totalRows) {
        throw new IndexOutOfBoundsException("Invalid row index: " + rowIndex);
    }
    processed.set(rowIndex);
}
```

This is an illustrative method inside a class that has imported `BitSet`. Checking `rowIndex < totalRows` is a **business rule**, not a built-in constraint of `BitSet`. When using a BitSet for 200 tasks, `set(1000)` can cause the object to grow its storage instead of rejecting it against N=200.

After marking:

- `processed.cardinality()` gives the number of tasks marked complete.
- `processed.get(i)` indicates whether the task at index `i` has been marked.
- `processed.nextClearBit(0)` gives the first unprocessed position; **you must compare it against N** to know whether any valid task remains.
- When `processed.cardinality() == N` and **all bits in [0,N) are set**, the batch can be considered complete; ensure no out-of-range bits skew the count. A safer approach is to check the range rather than trusting only the total count.
- Use `processed.get(0,N)` to inspect a snapshot of states within [0,N), where result indices correspond to 0..N−1.

For batches that are sparse with non-contiguous, very large IDs, do not map each ID directly to a bit index if doing so makes the BitSet expand unreasonably. You can map IDs to contiguous indices first or choose a different data structure.

## 10. Packing and Restoring Bits: toLongArray, toByteArray, valueOf

`BitSet` can convert to primitive arrays for storing or transmitting data:

- `bits.toLongArray()` → `long[]`; each element holds up to 64 bits.
- `bits.toByteArray()` → `byte[]`; each element holds up to 8 bits.
- `BitSet.valueOf(long[])` and `BitSet.valueOf(byte[])` → creates a new BitSet from an array.
- The `valueOf(LongBuffer)` and `valueOf(ByteBuffer)` overloads support data in buffers, interpreting bits according to the official documentation.

Example:

```java
BitSet bits = new BitSet();
bits.set(1);
bits.set(4);
System.out.println(java.util.Arrays.toString(bits.toLongArray())); // [18]
System.out.println(java.util.Arrays.toString(bits.toByteArray())); // [18]
System.out.println(BitSet.valueOf(new long[]{18L})); // {1, 4}
```

This is an illustrative snippet to place inside a method. Since 18 = 2¹ + 2⁴, both the low byte and low long have bits 1 and 4 set. Note the **little-endian** bit order: in the first byte, bit 0 is the least significant bit; position `n` resides in `bytes[n / 8]`, at bit `n % 8`. Similarly, `longs[n / 64]` and bit `n % 64`.

### 10.1. Do Not Confuse Bit Order with a "Binary String"

`BitSet.toString()` returns a list of true positions, such as `{1, 4}`. It does **not** return `"00010010"`. If you want a fixed-length binary string, you must define the index order and padding according to your application format.

For example, to display exactly eight bits with **bit 7 on the left and bit 0 on the right**:

```java
static String formatEightBits(BitSet bits) {
    StringBuilder out = new StringBuilder(8);
    for (int i = 7; i >= 0; i--) {
        out.append(bits.get(i) ? '1' : '0');
    }
    return out.toString();
}
```

This is an illustrative method. If `bits` contains {1,4}, the result will be `"00010010"`. For other formats, define the bit order explicitly so two systems do not decode in opposite directions.

### 10.2. When Persisting Data, Domain Length Is Not Automatically Preserved

`toByteArray()` and `toLongArray()` return just enough data to represent **the true bits**, without necessarily keeping trailing bytes/longs that contain only false bits. Therefore, if a flag sequence has logical domain [0,100) but the highest true bit is 12, the exported array may **not be enough to deduce N=100**.

For a durable format:

1. Store **logical length N** separately or define a schema with a known N.
2. Fix the mapping between index ↔ flag meaning.
3. When exchanging across different systems, specify bit order, byte order, version, and invalid input handling.
4. Validate that input data does not exceed range/memory budgets before constructing a BitSet from bytes coming from untrusted sources.
5. Test round-trip `valueOf(bits.toByteArray())` **for the set positions**, not using `size()` as the equality condition.

`BitSet.equals(...)` checks true positions; it does not mean serialized contents must store the same internal capacity. For protocols requiring compatibility guarantees, do not rely on default Java object serialization when a cross-language stable format is needed; define an explicit schema.

## 11. Performance and Memory Usage: Choosing BitSet for the Right Domain

A `BitSet` typically uses less memory than storing each flag as an object, because bits are packed into storage words. However, **there is no rule that BitSet is always best**:

- **Fairly dense index domain, many boolean states, or fast set operations needed:** BitSet is usually suitable. For example, 50,000 contiguous positions, or frequent union/intersection of two sets.
- **Small, fixed index domain needing clear names/types:** `EnumSet` or a few named booleans/fields can be easier to understand.
- **Very sparse ID set with an extremely large maximum index:** `HashSet<Integer>` or a specialized sparse set structure may be better. BitSet reserves space up to the highest bit position, so setting just one bit at a very large index can consume substantial memory.
- **Fixed-size sequence needing direct per-element reads:** `boolean[]` is simple and clear, though it generally uses more bytes than BitSet for the same number of flags.
- **At most 64 flags with a clear bitmask protocol:** a `long` with `& | ^ ~ <<` can be more compact, though shifts and bitmasks must be managed carefully and are error-prone when scaling up.
- **Need to preserve insertion order or arbitrary keys:** BitSet is not an insertion-ordered list or a Map. It only represents membership by non-negative indices.

### 11.1. Capacity Can Grow with the Highest Index

`BitSet` expands automatically as needed. Setting just one bit with a very large index can force storage to span many false positions in between. This differs from `HashSet<Integer>`, which stores only the added elements without reserving a bit for every integer smaller than the largest element.

Therefore, before using database IDs as bit indices, inspect the magnitude and contiguity of the IDs. If IDs are random or non-contiguous, you may need an **ID → index mapping** or an appropriate sparse set.

### 11.2. Cost of Logical Operations

`and/or/xor/andNot` operate on groups of bits, which is more efficient than looping over individual indices in many scenarios. However, actual speed depends on domain size, number of operations, allocation/cloning patterns, and data characteristics. If performance is a goal, **benchmark your actual workload**; do not assume every BitSet operation is O(1) or that BitSet is always faster than a standard Set.

## 12. Mutability, Copying, and Multithreaded Synchronization

`BitSet` is **mutable**. Both `set/clear/flip` and set operations like `or/and/xor` modify the object. Two variables pointing to the same BitSet will observe the same changes:

```java
BitSet original = new BitSet();
original.set(1);
BitSet alias = original;
alias.set(2);
System.out.println(original); // {1, 2}

BitSet copy = (BitSet) original.clone();
copy.clear(1);
System.out.println(original); // {1, 2}
System.out.println(copy);     // {2}
```

This is a snippet inside a method. `clone()` creates a BitSet object with independent bit state, though its return type is `Object` so a `(BitSet)` cast is needed.

**BitSet does not guarantee thread safety when multiple threads access and modify it concurrently.** If sharing a mutable object across threads, external synchronization or an appropriate concurrent data design is required. Do not assume `stream()` is safe when one thread modifies the BitSet while another thread traverses it.

For read-only APIs, you can pass a snapshot via `(BitSet) bits.clone()`, but that **does not automatically solve** the case where the source is modified concurrently while the snapshot is being taken. Access coordination and ownership must be designed from the start.

### 12.1. Do Not Use BitSet as an Automatic Thread-Safe Access Control Mechanism

A `BitSet` marking "task completed" across multiple workers can suffer race conditions without synchronization. BitSet does not replace `AtomicIntegerArray`, concurrent structures, or locks when atomic updates are required. Choose a synchronization mechanism based on your multithreaded design.

## 13. Comparing BitSet with Common Alternatives

| Requirement | BitSet | boolean[] | HashSet<Integer> | EnumSet |
| --- | --- | --- | --- | --- |
| Membership by non-negative index | Very suitable | Suitable for fixed domain | Suitable even for sparse indices | No, accepts enums only |
| Auto-growing bit range | Yes | No, must allocate new array | Independent of maximum index | Based on enum type |
| Counting true bits / elements | `cardinality()` | Count manually | `size()` | `size()` |
| Union / intersection / difference | `or/and/andNot` | Loop manually | `addAll/retainAll/removeAll` | Supports Set operations |
| Type-safe named flags | Needs separate mapping | Needs separate mapping | Needs separate mapping | Very suitable if flags are enums |
| Sparse data with very large indices | Must consider memory | Can waste too much | Usually more suitable | Not applicable |
| Mutable state | Yes | Yes | Yes | Yes |

This table only helps guide data structure selection; the actual choice also depends on size, index distribution, workload, and API constraints. An `EnumSet` can be efficiently implemented with a bit vector while still providing **explicit enum typing**, so do not replace `EnumSet` with `BitSet` just out of speculation about saving a few bytes.

## 14. Common Mistakes When Using BitSet

**Mistake 1 — Confusing `size()` with the number of true bits.** Incorrect; the number of true bits is `cardinality()`. `size()` is internal representation capacity.

**Mistake 2 — Confusing `length()` with total defined flags.** Incorrect; `length()` is based on the highest true bit. Trailing false bits in the domain are not counted in length.

**Mistake 3 — Indexing from 1.** BitSet uses 0-based indexing. If a business structure uses 1-based IDs, map explicitly to avoid off-by-one errors.

**Mistake 4 — Treating `set(2, 6)` as including 6.** Incorrect; the upper bound is exclusive. It sets 2, 3, 4, 5.

**Mistake 5 — Using `flip(i)` instead of `set(i)` when reprocessing events.** Flip can erase a previously set state; set preserves idempotency for marking tasks.

**Mistake 6 — Assuming `get(from,to)` preserves original indices.** Incorrect; the result is a new BitSet with indices shifted to 0 relative to `from`.

**Mistake 7 — Thinking `and/or/xor` return a new BitSet.** Incorrect; these methods return `void` and mutate the receiver. Clone first if you want to preserve the original.

**Mistake 8 — Iterating with `for (int i=0; i<bits.size(); i++)` and treating it as element count.** Incorrect. It iterates over capacity, not true bits. Use `nextSetBit` or `stream()` when targeting set indices.

**Mistake 9 — Using the result of `nextClearBit(0)` as a valid index without bounds checking.** Incorrect if the domain has N elements; the result can be N or greater.

**Mistake 10 — Using large database IDs directly as bit indices.** Can cause BitSet to allocate a lot of memory even with only a few true bits.

**Mistake 11 — Assuming `toByteArray()` stores all trailing false bits of the domain.** Incorrect; store N/schema separately when the format requires it.

**Mistake 12 — Reading `{1, 4}` as a binary string.** `toString()` prints the list of set indices, not an ordered bit sequence.

**Mistake 13 — Sharing a mutable BitSet across multiple threads without synchronization.** Unsafe per Javadoc; requires its own concurrency mechanism.

**Mistake 14 — Replacing EnumSet with BitSet without defining a mapping.** Loses type safety and flag meaning; EnumSet may be more suitable if the domain is an enum.

**Mistake 15 — Treating BitSet data received from a client as verified permissions.** No. BitSet is only a representation; authorization must be checked in a trusted layer.

## 15. Project Code Review Checklist

When reviewing code that uses BitSet, check:

1. **Bit meaning:** which object/flag does each index correspond to? Is the mapping stable across versions if stored or transmitted?
2. **Valid domain:** what is N? Are indices checked against 0..N−1, or can data grow unboundedly?
3. **Data structure:** is the domain dense enough for BitSet, or so sparse that HashSet<Integer>/mapping is more efficient?
4. **Indices and ranges:** do `set/clear/flip/get` calls use zero-based indices and `[from,to)` ranges properly?
5. **Counts:** does the code use `cardinality` to count true bits rather than misusing `size` or `length`?
6. **Mutation:** do `or/and/xor/andNot` calls unintentionally mutate a caller's object? Clone first if needed.
7. **Traversal:** choose `nextSetBit` or `stream` when only set bits are needed; handle sentinel `-1` properly.
8. **Finding free slots:** with `nextClearBit`, is the result checked against domain limit N?
9. **Serialization:** are bit order, byte order, logical length N, and flag mapping clearly specified? Are there round-trip tests?
10. **Concurrency:** if sharing a mutable BitSet, is synchronization or ownership handled properly?
11. **Untrusted input:** are input indices and array sizes bounded to prevent excessive memory consumption?
12. **Appropriate API:** if flags are named enum constants, would EnumSet be clearer? If the domain is small and fixed, is boolean[] or long sufficient?
13. **Boundary tests:** empty set, bit 0, highest valid index, negative index, empty range, set operations on sets of different lengths, clone, and byte round-trip.
14. **Privacy/security:** never send a bitset to the client and trust that the client cannot enable sensitive flags.

This checklist is a systematic way to organize reviews; it does not mean every problem must use every BitSet API.

## 16. Self-Check Exercises

**1.** `BitSet b = new BitSet(); b.set(2); b.set(7);`. What are `cardinality()` and `length()`? — **2 and 8**. There are two true bits; the highest is 7.

**2.** Does a newly created `new BitSet(200)` have 200 true bits? — **No**. All are false; `cardinality()` is 0.

**3.** Which indices does `set(3, 6)` turn on? — **3, 4, 5**. Bit 6 is not set because `toIndex` is exclusive.

**4.** `A={1,4}`, `B={4,5}`. After `A.and(B)`, what is A? — **{4}**. A is mutated; B is not modified by that call.

**5.** You need the union A∪B while keeping the original A. How? — Clone A, then call `or(B)` on the copy.

**6.** `BitSet b` has true bits at 4 and 7; which indices does `b.get(3,8)` contain? — **{1,4}**, because bits are shifted to the start of the range.

**7.** What should you use to count the number of true positions? — **`cardinality()`**. Not size or length.

**8.** How do you iterate over all true positions in ascending order? — Use **`nextSetBit`** in a loop or **`stream()`** on Java 17+.

**9.** When using `nextClearBit(0)` to find unfinished tasks among 100 items, is an extra condition needed? — **Yes**. The returned index must be **less than 100**.

**10.** Which bits are true in `BitSet.valueOf(new byte[]{18})`? — **1 and 4** (18 = 0b00010010).

**11.** If a sequence has 100 flags but the highest true bit is 12, does `toByteArray()` automatically store the number 100? — **No**. You must store logical length/schema separately.

**12.** Why might BitSet be unsuitable for storing a few very large, sparse IDs? — Because the bit storage may have to expand up to the highest index, wasting memory.

**13.** Does BitSet automatically provide thread safety for multiple workers updating it concurrently? — **No**. You must guard access or use an appropriate concurrent structure.

**14.** Which class should you consider first for a set of permissions defined as an enum? — **`EnumSet<Permission>`**, because it expresses enum types and semantics more clearly.

## Official Documentation Still Applicable

- [Java SE 17 API — java.util.BitSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/BitSet.html): signatures and contracts of `set/clear/flip/get`, `cardinality/length/size`, `and/or/xor/andNot`, `stream`, `valueOf`, `toLongArray`, `toByteArray`, and thread-safety limitations.
- [Java SE 17 API — java.util.EnumSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/EnumSet.html): appropriate choice when the set consists of enum constants.
- [Java SE 17 API — java.util.HashSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashSet.html): option for representing sparse value sets independent of the highest bit position.
- [Java SE 17 API — java.util.stream.IntStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/IntStream.html): processing the stream of integer indices from `BitSet.stream()`.

**Takeaway:** `BitSet` is **a set of non-negative integer indices whose bits are true**, not a fixed boolean list. Toggle with `set/clear/flip`; count with `cardinality()`; distinguish `length()` from `size()`; iterate with `nextSetBit/stream`; use `or/and/andNot/xor` on a copy if you need to preserve the original data. For schema-based flag sequences, manage the mapping and logical length N separately, and consider other structures if data is very sparse or is actually an EnumSet.