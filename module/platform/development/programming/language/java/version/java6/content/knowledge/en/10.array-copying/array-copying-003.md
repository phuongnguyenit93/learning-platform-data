# Padding Values When the Resulting Array Is Longer Than the Source Data

## 1. Why Does Padding Appear?

When you request a copy that is longer than the data available from the source, `Arrays.copyOf` and `Arrays.copyOfRange` can still create an array of the requested length. Slots without a corresponding source element are filled with **padding values** according to the element type.

For example, from two numbers `[6, 9]`, creating a copy of length 5 gives:

```text
Result index:  0   1   2   3   4
Value:         6   9   0   0   0
Data origin:   copied  | padding
```

Padding satisfies the shape of the result, such as a fixed-length data block. However, it does not create additional business data. Three trailing zeros do not automatically mean three measurements equal to 0.

This lesson focuses on how to recognize, predict, and handle padding. The APIs illustrated still apply in modern Java; the programs run on Java 17+.

## 2. The Filled Value Depends on the Element Type

New slots receive the default value corresponding to the array's element type:

| Resulting array | Padding value | What not to infer |
| --- | --- | --- |
| `byte[]`, `short[]`, `int[]` | Integer `0` | Do not assume it is a "no data" code |
| `long[]` | `0L` | Not a special timestamp chosen by the API |
| `float[]` | `0.0f` | Not `NaN` |
| `double[]` | `0.0d` | Not an average or interpolated value |
| `boolean[]` | `false` | Does not automatically mean "undetermined" |
| `char[]` | Character with code 0, `'\u0000'` | Different from `'0'` and different from a space |
| Reference arrays such as `String[]`, `Integer[]`, `Object[]` | `null` | Does not automatically create a new object |
| `int[][]` | `null` in new slots of the outer array | Does not automatically create an `int[]` row |

These are the default initialization values of Java array elements, per [JLS §4.12.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.5). Specific padding rules of the copy methods are described in the [Arrays documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html).

Two easily confused pairs:

- `int[]` pads with the number 0, whereas `Integer[]` pads with `null`. The fact that `Integer` can unbox to `int` does not change the initialization rule.
- `char[]` has character code 0, while `Character[]` has `null` in padded slots. The code-0 character can be hard to see when printed directly, so inspect its numeric code.

New arrays do not contain uninitialized memory that the program is allowed to read arbitrarily. Padded slots have values defined by the language and the method contract.

## 3. Complete Runnable Example with Multiple Data Types

Save as `ArrayPaddingDefaultsDemo.java`:

```java
import java.util.Arrays;

public class ArrayPaddingDefaultsDemo {
    public static void main(String[] args) {
        int[] numbers = Arrays.copyOf(new int[] {6, 9}, 5);
        double[] prices = Arrays.copyOf(new double[] {2.5}, 3);
        boolean[] checks = Arrays.copyOf(new boolean[] {true}, 3);

        String[] names = Arrays.copyOf(new String[] {"Mai"}, 3);
        Integer[] boxed = Arrays.copyOf(new Integer[] {12}, 3);

        char[] letters = Arrays.copyOf(new char[] {'X'}, 3);
        int[][] rows = Arrays.copyOf(new int[][] {{7, 8}}, 3);

        System.out.println("int: " + Arrays.toString(numbers));
        System.out.println("double: " + Arrays.toString(prices));
        System.out.println("boolean: " + Arrays.toString(checks));
        System.out.println("String: " + Arrays.toString(names));
        System.out.println("Integer: " + Arrays.toString(boxed));

        System.out.println("char padding code: " + (int) letters[1]);
        System.out.println("char padding is digit zero: "
                + (letters[1] == '0'));
        System.out.println("nested arrays: " + Arrays.deepToString(rows));

        try {
            int value = boxed[1];
            System.out.println(value);
        } catch (NullPointerException e) {
            System.out.println("cannot unbox padding null");
        }
    }
}
```

Compile and run:

```shell
javac ArrayPaddingDefaultsDemo.java
java ArrayPaddingDefaultsDemo
```

Stdout:

```text
int: [6, 9, 0, 0, 0]
double: [2.5, 0.0, 0.0]
boolean: [true, false, false]
String: [Mai, null, null]
Integer: [12, null, null]
char padding code: 0
char padding is digit zero: false
nested arrays: [[7, 8], null, null]
cannot unbox padding null
```

The line `int value = boxed[1];` illustrates an auto-unboxing error from `null`. In application code, know the valid data range or check for `null` beforehand instead of using exceptions as normal control flow.

With `rows`, only the outer array grows longer. Calling `rows[1][0]` right now will cause a `NullPointerException`, because `rows[1]` is not yet a row array.

## 4. Computing the Exact Padding of copyOf

With:

```java
int[] result = Arrays.copyOf(source, newLength);
```

This is an illustrative snippet, assuming the source is non-`null` and `newLength >= 0`.

You can compute:

```text
Copied element count   = min(source.length, newLength)
Padding slot count     = newLength - copied element count
Padding start index    = copied element count
```

For example, source length 2 and result length 5:

```text
Copied:   min(2, 5) = 2 elements
Padding:  5 - 2 = 3 slots
Padding positions in result: [2, 5)
```

The notation `[2, 5)` means indices 2, 3, and 4; it excludes index 5.

If the result is the same length as or shorter than the source, there is no padding. In that case, the method simply keeps as many leading elements as needed. With a valid empty source array and a positive result length, the entire result is padding.

A `null` source is different from an empty source. You cannot pass a `null` source to `copyOf` expecting it to create an array filled solely with default values; a `null` source is an error.

## 5. Computing the Exact Padding of copyOfRange

`Arrays.copyOfRange(source, from, to)` requests a range `[from, to)`:

- `from` is included in the range.
- `to` is excluded from the range.
- The resulting length is `to - from`.
- `to` is allowed to exceed the source length, in which case the excess tail is padded.

The key point is that the resulting length is calculated from the requested range, not always equal to the number of real elements that can be read. See the [copyOfRange contract for int[]](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#copyOfRange(int%5B%5D,int,int)).

When `0 <= from <= source.length`, `to >= from`, and the resulting size can be allocated:

```text
resultLength = to - from
available    = source.length - from
copiedCount  = min(available, resultLength)
paddingCount = resultLength - copiedCount
```

Example:

```text
source       = [10, 0, 30, 40, 50]
from         = 1
to           = 7

Requested range:     [1, 7) -> length 6
Real data available: [0, 30, 40, 50] -> 4 elements
Result:              [0, 30, 40, 50, 0, 0]
Padding indices in result: 4 and 5
```

The 0 at the start of the result is copied from the source. Only the last two 0s are padding. Looking at the value 0 alone is not enough to distinguish them.

### Boundaries to Remember

| Condition | Result or constraint |
| --- | --- |
| `from == source.length`, `to > from` | No real elements left to take; entire result is padding |
| `from == to`, `from` within valid bounds | Empty resulting array |
| `from > source.length` | Not allowed to start completely outside the source; throws `ArrayIndexOutOfBoundsException` |
| `from < 0` | Throws `ArrayIndexOutOfBoundsException`; no automatic leading padding |
| `from > to` | Invalid range; throws `IllegalArgumentException` |
| Source is `null` | Throws `NullPointerException` |

The error rows above illustrate each condition individually. You should not rely on the order an implementation chooses to check when multiple invalid arguments are passed at once.

## 6. Complete Runnable Example: Keeping Real Data and Changing Padding

If business logic needs a padding value other than the default, you can copy first and then use `Arrays.fill` to replace **only the padding slots**.

Save as `ArrayRangePaddingDemo.java`:

```java
import java.util.Arrays;

public class ArrayRangePaddingDemo {
    public static void main(String[] args) {
        int[] source = {10, 0, 30, 40, 50};
        int from = 1;
        int to = 7;

        int[] result = Arrays.copyOfRange(source, from, to);
        int copiedCount = Math.min(source.length - from, result.length);

        System.out.println("copied count: " + copiedCount);
        System.out.println("default padding: " + Arrays.toString(result));

        // Only replace padding, do not replace real zeros in the data.
        Arrays.fill(result, copiedCount, result.length, -1);
        System.out.println("custom padding: " + Arrays.toString(result));
        System.out.println("source unchanged: " + Arrays.toString(source));

        int[] allPadding =
                Arrays.copyOfRange(source, source.length, 8);
        System.out.println("all padding: " + Arrays.toString(allPadding));

        int[] empty =
                Arrays.copyOfRange(source, source.length, source.length);
        System.out.println("empty length: " + empty.length);

        try {
            Arrays.copyOfRange(source, source.length + 1, 8);
        } catch (ArrayIndexOutOfBoundsException e) {
            System.out.println("start outside source rejected");
        }
    }
}
```

Compile and run:

```shell
javac ArrayRangePaddingDemo.java
java ArrayRangePaddingDemo
```

Stdout:

```text
copied count: 4
default padding: [0, 30, 40, 50, 0, 0]
custom padding: [0, 30, 40, 50, -1, -1]
source unchanged: [10, 0, 30, 40, 50]
all padding: [0, 0, 0]
empty length: 0
start outside source rejected
```

`copiedCount` is the starting index of the padding **in the resulting array**. It is not always `source.length`.

In the example, the source has length 5, but the padding in the result starts at index 4. If you fill starting from index 5, you will miss one padding slot.

With `copyOf`, you can apply the same principle:

```java
int[] result = Arrays.copyOf(source, desiredLength);
int copiedCount = Math.min(source.length, result.length);
Arrays.fill(result, copiedCount, result.length, -1);
```

This is a usage pattern; it requires valid `source` and `desiredLength` variables in your program.

Do not use a loop to replace **every** 0 with `-1`; that corrupts real data if the source contains 0. Likewise, do not assume `-1` means missing data in every problem: that value may be valid data. If you must distinguish them reliably, store the real element count or validity markers separately.

## 7. Default Padding Does Not Replace Business Validation

### A Longer Result Does Not Mean the Source Data Is Complete

Suppose a record requires exactly 16 bytes, but the source only has 10 bytes. `Arrays.copyOf(source, 16)` creates a 16-byte array with six trailing zero bytes. If the application requires 16 bytes of real data, checking only `result.length == 16` will miss the truncated-input error.

There are two distinct choices:

- If full input is mandatory, check the length first and reject an incomplete source.
- If the format permits padding, pad according to the format rules and retain information about the real data length when needed.

Do not let API convenience make decisions in place of business requirements.

### Array-Wide Calculations May Include Padding

For example, two measurements `[4, 8]` are padded to `[4, 8, 0, 0, 0]`. The average of the two real measurements is 6. If you divide the sum by the new array's length, the result becomes 2.4.

All five slots are valid array elements from Java's perspective. The language does not automatically know that the last three slots are only padding. The calculation side must use the real data range or a missing-data policy.

### null Can Be Real Data or Padding

If the source originally contained `null`, the copy retains that `null` in the corresponding position. The API attaches no tag to distinguish a copied `null` from a padded `null`.

For example, `["A", null]` copied to length 4 produces `["A", null, null, null]`. There is one `null` from the source and two `null`s from padding; the single value itself carries no provenance information.

## 8. Do Not Apply Padding Rules to Every Copy Operation

`System.arraycopy` takes an existing target array and copies the exact number of elements requested. It does not synthesize a padding segment to make up for requesting a read past the end of the source. If the source or target range is invalid, the operation may be rejected under the bounds-checking contract.

If you create `new int[10]` and only copy three elements into the beginning, the remaining slots may still be 0 because they were initialized when the array was created. That is different from asking `arraycopy` to copy ten elements from a source that only has three elements.

Furthermore, if the target array already exists and slots outside the copied range already hold non-zero values, `arraycopy` does not reset them to defaults. See [System.arraycopy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int)).

Similarly, simply accessing `source[source.length]` does not produce a padding value. That is an out-of-bounds access. Padding belongs to the contract of specific copy methods.

## 9. How to Predict the Result Before Running

For each copy call, answer these in order:

1. What is the element type of the resulting array?
2. What is the resulting length?
3. Which part of the source is selected?
4. How many source elements are actually copied?
5. At which index in the result do the padding slots begin?
6. Is that default value allowed to participate in business processing?

Self-check exercises:

| Question | Answer |
| --- | --- |
| Copy `byte[] {2, 3}` to length 4 | `[2, 3, 0, 0]` |
| Copy `Boolean[] {true}` to length 3 | `[true, null, null]` |
| `copyOfRange(new int[] {5, 7, 9}, 2, 5)` | `[9, 0, 0]` |
| `copyOfRange(new int[] {5, 7, 9}, 3, 5)` | `[0, 0]` |
| `copyOfRange(new int[] {5, 7, 9}, 4, 5)` | Error because the starting position exceeds the source length |
| Can real zeros and padded zeros be distinguished by value alone? | No; you need the boundary or validity metadata |
| Does growing a `String[]` invoke the `String` constructor for the new slots? | No; padded slots receive `null` |
