# Array Components and Default Content-Comparison Limits in Java Records

## 1. Core Issue: Records Carry Values, Yet Arrays Remain Reference Objects

A `record` is a way to declare a data-carrying type whose components are described in its header. Java automatically generates a canonical constructor, accessors, and the three methods `equals`, `hashCode`, and `toString` when you do not declare them explicitly. Records have been a standard feature since **Java 16** and work normally on **Java 17+** without preview flags.

Consider:

~~~java
record Packet(byte[] data) {}
~~~

Java generates a `private final byte[] data` component field, a `data()` accessor, and comparison/string-representation methods. However, `final` only prevents **reassigning the reference** inside the record; it does not prevent mutating the array's elements. By default, the accessor returns **the exact reference to the stored array**, without cloning it automatically.

Another critical distinction: two arrays with the same elements are **not necessarily considered equal** under `Object.equals`. Java arrays do not override `Object.equals` to compare element by element. When a record component is an array, the record's generated `equals` compares the reference component with `Objects.equals` semantics, which for arrays essentially checks **whether they are the exact same array object**.

~~~java
record Packet(byte[] data) {}

Packet first = new Packet(new byte[] {1, 2, 3});
Packet second = new Packet(new byte[] {1, 2, 3});

System.out.println(first.equals(second));                // false
System.out.println(java.util.Arrays.equals(
        first.data(), second.data()));                     // true
~~~

This is an illustrative snippet meant to be placed in an appropriate class or method. The two `new byte[]` expressions allocate two distinct arrays despite having identical contents. `first.equals(second)` is `false`; `Arrays.equals` on the two byte arrays returns `true`.

**Learning takeaway:** do not infer from the word "record" that Java automatically deep-compares all data inside it. A record has value semantics built on the **comparison semantics of each component**; if a component is an array, the array's default comparison is by reference.

## 2. What Do the Three Generated Methods Mean for an Array Component?

Suppose:

~~~java
record FileChunk(int part, byte[] bytes) {}
~~~

| Member | Default behavior | Important caveat |
| --- | --- | --- |
| `equals(Object)` | Compares each component; `part` numerically, `bytes` via `Objects.equals` | Two byte arrays with identical contents but distinct instances make two records **unequal** |
| `hashCode()` | Combines component hashes per the record contract | The array component's hash follows the array object's own `hashCode`, **not** `Arrays.hashCode(bytes)` |
| `toString()` | Describes record name, component names, and values | Arrays typically render as reference representations like `[B@...`, **not** `[1, 2, 3]` |
| Accessor `bytes()` | Returns the stored component reference | Callers can mutate `record.bytes()[0]`, changing data inside the record |

Because the exact algorithms used to generate a record's hash code and string representation are not standardized into a fixed format, **do not** write tests relying on specific numeric hashes, specific `[B@...` suffixes, or the exact full `toString()` format. Test the **semantics**, not unspecified formatting details.

Two records holding the **exact same array reference** are considered equal, even though anyone holding that reference can mutate the array contents:

~~~java
byte[] shared = {10, 20};
var x = new FileChunk(1, shared);
var y = new FileChunk(1, shared);

System.out.println(x.equals(y));  // true: same part, same array
shared[0] = 99;
System.out.println(x.bytes()[0]); // 99
~~~

Mutating an element **does not turn** `x` and `y` into unequal objects here. Still, it shows that a default `record` **does not guarantee** an immutable snapshot fixed at construction time.

## 3. Why Shallow Immutability Causes Real Bugs

Records have no generated setters, yet an array component still has two mutation paths:

**Path 1 — Mutating the input array after constructing the record.**

~~~java
byte[] input = {1, 2};
var packet = new Packet(input);
input[0] = 9;

System.out.println(packet.data()[0]); // 9
~~~

**Path 2 — Mutating the array returned by the accessor.**

~~~java
var packet = new Packet(new byte[] {1, 2});
packet.data()[1] = 7;

System.out.println(packet.data()[1]); // 7
~~~

This can cause:

- Data passing through an API that "looks immutable" while actually being mutated elsewhere.
- A computation reading the record at different times yielding different results; array elements are not protected by `final`.
- A record used as a key in a hash-based data structure breaking semantics if you define a custom `hashCode` based on the **mutable contents** of the array.
- Confusing behavior in snapshots, caching, or data-comparison tests.
- Sensitive array contents leaking through unguarded accessors or uncontrolled logging.

Note on keys: with a default record, an array component typically contributes its **identity hash**, so mutating an array element does not necessarily change the record's default hash. The hazard of "`hashCode` changing after insertion into `HashSet`/`HashMap`" specifically arises when you **override `hashCode` to hash the contents** while leaving the array mutable. Do not conflate these two issues.

Whenever a record represents **binary values, coordinates, score lists, thumbnails, data keys, or computation state**, decide explicitly: should the component compare by content, and must the data be immutable after construction?

## 4. Content-Based Comparison with `java.util.Arrays`

The `Arrays` API provides content-based operations for many array types:

| Purpose | One-dimensional array | Nested array |
| --- | --- | --- |
| Compare contents | `Arrays.equals(a, b)` | `Arrays.deepEquals(a, b)` for reference arrays containing nested arrays |
| Compute content hash | `Arrays.hashCode(a)` | `Arrays.deepHashCode(a)` |
| Print elements | `Arrays.toString(a)` | `Arrays.deepToString(a)` |

**Choosing the right overload:**

- `int[]`, `byte[]`, `long[]`, `char[]`, and other 1D primitive arrays: use the corresponding overload of `Arrays.equals`, `hashCode`, and `toString`.
- `String[]`: `Arrays.equals(Object[], Object[])` compares elements with `Objects.equals`; for `String`, comparison is by string contents.
- `int[][]` or `String[][]`: the outer array actually holds **inner sub-arrays**; use `deepEquals`/`deepHashCode`/`deepToString` to compare elements deeply.
- `List<int[]>`: `List.equals` does **not** automatically deep-compare arrays inside the list. Design a specialized representation or comparator.

Example:

~~~java
import java.util.Arrays;

int[] a = {2, 4, 6};
int[] b = {2, 4, 6};

System.out.println(a.equals(b));              // false
System.out.println(Arrays.equals(a, b));       // true
System.out.println(Arrays.hashCode(a)
        == Arrays.hashCode(b));                 // true
System.out.println(Arrays.toString(a));        // [2, 4, 6]

int[][] left = {{1, 2}, {3}};
int[][] right = {{1, 2}, {3}};

System.out.println(Arrays.equals(left, right));      // false
System.out.println(Arrays.deepEquals(left, right));  // true
~~~

This snippet belongs inside a method body. `Arrays.equals(left, right)` resolves to the `Object[]` overload because `int[][]` is an array of `int[]`; it compares each inner array using default reference `equals`, resulting in `false`.

**Pairing rule:** if you use `Arrays.equals` to override a record's `equals`, you must use the matching `Arrays.hashCode`; if you use `deepEquals` for multidimensional arrays, use the matching `deepHashCode`. Overriding only one method can violate the `equals/hashCode` contract and cause bugs in hash-based sets and maps.

## 5. Standalone Runnable Java 17+ Program Example

The example below compares a default record with a record designed for **safe snapshots and content-based equality**, and then shows a record holding an immutable list as an alternative where suitable.

Save as **`RecordArrayDemo.java`** (UTF-8):

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class RecordArrayDemo {

    record RawPacket(byte[] payload) {}

    record SafePacket(byte[] payload) {
        // Protect against mutating the input array after construction.
        SafePacket {
            payload = Objects.requireNonNull(payload, "payload").clone();
        }

        // Protect against mutating the internal array via the accessor.
        @Override
        public byte[] payload() {
            return payload.clone();
        }

        // Compare contents rather than array identity.
        @Override
        public boolean equals(Object obj) {
            return obj instanceof SafePacket other
                    && Arrays.equals(payload, other.payload);
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(payload);
        }

        @Override
        public String toString() {
            return "SafePacket[payload="
                    + Arrays.toString(payload) + "]";
        }
    }

    record Labels(List<String> values) {
        Labels {
            values = List.copyOf(values);
        }
    }

    public static void main(String[] args) {
        RawPacket r1 = new RawPacket(new byte[] {1, 2, 3});
        RawPacket r2 = new RawPacket(new byte[] {1, 2, 3});

        System.out.println("raw equals: " + r1.equals(r2));
        System.out.println("array contents: "
                + Arrays.equals(r1.payload(), r2.payload()));

        byte[] shared = {4, 5};
        System.out.println("same array: "
                + new RawPacket(shared).equals(new RawPacket(shared)));

        byte[] rawInput = {1, 2, 3};
        RawPacket exposed = new RawPacket(rawInput);
        rawInput[0] = 9;
        exposed.payload()[1] = 8;
        System.out.println("raw after changes: "
                + Arrays.toString(exposed.payload()));

        byte[] safeInput = {1, 2, 3};
        SafePacket s1 = new SafePacket(safeInput);
        SafePacket s2 = new SafePacket(new byte[] {1, 2, 3});

        System.out.println("safe equals: " + s1.equals(s2));
        System.out.println("safe hash match: "
                + (s1.hashCode() == s2.hashCode()));

        safeInput[0] = 9;
        byte[] returned = s1.payload();
        returned[1] = 8;
        System.out.println("safe after changes: "
                + Arrays.toString(s1.payload()));
        System.out.println("safe display: " + s1);

        Set<SafePacket> unique = new HashSet<>();
        unique.add(s1);
        unique.add(s2);
        System.out.println("safe set size: " + unique.size());

        Labels l1 = new Labels(List.of("a", "b"));
        Labels l2 = new Labels(List.of("a", "b"));
        System.out.println("list record equals: " + l1.equals(l2));
    }
}
~~~

Run on JDK 17 or newer:

~~~bash
javac -encoding UTF-8 RecordArrayDemo.java
java RecordArrayDemo
~~~

**Exact output:**

~~~text
raw equals: false
array contents: true
same array: true
raw after changes: [9, 8, 3]
safe equals: true
safe hash match: true
safe after changes: [1, 2, 3]
safe display: SafePacket[payload=[1, 2, 3]]
safe set size: 1
list record equals: true
~~~

**Line-by-line explanation:**

1. `r1` and `r2` hold two distinct arrays, so default `RawPacket.equals` returns `false`; `Arrays.equals` compares byte by byte, returning `true`.
2. Two `RawPacket` instances holding `shared` are equal by default, even though they are two separate record objects.
3. `RawPacket` does not clone on input or output; mutating via the original variable and via the accessor both alter the internal data.
4. `SafePacket`'s compact canonical constructor clones the array on creation. The `payload()` accessor clones before returning. Thus, neither external mutation path affects the internal contents.
5. `SafePacket.equals/hashCode` are implemented consistently from contents; two records with identical bytes are considered equal, so `HashSet` stores only one element.
6. `SafePacket.toString()` explicitly uses `Arrays.toString` so readers can inspect elements. For secret data, **do not** print the payload like this; apply redaction or safe descriptive metadata instead.
7. `Labels` uses `List.copyOf` to store a list unmodifiable through its API. Because `List.equals/hashCode` use element-content semantics and `String` is immutable, a record with this list can keep default `equals/hashCode` and still support value-based comparison.

## 6. Why Must You Clone Both on Input and in the Accessor?

Cloning only in the constructor:

~~~java
record InputOnly(byte[] bytes) {
    InputOnly {
        bytes = bytes.clone();
    }
}
~~~

stops the caller from mutating the `byte[]` passed in, **but the default `bytes()` accessor still returns the internal array**. A caller can write:

~~~java
InputOnly packet = new InputOnly(new byte[] {1, 2});
packet.bytes()[0] = 9; // Still mutates the internal array.
~~~

Cloning only in the accessor:

~~~java
record OutputOnly(byte[] bytes) {
    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

protects the read path, but the caller can still keep and mutate the `bytes` array passed into the constructor. If the goal is a safe snapshot, protect **both sides**.

You must also define a `null` policy. `SafePacket` in Section 5 uses `Objects.requireNonNull` to reject `null`. If you want to allow `null`, both constructor and accessor must handle `null` explicitly; `Arrays.equals` and `Arrays.hashCode` have overloads that accept `null` arrays, whereas calling `clone()` will throw `NullPointerException` if the array is `null`.

Cloning does not "freeze" a Java array itself: each copy remains a mutable array. The design simply ensures outsiders cannot obtain a **reference to the internal array** through the exposed APIs, assuming no other record code leaks the reference elsewhere.

## 7. Special Note: The Record Copy Invariant

The `java.lang.Record` Javadoc states the expectation: if a record `r` is reconstructed by invoking its canonical constructor with the results of its own accessors, the copy should equal `r`:

~~~java
R copy = new R(r.c1(), r.c2(), /* ... */ r.cn());
// Expected record contract: r.equals(copy) == true
~~~

This is **conceptual pseudocode**, not standalone runnable Java; `R` and `c1`, `c2` stand for an arbitrary record and its components.

For an array-backed record, if you **only** clone on input and clone in the accessor while **keeping the default `equals`**, this expectation breaks:

~~~java
record CopiedButIdentity(byte[] bytes) {
    CopiedButIdentity {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}

var first = new CopiedButIdentity(new byte[] {1, 2});
var reconstructed = new CopiedButIdentity(first.bytes());
System.out.println(first.equals(reconstructed)); // false
~~~

Every copy allocates a **new array reference**, while generated `equals` compares array identity. Both hold the same data yet are treated as unequal; this record violates intuition about value semantics and breaks the copy invariant.

Therefore, when choosing to use an array as a record **value**, design all parts together:

1. Clone the array in the constructor (input snapshot).
2. Clone the array in the accessor (do not leak the internal reference).
3. Override `equals` using `Arrays.equals` or `Arrays.deepEquals` matching the structure.
4. Override `hashCode` using the corresponding content-based hash function.
5. Consider a clear `toString` if elements should be shown; handle sensitive data appropriately.
6. Test the copy invariant and stability after callers mutate arrays passed in or returned.

If these steps feel overly complex for your requirements, consider replacing the array with a representation that has appropriate value semantics or using an ordinary class with explicit encapsulation controls. Not every system needs content-based binary payload comparison; your actual usage contract decides.

## 8. Multiple Components: Do Not Forget the Remaining Fields

Real-world records often have an ID, a data kind, and an array:

~~~java
record Segment(long id, String type, byte[] data) {}
~~~

If equality must cover all three components, a proper override must include **every field belonging to the identity/value contract**:

~~~java
@Override
public boolean equals(Object obj) {
    return obj instanceof Segment other
            && id == other.id
            && java.util.Objects.equals(type, other.type)
            && java.util.Arrays.equals(data, other.data);
}

@Override
public int hashCode() {
    int result = Long.hashCode(id);
    result = 31 * result + java.util.Objects.hashCode(type);
    result = 31 * result + java.util.Arrays.hashCode(data);
    return result;
}
~~~

This snippet consists of **method fragments to place inside `Segment`'s body**; to make the record immutable, you also need constructor and accessor array copying as in Section 5. The hash-combining formula is merely one consistent implementation, **not** a mandatory record hash algorithm. Do not compare raw numeric hash values across JDK versions.

If you override `equals` by array contents while forgetting `id` or `type`, two distinct segments may accidentally compare equal. Conversely, if `equals` inspects every field while `hashCode` inspects only a subset, it may still satisfy the bare requirement "equal implies equal hash," yet increase unnecessary collisions; clearly align the participating fields to avoid confusion.

**Distinguish domain identity from record content equality.** If two records with the same ID but different payloads are still considered the same business entity, that is a domain-specific design choice; default records include **all** components in equality. Do not drop fields from `equals` without defining that contract up front.

## 9. Multidimensional Arrays Need Deep Equality **and Deep Copy**

For `int[][]`, calling `clone()` on the outer array creates a new outer array, but **the inner row arrays are still shared**:

~~~java
int[][] original = {{1, 2}, {3, 4}};
int[][] outerCopy = original.clone();

original[0][0] = 9;
System.out.println(outerCopy[0][0]); // 9
~~~

If external mutations must be prevented, copy **each row**. The following example is an **internally complete class snippet** that can be placed in a file and invoked from `main`:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class MatrixExample {
    static int[][] copyRows(int[][] source) {
        Objects.requireNonNull(source, "source");
        int[][] result = new int[source.length][];
        for (int i = 0; i < source.length; i++) {
            result[i] = Objects.requireNonNull(
                source[i], "row " + i
            ).clone();
        }
        return result;
    }

    record Matrix(int[][] cells) {
        Matrix {
            cells = copyRows(cells);
        }

        @Override
        public int[][] cells() {
            return copyRows(cells);
        }

        @Override
        public boolean equals(Object obj) {
            return obj instanceof Matrix other
                    && Arrays.deepEquals(cells, other.cells);
        }

        @Override
        public int hashCode() {
            return Arrays.deepHashCode(cells);
        }

        @Override
        public String toString() {
            return "Matrix[cells="
                    + Arrays.deepToString(cells) + "]";
        }
    }
}
~~~

`int[][]` is also an `Object[]` of `int[]` arrays, so `Arrays.deepEquals` and `deepHashCode` handle this structure. Two independent concerns are involved:

- **Deep comparison** determines when two values are considered equal.
- **Deep copy** determines whether internal data is shielded from external mutation.

Doing only one of the two does not guarantee **both the desired immutability and value equality**. For nested arrays containing mutable objects, copying array levels still does not deep-copy the element objects; design copying according to the actual data types. Cyclic array references are also unsuitable for `Arrays`'s deep methods by default, since those APIs have limitations when arrays reference each other cyclically.

## 10. Replacing an Array Component with an Immutable List

If the data is an ordinary ordered sequence of elements, using a `List` with an unmodifiable copy is often simpler:

~~~java
import java.util.List;
import java.util.Objects;

record Tags(List<String> values) {
    Tags {
        values = List.copyOf(
            Objects.requireNonNull(values, "values")
        );
    }
}
~~~

Benefits:

- `List.equals` compares size, order, and equality of **each element**; two distinct lists with the same `String` elements in order are equal.
- `List.hashCode` is consistent with `List.equals`. Generated `equals/hashCode` on `Tags` works cleanly for a list of strings.
- `List.copyOf` creates or reuses a list that is **unmodifiable** through the `List` API, without sharing a mutable `ArrayList` with callers.
- `String` is immutable, so individual elements do not need cloning here.

However, `List.copyOf` only guarantees the list cannot be modified via its API; **it does not deep-copy element objects**. If you use `List<byte[]>`, each `byte[]` remains mutable and compared by reference; choose a different representation or copy each array alongside content-based equality.

Do not reflexively replace every `byte[]` with `List<Byte>`. `List<Byte>` boxes every byte and carries memory/performance overhead; large binary payloads are often better served by carefully managed arrays. Choose your design based on data size, copy frequency, equality needs, and protection requirements.

## 11. Real-World Application Scenarios

### 11.1. DTOs Holding a Hash or Digest

Example:

~~~java
record DigestResult(String algorithm, byte[] digest) {}
~~~

If two digests are equal when **algorithm and bytes** match, generated `equals` is insufficient. A response DTO may be compared in tests, stored in a cache, or passed across service layers. For value-meaning data, use defensive copies and content-based equality or switch to a dedicated immutable value type.

Note: comparing cryptographic digests may require **constant-time comparison** in timing-sensitive contexts; `Arrays.equals` is a general equality API and must not be assumed to meet that security requirement. Security guarantees belong to cryptography/security engineering, outside ordinary record value comparison.

### 11.2. Records as `HashMap` Keys or `HashSet` Elements

If you put `record Key(byte[] bytes) {}` into a `HashMap` and later look it up with a new `Key` wrapping a different array with identical bytes, `Map.get` will **fail to find it** under default semantics because the keys are unequal. To look up by byte contents, use a key type with consistent `Arrays.equals/hashCode` and mutation protection.

If you implement content-based hashing while leaving the bytes mutable, mutating the array after inserting the key can change its hash, causing even `containsKey` on that same object to behave unexpectedly. Copying data at the boundary is therefore essential when designing value keys.

### 11.3. Query Results Containing Arrays

A projection query returning `byte[] fileBytes` or `int[] scores` may represent a snapshot at read time. Yet if the record exposes the raw array, caller code can accidentally mutate the snapshot. When passing such records across layers, consider cloning on construction/read and content equality as needed, or wrap the array in an encapsulating class with dedicated read APIs.

### 11.4. When Content Equality Is Not Needed

Some models **intentionally** treat array identity as significant, such as a shared handle to a mutable buffer. In that case, default `equals` behavior may match a very specific goal. However, such a type is a **handle/reference**, not an intuitive value record. Document the contract explicitly and consider a regular class if lifecycle, synchronization, resource management, or mutating methods are needed.

## 12. Common Mistakes and Fixes

| Mistake / misconception | Problem | Correct approach |
| --- | --- | --- |
| "Records have `equals`, so arrays compare by content." | Array `Object.equals` compares references | Override `equals` with `Arrays.equals` or use a component type with value equality |
| "`final byte[]` is an immutable array." | `final` locks the reference, not the elements | Defensive copy or change representation |
| "Cloning only in the constructor is enough." | Default accessor still exposes the array | Clone in **both constructor and accessor** |
| "Cloning only in the accessor is enough." | Caller still holds the input array | Clone the input too |
| "Two-way cloning while keeping default `equals`." | Copies with distinct array references are unequal; breaks copy invariant | Implement consistent content-based `equals/hashCode` |
| "Overriding `equals` without overriding `hashCode`." | Violates the `equals/hashCode` contract | Design both methods with matching criteria |
| "`Arrays.equals` is enough for `int[][]`." | Compares inner arrays by identity | Use `Arrays.deepEquals` / `deepHashCode` |
| "`int[][].clone()` performs a deep copy." | Inner arrays remain shared | Clone each row if a snapshot is needed |
| "`List.copyOf` deep-copies every element." | Element objects/arrays remain shared | Use only with immutable elements or snapshot them yourself |
| "Equal hash codes mean two records are equal." | Hash collisions can happen | Check `equals`, never infer equality from hash codes |
| "Default `toString` clearly prints array elements." | Arrays usually show reference strings; record format is unspecified | Use `Arrays.toString/deepToString` for intentional display |
| "Printing the whole array is always fine." | Can leak secrets or flood logs | Log metadata/length or redact per policy |

## 13. Design Checklist for Records with Array Components

Before publishing or using a record containing an array, check:

1. **Data semantics**: should comparison be by *content*, or is it truly a *reference* to a mutable buffer?
2. **External immutability**: can callers mutate the original array or the array returned by the accessor? Are snapshots at construction and copies on read required?
3. **`equals/hashCode` rules**: do both use the exact same component set and matching `Arrays.equals/hashCode` or `deepEquals/deepHashCode`?
4. **Record copy invariant**: if you build a new record from the old record's accessors, do they compare equal?
5. **Multidimensional arrays**: have you cloned every mutable nesting level that needs protection?
6. **Nulls and invalid data**: does the constructor reject `null` arrays or explicitly document `null` handling?
7. **Sensitive data**: what can accessors and `toString` expose? Are there logging or serialization risks?
8. **Collection keys**: will the record be used as a map key or set element? Does the hash stay stable after insertion?
9. **Data size**: does copying incur significant memory/CPU cost? Do you need a specialized API or another immutable type?
10. **Testing**: test two content-equal arrays with distinct references, shared references, two-way mutation, `HashSet`, and the copy invariant.

## 14. Practice Exercises

**Exercise 1 — Predict the outcome.** Given `record R(int[] values) {}`, predict `new R(new int[]{1,2}).equals(new R(new int[]{1,2}))`; then verify with `Arrays.equals`. Explain why the results differ.

**Exercise 2 — Spot the snapshot hole.** Implement `record Image(int[] pixels)` cloning only in the compact constructor; call `pixels()[0] = 99`. Add a defensive-copy accessor and explain why overriding `equals/hashCode` must still be considered.

**Exercise 3 — Test the copy invariant.** Using `SafePacket` from Section 5, run:

~~~java
SafePacket original = new SafePacket(new byte[] {5, 6});
SafePacket copy = new SafePacket(original.payload());
System.out.println(original.equals(copy)); // true
~~~

Compare with `CopiedButIdentity` in Section 7 and explain the difference.

**Exercise 4 — 2D arrays.** With `int[][]`, create two equal-valued matrices whose rows are distinct arrays. Test `Arrays.equals`, `Arrays.deepEquals`, and mutate one cell in the original data after constructing the record. Write a constructor/accessor that clones each row and a deep content-based `equals/hashCode` pair.

**Exercise 5 — API design.** An API returns `record SearchResult(String id, byte[] preview)`. Choose between: (a) `byte[]` with defensive copies and custom equality, (b) an appropriate immutable value type, or (c) replacing it with a URL/ID referencing the file. Justify your choice based on preview size, comparison needs, and access control.

## Official References

- [Oracle — Record (Java SE 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html): component equality contract, reconstructing copies from accessors, and `hashCode/toString` algorithm caveats.
- [Oracle — Record Classes (Java SE 21)](https://docs.oracle.com/en/java/javase/21/language/records.html): record declarations, compact constructors, explicit accessors, and mutable component semantics.
- [Oracle — Arrays (Java SE 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html): `equals/hashCode/toString`, `deepEquals/deepHashCode/deepToString`, and overloads.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): record design standardized in Java 16 and data-carrier semantics.
- [Java Language Specification §8.10 — Record Classes (Java SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): formal rules for record components, constructors, and generated methods.