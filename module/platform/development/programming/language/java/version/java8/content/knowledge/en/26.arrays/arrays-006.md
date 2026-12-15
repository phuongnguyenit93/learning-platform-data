# In-Place Array Mutation and Error Handling in Java

## 1. Lesson Objectives

**In-place array mutation** means modifying the elements inside **the existing array object itself**, rather than creating and returning a new array. In Java, an array is an object with a fixed length that stores primitive values or object references. Assigning `array[index] = value`, or calling `Arrays.fill`, `Arrays.sort`, `Arrays.setAll`, or `System.arraycopy` on a target array are operations that can mutate the array.

This lesson focuses on **safe array mutation and proper error handling**. You will learn to:

1. Distinguish **mutating contents**, **reassigning a reference variable**, and **creating a copy**; identify aliasing between variables or components of multidimensional arrays.
2. Use element assignment, `Arrays.fill`, `Arrays.setAll`, `Arrays.parallelSetAll`, `Arrays.sort`, and `System.arraycopy` appropriately within their scope and semantics.
3. Handle current exceptions: `ArrayIndexOutOfBoundsException`, `IndexOutOfBoundsException`, `ArrayStoreException`, `NullPointerException`, `NegativeArraySizeException`, `IllegalArgumentException`, and `ArithmeticException` in each scenario.
4. Understand that **an error occurring midway through mutating an array can leave partial changes behind**. Never assume in-place operations have automatic rollback.
5. When "either update everything, or keep intact" is required, design around **pre-validation**, **computing into a copy**, and **committing** under controlled access.
6. Recognize the limits of avoiding data races: an ordinary array has no built-in thread synchronization, and "committing via copy" **does not mean** atomic execution with respect to other threads.

The APIs presented remain applicable in modern Java. Runnable programs use **Java 17+**; `Objects.checkIndex` and range-checking methods were added after Java 8 and remain supported. The basic `Arrays` and `System.arraycopy` examples date back earlier and continue to work well.

## 2. Three Concepts Not to Confuse

### 2.1. In-Place Mutation: The Array Object Stays the Same

```java
int[] values = {10, 20, 30};
values[1] = 99; // Same array object, now [10, 99, 30]
```

The array is created once, and its second element is changed. No new array is created by the assignment statement.

### 2.2. Aliasing: Two Variables Pointing to One Array

```java
int[] a = {1, 2, 3};
int[] b = a;

b[0] = 88;

System.out.println(Arrays.toString(a)); // [88, 2, 3]
System.out.println(a == b);              // true
```

This is an **illustrative snippet** inside a method that imports `java.util.Arrays`. Both `a` and `b` point to the same object; mutations via `b` are visible through `a`. If an API accepts an array from a caller and mutates it directly, the caller also observes the changes.

### 2.3. Copy and Reassign: Different Objects, Different Meanings

```java
int[] a = {1, 2, 3};
int[] copied = a.clone();
copied[0] = 88;

System.out.println(Arrays.toString(a));     // [1, 2, 3]
System.out.println(Arrays.toString(copied)); // [88, 2, 3]

a = new int[]{7, 8}; // Reassigns variable a to point to a different array object.
```

`a = ...` **does not** resize the old array. It only points the reference variable `a` to a different object. Any aliases still pointing to the old array do not "follow" `a`.

**Note on `final`:**

```java
final int[] data = {1, 2};
data[0] = 10;           // Valid, mutates element.
// data = new int[3];   // Invalid: cannot reassign a final variable.
```

`final` freezes **the variable's reference**, not making the array's elements immutable. An ordinary Java array remains a mutable object.

## 3. Modifying One Element: Controlling Index and Value

Valid indices for an array of length `n` are `0` to `n - 1`. When `n == 0`, there are **no valid indices**.

```java
int[] scores = {50, 60, 70};
scores[2] = 95; // [50, 60, 95]

// scores[3] = 100; // ArrayIndexOutOfBoundsException.
// scores[-1] = 0;  // ArrayIndexOutOfBoundsException.
```

Java checks bounds on array access. There is no automatic "grow" mechanism when assigning at index `length`: that is an error. If flexible element addition/removal is needed, `ArrayList` or a dynamic data structure is usually better suited.

### 3.1. Index and Range Checks

Java 9+ provides utilities in `java.util.Objects`:

```java
int valid = Objects.checkIndex(2, scores.length);        // 2
int from = Objects.checkFromToIndex(1, 3, scores.length); // 1
int start = Objects.checkFromIndexSize(0, 2, scores.length); // 0
```

This is an **illustrative snippet** assuming `scores` is declared. These methods return the starting index when valid and throw `IndexOutOfBoundsException` if invalid. They are useful when you want to **validate before starting any mutation**.

**Half-open** range rules:

- `fromIndex` is **inclusive**.
- `toIndex` is **exclusive**.
- The range `[fromIndex, toIndex)` may be empty when both bounds are equal.
- Must satisfy `0 <= fromIndex <= toIndex <= array.length`.
- For `checkFromIndexSize(from, size, length)`, size must be non-negative and the whole segment must lie within the array, accounting for potential overflow when adding indices.

**Pick the check matching the API you intend to call.** With `Arrays.fill(a, from, to, val)`, you can use `Objects.checkFromToIndex` beforehand. With `System.arraycopy`, validate both source and target ranges for the copy length before calling.

### 3.2. Avoiding Partial Mutation Caused by Checking Too Late

Example to avoid:

```java
for (int i = 0; i < requestedCount; i++) {
    scores[i] += 10; // May mutate several elements before i goes out of bounds.
}
```

This is an **illustrative anti-pattern** assuming `requestedCount` comes externally. When `requestedCount > scores.length`, earlier elements are incremented before `ArrayIndexOutOfBoundsException` occurs.

Better approach:

```java
Objects.checkFromIndexSize(0, requestedCount, scores.length);
for (int i = 0; i < requestedCount; i++) {
    scores[i] = Math.addExact(scores[i], 10);
}
```

This snippet **prevents bounds errors after mutating some elements**, yet still **does not guarantee all-or-nothing if `Math.addExact` throws on a later element**. To guarantee preserving the array when a transformation fails, use the staging design in section 9.

## 4. `Arrays.fill`: Writing One Value to a Whole Array or a Range

Common overloads:

```java
Arrays.fill(int[] a, int value);
Arrays.fill(int[] a, int fromIndex, int toIndex, int value);
Arrays.fill(Object[] a, Object value);
Arrays.fill(Object[] a, int fromIndex, int toIndex, Object value);
```

These are **abbreviated overload signatures**, not methods declarable outside a class. `Arrays` also has overloads for other primitives.

Example:

```java
int[] codes = {1, 2, 3, 4, 5};
Arrays.fill(codes, 1, 4, 0);
// [1, 0, 0, 0, 5]

Arrays.fill(codes, -1);
// [-1, -1, -1, -1, -1]
```

Only indices `1`, `2`, `3` are changed in the first call. The value at index `4` is outside `[1,4)`. The second call overwrites **every position**, including previous elements.

**Note on `Object[]`:** `Arrays.fill(objects, mutableObject)` assigns **the same reference** into multiple slots; it does **not** create an independent copy per element:

```java
StringBuilder[] builders = new StringBuilder[2];
StringBuilder shared = new StringBuilder("x");
Arrays.fill(builders, shared);

builders[0].append("!");
System.out.println(builders[1]); // x!
```

This snippet demonstrates aliasing across two slots. If each slot needs an independent object, use `Arrays.setAll` with a generator creating a new instance per index.

Common errors: null array → `NullPointerException`; reversed range → `IllegalArgumentException`; out-of-bounds range → `ArrayIndexOutOfBoundsException`; storing an object incompatible with the object array's runtime component type → `ArrayStoreException`.

## 5. `Arrays.setAll` and `parallelSetAll`: Computing Values by Index

`Arrays.setAll` sets every element to the result of a function taking the **index**:

```java
int[] squares = new int[5];
Arrays.setAll(squares, i -> i * i);
// [0, 1, 4, 9, 16]
```

Current overloads:

| Array | Generator type |
| --- | --- |
| `int[]` | `IntUnaryOperator`, input `index`, output `int` |
| `long[]` | `IntToLongFunction` |
| `double[]` | `IntToDoubleFunction` |
| `T[]` | `IntFunction<? extends T>` |

**The parameter `i` is the position, not the old value**. With `Arrays.setAll(values, i -> i + 1)`, slots receive `1,2,3,...` by index, rather than incrementing each existing value by one.

### 5.1. Creating New Independent Objects

```java
StringBuilder[] builders = new StringBuilder[3];
Arrays.setAll(builders, i -> new StringBuilder("item-" + i));

builders[0].append("!");
// Only builders[0] changes; each slot was allocated its own object.
```

This is an illustrative snippet inside a method; requires `import java.util.Arrays`. The generator is called for each position and returns the value to assign there.

### 5.2. When the Generator Throws an Exception

Per the `Arrays.setAll` documentation: when the generator throws an exception, it is propagated to the caller and the array may be left in an **indeterminate state regarding which slots were written**. Do not assume automatic rollback, and do not write test logic relying on "definitely only the first `k` slots changed".

```java
int[] data = {9, 9, 9, 9};

try {
    Arrays.setAll(data, i -> {
        if (i == 2) {
            throw new IllegalStateException("Cannot generate value for index 2");
        }
        return i + 1;
    });
} catch (IllegalStateException ex) {
    // Error occurred. DO NOT assume data is still [9, 9, 9, 9].
}
```

This is an illustrative snippet with an intentional failure branch. If business rules require protecting old state, **compute into a new array and commit after the entire computation succeeds**.

### 5.3. Should You Always Use `parallelSetAll`?

`Arrays.parallelSetAll` also mutates the array itself, yet computes indices in parallel. It can help when per-element computation is heavy enough and the dataset is large enough; for a few dozen elements or simple generators, overhead can make it slower.

**Safety conditions:** the generator should be **side-effect-free**, depend only on the index or **stable, unmodified** input data, not rely on call ordering, not write to other slots of the array, and not use unsynchronized shared state.

```java
int[] powers = new int[5];
Arrays.parallelSetAll(powers, i -> i * i);
// [0, 1, 4, 9, 16]
```

When `parallelSetAll`'s generator throws an error, the API does not promise the array is restored; the exception may be propagated as an unchecked exception from the call. **Do not use `parallelSetAll` if atomicity or update ordering must be guaranteed.**

## 6. `System.arraycopy`: Copying a Range into an Existing Target Array

Signature:

```java
System.arraycopy(Object src, int srcPos,
                 Object dest, int destPos, int length);
```

When `src` and `dest` are compatible arrays, the method copies `length` elements from `src[srcPos ...]` to `dest[destPos ...]`. **It mutates the destination array in place**, without allocating a new destination array.

Example:

```java
int[] source = {10, 20, 30, 40};
int[] target = {0, 0, 0, 0, 0};

System.arraycopy(source, 1, target, 2, 2);
// target = [0, 0, 20, 30, 0]
// source remains unchanged.
```

**Overlapping-region semantics:** if source and target are **the same array**, `arraycopy` behaves as if the source data were first copied into a temporary area before copying to the destination, so results are not corrupted by overwriting within the read region.

```java
int[] a = {1, 2, 3, 4, 5};
System.arraycopy(a, 0, a, 1, 4);
// [1, 1, 2, 3, 4]
```

This outcome is guaranteed by `System.arraycopy`, not a JVM-specific trick.

### 6.1. Checking Indices, Length, and Array Types

Errors to remember:

- `src` or `dest` is null → `NullPointerException`.
- `srcPos < 0`, `destPos < 0`, `length < 0`, or segment exceeds size → `IndexOutOfBoundsException`.
- `src`/`dest` is not an array; mixing different primitive array types (`int[]` to `long[]`); mixing primitive and reference arrays → `ArrayStoreException`.
- With reference arrays, when a source element cannot be assigned to the destination's runtime component type → `ArrayStoreException`.

`System.arraycopy` **does not perform automatic widening between primitive arrays**. For example, `int[]` cannot be copied directly to `long[]` just because an `int` widens to `long`; use an element-by-element loop or an explicit conversion API.

### 6.2. Errors Can Occur **After Some Slots Have Been Copied**

A crucial detail of the `System.arraycopy` contract: when both are reference arrays and the `k`-th source element is incompatible with the destination array's runtime component type, **the elements before `k` have already been copied**, while the failing element and subsequent slots remain unmodified.

```java
Object[] mixed = {"copied", Integer.valueOf(42), "not copied"};
String[] destination = {"start", "stay", "end"};

try {
    System.arraycopy(mixed, 0, destination, 0, 3);
} catch (ArrayStoreException ex) {
    System.out.println(Arrays.toString(destination));
    // [copied, stay, end]
}
```

This is Java code inside a method with `import java.util.Arrays`. **The destination array was partially modified** even though the call threw `ArrayStoreException`. If the caller requires all-or-nothing, you cannot just `try/catch` and assume old data is intact.

**Distinction:** for bounds-check errors or differing primitive array types, documentation states the destination **is not modified**; however, incompatibility of **an element during a reference-array copy** can leave a copied prefix behind.

## 7. `Arrays.sort` and `parallelSort` Also Mutate the Array Itself

`Arrays.sort(a)` orders the elements **directly inside array `a`**:

```java
int[] values = {7, 2, 9, 1};
Arrays.sort(values);
// values = [1, 2, 7, 9]
```

Sorting a range:

```java
int[] a = {10, 9, 5, 8, 7};
Arrays.sort(a, 1, 4);
// [10, 5, 8, 9, 7], only range [1,4) is sorted.
```

For object arrays, a comparator can be used:

```java
String[] labels = {"bbb", "a", "cc"};
Arrays.sort(labels, Comparator.comparingInt(String::length)
        .thenComparing(Comparator.naturalOrder()));
// [a, cc, bbb]
```

This is an illustrative snippet inside a method; requires `import java.util.*`. The comparator must obey its contract, remain stable during the sort, and match the data; `Arrays.sort(T[], Comparator)` guarantees a **stable sort** for elements comparing equal. Primitive overloads do not take a `Comparator` object.

**Error handling:**

- Range `fromIndex > toIndex` → `IllegalArgumentException`.
- Out-of-bounds range → `ArrayIndexOutOfBoundsException`.
- Natural ordering of object arrays requires comparable elements; mixed incompatible types can throw `ClassCastException`.
- A contract-violating comparator can cause `IllegalArgumentException` on some execution paths; do not rely on an exception being thrown for all bad inputs.
- If comparator code or sorting API fails, do not assume the array remains completely untouched unless a specific contract guarantees it.

`Arrays.parallelSort` also mutates the array itself and may use parallel tasks plus temporary workspace. Do not assume "parallel is always fast"; performance depends on element count, data type, and comparison cost.

### 7.1. `Stream.sorted` Is a Different Operation

```java
int[] original = {3, 1, 2};
int[] sortedCopy = Arrays.stream(original).sorted().toArray();
// original is still [3, 1, 2].
// sortedCopy is [1, 2, 3].
```

A new Stream pipeline produces a result via `toArray`, without mutating the original source. When the goal is **in-place**, use `Arrays.sort(original)` rather than expecting `Stream.sorted()` to change the source array.

## 8. `Arrays.copyOf`, `copyOfRange`, and `clone()` Are Not In-Place Updates

APIs that return a new array:

| API | Behavior | Warning |
| --- | --- | --- |
| `a.clone()` | New array copy with same element count | Shallow if elements hold references |
| `Arrays.copyOf(a, n)` | New array of length `n`, truncated or padded with default values | Does not change old array's `length` |
| `Arrays.copyOfRange(a, from, to)` | New array with range `[from,to)` | `to` may exceed `length` and be padded with defaults |
| `System.arraycopy(src,...,dest,...)` | Writes into **existing** `dest` array | May cause partial mutation on reference-element type failure |
| `Arrays.fill` / `Arrays.sort` / `Arrays.setAll` | Mutates the passed-in array | Does not create an independent result array |

Example:

```java
int[] data = {1, 2, 3};
int[] bigger = Arrays.copyOf(data, 5);          // [1, 2, 3, 0, 0]
int[] sub = Arrays.copyOfRange(data, 1, 5);     // [2, 3, 0, 0]
int[] copy = data.clone();                      // [1, 2, 3]
```

**`copyOfRange` trap:** some assume `to` greater than `length` must always fail. With `Arrays.copyOfRange`, `to` can exceed the original length and the result is **padded with zeros** for numeric primitives or `null` for objects. However, `from` must still be valid, `from <= to`, and the requested length must be valid/feasible.

**Distinguish "new array" from "deep copy":** for `T[]`, `copyOf`/`clone` only copy each element's reference without cloning inner objects.

### 8.1. When You Must Change Length

Java arrays have a fixed `length` from creation. To get a "longer array":

```java
int[] old = {1, 2};
int[] extended = Arrays.copyOf(old, 3); // [1, 2, 0]
extended[2] = 3;                        // [1, 2, 3]
```

`old` itself does not grow. If another variable still points to `old`, it sees the old array. If the application frequently adds/removes elements, use a collection instead of copying arrays repeatedly.

## 9. Guarantees on Failure: Validation, Staging, and Commit

### 9.1. "Catching an Exception" Does Not Mean "Rolled Back"

Suppose:

```java
int[] amounts = {1, 2, 3};
for (int i = 0; i < amounts.length; i++) {
    amounts[i] = Math.multiplyExact(amounts[i], 1_000_000_000);
}
```

With `int`, the first two elements become 1,000,000,000 and 2,000,000,000, and then element 3 triggers `ArithmeticException` due to overflow. **The array may have been partially mutated before the exception is thrown**. `catch (ArithmeticException ex)` does not automatically restore previous values.

**Guarantee levels to distinguish:**

| Level | Meaning |
| --- | --- |
| Uncontrolled | Some elements may change before error; caller must re-check state |
| Pre-validation | Prevents bounds/format errors but cannot prevent all mid-transform failures |
| Staging on a copy | If computation fails before commit, original array remains intact |
| Atomic across threads | Other threads observe either the entire old state **or** new state; requires dedicated synchronization/snapshot publication, not provided by `arraycopy` |

### 9.2. Staging Design for an `int[]` Array

A useful pattern when the caller has exclusive ownership during the update:

```java
static void updateAllOrKeep(int[] array, IntUnaryOperator transform) {
    Objects.requireNonNull(array);
    Objects.requireNonNull(transform);

    int[] staged = array.clone(); // Working copy.

    for (int i = 0; i < staged.length; i++) {
        staged[i] = transform.applyAsInt(staged[i]);
    }

    // Commit only after ALL elements succeed.
    System.arraycopy(staged, 0, array, 0, array.length);
}
```

This method snippet can go inside a class and requires `import java.util.Objects` and `import java.util.function.IntUnaryOperator`. Provided the original array is not concurrently modified, if `transform` throws an exception then `arraycopy` **has not run**, so the original array stays intact.

With `int[]` of identical known length, the commit step cannot fail due to element type conversion. Yet this is still not a **multithreaded transaction**: a thread reading the array concurrently while `arraycopy` writes can observe a mixed state. To give readers a consistent snapshot, design around immutability + safe **snapshot reference** replacement (e.g. via `volatile` or `AtomicReference`) or proper locking.

**Another limit:** `transform` must operate on the passed value without mutating `array` or external data. If `transform` has side effects outside the original array, staging cannot roll back those side effects.

### 9.3. Two Alternatives

- **Prevalidate all data:** suitable when you can prove the remaining operation cannot fail after checking, avoiding a copy; still understand exceptions can occur in other code.
- **Return a new array instead of mutating input:** write `int[] result = ...` and return `result`; the caller decides whether to update its reference. This is often easier to reason about when keeping inputs immutable.

Not every `a[i] = x` assignment needs staging. Apply it only when partial mutation causes real business harm and copy cost is reasonable.

## 10. Object Arrays, Covariance, and `ArrayStoreException`

Reference arrays in Java are **covariant**: a `String[]` can be assigned to an `Object[]` variable:

```java
Object[] objects = new String[2];
objects[0] = "OK";

// This line compiles but fails at runtime:
// objects[1] = Integer.valueOf(42);
```

**Why?** The variable's compile-time type is `Object[]`, yet the actual array object has runtime component type `String`. Java checks the assigned value at runtime and throws `ArrayStoreException` if invalid.

This differs from `List<String>` and `List<Object>`: generic collections are not covariant in the same way. Do not cast array types or use `Object[]` to bypass type checking and expect any value to store safely.

### 10.1. Multidimensional Arrays Are Arrays of Arrays

`int[][]` is an array whose elements are `int[]`. Java allows "jagged" forms where rows have different lengths:

```java
int[][] grid = {{1, 2, 3}, {4}};
// grid.length == 2
// grid[0].length == 3
// grid[1].length == 1
```

When reading or mutating, do not always assume `grid[0].length` is the width of every row. Each row can be `null` or have its own length if allowed by the data, so validate at the appropriate level.

### 10.2. Shallow Copy Does Not Protect Inner Rows

```java
int[][] grid = {{1, 2}, {3}};
int[][] outerOnly = grid.clone();

outerOnly[0][0] = 99;
System.out.println(grid[0][0]); // 99
```

`grid.clone()` copies only the outer array; `outerOnly[0]` and `grid[0]` still point to **the same inner subarray**.

If all rows are non-null and you need a copy of each row:

```java
int[][] deepRows = Arrays.stream(grid)
        .map(row -> row.clone())
        .toArray(int[][]::new);
deepRows[0][0] = 123;
// grid[0][0] is still 99.
```

This is a **deep copy at the inner `int[]` level**, appropriate for `int[][]`. If a multidimensional array holds **mutable objects**, objects must also be cloned/copied per domain policy; `row.clone()` alone is still shallow at the object level.

## 11. Exception Handling Table When Mutating Arrays

| Error | Typical scenario | Could mutation already have occurred? | Prevention |
| --- | --- | --- | --- |
| `ArrayIndexOutOfBoundsException` | `a[a.length] = 1`, `a[-1]` | For a failing single assignment, target slot is not written; inside a loop, earlier slots may have changed | Validate index/range before the loop |
| `IndexOutOfBoundsException` | `Objects.checkIndex` or invalid `System.arraycopy` range | API-dependent; `arraycopy` specifies destination unchanged on range errors | Use `checkIndex`/`checkFromIndexSize` beforehand |
| `NullPointerException` | `a[0]` when `a == null`, passing null to `Arrays.fill` | Possible if error occurs partway through another sequence | `Objects.requireNonNull` and clear input contracts |
| `NegativeArraySizeException` | `new int[-1]` | New array not created | Validate `size >= 0` before allocating |
| `ArrayStoreException` | Storing `Integer` into runtime `String[]`, or incompatible reference element in `arraycopy` | `arraycopy` may already have copied valid prefix | Choose exact runtime type; validate or stage |
| `IllegalArgumentException` | `Arrays.sort/fill(a, from, to)` with `from > to` | Specific operation checks range; rule does not auto-apply to custom code | Validate bound order |
| `ArithmeticException` | `Math.addExact`/`multiplyExact` overflow | An in-place loop may already have modified earlier elements | Check range/width, stage, use wider type |
| `ClassCastException` | Object array natural-order sort with mutually incomparable elements | Does not guarantee array is completely untouched | Check types and comparator |
| `UnsupportedOperationException` | Trying `add` on `Arrays.asList`, not directly from array | Fixed-size list view cannot be resized | Distinguish fixed-size view from dynamic collection |

**Do not use exceptions for normal loop control.** For instance, assigning `a[i]` until `ArrayIndexOutOfBoundsException` is thrown is confusing design and can mask bugs. Use `for (int i=0; i<a.length; i++)` or pre-validate.

**Do not catch broad `Exception`/`RuntimeException` just to swallow errors and continue using an array that may be in a broken state.** Record the cause clearly, define whether retry/rollback applies, and preserve business invariants for critical operations.

## 12. Complete, Testable Java 17+ Program

Create the file **`InPlaceArrayDemo.java`** with the following contents:

```java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class InPlaceArrayDemo {
    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void updateAllOrKeep(int[] array, IntUnaryOperator transform) {
        Objects.requireNonNull(array);
        Objects.requireNonNull(transform);
        int[] staged = array.clone();
        for (int i = 0; i < staged.length; i++) {
            staged[i] = transform.applyAsInt(staged[i]);
        }
        System.arraycopy(staged, 0, array, 0, array.length);
    }

    public static void main(String[] args) {
        int[] values = {4, 1, 3};
        int[] alias = values;
        alias[1] = 9;
        check(Arrays.equals(values, new int[]{4, 9, 3}), "alias");
        System.out.println("aliasMutatesOriginal=" +
                Arrays.toString(values));

        int[] copy = values.clone();
        copy[0] = 99;
        check(values[0] == 4 && copy[0] == 99, "copy");
        System.out.println("copyIndependent=" + Arrays.toString(copy));

        Arrays.fill(values, 1, 3, 7);
        System.out.println("afterFill=" + Arrays.toString(values));

        System.arraycopy(values, 0, values, 1, 2);
        System.out.println("afterOverlappingCopy=" +
                Arrays.toString(values));

        Arrays.sort(values);
        System.out.println("afterSort=" + Arrays.toString(values));

        Arrays.setAll(values, i -> i * 10);
        System.out.println("afterSetAll=" + Arrays.toString(values));

        values[Objects.checkIndex(2, values.length)] = 21;
        System.out.println("afterCheckedIndex=" +
                Arrays.toString(values));

        try {
            Objects.checkIndex(3, values.length);
            throw new AssertionError("should fail");
        } catch (IndexOutOfBoundsException expected) {
            System.out.println("invalidIndexCaught=true");
        }

        System.out.println("paddedRange=" +
                Arrays.toString(Arrays.copyOfRange(values, 1, 5)));

        // An ArrayStoreException can occur AFTER copying a prefix.
        String[] destination = {"start", "stay", "end"};
        Object[] mixed = {
                "copied", Integer.valueOf(42), "not copied"
        };
        try {
            System.arraycopy(mixed, 0, destination, 0, 3);
            throw new AssertionError(
                    "incompatible value should fail");
        } catch (ArrayStoreException expected) {
            System.out.println("partialArraycopy=" +
                    Arrays.toString(destination));
        }

        // Actual runtime array type differs from Object[] variable type.
        Object[] covariant = new String[2];
        covariant[0] = "fine";
        try {
            covariant[1] = 5;
            throw new AssertionError("runtime type should fail");
        } catch (ArrayStoreException expected) {
            System.out.println("covariantStoreCaught=true");
        }

        // Outer array copy is shallow.
        int[][] grid = {{1, 2}, {3}};
        int[][] shallow = grid.clone();
        shallow[0][0] = 99;
        System.out.println("shallowChangesSource=" + grid[0][0]);

        int[][] deep = Arrays.stream(grid)
                .map(row -> row.clone())
                .toArray(int[][]::new);
        deep[0][0] = 123;
        System.out.println("deepCopyKeepsSource=" + grid[0][0]);

        // Staging prevents a failing calculation from partially mutating the original array.
        int[] atomicish = {1, 2, 3};
        try {
            updateAllOrKeep(atomicish,
                    v -> Math.multiplyExact(v, 1_000_000_000));
            throw new AssertionError("overflow must fail");
        } catch (ArithmeticException expected) {
            System.out.println("stagedFailurePreserved=" +
                    Arrays.toString(atomicish));
        }
        updateAllOrKeep(atomicish, v -> Math.multiplyExact(v, 10));
        System.out.println("successfulStagedUpdate=" +
                Arrays.toString(atomicish));

        // Pure generator: each index yields an independent result.
        int[] parallel = new int[5];
        Arrays.parallelSetAll(parallel, i -> i * i);
        System.out.println("parallelSetAll=" + Arrays.toString(parallel));

        // Do not rely on the array being in any state after setAll fails.
        int[] uncertain = {9, 9, 9, 9};
        boolean failureCaught = false;
        try {
            Arrays.setAll(uncertain, i -> {
                if (i == 2) {
                    throw new IllegalStateException("index 2");
                }
                return i + 1;
            });
        } catch (IllegalStateException expected) {
            failureCaught = true;
        }
        check(failureCaught, "setAll failure");
        System.out.println("setAllFailureCaught=" + failureCaught);

        // Fixed-size view backed by String[].
        String[] names = {"A", "B"};
        List<String> view = Arrays.asList(names);
        view.set(0, "Z");
        System.out.println("asListBackedArray=" +
                Arrays.toString(names));

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac InPlaceArrayDemo.java
java InPlaceArrayDemo
```

**Expected stdout (exact):**

```text
aliasMutatesOriginal=[4, 9, 3]
copyIndependent=[99, 9, 3]
afterFill=[4, 7, 7]
afterOverlappingCopy=[4, 4, 7]
afterSort=[4, 4, 7]
afterSetAll=[0, 10, 20]
afterCheckedIndex=[0, 10, 21]
invalidIndexCaught=true
paddedRange=[10, 21, 0, 0]
partialArraycopy=[copied, stay, end]
covariantStoreCaught=true
shallowChangesSource=99
deepCopyKeepsSource=99
stagedFailurePreserved=[1, 2, 3]
successfulStagedUpdate=[10, 20, 30]
parallelSetAll=[0, 1, 4, 9, 16]
setAllFailureCaught=true
asListBackedArray=[Z, B]
ALL CHECKS PASSED
```

### 12.1. Explaining the Data and Mutation Order

1. `alias` points to the same array as `values`; modifying `alias[1]` changes `values` to `[4,9,3]`.
2. `copy = values.clone()` creates a different array; `copy[0]=99` does not modify `values[0]`.
3. `Arrays.fill(values,1,3,7)` replaces exactly two slots at indices 1 and 2.
4. `arraycopy(values,0,values,1,2)` produces `[4,4,7]` because overlapping source/target ranges are handled safely.
5. `Arrays.sort` mutates the array in place; `Arrays.setAll(values,i->i*10)` writes values by **index**, rather than multiplying old numbers.
6. `Objects.checkIndex(2,3)` accepts index 2; index 3 is blocked **before writing**. `copyOfRange(values,1,5)` creates a new array and pads two slots with zeros.
7. `System.arraycopy` from an `Object[]` containing `Integer` into `String[]` fails with `ArrayStoreException` after `"copied"` was already copied. That proves a failing call does not necessarily leave the destination intact.
8. An `Object[]` variable pointing to a `String[]` object rejects storing an `Integer`. Runtime type is checked on assignment.
9. `grid.clone()` copies only the outer array, so mutating a row via the shallow copy affects `grid`. Cloning each row with `row.clone()` isolates the inner arrays.
10. `Math.multiplyExact(3,1_000_000_000)` overflows `int`. Because computation ran on `staged`, `atomicish` stays `[1,2,3]`. The safe multiply-by-10 transform commits, producing `[10,20,30]`.
11. `parallelSetAll` uses a function depending only on index, yielding accurate results regardless of task order. The error from `setAll` is caught, yet **no assertion is made about `uncertain`'s state after failure**.
12. `Arrays.asList(names)` returns a List view backed by the array: `view.set(0,"Z")` mutates `names[0]`. This view has fixed size, unlike an `ArrayList` that supports adding elements.

### 12.2. What the Example Deliberately Does Not Promise

- Does not promise `parallelSetAll` is faster than `setAll`.
- Does not promise the array is rolled back after a generator exception.
- Does not promise staging + `System.arraycopy` is atomic if another thread reads the array concurrently.
- Does not promise `Arrays.copyOf` creates a deep copy for object arrays.
- Does not print fixed JVM error messages or stack traces: those can vary across JDK versions.

## 13. `Arrays.asList` Also Has "Backed by Array" Effects

In Java, `Arrays.asList(T... a)` returns a fixed-size List **backed directly by the passed reference array**. Calling `set(index,value)` mutates the source array and vice versa:

```java
String[] names = {"A", "B"};
List<String> backed = Arrays.asList(names);

backed.set(1, "C");           // names is now [A, C].
names[0] = "Z";               // backed.get(0) == "Z".
// backed.add("D");           // UnsupportedOperationException.
```

This is Java code inside a method with `import java.util.*`. This commonly causes bugs when callers think `Arrays.asList` "copies into an independent List".

**Especially with primitive arrays:**

```java
int[] ints = {1, 2, 3};
List<int[]> oneElement = Arrays.asList(ints);
int size = oneElement.size(); // 1, not 3.
```

Because `int[]` is not `Integer[]`, the generic varargs method treats the entire primitive array as **a single reference element**. To get a true `List<Integer>`, you can use `Arrays.stream(ints).boxed().toList()`; that creates an independent object list from the values rather than a backing view coupled to the primitive array.

`Stream.toList()` in Java 17+ returns an unmodifiable list. Do not confuse it with `Arrays.asList`'s fixed-size backed view.

## 14. Thread Safety and Sharing Arrays

**Java arrays do not automatically synchronize read/write operations under a thread-safe contract**. Two threads concurrently executing `a[i]++` can lose updates because it is a compound read-add-write sequence rather than a single atomic primitive operation.

In multithreaded applications, consider:

- **Do not share mutable arrays:** each task works on separate data, then combines results under clear ownership.
- **Appropriate locking:** synchronize every access path to the array under the same lock when consistent state is required.
- **`AtomicIntegerArray`/`AtomicLongArray`:** support atomic updates on individual primitive elements when needed; not equivalent to multi-element transactions.
- **Versioned immutable snapshots:** compute a new array and **publish the snapshot reference** via a mechanism with proper happens-before semantics (e.g., a `volatile` reference/`AtomicReference`), while readers do not mutate the snapshot.

**Note:** A `volatile int[] array` variable gives **reads/writes of the reference** volatile semantics, not turning every `array[index]` into a volatile access. If the same array object is mutated, element accesses are not automatically synchronized.

`Arrays.parallelSetAll` coordinates filling values by index within one call, yet the generator must still obey non-interference and avoid arbitrary shared mutable state. Do not use it to perform a multithreaded "parallel increment" on the same slot.

## 15. Post-Mutation Testing Checklist

| Scenario | Expectation to verify |
| --- | --- |
| Empty array | No access to index 0; empty-range operations valid where API supports |
| Single-element array | Index 0 valid, index 1 invalid |
| Left/right bounds | `from` inclusive, `to` exclusive; handle `from==to` |
| Null array | Catch invalid input before any other side effect |
| Aliasing | Mutation via alias affects the same array; a separate 1D copy does not |
| `Arrays.fill` | Only target segment changes, outside segment preserved |
| Overlapping `System.arraycopy` | Result matches copying through a temporary buffer |
| `System.arraycopy` element type mismatch | May copy a prefix before throwing exception |
| `Arrays.setAll` throws exception | Do not use post-error state if undefined by contract; redesign if rollback is needed |
| Staging with overflowing transform | Original array stays intact because commit did not execute |
| Two-dimensional array | Test rows of different lengths, shallow vs. deep copy |
| Object-array covariance | Runtime type check throws `ArrayStoreException` |
| Sorting | Data in proper order, elements outside sorted range unchanged |
| Multiple threads | Explicit synchronization/ownership strategy, no tests relying on a lucky schedule |

**Use `Arrays.equals` for 1D arrays** instead of `array1.equals(array2)`: arrays do not override `Object.equals` for content comparison. For nested arrays, consider `Arrays.deepEquals`; for logs/tests, `Arrays.deepToString` helps inspect nested structures.

Example:

```java
int[] a = {1, 2};
int[] b = {1, 2};

boolean valuesEqual = Arrays.equals(a, b); // true
boolean sameObject = a == b;               // false
```

The two comparisons answer **two different questions**. When testing whether a copy is independent, you can assert `a != b` and mutate `b` to verify `a` stays intact.

## 16. Common Mistakes in Real Java Programs

### Mistake 1: Calling `Arrays.copyOf` and thinking the old array changed

```java
int[] old = {1, 2};
Arrays.copyOf(old, 3); // New array is discarded; old is still length 2.
```

**Fix:** assign the result to an appropriate variable, or return it to the caller. You cannot grow a Java array in place.

### Mistake 2: Mutating an input array when a method promises "does not modify input"

If a public API accepts `int[] input` and calls `Arrays.sort(input)`, the caller sees its data reordered. If the contract requires immutable input, sort a copy:

```java
int[] sortedCopy = input.clone();
Arrays.sort(sortedCopy);
return sortedCopy;
```

This is an **illustrative method body**, not runnable top-level standalone code; requires non-null `input`.

### Mistake 3: Checking bounds inside each loop iteration after earlier mutations

This can cause errors after state has already been mutated. **Fix:** validate the entire range upfront; if errors can still arise inside the transformation, use staging.

### Mistake 4: Assuming `setAll` has rollback

The API documents that it can leave indeterminate state if the generator fails. **Fix:** pure generator, upfront validation, or build a copy and commit.

### Mistake 5: Using `arraycopy` as a type-casting operation

`int[]` to `long[]` does not auto-widen; `Object[]` holding values incompatible with `String[]` can cause a partial copy. **Fix:** convert elements with type checking, and use a buffer when destination state must be protected.

### Mistake 6: Forgetting object arrays hold references

`Arrays.fill(new StringBuilder[3], shared)` creates aliases, not three independent builders. **Fix:** use `Arrays.setAll` to allocate separately when needed.

### Mistake 7: Thinking cloning a multidimensional array is a deep copy

`int[][] copy = original.clone()` still shares the inner rows. **Fix:** clone each row or deep-copy objects per domain semantics.

### Mistake 8: Reading elements via iterator/Stream while concurrently mutating the source array

Reading a Stream over an array while mutating the array externally can cause inconsistent data and violate Stream non-interference rules. **Fix:** finish mutating before creating the pipeline, or process a data copy.

### Mistake 9: Using `parallel()` for speed while keeping side effects

Generators/lambdas sharing a mutable counter can race and give non-reproducible results. **Fix:** use index-independent transformations, proper parallel design, and benchmark when needed.

### Mistake 10: Swallowing all exceptions and continuing with a potentially corrupted array

`catch (Exception ignored) {}` hides partial-mutation state. **Fix:** define post-error state clearly, roll back per policy, or discard failed arrays.

## 17. Practice Exercises and Solutions

**Exercise 1.** Given `int[] a={4,5,6,7}`, what is `a` after `System.arraycopy(a,0,a,1,3)`?

**Solution:** `[4,4,5,6]`. Source and destination overlap, yet `arraycopy` guarantees temporary-buffer copy semantics.

**Exercise 2.** Given `int[] a={1,2,3,4,5}`, which indices does `Arrays.fill(a,1,4,0)` modify?

**Solution:** `1,2,3`. Index `4` is outside the range because `toIndex` is exclusive.

**Exercise 3.** Why does `Object[] a = new String[2]; a[0]=100;` compile yet throw an exception at runtime?

**Solution:** The variable type is `Object[]`, yet the runtime component type of the array is `String`, so assigning an `Integer` throws `ArrayStoreException`.

**Exercise 4.** Given `int[][] a={{1},{2,3}}; int[][] b=a.clone(); b[0][0]=8;`, what is `a[0][0]`?

**Solution:** `8`, because cloning the outer array still shares row references.

**Exercise 5.** With `Arrays.setAll(a, i -> i*10)`, is `i` the old value or the index?

**Solution:** Index. `a` is populated with `0,10,20,...` by index.

**Exercise 6.** If an in-place loop runs `Math.multiplyExact` and the last element overflows, does catching `ArithmeticException` revert earlier elements to their old values?

**Solution:** No. If "do not alter input on error" is required, compute into a temporary array first and commit only when all computations succeed.

**Exercise 7.** What does `Arrays.copyOfRange(new int[]{1,2,3},1,5)` produce?

**Solution:** `[2,3,0,0]`. `to` is allowed to exceed the source length and missing slots are padded with default values; this is a feature of `copyOfRange`, not a rule for all range APIs.

**Exercise 8.** Is `final int[] a={1}; a[0]=2;` valid?

**Solution:** Yes. `final` prevents reassigning variable `a` but does not make the array immutable.

**Exercise 9.** Can `System.arraycopy` be considered an atomic commit step for multiple threads?

**Solution:** No. Elements are updated individually, so other threads may observe inconsistent data without synchronization. When snapshots are required, create a new array and publish the reference safely.

**Exercise 10.** What is a simple way to sort an input array without modifying the input?

**Solution:**

```java
int[] result = input.clone();
Arrays.sort(result);
```

This snippet requires `input != null` and belongs inside a method. It suits one-dimensional primitive arrays; for object/nested arrays, check requirements for protecting inner objects.

## 18. Production Application Checklist

- [ ] Clearly defined whether the method **is allowed to mutate input** or must return an independent copy?
- [ ] Checked for aliasing through parameters, fields, array-backed lists, or subarrays?
- [ ] Distinguished elements, runtime type, fixed length, and resizing needs?
- [ ] For all indexed writes, validated `[from,to)` or `[from,from+length)` before starting?
- [ ] Recognized `Arrays.fill`, `Arrays.setAll`, `Arrays.sort` are in-place; `copyOf/clone` create new arrays?
- [ ] For `System.arraycopy`, accounted for overlap, length, and mid-copy reference-array failure?
- [ ] For generators/lambdas, avoided side effects, cross-index mutations, or reading concurrently updated state?
- [ ] Where mid-operation failure would cause damage, chosen validation/staging/commit or returning a new result?
- [ ] Tested empty/singleton, invalid ranges, null, type mismatch, overflow, and partial mutation?
- [ ] If multidimensional or holding mutable objects, determined the required depth of copying?
- [ ] If multithreaded, chosen explicit ownership/locking/atomic array/snapshot publication?
- [ ] Verified results with `Arrays.equals` or `deepEquals` instead of only `==`?

## Applicable Official References

1. [Oracle Java SE 26 — Arrays: fill, setAll, parallelSetAll, sort, parallelSort, copyOf, copyOfRange](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
2. [Oracle Java SE 26 — System.arraycopy and overlap/partial copy contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html)
3. [Oracle Java SE 26 — Objects.checkIndex/checkFromToIndex/checkFromIndexSize](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html)
4. [Oracle Java SE 26 — ArrayStoreException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ArrayStoreException.html)
5. [Oracle Java SE 26 — AtomicIntegerArray when per-element atomic updates are needed](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerArray.html)

**Takeaway:** In-place array mutation can be efficient, yet is only safe when you understand **who shares references**, **which range may be modified**, and **what state the array is left in upon error**. Do not confuse "caught an exception" with "rolled back"; do not confuse "copied an array" with "deep copy"; do not confuse "element-by-element commit" with multithreaded atomicity.
