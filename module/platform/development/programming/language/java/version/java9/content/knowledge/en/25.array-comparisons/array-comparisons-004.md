# Rules When One Array Is a Prefix of Another

When comparing two arrays in lexicographical order, Java compares elements at matching positions sequentially from start to finish. If all elements in the common part are equal and one array ends first, **the shorter array is considered smaller**. This is the deciding rule when one array is a prefix of another.

Since Java 9, you can use **Arrays.compare()** to compare two arrays according to this rule. The method supports primitive arrays and object arrays, and also provides overloads accepting a Comparator to customize element ordering.

## 1. What Makes One Array a Prefix of Another?

Array A is a prefix of array B when:

- A is no longer than B.
- Every element of A equals the element at the same index in B.
- A ends before or at the same time as B.

Example:

~~~text
A = [2, 4]
B = [2, 4, 6]
~~~

The two common elements at indices 0 and 1 are equal. A ends before B's third element, so A is a proper prefix of B.

In lexicographical order:

~~~text
[2, 4] < [2, 4, 6]
[2, 4, 6] > [2, 4]
~~~

If both arrays have the same length and all corresponding elements are equal, they are considered equal under the comparison:

~~~text
[2, 4] = [2, 4]
~~~

An empty array is a prefix of every non-empty array of the same element type:

~~~text
[] < [1]
[] < [1, 2, 3]
~~~

## 2. Left-to-Right Comparison Rules

When comparing two arrays, the order is determined by these steps:

1. Compare the elements at index 0.
2. If the two elements differ, the result of comparing those elements determines the order of both arrays; there is no need to inspect later elements.
3. If the two elements are equal, continue to the next index.
4. If all elements of the shorter array have been compared without finding any difference, compare the lengths of the two arrays.
5. If the lengths are also equal, the two arrays are equal under comparison order.

Examples:

| Array A | Array B | Result | Reason |
|---|---|---|---|
| [1, 2] | [1, 2, 3] | A < B | A is a prefix of B; A is shorter |
| [1, 2, 3] | [1, 2] | A > B | B is a prefix of A; B is shorter |
| [1, 4] | [1, 3, 9] | A > B | Differ at index 1; 4 is greater than 3 |
| [1, 2] | [1, 2] | A = B | Same length and all corresponding elements are equal |
| [] | [5] | A < B | Empty array is a prefix and is shorter |

**Note:** The length rule is applied only after the entire common part is equal. You must not conclude that the shorter array is always smaller if the two arrays already differ at a position before the shorter array ends.

For example, [1, 9] is greater than [1, 5, 7], even though the first array is shorter, because the first differing elements are 9 and 5 at index 1.

## 3. Using Arrays.compare() Since Java 9

The Arrays.compare() method was added in Java 9. It returns an integer representing the relative order of the two arrays:

~~~java
int result = Arrays.compare(first, second);
~~~

Meaning of the result:

- Negative value: the first array is less than the second array.
- Value 0: the two arrays are equal according to the comparison rules.
- Positive value: the first array is greater than the second array.

Rely only on whether the sign is negative, 0, or positive. Do not depend on a specific negative or positive number, because the exact magnitude of the result is not what you should use to determine ordering.

### Primitive Arrays

Arrays.compare() has overloads for primitive array types such as:

- byte[]
- short[]
- int[]
- long[]
- char[]
- float[]
- double[]
- boolean[]

Example:

~~~java
int[] shorter = {1, 2};
int[] longer = {1, 2, 3};

int result = Arrays.compare(shorter, longer);

if (result < 0) {
    System.out.println("shorter comes first");
}
~~~

Output:

~~~text
shorter comes first
~~~

For primitive arrays, elements are compared according to the rules for that data type. For float and double, Java uses the comparison rules of those types; if an application needs special arithmetic ordering for NaN or signed zero, explicitly verify requirements before choosing the comparison.

### Object Arrays

You can compare object arrays if the elements have a natural ordering, meaning the element type implements Comparable:

~~~java
String[] first = {"api", "stream"};
String[] second = {"api", "stream", "optional"};

int result = Arrays.compare(first, second);
~~~

String implements Comparable<String>, so Java can use String's natural ordering. Because the first two strings are identical and `first` ends earlier, the result is negative.

If elements do not have a suitable natural ordering or the application requires a different rule, use the overload taking a Comparator.

## 4. Using Comparator to Change Element Comparison

The overload with a Comparator lets you specify how each pair of elements is compared:

~~~java
Arrays.compare(first, second, comparator);
~~~

The Comparator determines the order of the elements at the current position. The prefix rule remains unchanged: only when every pair of elements in the common part is considered equal by the Comparator is length used to decide.

Example comparing Strings case-insensitively:

~~~java
String[] first = {"Alpha", "zeta"};
String[] second = {"alpha", "beta"};

int result = Arrays.compare(
        first,
        second,
        String.CASE_INSENSITIVE_ORDER
);
~~~

At the first element, Alpha and alpha are considered equal by the Comparator. At the second element, zeta is greater than beta, so `first` is greater than `second`.

The Comparator can also specify how null elements are handled. If the arrays contain nulls, the Comparator must be designed to handle null safely; do not assume the elements' natural ordering handles null automatically.

## 5. Complete Example: Comparing Prefixes and Differing Elements

Save the program as **ArrayPrefixComparisonDemo.java**. The example uses the Arrays.compare() API introduced in Java 9 and compiles on Java 9 or later.

~~~java
import java.util.Arrays;

public class ArrayPrefixComparisonDemo {
    public static void main(String[] args) {
        int[] prefix = {1, 2};
        int[] longer = {1, 2, 3};
        int[] firstDifferenceLeft = {1, 4, 9};
        int[] firstDifferenceRight = {1, 3, 9};

        System.out.println("prefix vs longer: " +
                Integer.signum(Arrays.compare(prefix, longer)));
        System.out.println("longer vs prefix: " +
                Integer.signum(Arrays.compare(longer, prefix)));
        System.out.println("first differing element: " +
                Integer.signum(Arrays.compare(firstDifferenceLeft, firstDifferenceRight)));
        System.out.println("equal arrays: " +
                Arrays.compare(new int[]{1, 2}, new int[]{1, 2}));

        String[] wordsPrefix = {"api", "stream"};
        String[] wordsLonger = {"api", "stream", "optional"};
        System.out.println("object prefix: " +
                Integer.signum(Arrays.compare(wordsPrefix, wordsLonger)));

        String[] caseLeft = {"Alpha", "zeta"};
        String[] caseRight = {"alpha", "beta"};
        System.out.println("natural object order: " +
                Integer.signum(Arrays.compare(caseLeft, caseRight)));
        System.out.println("custom comparator: " +
                Integer.signum(Arrays.compare(
                        caseLeft, caseRight, String.CASE_INSENSITIVE_ORDER)));

        System.out.println("empty vs non-empty: " +
                Integer.signum(Arrays.compare(new int[0], new int[]{1})));
    }
}
~~~

Compile and run:

~~~bash
javac --release 9 ArrayPrefixComparisonDemo.java
java ArrayPrefixComparisonDemo
~~~

Stdout output:

~~~text
prefix vs longer: -1
longer vs prefix: 1
first differing element: 1
equal arrays: 0
object prefix: -1
natural object order: -1
custom comparator: 1
empty vs non-empty: -1
~~~

Explanation:

- prefix vs longer is -1 because `[1, 2]` is a prefix of `[1, 2, 3]` and is shorter.
- longer vs prefix is 1 because the comparison order is reversed.
- first differing element is 1 because at index 1, the value 4 is greater than 3; length is no longer the deciding factor.
- equal arrays is 0 because both int arrays have identical contents.
- object prefix is -1 because the two common String elements are equal and the first array ends earlier.
- natural object order is -1 because Strings are compared in natural order, which is case-sensitive.
- custom comparator is 1 because the Comparator ignores the case difference on the first element, then determines zeta is greater than beta on the next element.
- empty vs non-empty is -1 because an empty array is shorter than a one-element array.

## 6. Understanding the Prefix Algorithm

You can visualize the general rule as follows:

~~~text
Compare each pair of elements from left to right
                 |
                 v
     Is there a differing pair?
            /           \
          Yes            No
          |                |
          v                v
  Return order of      Compare lengths
  differing pair            |
                            v
                 Shorter array is smaller
                 Same length means equal
~~~

For object arrays, each pair of elements is compared using natural ordering or the passed Comparator. For primitive arrays, Java uses the comparison appropriate for the primitive type.

This is a mental model for predicting results. In applications, use Arrays.compare() rather than writing manual loops when only standard comparison is needed.

## 7. Distinguishing Arrays.compare() and Arrays.equals()

The two methods serve different purposes:

| Method | Purpose | Result |
|---|---|---|
| Arrays.compare(a, b) | Determines lexicographical order between two arrays | Negative number, 0, or positive number |
| Arrays.equals(a, b) | Checks whether two arrays have equal corresponding contents | true or false |

Example:

~~~java
int[] prefix = {1, 2};
int[] longer = {1, 2, 3};

System.out.println(Arrays.equals(prefix, longer));
System.out.println(Arrays.compare(prefix, longer) < 0);
~~~

Output:

~~~text
false
true
~~~

Arrays.equals() returns false because the two arrays have different lengths. Arrays.compare() provides additional information that `prefix` comes before `longer` in lexicographical order.

Arrays.compare() does not modify the contents of either array. It only reads and compares the elements.

## 8. Common Pitfalls

| Mistake | Consequence | How to handle |
|---|---|---|
| Assuming the shorter array is always smaller | Wrong conclusion when the two arrays differ before the shorter array ends | Compare lengths only after the common part is equal |
| Comparing length before comparing elements | Violates lexicographical order | Compare from index 0 and stop at the first differing pair |
| Checking `result == -1` or `result == 1` | Depends on a result magnitude that is not guaranteed | Use `result < 0`, `result == 0`, or `result > 0` |
| Using Arrays.compare() on objects without natural ordering | No suitable element comparison available | Implement Comparable or pass a Comparator |
| Using a Comparator that does not handle null when the array has nulls | May throw NullPointerException | Use a Comparator with an explicit null policy |
| Confusing Arrays.compare() with Arrays.equals() | Using an equality check when ordering is needed | Use compare for ordering; equals for content equality |
| Thinking Arrays.compare() sorts the array | Misunderstanding what the API does | compare only returns the comparison result and does not mutate the arrays |

## 9. Takeaways

- Java 9 added Arrays.compare() to compare arrays in lexicographical order.
- Two arrays are compared from left to right; the first differing pair of elements determines the result.
- If all elements in the common part are equal, the shorter array is smaller.
- If lengths are equal and all corresponding elements are equal, the result is 0.
- The prefix rule applies to both primitive arrays and object arrays.
- For object arrays, you can use natural ordering or a Comparator to customize element comparison.
- Rely only on whether the sign of the result is negative, 0, or positive; do not depend on a specific value.
- Arrays.compare() does not modify arrays and does not replace Arrays.equals() when the goal is solely checking equality.