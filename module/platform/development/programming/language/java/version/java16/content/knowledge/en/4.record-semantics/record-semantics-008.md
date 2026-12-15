# Array Components and the Reference-Equality Trap

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records automatically generate `equals(Object)` and `hashCode()` based on record components. For reference-type components, the default semantics is equivalent to `Objects.equals` and `Objects.hashCode`. This works properly for types like `String` or nested records, yet carries a crucial trap: **arrays do not override `Object`'s `equals` and `hashCode`**. Therefore, a record containing an array compares that component by array identity by default, not by element contents.

If business logic requires two arrays with the same contents to be treated as the same value, you must explicitly choose comparison semantics, matching hash codes, and a way to protect the array from unintended mutation.

## 1. Why Are Two Records Holding Identical Array Contents Still Not Equal?

Consider the example:

```java
record Packet(byte[] data) {}

byte[] first = {1, 2, 3};
byte[] second = {1, 2, 3};

Packet a = new Packet(first);
Packet b = new Packet(second);
Packet c = new Packet(first);

System.out.println(java.util.Arrays.equals(first, second)); // true
System.out.println(a.equals(b)); // false
System.out.println(a.equals(c)); // true
```

`first` and `second` are two separate arrays. They contain the same bytes, yet `first.equals(second)` is still `false` because arrays inherit `Object.equals`, which compares identity. A default record uses the component's `equals` semantics, so `a` and `b` are not equal either.

`c` holds the exact `first` array reference, so the components of `a` and `c` are the same array. Hence `a.equals(c)` returns `true`.

Three comparisons can be distinguished:

| Expression | Meaning | Result in example |
| --- | --- | --- |
| `first == second` | Do the two variables hold the same array reference? | `false` |
| `Arrays.equals(first, second)` | Are corresponding elements equal? | `true` |
| `a.equals(b)` | Are the two records' components equal under default semantics? | `false` |

This is not a bug in records. Records preserve the `equals` contract of the component type; for arrays, the default contract is identity comparison.

## 2. This Rule Still Holds If the Component Is Declared as `Object`

Declaring the component as `Object` instead of `byte[]` does not automatically turn the comparison into content comparison:

```java
record Payload(Object value) {}

Payload a = new Payload(new int[] {1, 2});
Payload b = new Payload(new int[] {1, 2});

System.out.println(a.equals(b)); // false
```

The `value` component is a reference to an array. When comparing the two components, `Objects.equals(a.value(), b.value())` invokes `equals` on the left-hand array; the array still uses identity comparison. A broader declared type does not change how arrays implement `equals`.

## 3. Choosing the Right `Arrays` API

The `java.util.Arrays` class provides methods for content-based array comparison and hashing. Choose the method matching your array kind and data structure:

| API | Purpose | Behavior |
| --- | --- | --- |
| `Arrays.equals(primitiveArray1, primitiveArray2)` | Compare 1D primitive arrays | Compares elements by primitive type. |
| `Arrays.equals(objectArray1, objectArray2)` | Compare 1D reference arrays | Compares elements using `Objects.equals` semantics. |
| `Arrays.deepEquals(objectArray1, objectArray2)` | Deeply compare reference arrays, including nested arrays | Recurses into array elements. |
| `Arrays.hashCode(array)` | Hash code by 1D array contents | Matches `Arrays.equals` semantics. |
| `Arrays.deepHashCode(objectArray)` | Deep hash code for nested reference arrays | Matches `Arrays.deepEquals` semantics. |

Example with primitive arrays:

```java
import java.util.Arrays;

int[] left = {10, 20, 30};
int[] right = {10, 20, 30};

System.out.println(left.equals(right));         // false
System.out.println(Arrays.equals(left, right)); // true
System.out.println(Arrays.hashCode(left) == Arrays.hashCode(right)); // true
```

With 1D object arrays:

```java
import java.util.Arrays;

String[] left = {"Java", "Records"};
String[] right = {"Java", "Records"};

System.out.println(Arrays.equals(left, right)); // true
```

Here `Arrays.equals` compares each pair of `String`s using `String.equals`, so the strings do not need to be the same instance.

### Nested Arrays Require Deep Comparison

A two-dimensional array in Java is actually an array of arrays. `Arrays.equals` on the outer array only compares rows using each row's `equals`; each row is still an array and compares by identity:

```java
import java.util.Arrays;

int[][] left = {{1, 2}, {3, 4}};
int[][] right = {{1, 2}, {3, 4}};

System.out.println(Arrays.equals(left, right));     // false
System.out.println(Arrays.deepEquals(left, right)); // true
```

With `int[][]`, the outer array type is `int[][]` and can also be passed to APIs accepting `Object[]` because each element is an `int[]`. `deepEquals` descends into each row and applies the comparison matching the sub-array type.

The same rule applies to hashing:

```java
System.out.println(Arrays.hashCode(left) == Arrays.hashCode(right)); // not guaranteed
System.out.println(Arrays.deepHashCode(left)
        == Arrays.deepHashCode(right)); // true
```

When using `deepEquals`, use the corresponding `deepHashCode`. Do not pair `deepEquals` with shallow `hashCode`, as that can break the `equals`/`hashCode` contract.

## 4. If You Want a Record to Compare Arrays by Content

When an array represents a value, override both `equals` and `hashCode` in the record. The example below models a byte sequence:

```java
import java.util.Arrays;
import java.util.Objects;

record ByteValue(byte[] bytes) {
    ByteValue {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof ByteValue that
                && Arrays.equals(this.bytes, that.bytes));
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

The implementation above has four key points:

1. The compact constructor uses `clone()` to copy the input array. Mutating the original array after record creation does not alter internal data.
2. The `bytes()` accessor returns a copy so callers cannot directly mutate the internal array.
3. `equals` uses `Arrays.equals` to compare contents.
4. `hashCode` uses `Arrays.hashCode` so equal contents yield the same hash code.

Usage example:

```java
ByteValue first = new ByteValue(new byte[] {1, 2, 3});
ByteValue second = new ByteValue(new byte[] {1, 2, 3});

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
System.out.println(first.hashCode() == second.hashCode()); // true
```

The two records remain two separate instances; only `equals` semantics is defined by byte content. This is an example of a record with domain-driven value equality.

### Why Copy in Both the Constructor and the Accessor?

If you only copy in the constructor while keeping the default accessor, callers still obtain a reference to the internal array:

```java
record UnsafeBytes(byte[] data) {
    UnsafeBytes {
        data = data.clone();
    }
}

UnsafeBytes value = new UnsafeBytes(new byte[] {1, 2});
value.data()[0] = 99; // Can still mutate internal array via default accessor.
```

Conversely, if you only override the accessor without copying the input in the constructor, callers can still mutate the original array after passing it in. To protect a 1D array, copying on both sides is generally needed.

## 5. Nested Arrays: Shallow Copying Is Not Enough

Calling `clone()` on a two-dimensional array only creates a new outer array; the inner rows remain the old arrays. If content-based immutability is required, copy each row as well and return a deep copy from the accessor.

Example for an `int[][]` matrix:

```java
import java.util.Arrays;
import java.util.Objects;

record IntMatrix(int[][] values) {
    IntMatrix {
        Objects.requireNonNull(values, "values");
        values = Arrays.stream(values)
            .map(row -> Objects.requireNonNull(row, "row").clone())
            .toArray(int[][]::new);
    }

    @Override
    public int[][] values() {
        return Arrays.stream(values)
            .map(row -> row.clone())
            .toArray(int[][]::new);
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof IntMatrix that
                && Arrays.deepEquals(this.values, that.values));
    }

    @Override
    public int hashCode() {
        return Arrays.deepHashCode(values);
    }
}
```

Here the constructor copies the outer array and each row; the accessor likewise returns a copy of the outer array along with its rows. `deepEquals` and `deepHashCode` ensure two matrices with matching structure and values are treated as equal.

This example assumes neither the matrix nor any row is `null`. If your data model permits `null` rows, define an appropriate copying and comparison policy instead of calling `clone()` directly on rows.

## 6. When Does Keeping Array Identity Equality Make Sense?

Not every record containing an array needs content-based comparison. If the array component represents a reference to a specific data region or buffer, keeping the default identity semantics may match the design intent.

Example:

```java
record BufferHandle(byte[] storage) {}

byte[] storage = new byte[1024];
BufferHandle first = new BufferHandle(storage);
BufferHandle second = new BufferHandle(storage);

System.out.println(first.equals(second)); // true: same storage reference
```

In this case, both records reference the same storage region. Creating a new array with the same size and contents does not necessarily represent the same buffer. Choose identity semantics when the identity of the storage region itself is what the business logic needs to distinguish.

By contrast, for byte sequences, checksum inputs, file contents, or numeric vectors, content-based equality is usually desired. In that case, encapsulate the array in a value type with clear `equals`/`hashCode` such as `ByteValue` above.

## 7. Impact When Using Array-Containing Records as Collection Keys

With a default record:

```java
import java.util.HashSet;
import java.util.Set;

record ArrayKey(int[] values) {}

Set<ArrayKey> keys = new HashSet<>();
keys.add(new ArrayKey(new int[] {1, 2}));
keys.add(new ArrayKey(new int[] {1, 2}));

System.out.println(keys.size()); // 2
```

The two arrays have different references, so the two default records are not equal. `HashSet` can hold both elements.

If the record customizes `equals`/`hashCode` by array content, two arrays with equal elements are treated as the same key. However, if the internal array can still be mutated, content-based `hashCode` can change after the element was added to `HashSet` or used as a `HashMap` key. Lookup or removal may then fail to work as expected.

Therefore, when choosing content equality for arrays:

- Copy the input data in the constructor.
- Do not expose the internal array directly via the accessor.
- For nested arrays, deep-copy according to the structure that needs protection.
- Use matching pairs: `Arrays.equals`/`Arrays.hashCode` or `Arrays.deepEquals`/`Arrays.deepHashCode`.

Note further: with a default record, mutating array contents does not change the component's comparison or hash code because arrays use identity-based `equals`/`hashCode`. With a customized record comparing deeply, mutating contents can change both `equals` and `hashCode`; protecting the array is therefore especially important.

## 8. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Two records holding two arrays with the same elements are equal by default. | **False** | Arrays use `Object.equals`, so they compare identity. |
| `Arrays.equals` compares contents of primitive arrays. | **True** | Overloads exist for each primitive array type. |
| `Arrays.equals` on `int[][]` always deeply compares individual integers. | **False** | It compares rows using sub-array equality; use `deepEquals`. |
| `Arrays.deepEquals` is suitable for nested arrays. | **True** | It recurses into array elements. |
| Overriding `equals` without overriding `hashCode` is still safe for hash collections. | **False** | Must maintain the contract: equal objects have equal hash codes. |
| Cloning the array only in the constructor is enough to protect the record from external mutation. | **False** | The default accessor can still return the internal array. |
| Arrays sharing the same reference can make two default records equal. | **True** | The reference component points to the same array. |

## 9. Checklist When Designing Records with Array Components

1. Does the array represent a specific storage buffer or a value defined by its contents?
2. Is the default identity semantics aligned with requirements?
3. If content comparison is needed, should `Arrays.equals` or `Arrays.deepEquals` be used?
4. Does `hashCode` use the matching method?
5. Does the constructor copy input data?
6. Does the accessor return a copy rather than the internal array?
7. For nested arrays, are sub-arrays protected?
8. Is the record used as a `HashMap` key or `HashSet` element while data could mutate?

**Key Takeaway:** Records compare array components by identity by default because arrays inherit `Object.equals` and `Object.hashCode`. If content-based equality is desired, implement the `equals`/`hashCode` pair using `Arrays.equals`/`Arrays.hashCode` or their deep counterparts, together with defensive copying to protect array state.

## Official Documentation

- [Java SE 26 API — `java.util.Arrays.equals`, `deepEquals`, `hashCode`, and `deepHashCode`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html).
- [Java SE 26 API — `java.lang.Object.equals` and `hashCode`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html).
- [Java SE 26 API — `java.lang.Record`, equality contract and copy invariant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
