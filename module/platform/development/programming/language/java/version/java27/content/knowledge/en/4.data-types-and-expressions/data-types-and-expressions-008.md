# One-Dimensional Arrays, Multidimensional Arrays, and Operations with Arrays

An array is a data structure used to store a fixed number of elements of a defined type, with each element accessed by index. In Java, an array is an object with a fixed length once created. Every element has the same component type; that type can be a primitive type, a reference type, or another array type.

Arrays are well-suited when the number of elements is known or when you need a simple data region with fast index-based access, such as a list of scores, a sequence of measurements, a data table, or API input/output data. Java provides the utility class **java.util.Arrays** to sort, search, copy, compare, fill values, and convert arrays into a Stream or List view.

This article applies to Java 27 and uses only supported syntax and APIs. Language rules are cross-checked against [Java Language Specification 27 – Chapter 10: Arrays](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-10.html); utility methods are cross-checked against [Java SE 27 API – java.util.Arrays](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html).

## 1. Characteristics and how to declare arrays

### 1.1. An array is an object with a fixed length

Declaring an array variable creates only a reference variable. The actual array is created when using an initializer expression or array creation syntax:

~~~~java
int[] scores;                 // Only declares a reference variable
scores = new int[5];          // Creates an array of 5 int elements

int[] ages = new int[3];      // Declares and creates an array
String[] names = new String[4];
~~~~

The length is fixed when the array is created and cannot be changed. To have more or fewer elements, the program must create another array, typically copying over the data to keep. Therefore, you cannot call an `add`-style method to directly grow an array's length.

Every array has a **length** field to get the number of elements:

~~~~java
int[] scores = new int[5];
System.out.println(scores.length); // 5
~~~~

This is a field, not a method: use **scores.length**, not **scores.length()**. An empty array can have length 0, for example **new int[0]**; this case differs from an array variable holding **null**.

### 1.2. Declaration and initialization syntax

Place square brackets next to the data type for readability:

~~~~java
int[] quantities;
double[] prices;
String[] productNames;

int[] primeNumbers = {2, 3, 5, 7, 11};
String[] weekdays = {"Monday", "Tuesday", "Wednesday"};
~~~~

You can also use explicit array creation syntax:

~~~~java
int[] values = new int[] {10, 20, 30};
~~~~

When a variable is already declared, you can assign a new array creation expression:

~~~~java
int[] values;
values = new int[] {10, 20, 30};
~~~~

An initializer in curly braces automatically determines the length from the number of initializer expressions. The values must be compatible with the array's element type. A trailing comma after the last element is permitted.

Avoid mixing the two bracket placement styles in the same declaration, such as **int values[]** and **int[] values**. Both are valid, but placing brackets after the data type generally makes each variable's type clearer, especially when declaring multiple variables on one line.

### 1.3. Default values of elements

When creating an array with **new** without providing an initializer, Java automatically assigns default values to all elements:

| Element type | Default value |
| --- | --- |
| byte, short, int, long | 0 |
| float, double | 0.0 |
| char | NUL character, Unicode code U+0000 |
| boolean | false |
| Reference types such as String, Integer, objects, or subarrays | null |

Example:

~~~~java
import java.util.Arrays;

int[] counts = new int[3];
String[] labels = new String[2];

System.out.println(Arrays.toString(counts)); // [0, 0, 0]
System.out.println(Arrays.toString(labels)); // [null, null]
~~~~

Default values ensure the array always has elements validly initialized under the data type's rules, but for a reference array, **null** means no object has been assigned yet. Before invoking a method on a reference element, ensure that element is non-null.

### 1.4. Primitive and reference element types

Primitive-type arrays store values of the corresponding type directly:

~~~~java
int[] measurements = {12, 18, 25};
double[] ratios = {0.25, 0.5, 0.75};
boolean[] flags = {true, false, true};
~~~~

Reference-type arrays store references to objects:

~~~~java
String[] cities = {"Hanoi", "Da Nang", "Ho Chi Minh City"};
Integer[] retryCounts = {1, 2, 3};
~~~~

An object array does not automatically create objects at each slot. For example, **new String[3]** creates an array with three references currently set to `null`; the program must assign each String object before using them.

Arrays can be declared with an interface or abstract class type:

~~~~java
CharSequence[] messages = {
    "Hello",
    new StringBuilder("Welcome")
};
~~~~

Each element can be `null` or an object of a type compatible with the declared element type.

## 2. Accessing, updating, and iterating one-dimensional arrays

### 2.1. Zero-based indexing

Java arrays are zero-indexed. If an array has length `n`, valid indices range from `0` to `n - 1`:

~~~~java
int[] scores = {75, 82, 91, 68};

System.out.println(scores[0]); // 75
System.out.println(scores[3]); // 68

scores[1] = 88;
System.out.println(scores[1]); // 88
~~~~

The element access expression has the form **array[index]**. The index type is `int` after unary numeric promotion; `long` indices are not accepted. If the index is negative or greater than or equal to the length, the JVM throws **ArrayIndexOutOfBoundsException** at runtime.

### 2.2. Iterating with for

A traditional `for` loop is suitable when you need the index, want to update by position, or want to traverse a slice of the array:

~~~~java
int[] scores = {75, 82, 91, 68};

for (int i = 0; i < scores.length; i++) {
    System.out.printf("scores[%d] = %d%n", i, scores[i]);
}
~~~~

The standard condition is **i < array.length**. Do not use **i <= array.length**, because an index equal to `length` is already out of bounds.

### 2.3. Iterating with enhanced for

When you only need to read each element and do not need the index, enhanced `for` keeps the code concise:

~~~~java
int[] scores = {75, 82, 91, 68};
int total = 0;

for (int score : scores) {
    total += score;
}

double average = scores.length == 0
        ? 0.0
        : (double) total / scores.length;

System.out.println("Average: " + average);
~~~~

The loop variable receives the value of each element. With primitive arrays, modifying the loop variable does not update the element back in the array. If you need to modify the array, use an index-based `for` loop or an API that takes an index.

### 2.4. Checking and handling null or empty arrays

These two states are distinct:

- **null**: the variable does not reference any array object.
- **Empty array**: an array object exists, but **length == 0**.

Before accessing `length` or elements, you can check:

~~~~java
if (scores == null) {
    System.out.println("Array reference is null");
} else if (scores.length == 0) {
    System.out.println("Array has no elements");
} else {
    System.out.println("Number of scores: " + scores.length);
}
~~~~

An API accepting an array should clearly define how `null` is handled: reject it with `NullPointerException` or intentionally accept `null` as representing no data. Do not let behavior depend on an accidental array access failing deep inside the program.

## 3. Multidimensional arrays and jagged arrays

### 3.1. Nature of multidimensional arrays

In Java, a two-dimensional array is an array whose every element has a one-dimensional array type; a three-dimensional array is an array containing two-dimensional arrays, and so on. Thus, multidimensional arrays are nested arrays, rather than a single multidimensional block guaranteed to have equal row and column sizes.

Common declarations:

~~~~java
int[][] matrix;
double[][][] cube;
String[][] table;
~~~~

The number of bracket pairs indicates the nesting depth. For instance, **int[][]** is an array containing elements of type **int[]**; **int[][][]** is an array containing elements of type **int[][]**.

### 3.2. Creating a matrix with fixed rows and columns

To create a matrix of 3 rows, each with 4 columns:

~~~~java
int[][] matrix = new int[3][4];

matrix[0][0] = 10;
matrix[0][1] = 20;
matrix[1][2] = 30;
matrix[2][3] = 40;

System.out.println(matrix.length);       // 3 rows
System.out.println(matrix[0].length);    // 4 columns in the first row
System.out.println(matrix[1][2]);        // 30
~~~~

**matrix.length** is the number of rows in the outer array. **matrix[row].length** is the number of elements in the corresponding row. For a rectangular matrix created with **new int[3][4]**, all rows have 4 elements.

You can initialize data directly:

~~~~java
int[][] matrix = {
    {1, 2, 3},
    {4, 5, 6},
    {7, 8, 9}
};
~~~~

Each inner pair of curly braces initializes a subarray. The number of elements in each subarray determines the actual column count of that row.

### 3.3. Jagged arrays

Because each row is a separate array, rows can have different lengths:

~~~~java
int[][] triangle = {
    {1},
    {2, 3},
    {4, 5, 6},
    {7, 8, 9, 10}
};

for (int row = 0; row < triangle.length; row++) {
    System.out.println(Arrays.toString(triangle[row]));
}
~~~~

Such an array is called a jagged array. It is useful when each data group has a different number of elements, such as lists of subjects per class, daily schedules, or data lines of uneven length.

You can create the outer array first, then create each row later:

~~~~java
int[][] data = new int[3][];
data[0] = new int[2];
data[1] = new int[4];
data[2] = new int[1];

data[0][0] = 10;
data[1][3] = 40;
data[2][0] = 50;
~~~~

Here only the outer array is created initially. Its elements are subarray references defaulting to `null` until assigned. Accessing **data[0][0]** before assigning **data[0]** will cause a `NullPointerException`.

### 3.4. Safe traversal of multidimensional arrays

For a rectangular matrix, you can use nested `for` loops. For a jagged array, you must read the length of each row:

~~~~java
int[][] values = {
    {10, 20},
    {30, 40, 50},
    {60}
};

for (int row = 0; row < values.length; row++) {
    for (int column = 0; column < values[row].length; column++) {
        System.out.printf("values[%d][%d] = %d%n",
                row, column, values[row][column]);
    }
}
~~~~

If a row can be `null`, check before reading `length`:

~~~~java
for (int[] row : values) {
    if (row == null) {
        continue;
    }

    for (int value : row) {
        System.out.println(value);
    }
}
~~~~

Do not assume **values[row].length** equals **values[0].length** unless the program has guaranteed the matrix is rectangular and every row is non-null.

## 4. Important array data-type rules

### 4.1. Reference-type arrays are covariant in element types

A reference-type array can be assigned to an array variable of a compatible supertype. Example:

~~~~java
class Animal {
}

class Dog extends Animal {
}

Animal[] animals = new Dog[2];
animals[0] = new Dog();
~~~~

The assignment is valid because `Dog` is an `Animal`. However, the actual array object still has runtime type **Dog[]**. If you assign an `Animal` that is not a `Dog` into this array, the JVM throws `ArrayStoreException`:

~~~~java
Animal[] animals = new Dog[2];
animals[0] = new Animal(); // ArrayStoreException at runtime
~~~~

This is a consequence of reference array covariance and runtime element type checking. Do not rely on a supertype array variable to arbitrarily store superclass objects when the underlying array object was created as a subclass array.

### 4.2. Reference comparison and content comparison

The **==** operator on two array variables checks whether they reference the same object. It does not compare elements:

~~~~java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second); // false
~~~~

To compare the contents of one-dimensional arrays, use **Arrays.equals**:

~~~~java
System.out.println(Arrays.equals(first, second)); // true
~~~~

For multidimensional arrays, deeper care is needed when comparing. **Arrays.equals** on an outer array compares only direct elements; if those elements are subarrays, the default comparison between two subarrays is still reference comparison. Use **Arrays.deepEquals** when you want recursive content comparison of nested arrays:

~~~~java
int[][] left = {{1, 2}, {3, 4}};
int[][] right = {{1, 2}, {3, 4}};

System.out.println(Arrays.equals(left, right));     // false
System.out.println(Arrays.deepEquals(left, right)); // true
~~~~

Similarly, use **Arrays.deepHashCode** when you need a hash code based on multi-level contents; **Arrays.hashCode** is suitable for the contents of an array at the current level. When implementing `equals` and `hashCode` for a class containing an array, pick a matching pair consistent with the class's data structure.

### 4.3. Is copying an array shallow or deep?

Assignment only copies the reference:

~~~~java
int[] source = {1, 2, 3};
int[] alias = source;

alias[0] = 99;
System.out.println(source[0]); // 99
~~~~

To create an independent one-dimensional array, use **clone** or **Arrays.copyOf**:

~~~~java
int[] source = {1, 2, 3};
int[] copy = Arrays.copyOf(source, source.length);

copy[0] = 99;
System.out.println(source[0]); // 1
~~~~

For multidimensional arrays, **clone** or **Arrays.copyOf** creates only a new outer array; the subarrays remain shared. This is a shallow copy:

~~~~java
int[][] source = {{1, 2}, {3, 4}};
int[][] shallowCopy = source.clone();

shallowCopy[0][0] = 99;
System.out.println(source[0][0]); // 99: the first row is still shared
~~~~

If you need an independent copy of a two-dimensional array of primitive rows, copy each row:

~~~~java
int[][] source = {{1, 2}, {3, 4}};
int[][] deepCopy = Arrays.stream(source)
        .map(row -> row == null ? null : Arrays.copyOf(row, row.length))
        .toArray(int[][]::new);

deepCopy[0][0] = 99;
System.out.println(source[0][0]); // 1
~~~~

This example creates a new outer array and a new array for each non-null row. For arrays containing objects, copying each row still only copies object references; if the objects themselves must be independent, the program must define and execute an appropriate object-copying strategy.

## 5. The java.util.Arrays utility class

**Arrays** is a utility class with static methods for working with arrays. Import the class when using it:

~~~~java
import java.util.Arrays;
~~~~

The methods below are described according to the Java SE 27 API. Most methods throw `NullPointerException` when passed a `null` array, except where the API explicitly specifies otherwise.

### 5.1. Converting array contents to a string for display

Do not use direct string concatenation on an array variable to inspect its contents, because the result is typically object identity information. Use **Arrays.toString** for one-dimensional arrays:

~~~~java
int[] scores = {75, 82, 91};
System.out.println(Arrays.toString(scores)); // [75, 82, 91]
~~~~

For multidimensional arrays, **Arrays.deepToString** displays nested contents:

~~~~java
int[][] matrix = {
    {1, 2, 3},
    {4, 5, 6}
};

System.out.println(Arrays.deepToString(matrix));
// [[1, 2, 3], [4, 5, 6]]
~~~~

**Arrays.toString(Object[])** does not recurse into subarrays; use `deepToString` to inspect multidimensional structures. These methods are useful for logging or debugging, but are not a stable serialization format for long-term data storage.

### 5.2. Filling values with fill

**Arrays.fill** assigns the same value to every element or a range of the array. The index range has an inclusive start and an exclusive end:

~~~~java
int[] seats = new int[8];
Arrays.fill(seats, 1);
System.out.println(Arrays.toString(seats));
// [1, 1, 1, 1, 1, 1, 1, 1]

Arrays.fill(seats, 2, 5, 0);
System.out.println(Arrays.toString(seats));
// [1, 1, 0, 0, 0, 1, 1, 1]
~~~~

For reference arrays, `fill` writes the same reference into every slot:

~~~~java
StringBuilder shared = new StringBuilder("start");
StringBuilder[] buffers = new StringBuilder[3];
Arrays.fill(buffers, shared);
~~~~

All three elements above reference the same `StringBuilder`. Modifying the object through one element makes the change visible through the other elements. If each slot needs its own object, create a separate object per slot using a loop or **Arrays.setAll**.

### 5.3. Generating or updating elements with setAll

**Arrays.setAll** takes a generator function mapping an index to a value. This method fits when an element's value depends on its position:

~~~~java
int[] squares = new int[6];
Arrays.setAll(squares, index -> index * index);

System.out.println(Arrays.toString(squares));
// [0, 1, 4, 9, 16, 25]

StringBuilder[] buffers = new StringBuilder[3];
Arrays.setAll(buffers, index -> new StringBuilder("slot-" + index));
~~~~

Overloads exist for `int`, `long`, `double` primitive arrays and reference arrays. **Arrays.parallelSetAll** performs assignments in parallel. Only use the parallel variant when the generator function is independent per index, does not rely on execution order, and does not write to unsynchronized shared state. For small arrays, a loop or `setAll` is usually clearer; parallel is not automatically faster.

### 5.4. Sorting with sort

**Arrays.sort** sorts the passed array in place:

~~~~java
int[] scores = {91, 75, 82, 68};
Arrays.sort(scores);
System.out.println(Arrays.toString(scores));
// [68, 75, 82, 91]
~~~~

For object arrays, you can use elements' natural ordering or provide a `Comparator`:

~~~~java
import java.util.Arrays;
import java.util.Comparator;

String[] names = {"Minh", "An", "Binh", "Lan"};

Arrays.sort(names);
System.out.println(Arrays.toString(names));
// [An, Binh, Lan, Minh]

Arrays.sort(names, Comparator.comparingInt(String::length));
System.out.println(Arrays.toString(names));
~~~~

Sorting with a `Comparator` lets you define order across multiple properties:

~~~~java
import java.util.Arrays;
import java.util.Comparator;

record Student(String name, int score) {}

class StudentSortingDemo {
    public static void main(String[] args) {
        Student[] students = {
            new Student("Lan", 85),
            new Student("An", 92),
            new Student("Minh", 85)
        };

        Arrays.sort(students,
                Comparator.comparingInt(Student::score).reversed()
                        .thenComparing(Student::name));
    }
}
~~~~

The code above sorts by score descending, then by name ascending. Elements in the sorted range must be mutually comparable according to `Comparable` or the given `Comparator`. Object array sorting via `Arrays.sort` is stable: elements considered equal retain their prior relative order.

You can sort a range from **fromIndex** to before **toIndex**:

~~~~java
int[] values = {9, 5, 8, 2, 7, 1};
Arrays.sort(values, 1, 5);
System.out.println(Arrays.toString(values));
// [9, 2, 5, 7, 8, 1]
~~~~

### 5.5. Parallel sorting with parallelSort

**Arrays.parallelSort** has overloads for primitive types and object arrays. The API splits the sorting work into parts that can be processed in parallel, then merges the results. For small arrays, the method may fall back to sequential sorting; parallel coordination overhead can outweigh the benefit.

~~~~java
int[] values = {9, 5, 8, 2, 7, 1};
Arrays.parallelSort(values);
System.out.println(Arrays.toString(values));
// [1, 2, 5, 7, 8, 9]
~~~~

Do not replace every `sort` call with `parallelSort` out of habit. Benchmark performance on your application's actual data sizes and workloads; `parallelSort` uses the ForkJoin common pool and can contend for resources with other parallel tasks.

### 5.6. Searching with binarySearch

**Arrays.binarySearch** searches for a value in an array already sorted in the matching search order. If the array is unsorted or was sorted with a different `Comparator` than the one used to search, the result is undefined.

~~~~java
int[] values = {10, 20, 30, 40, 50};

int foundIndex = Arrays.binarySearch(values, 30);
System.out.println(foundIndex); // 2

int missingIndex = Arrays.binarySearch(values, 35);
System.out.println(missingIndex); // -4
~~~~

When not found, the method returns a negative number following the formula **-(insertionPoint) - 1**. The insertion point is the index at which the key would be inserted to maintain ascending order. In the example, 35 would be inserted at index 3, so the result is -4.

For object arrays with a `Comparator`:

~~~~java
import java.util.Arrays;
import java.util.Comparator;

String[] names = {"An", "Binh", "Lan", "Minh"};
int index = Arrays.binarySearch(names, "Lan", Comparator.naturalOrder());
~~~~

If sorted using a custom `Comparator`, pass the same comparison rule when searching. For unsorted data, use a linear loop or sort before binary searching.

### 5.7. Copying with copyOf and copyOfRange

**Arrays.copyOf** creates a new array with the specified length. If the new length is smaller, trailing data is truncated; if larger, added slots receive the default value of the element type:

~~~~java
int[] original = {10, 20, 30};

int[] longer = Arrays.copyOf(original, 5);
System.out.println(Arrays.toString(longer));
// [10, 20, 30, 0, 0]

int[] shorter = Arrays.copyOf(original, 2);
System.out.println(Arrays.toString(shorter));
// [10, 20]
~~~~

**Arrays.copyOfRange** copies a range with an inclusive start and an exclusive end:

~~~~java
int[] original = {10, 20, 30, 40, 50};
int[] middle = Arrays.copyOfRange(original, 1, 4);

System.out.println(Arrays.toString(middle));
// [20, 30, 40]
~~~~

For object arrays, these methods copy element references and do not automatically deep-copy objects. For multidimensional arrays, they likewise copy only references to subarrays.

### 5.8. Comparing contents with equals and deepEquals

| Method | Purpose |
| --- | --- |
| Arrays.equals(a, b) | Compares length and each element at the current level |
| Arrays.deepEquals(a, b) | Recursively compares contents of nested arrays |
| Arrays.hashCode(a) | Computes a hash code based on elements at the current level |
| Arrays.deepHashCode(a) | Computes a hash code based on nested contents |

Example:

~~~~java
int[][] first = {{1, 2}, {3, 4}};
int[][] second = {{1, 2}, {3, 4}};

System.out.println(Arrays.equals(first, second));     // false
System.out.println(Arrays.deepEquals(first, second)); // true
System.out.println(Arrays.deepHashCode(first)
        == Arrays.deepHashCode(second));               // true
~~~~

Do not use hash codes to conclude two arrays are equal. Two values can share the same hash code while having different contents; use `equals` or `deepEquals` to determine equality.

### 5.9. Lexicographical comparison and finding differences

Java SE provides **Arrays.compare** and **Arrays.mismatch** for comparing arrays:

- **compare** compares lexicographically. The result is negative if the first array precedes the second, 0 if equal under the comparison rule, and positive if it follows.
- **mismatch** returns the first index where two arrays differ; returns -1 if there is no mismatch.

~~~~java
int[] a = {1, 3, 5, 7};
int[] b = {1, 3, 6, 7};

System.out.println(Arrays.compare(a, b));  // Negative number
System.out.println(Arrays.mismatch(a, b)); // 2
~~~~

Range overloads also use an exclusive end index. For object arrays, a `Comparator` can be passed to define the comparison. These methods are useful when checking data versions, comparing processing outputs, or finding the first element where two sequences diverge.

### 5.10. Prefix accumulation with parallelPrefix

**Arrays.parallelPrefix** modifies an array in place by computing cumulative values from left to right. Example using addition:

~~~~java
int[] values = {2, 1, 0, 3};
Arrays.parallelPrefix(values, Integer::sum);

System.out.println(Arrays.toString(values));
// [2, 3, 3, 6]
~~~~

The supplied operator must be associative and free of side effects, because subranges may be computed in parallel. For floating-point numbers, addition is not strictly associative due to rounding errors, so results may differ from sequential addition. Choose operators suited to the data's precision requirements.

### 5.11. Converting an array to a Stream

**Arrays.stream** creates a `Stream` from an object array and corresponding primitive streams for `int`, `long`, and `double`:

~~~~java
int[] scores = {75, 82, 91, 68, 82};

int total = Arrays.stream(scores).sum();
double average = Arrays.stream(scores).average().orElse(0.0);
long passed = Arrays.stream(scores).filter(score -> score >= 80).count();

System.out.println(total);
System.out.println(average);
System.out.println(passed);
~~~~

For object arrays:

~~~~java
import java.util.List;

String[] names = {"An", "Binh", "Lan", "Minh"};

List<String> longNames = Arrays.stream(names)
        .filter(name -> name.length() >= 4)
        .toList();
~~~~

Streams fit filtering, transforming, aggregating, and data pipelines. If you need to update elements directly by index, a loop or `setAll` is usually clearer.

### 5.12. Converting an object array to a List with asList

**Arrays.asList** creates a fixed-size `List` backed by the original array:

~~~~java
String[] names = {"An", "Binh", "Lan"};
List<String> view = Arrays.asList(names);

view.set(1, "Bao");
System.out.println(names[1]); // Bao
~~~~

You can replace elements via **set**, and changes made through the array are visible through the `List`. However, size-changing operations such as **add** or **remove** are unsupported and throw `UnsupportedOperationException`.

Note regarding primitive arrays:

~~~~java
int[] numbers = {1, 2, 3};
List<int[]> oneElementList = Arrays.asList(numbers);
~~~~

Because the method takes a reference-type varargs parameter, the `int` array is passed as a single object; the result is a `List` containing one element of type `int[]`, not a `List<Integer>` of three elements. If you need `List<Integer>`, use:

~~~~java
List<Integer> boxedNumbers = Arrays.stream(numbers)
        .boxed()
        .toList();
~~~~

**Stream.toList()** returns an unmodifiable `List`. If you need a `List` where elements can be added or removed, construct a new `ArrayList` from the converted data.

## 6. Comprehensive example: processing scores and data matrices

The following example combines one-dimensional arrays, multidimensional arrays, and common `Arrays` methods:

~~~~java
import java.util.Arrays;
import java.util.Comparator;

public class ArrayOperationsDemo {
    public static void main(String[] args) {
        int[] scores = {82, 75, 91, 68, 82};

        // Sort the array in place.
        Arrays.sort(scores);
        System.out.println("Sorted: " + Arrays.toString(scores));

        // Binary search on the sorted array.
        int index = Arrays.binarySearch(scores, 82);
        System.out.println("Index of 82: " + index);

        // Create an independent copy and fill new slots.
        int[] expanded = Arrays.copyOf(scores, scores.length + 2);
        Arrays.fill(expanded, scores.length, expanded.length, 0);
        System.out.println("Expanded: " + Arrays.toString(expanded));

        // Compute prefix sums.
        int[] cumulative = {10, 20, 15, 5};
        Arrays.parallelPrefix(cumulative, Integer::sum);
        System.out.println("Cumulative: " + Arrays.toString(cumulative));

        // Multidimensional array with rows of differing lengths.
        int[][] monthlySales = {
            {120, 150, 130},
            {90, 110},
            {200, 180, 210, 190}
        };

        System.out.println("Sales: " + Arrays.deepToString(monthlySales));

        int totalSales = 0;
        for (int[] month : monthlySales) {
            if (month == null) {
                continue;
            }
            for (int value : month) {
                totalSales += value;
            }
        }
        System.out.println("Total sales: " + totalSales);

        // Sort object array by name length then alphabetically.
        String[] names = {"Minh", "An", "Binh", "Lan"};
        Arrays.sort(names,
                Comparator.comparingInt(String::length)
                        .thenComparing(Comparator.naturalOrder()));
        System.out.println("Names: " + Arrays.toString(names));

        // Create a Stream from the integer array to compute the average.
        double average = Arrays.stream(scores).average().orElse(0.0);
        System.out.println("Average score: " + average);
    }
}
~~~~

In the example:

1. `sort` changes the element order in the `scores` array.
2. `binarySearch` is called only after `scores` has been sorted.
3. `copyOf` creates a new array, while `fill` updates a range with an exclusive end index.
4. `parallelPrefix` updates the `cumulative` array directly in place.
5. `monthlySales` is a jagged array; the loop reads each row's individual length.
6. `Comparator` defines the sort order for the `String` array.
7. `Arrays.stream` creates an `IntStream` to compute the average.

## 7. Common errors and how to handle them

| Situation | Cause | How to handle |
| --- | --- | --- |
| ArrayIndexOutOfBoundsException | Negative index or index greater than or equal to length | Check loop bounds and indices before accessing |
| NullPointerException when reading a multidimensional array | Outer array created, but a row has not been initialized | Create the subarray before access or check for null rows |
| ArrayStoreException | Assigning an object incompatible with the reference array's runtime type | Ensure assigned objects are compatible with the actual element type |
| Printing an identifier-like string such as [I@... | Direct string concatenation with an array | Use `Arrays.toString` or `Arrays.deepToString` |
| Two arrays have identical data but == returns false | == compares references, not contents | Use `Arrays.equals` or `Arrays.deepEquals` |
| Arrays.equals on a 2D array unexpectedly returns false | Direct elements are subarrays; comparison only checks the current level | Use `Arrays.deepEquals` and `deepHashCode` |
| binarySearch returns a negative result | Key not found; result encodes insertion point | Check result >= 0 before treating it as an index, or decode insertion point |
| binarySearch gives unexpected results | Array is unsorted or uses a different Comparator than when sorted | Sort and search using the same ordering |
| asList disallows add/remove | The List view is fixed-size and backed by the array | Create a new ArrayList if resizing is required |
| Arrays.asList(intArray) has only one element | Primitive array is passed as a single object to varargs | Use `Arrays.stream(intArray).boxed().toList()` |
| Modifying a 2D copy alters the original data | `copyOf` or `clone` only copies the outer array | Copy each row; for objects, apply a dedicated deep-copy strategy |

When troubleshooting array access errors, check both index values and the reference state at each level. In multidimensional arrays, a valid row index does not guarantee that the row has been initialized or that the column index is valid.

## 8. When should you use arrays?

Arrays are appropriate when:

- The number of elements is known in advance or changes infrequently.
- Direct element access by index is needed.
- Primitive data needs to be stored without boxing each value into an object.
- Data must be passed to APIs, libraries, or interfaces requiring array types.
- The data structure has rows/columns or subgroups with known sizes.

If the size needs to grow and shrink frequently, requires inserting/removing elements at arbitrary positions, or benefits from Collections Framework utilities, consider an appropriate Collection structure. Arrays remain useful as an underlying data representation, while Collections provide a more flexible manipulation interface when application requirements call for it.

Do not choose a multidimensional array merely because data is presented in tabular form. Determine whether the data truly requires all rows to have the same column count. If each row's length varies, the jagged array model reflects the structure accurately. If a rectangular matrix is required, validate row sizes when receiving data from external sources.

## 9. Summary of essential Arrays API methods

| Need | Method |
| --- | --- |
| Print a one-dimensional array | Arrays.toString |
| Print a multidimensional array | Arrays.deepToString |
| Fill with a single value | Arrays.fill |
| Generate values by index | Arrays.setAll |
| Sort ascending or by Comparator | Arrays.sort |
| Parallel sort for suitable data | Arrays.parallelSort |
| Search in a sorted array | Arrays.binarySearch |
| Copy or resize | Arrays.copyOf |
| Copy a range | Arrays.copyOfRange |
| Compare one-level contents | Arrays.equals |
| Compare nested array contents | Arrays.deepEquals |
| Lexicographical comparison | Arrays.compare |
| Find first mismatch index | Arrays.mismatch |
| Compute cumulative prefix | Arrays.parallelPrefix |
| Create a Stream from an array | Arrays.stream |
| Create a fixed-size List view | Arrays.asList |

Understanding that arrays are fixed-length objects, how multidimensional arrays are composed of subarrays, and the difference between shallow and deep copying avoids most data-handling bugs. Combining methods in `Arrays` with loops, `Comparator`, and `Stream` keeps programs concise, readable, and aligned with current Java APIs.
