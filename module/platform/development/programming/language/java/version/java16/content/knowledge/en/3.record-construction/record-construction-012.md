# Copying Arrays in Constructors and Accessors to Protect Data

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson guides you through protecting array-typed components on both constructor input and accessor output so callers cannot mutate internal data via a shared array reference.

## Learning Objectives

After this lesson, you will be able to:

- Explain why a `final` component field does not make an array immutable.
- Copy input arrays inside a compact constructor using `clone()` or `Arrays.copyOf()`.
- Override accessors to return copies rather than exposing internal arrays.
- Distinguish shallow copies from deep copies for object arrays and multidimensional arrays.
- Define a null policy for arrays and individual elements.
- Understand how arrays affect record-generated `equals()`, `hashCode()`, and `toString()`.
- Test that modifying the source array or the returned array does not alter record state.

## 1. Why Do Arrays in Records Need Defensive Copies?

Records are well suited to modeling value data. Components in the record header generate `private final` component fields and matching accessors.

Example:

```java
public record BytePayload(byte[] bytes) {}
```

The `final` keyword guarantees that the `bytes` field cannot be reassigned to another array after initialization. However, arrays are mutable objects: each element can still be modified.

If the constructor stores the caller-supplied reference directly, both sides share the same array:

```java
byte[] source = {10, 20, 30};
BytePayload payload = new BytePayload(source);

source[0] = 99;

System.out.println(payload.bytes()[0]); // 99
```

The record has been affected by a change through an external reference. The state represented by the record is therefore no longer an independent snapshot.

Even if the constructor copies the input array, the default accessor still returns a reference to the internal array. Callers can modify data through the accessor:

```java
byte[] source = {10, 20, 30};
BytePayload payload = new BytePayload(source);

// Even assuming the constructor copied the input,
// the default accessor still returns the internal array.
payload.bytes()[0] = 99;

System.out.println(payload.bytes()[0]); // 99 if accessor does not copy
```

To protect array-typed components, address both directions:

1. **Input:** copy the array before storing it in the component field.
2. **Output:** override the accessor to return a fresh copy.

## 2. Copying Input Arrays in a Compact Constructor

Arrays have a `clone()` method. Calling it creates a new array of the same runtime type and length and copies the elements into the new array.

Example:

```java
import java.util.Objects;

public record BytePayload(byte[] bytes) {

    public BytePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }
}
```

In the compact constructor:

- `Objects.requireNonNull` explicitly specifies that the array is required.
- `clone()` creates a new array.
- The implicit parameter `bytes` is reassigned with the copy.
- When the constructor body completes normally, the compiler assigns the final parameter to the component field.

Do not write `this.bytes = ...` in a compact constructor. Reassign the implicit parameter according to record initialization rules.

After creating the record, mutating the source array does not affect the stored array:

```java
byte[] source = {1, 2, 3};
BytePayload payload = new BytePayload(source);

source[0] = 100;

System.out.println(payload.bytes()[0]); // 1
```

The input array and the array stored by the record are two distinct objects.

## 3. Overriding the Accessor to Avoid Exposing the Internal Array

Copying in the constructor only protects incoming data. The default accessor still returns a reference to the component field.

Override the accessor and return a copy:

```java
import java.util.Objects;

public record BytePayload(byte[] bytes) {

    public BytePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

When the caller retrieves the data:

```java
BytePayload payload = new BytePayload(new byte[] {1, 2, 3});

byte[] returned = payload.bytes();
returned[0] = 99;

System.out.println(payload.bytes()[0]); // 1
```

The accessor creates a new array on every call. Callers can mutate the copy they receive, but cannot mutate the record's internal array through that reference.

A defensive-copy accessor does not need to return the same array object on repeated calls. The accessor's contract is to return data with the same contents, not to preserve array identity.

## 4. Complete Example: Protecting a Byte Array

`byte[]` is commonly used to represent binary payloads, file contents, or encrypted data. A record can protect the array in both directions as follows:

```java
import java.util.Arrays;
import java.util.Objects;

public record BytePayload(byte[] bytes) {

    public BytePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    public int length() {
        return bytes.length;
    }

    public byte byteAt(int index) {
        return bytes[index];
    }

    @Override
    public String toString() {
        return "BytePayload[bytes=" + Arrays.toString(bytes) + "]";
    }
}
```

Usage:

```java
byte[] input = {10, 20, 30};
BytePayload payload = new BytePayload(input);

input[0] = 99;

System.out.println(payload.byteAt(0)); // 10
System.out.println(payload.length());  // 3
System.out.println(payload);           // BytePayload[bytes=[10, 20, 30]]
```

Methods `length()` and `byteAt()` provide read operations without returning the entire internal array. The `bytes()` accessor still exists per the record contract, returning a copy.

If callers only need to read a few values, query methods such as `length()` or `byteAt()` can avoid allocating a new array. When the full data is needed, an accessor returning a copy establishes a clear ownership boundary.

## 5. Using `Arrays.copyOf` Instead of `clone()`

`Arrays.copyOf()` also creates a new array and copies elements. For primitive arrays or object arrays of the same type, you can use:

```java
import java.util.Arrays;
import java.util.Objects;

public record Scores(int[] values) {

    public Scores {
        values = Arrays.copyOf(
                Objects.requireNonNull(values, "values"),
                values.length
        );
    }

    @Override
    public int[] values() {
        return Arrays.copyOf(values, values.length);
    }
}
```

Both `clone()` and `Arrays.copyOf()` are suitable for defensive copies of one-dimensional arrays:

| Approach | Characteristics |
| --- | --- |
| `array.clone()` | Concise, preserves runtime array type, copies full current length. |
| `Arrays.copyOf(array, array.length)` | States destination length explicitly; convenient when resizing is desired in certain cases. |

When you just need a copy of the same length and type, `clone()` is usually simpler. `Arrays.copyOf()` is helpful when a specific target length is needed or when you want the copy operation explicit in the API.

Both are **shallow copies** for object arrays: they copy element references without cloning each object inside.

## 6. Shallow Copy vs. Deep Copy for Object Arrays

Consider an array holding mutable objects:

```java
// File: TagBatch.java
final class MutableTag {
    private String name;

    MutableTag(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }

    void rename(String name) {
        this.name = name;
    }
}

public record TagBatch(MutableTag[] tags) {

    public TagBatch {
        tags = java.util.Objects.requireNonNull(tags, "tags").clone();
    }

    @Override
    public MutableTag[] tags() {
        return tags.clone();
    }
}
```

Both constructor and accessor clone the array, yet the `MutableTag` elements remain the old references.

Usage:

```java
MutableTag tag = new MutableTag("java");
TagBatch batch = new TagBatch(new MutableTag[] {tag});

tag.rename("changed");

System.out.println(batch.tags()[0].name()); // changed
```

The outer array was copied, but the `MutableTag` object is still shared. This is a shallow copy.

If elements are mutable and need protection, you must create a copy for each element. Example:

```java
import java.util.Objects;

// File: SafeTagBatch.java
final class MutableTag {
    private String name;

    MutableTag(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }

    void rename(String name) {
        this.name = name;
    }
}

public record SafeTagBatch(MutableTag[] tags) {

    public SafeTagBatch {
        tags = deepCopy(tags);
    }

    @Override
    public MutableTag[] tags() {
        return deepCopy(tags);
    }

    private static MutableTag[] deepCopy(MutableTag[] source) {
        Objects.requireNonNull(source, "tags");

        MutableTag[] copy = new MutableTag[source.length];

        for (int i = 0; i < source.length; i++) {
            MutableTag tag = Objects.requireNonNull(
                    source[i], "tags[" + i + "]"
            );

            copy[i] = new MutableTag(tag.name());
        }

        return copy;
    }
}
```

In this example:

- The constructor creates a new array and a new `MutableTag` for each element.
- The accessor continues creating a new array and copying each element.
- The source array and source objects are no longer shared with the record.
- Null arrays and null elements are rejected per the chosen contract.

The copying approach must fit the element type. If an element holds collections, arrays, or other mutable objects, the element's copy logic must handle those components per its own policy.

There is no single generic `clone()` that automatically produces a right deep copy for every object graph. Deep copying requires understanding the structure, sharing semantics, reference cycles, and business meaning of each object type.

## 7. Multidimensional Arrays Also Require Layer-by-Layer Copying

In Java, a two-dimensional array such as `int[][]` is actually an array of other arrays. Calling `clone()` on the outer array creates only a new outer array; the inner sub-arrays remain shared.

Example:

```java
int[][] source = {
        {1, 2},
        {3, 4}
};

int[][] shallow = source.clone();

source[0][0] = 99;

System.out.println(shallow[0][0]); // 99
```

To protect the data, clone each row in both the constructor and the accessor:

```java
import java.util.Objects;

public record IntMatrix(int[][] values) {

    public IntMatrix {
        values = deepCopy(values);
    }

    @Override
    public int[][] values() {
        return deepCopy(values);
    }

    private static int[][] deepCopy(int[][] source) {
        Objects.requireNonNull(source, "values");

        int[][] copy = new int[source.length][];

        for (int i = 0; i < source.length; i++) {
            copy[i] = Objects.requireNonNull(
                    source[i], "values[" + i + "]"
            ).clone();
        }

        return copy;
    }
}
```

The method above mandates that both the outer array and every row are non-null. If the domain allows null rows, you can preserve null deliberately:

```java
copy[i] = source[i] == null ? null : source[i].clone();
```

For three-dimensional arrays or deeper nesting, continue copying layer by layer. If the innermost elements are mutable objects, add a copy policy for those objects as well.

## 8. Define a Clear Null Policy

`clone()` does not check for null. Calling `values.clone()` when `values` is null throws `NullPointerException`.

Choose a clear contract:

- **Required array:** use `Objects.requireNonNull(values, "values")` before cloning.
- **Nullable array:** preserve null in the component and handle it consistently in the accessor and other methods.
- **Non-null array with nullable elements:** cloning the array retains null elements; deep-copy helpers must specify whether they are accepted.

Example of a required array that permits an empty array:

```java
import java.util.Objects;

public record Payload(byte[] data) {

    public Payload {
        data = Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }
}
```

An empty array `new byte[0]` is valid. Null is rejected. These are two different states and should not be silently converted from null to an empty array unless the data contract specifies doing so.

## 9. Records with Arrays: Default `equals()` and `hashCode()` Do Not Compare Contents

An important detail: records automatically generate `equals()` and `hashCode()` based on components. For array-typed components, an array's `equals()` and `hashCode()` methods inherit identity semantics from `Object`; they do not compare element contents like `Arrays.equals()`.

Example:

```java
public record BytePayload(byte[] bytes) {
    public BytePayload {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Two records created from two arrays with the same contents can still be unequal:

```java
BytePayload a = new BytePayload(new byte[] {1, 2});
BytePayload b = new BytePayload(new byte[] {1, 2});

System.out.println(a.equals(b)); // false with record's default equals
```

Each constructor clones into a different array. Thus, the component fields of the two records reference two distinct array objects.

If the contract requires equality by **array contents**, override both `equals()` and `hashCode()`:

```java
import java.util.Arrays;
import java.util.Objects;

public record BytePayload(byte[] bytes) {

    public BytePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object obj) {
        return this == obj
                || obj instanceof BytePayload other
                && Arrays.equals(bytes, other.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

`Arrays.equals(byte[], byte[])` compares each byte; `Arrays.hashCode(byte[])` computes a hash code based on the corresponding contents. Two records with byte arrays of equal contents will have consistent equality and hash codes.

The pattern matching for `instanceof` syntax in the example above was finalized in Java 16. It remains valid in modern Java versions.

For other array types, choose the corresponding overload of `Arrays.equals` and `Arrays.hashCode`. For multidimensional or nested object arrays, `Arrays.deepEquals` and `Arrays.deepHashCode` may be needed.

Note: `Arrays.deepEquals` recurses through nested arrays, but for non-array elements it still relies on each element's own `equals()`. It does not create deep copies and does not automatically define equality across all properties of mutable objects.

## 10. Default Record `toString()` Does Not Display Array Contents

Records automatically generate `toString()`, yet for array-typed components the default representation is usually the array's identity string, such as `[B@...` for `byte[]`.

Example:

```java
public record BytePayload(byte[] bytes) {
    public BytePayload {
        bytes = bytes.clone();
    }
}
```

```java
BytePayload payload = new BytePayload(new byte[] {1, 2, 3});

System.out.println(payload);
// Looks like BytePayload[bytes=[B@...]
```

If you need to log contents, override `toString()` using `Arrays.toString()` or `Arrays.deepToString()` depending on the array structure:

```java
import java.util.Arrays;
import java.util.Objects;

public record BytePayload(byte[] bytes) {
    public BytePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public String toString() {
        return "BytePayload[bytes=" + Arrays.toString(bytes) + "]";
    }
}
```

This is a representation choice independent of defensive copying. Be careful not to log sensitive payloads or large data unintentionally.

## 11. Arrays Can Be Queried Without Returning a Copy

Returning a clone from an accessor protects internal state at the cost of extra memory allocation. If an API commonly needs only part of the data, you can offer narrower read methods:

```java
public record IntSamples(int[] values) {

    public IntSamples {
        values = java.util.Objects.requireNonNull(values, "values").clone();
    }

    @Override
    public int[] values() {
        return values.clone();
    }

    public int size() {
        return values.length;
    }

    public int get(int index) {
        return values[index];
    }

    public boolean isEmpty() {
        return values.length == 0;
    }
}
```

The `size()`, `get()`, and `isEmpty()` methods read the internal field directly while returning only primitive values. Callers do not receive a reference to the underlying array.

If full data access is needed frequently, consider an API that streams elements piecemeal or uses an appropriate collection/abstraction. Do not drop defensive copying solely out of allocation worries; measure performance in a realistic context before changing the data-protection contract.

## 12. Testing Defensive Copies in Constructors and Accessors

A test suite should check both directions of aliasing:

1. Modifying the source array after record creation does not alter the component.
2. Modifying the array returned by the accessor does not alter the component.
3. Null is handled according to the contract.
4. Content-based equality works if the record overrides `equals()` and `hashCode()`.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class BytePayloadTest {

    @Test
    void copiesInputArray() {
        byte[] source = {1, 2, 3};

        BytePayload payload = new BytePayload(source);
        source[0] = 99;

        assertArrayEquals(new byte[] {1, 2, 3}, payload.bytes());
    }

    @Test
    void accessorReturnsIndependentArray() {
        BytePayload payload = new BytePayload(new byte[] {1, 2, 3});

        byte[] returned = payload.bytes();
        returned[1] = 99;

        assertArrayEquals(new byte[] {1, 2, 3}, payload.bytes());
    }

    @Test
    void rejectsNullArray() {
        assertThrows(
                NullPointerException.class,
                () -> new BytePayload(null)
        );
    }

    @Test
    void comparesArrayContentsWhenValueEqualityIsImplemented() {
        BytePayload first = new BytePayload(new byte[] {1, 2});
        BytePayload second = new BytePayload(new byte[] {1, 2});

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }
}
```

The final equality test only passes for the `BytePayload` version that overrides `equals()` and `hashCode()` in Section 9. If you use a record that only clones the array and keeps default equality, two instances with distinct arrays will not compare equal by content.

For object arrays or multidimensional arrays, add tests mutating elements and sub-arrays after record creation, as well as mutating objects obtained via the accessor.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only declaring the component field `final` | Array elements can still be modified. | Clone the array in the constructor. |
| Cloning in the constructor while keeping the default accessor | Callers can still mutate the internal array. | Override the accessor and return a clone. |
| Cloning an object array and assuming it is a deep copy | Element objects still share references. | Copy each mutable element. |
| Cloning only the outer array of `int[][]` | Inner rows remain shared. | Clone each row. |
| Forgetting to check null before `clone()` | Throws `NullPointerException` without a clear message. | Use `Objects.requireNonNull`. |
| Overriding only the accessor without copying input | External source can still mutate the stored array. | Copy both input and output. |
| Thinking records compare array contents automatically | Default `equals()` uses array identity equality. | Override using `Arrays.equals` and `Arrays.hashCode`. |
| Thinking default `toString()` prints array contents | Usually shows an identity string like `[B@...`. | Use `Arrays.toString` or `Arrays.deepToString`. |
| Deep-copying an object graph with an arbitrary generic helper | Can break aliasing, cycles, or object semantics. | Build copies tailored to specific types and contracts. |
| Returning the internal array to avoid allocations | Exposes the record's mutable state. | Provide a cloning accessor or narrow query methods. |

## 14. Practice Exercises

### Exercise 1: Protect a byte array

Write a record `FileDigest(byte[] bytes)` such that:

- The array cannot be null.
- The constructor copies the input array.
- The accessor returns a copy.
- Callers mutating the source array or returned array cannot alter the record.

**Reference answer:**

```java
import java.util.Objects;

public record FileDigest(byte[] bytes) {
    public FileDigest {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

### Exercise 2: Distinguish shallow copy

A record accepts `String[] names` and calls `names.clone()` in its constructor. Does this protect each string?

**Answer:** Yes. `String` is immutable, so copying the array structure is sufficient to prevent element changes via aliases to the source array. If elements are mutable objects, cloning the array only copies references and is insufficient.

### Exercise 3: Copy a two-dimensional array

Write a helper to copy `int[][]` so both the outer array and each row are independent.

**Reference answer:**

```java
private static int[][] deepCopy(int[][] source) {
    java.util.Objects.requireNonNull(source, "source");

    int[][] copy = new int[source.length][];
    for (int i = 0; i < source.length; i++) {
        copy[i] = java.util.Objects.requireNonNull(
                source[i], "row " + i
        ).clone();
    }
    return copy;
}
```

### Exercise 4: Content-based equality

Two `BytePayload` records are constructed from two different byte arrays with identical contents. Why might default equality return false?

**Answer:** Each constructor clones into a separate array object. Arrays use identity-based equality, so the array components of the two records are not equal under default `equals()`. If value equality is required, override `equals()` with `Arrays.equals()` and `hashCode()` with `Arrays.hashCode()`.

### Exercise 5: Should an accessor return the internal array?

An API wants to optimize performance by returning the array component directly. State the risk and an alternative design.

**Answer:** Callers can mutate the internal array and change the record's state. Return a clone or provide narrow read methods such as `size()`, `get(index)`, and `byteAt(index)` to avoid exposing a mutable reference.

## Key Takeaways

Arrays are mutable even though a record's component fields are `final`. Clone input arrays inside the compact or canonical constructor and override accessors to return copies. `clone()` and `Arrays.copyOf()` only copy structure; object arrays or multidimensional arrays require copying each element or layer if inner data is mutable. Records with arrays also do not compare contents via default `equals()` and `hashCode()`; if value equality is needed, use the appropriate `Arrays` methods. Test mutations on both the source array and the returned array to confirm the record maintains independent state.

## References

- [Java API — Object.clone](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html#clone()).
- [Java API — Arrays.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html#copyOf(T%5B%5D,int)).
- [Java API — Arrays.equals and Arrays.hashCode](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html).
- [Java Language Specification — Java SE 26, `8.10` Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
