# Diagnosing Null in Array Element Access, Array Length Reads, and Unboxing

## 1. Lesson Objectives

When seeing a `NullPointerException` (NPE) in Java, many developers only look for a variable holding `null` near the failing line. That is not enough, especially when a single line contains **multiple operations**: accessing an array element, accessing a sub-array, reading `length`, or converting `Integer` to `int`. A helpful error message should answer **which operation failed** and **which expression had the value `null`**.

This lesson focuses on three groups of operations:

- **Reading/writing array elements:** `numbers[index]` or `numbers[index] = value` when the `numbers` reference is `null`.
- **Reading array length:** `numbers.length` when `numbers` is `null`.
- **Unboxing:** converting a wrapper such as `Integer`, `Long`, or `Boolean` to its corresponding primitive type when the wrapper itself is `null`; including wrappers stored inside an array.

This lesson also shows how to read JVM-generated **Helpful NullPointerExceptions** per **JEP 358**, how to distinguish a null array from a null element, and how to prevent these errors through data design.

### Current Version Scope

The **Helpful NullPointerExceptions** feature was introduced in **Java 14 (JEP 358)**. In Java 14, detailed messages had to be enabled with `-XX:+ShowCodeDetailsInExceptionMessages`; starting in **Java 15**, HotSpot enables this feature by default in standard configurations. It remains a useful mechanism in modern Java releases.

The primary examples use **Java 17+**, require no preview features, and explicitly note the JVM option so messages include details on HotSpot. **The exact text of an NPE message is not an immutable API contract**: it can vary across JVMs, JDK builds, debug options, and compilation settings. Learn the **mechanism and diagnostic patterns**, not business logic based on exact message strings.

## 2. Distinguishing States Before Diagnosing

The following examples look similar, yet behave very differently:

| Value | Example | When using `[0]` or `length` |
| --- | --- | --- |
| **Null array** | `int[] a = null;` | `a[0]` and `a.length` throw an NPE |
| **Empty non-null array** | `int[] a = new int[0];` | `a.length == 0`; `a[0]` throws `ArrayIndexOutOfBoundsException` |
| **Primitive array with default element** | `int[] a = new int[1];` | `a[0] == 0`; an `int` element **cannot be null** |
| **Wrapper array with a null element** | `Integer[] a = {null};` | `a.length == 1`; reading `a[0]` as an `Integer` is valid, but **unboxing** it to `int` throws an NPE |
| **Reference array with a null element** | `String[] a = {null};` | `a[0]` returns `null`; only when **using that value as an object**, e.g., `a[0].length()`, does an NPE occur |

**Do not conclude:** "Whenever I see `arr[0]` and an NPE, `arr` must be null." With an `Integer[]` array, `arr` can be completely valid while `arr[0]` itself is null, and the error only happens during the unboxing step.

~~~java
Integer[] boxed = {null}; // The array itself has one element.
Integer ref = boxed[0];   // Valid: ref receives null.
// int number = boxed[0]; // If uncommented: unboxing null throws an NPE.
~~~

The snippet above is **illustrative code** and must be placed inside an appropriate Java method or block.

## 3. Helpful NPE Message Structure

With a supporting HotSpot JVM and detailed mode enabled, JVM-generated NPE messages usually follow the structure:

~~~text
Cannot <operation> because "<expression>" is null
~~~

It has two parts:

1. **The failing operation** — for example `Cannot load from int array`, `Cannot read the array length`, or `Cannot invoke "java.lang.Integer.intValue()"`.
2. **The nearest cause** — for example `because "values" is null`, `because "grid[0]" is null`, or `because "boxed[0]" is null`.

The JVM analyzes the bytecode location where null was used, then traces back as far as possible to describe the expression that produced the null reference. **The message is not a system-wide data provenance prover**: it reports the expression at the failure point, not which HTTP request, database query, or mapper omitted the data earlier.

### 3.1. Quick Identification Table

| Operation in Bytecode / Expression | Typical Message Prefix | What Is Null |
| --- | --- | --- |
| Reading `int[]` via `arr[i]` | `Cannot load from int array` | Reference to the `int[]` array |
| Writing `int[]` via `arr[i] = n` | `Cannot store to int array` | Reference to the `int[]` array |
| Reading `String[]` or `Integer[]` via `arr[i]` | `Cannot load from object array` | Reference to the reference-type array |
| Writing to a reference-type array | `Cannot store to object array` | Reference to the reference-type array |
| Accessing `arr.length` | `Cannot read the array length` | Array reference; length cannot be read |
| Unboxing `Integer` | `Cannot invoke "java.lang.Integer.intValue()"` | An `Integer` object to convert to `int` |
| Unboxing `Boolean` | `Cannot invoke "java.lang.Boolean.booleanValue()"` | A `Boolean` object to convert to `boolean` |
| Unboxing `Long` | `Cannot invoke "java.lang.Long.longValue()"` | A `Long` object to convert to `long` |

These are **message patterns** from HotSpot when sufficient diagnostic data is available, not a guarantee that every JVM returns the exact same wording. The array type and wrapper type help you infer **which step occurred**, while reading the `because ... is null` clause tells you the specific location.

## 4. Array Element Access: Reading and Writing

### 4.1. Reading from a Null Array Reference

~~~java
static int readFirst() {
    int[] values = null;
    return values[0];
}
~~~

On HotSpot compiled with variable name info and detailed messages enabled, the error can be:

~~~text
Cannot load from int array because "values" is null
~~~

When executing `values[0]`, the JVM needs an actual `int[]` array. The `values` reference is null, so an element cannot be loaded.

**Note:** This is an **NPE due to a null array**, not an index error. Even if the index is `0`, `-1`, or large, if the array reference is null, the first issue to diagnose is that there is no array to access. The index expression still has its own JLS evaluation rules; do not use an NPE to infer that other sub-expressions certainly did not run.

### 4.2. Writing to a Null Array Reference

~~~java
static void writeFirst() {
    int[] values = null;
    values[0] = 7;
}
~~~

Message pattern:

~~~text
Cannot store to int array because "values" is null
~~~

The keyword `store` indicates an **assignment into an array slot**, unlike `load` for reading. The error does not mean the number `7` is invalid; **the target array object does not exist**.

For `String[]` or `Integer[]`, array read/write messages may say `object array` because the elements are references rather than primitives.

### 4.3. Non-Null Array with Invalid Index

~~~java
int[] values = new int[0];
System.out.println(values.length); // 0
// System.out.println(values[0]);  // ArrayIndexOutOfBoundsException.
~~~

This is **illustrative code** that belongs inside a method. `values.length` is valid because the array exists. `values[0]` fails because the length is `0`. Do not "fix an NPE" by replacing a null array with an empty array and skipping index checks: those are **two distinct conditions**.

For an array of `n` elements, valid indices run from `0` to `n - 1`. When `n == 0`, there are no valid indices.

## 5. `array.length`: Null Reference vs. Zero Length

In Java, `length` is a special field for reading an array's length, **not a method call**. Correct syntax:

~~~java
int[] values = {10, 20, 30};
System.out.println(values.length); // 3
// values.length(); // Invalid Java syntax: length is not a method on arrays.
~~~

If the array variable is null:

~~~java
int[] values = null;
// int n = values.length; // If uncommented: NullPointerException.
~~~

Message pattern:

~~~text
Cannot read the array length because "values" is null
~~~

Explanation:
- `values == null`: there is no array object; the JVM has no length to read → NPE.
- `values = new int[0]`: there is a valid array object with `length == 0`.
- `values = new int[3]`: there is a valid array object with `length == 3`, with elements defaulting to `0`.

**Mistake to avoid:** Seeing an NPE on `for (int i = 0; i < values.length; i++)` and only fixing the loop variable `i`. If the message says `Cannot read the array length`, trace how **`values`** was assigned. Only once the array is valid do you need to examine index bounds.

### 5.1. `String.length()` and `array.length` Are Not the Same

~~~java
String text = null;
// text.length();     // NPE: cannot invoke String.length().
String[] words = null;
// int n = words.length; // NPE: cannot read the array length.
~~~

Both throw NPEs, but the bytecode operations differ. `String` is an object with a `length()` method, whereas a Java array has a special `length` field. Reading **Cannot invoke** vs. **Cannot read the array length** helps tell them apart.

## 6. Multidimensional Arrays: Which Level Is Null?

Multidimensional arrays in Java are represented as **arrays of arrays**. That means the outer array can be non-null while an inner sub-array inside it is null:

~~~java
int[][] grid = new int[1][];
// grid != null and grid.length == 1.
// grid[0] == null, because the outer array element is an unassigned reference.
// int value = grid[0][0]; // NPE on sub-array grid[0].
~~~

Message pattern:

~~~text
Cannot load from int array because "grid[0]" is null
~~~

**The null expression here is `grid[0]`, not `grid`.** The outer array exists and reading the element at index 0 succeeds; that element is null, so the next `[0]` access cannot proceed.

If you do:

~~~java
int[][] grid = new int[1][];
// int count = grid[0].length; // NPE on array length of grid[0].
~~~

the message pattern will reflect **reading the array length**, because the final operation is `arraylength`, not loading an `int` element.

### 6.1. A Field Holding an Array Can Also Be Null

~~~java
class Inventory {
    int[] counts;
    Inventory(int[] counts) { this.counts = counts; }
}

Inventory inventory = new Inventory(null);
// int first = inventory.counts[0]; // NPE: inventory.counts is null.
~~~

The last lines are illustrative inside a method; `Inventory` can be placed in the same file if not `public`. A Helpful NPE can report:

~~~text
Cannot load from int array because "inventory.counts" is null
~~~

It specifically names **the `counts` field of `inventory`**. If `inventory` itself were null, the failure would occur **earlier**, right when reading field `counts`, with a related message like `Cannot read field "counts"`. Therefore, read **both the left and right sides of the message**, rather than just spotting `counts` and jumping to conclusions.

## 7. Unboxing: Why Does a Null `Integer` Throw an NPE in an `int` Expression?

**Unboxing** is converting a wrapper reference to its corresponding primitive value, such as `Integer` → `int`. Java can perform this **implicitly** in many contexts without the programmer writing `intValue()`.

~~~java
Integer count = null;
// int number = count; // NPE during unboxing.
~~~

Behaviorally, the conversion acts like calling `count.intValue()`. If `count` is null, that instance method cannot be invoked. On HotSpot, the message is typically:

~~~text
Cannot invoke "java.lang.Integer.intValue()" because "count" is null
~~~

**Important trap:** There is no `.intValue()` written in the source line, yet the NPE message mentions it because the compiler inserts the appropriate conversion operation.

### 7.1. Common Unboxing Contexts

| Example | Why Unboxing Happens | When Wrapper Is Null |
| --- | --- | --- |
| `Integer boxed = null; int x = boxed;` | Assigning wrapper to `int` | NPE |
| `Integer boxed = null; int x = boxed + 1;` | Numeric addition operator requires primitive value | NPE |
| `Long boxed = null; long x = boxed;` | `Long` → `long` | NPE |
| `Boolean flag = null; if (flag) { ... }` | `if` condition requires `boolean` | NPE |
| `Integer boxed = null; Integer copy = boxed;` | Only copies the reference, no unboxing | **No** NPE at assignment |

These lines are **illustrative code**; several reuse the same variable names and cannot be copied verbatim sequentially into one method. To run each case, put them in separate blocks.

**Do not assume that every time you hold a null `Integer`, an NPE is thrown.** An NPE occurs only when an operation needs to dereference it or convert it to a primitive. Storing it, passing it in a reference context, or comparing `boxed == null` is valid.

### 7.2. Null `Integer[]` Elements and Unboxing

~~~java
Integer[] boxed = {null};
Integer ref = boxed[0]; // Valid: returns null reference.
// int number = boxed[0]; // NPE: element boxed[0] must be unboxed.
~~~

Very helpful message pattern:

~~~text
Cannot invoke "java.lang.Integer.intValue()" because "boxed[0]" is null
~~~

The `boxed[0]` phrase pinpoints **which array element** is null. The `boxed` array itself is non-null, has size `1`, index `0` is valid, and **reading the reference** succeeded. The failure occurs only when Java needs an `int`.

### 7.3. If the `Integer[]` Array Itself Is Null, Failure Occurs at an Earlier Step

~~~java
Integer[] boxed = null;
// int number = boxed[0]; // Before unboxing, the array must be read.
~~~

On HotSpot, the message looks like:

~~~text
Cannot load from object array because "boxed" is null
~~~

**Not** `Cannot invoke Integer.intValue()`: Java could not even fetch element `boxed[0]`, so it never reached the unboxing step. This distinguishes two causes behind the identical-looking line `int number = boxed[0]`.

### 7.4. Primitive Arrays Have No Null Elements

~~~java
int[] numbers = new int[1];
System.out.println(numbers[0]); // 0
~~~

`int[]` stores primitive `int` values directly; each element defaults to `0`. It cannot store a `null` element. If you need to represent an absent value, you might consider `Integer[]` or another data structure, but choosing a wrapper requires handling potential `null` values before unboxing.

## 8. Runnable Java 17+ Program: Comparing Real NPE Messages

The following program isolates each risky expression into its own method to **make the failing step clear**. Each call is caught with `catch (NullPointerException)` to display the message and continue running the remaining cases. This is a **demo/test** technique, not a recommendation to catch and ignore all NPEs in an application.

Save the entire code to **`HelpfulNpeArrayDemo.java`**:

~~~java
import java.util.function.Supplier;

public final class HelpfulNpeArrayDemo {
    static final class Inventory {
        int[] counts;

        Inventory(int[] counts) {
            this.counts = counts;
        }
    }

    private static void check(String label, Supplier<?> operation) {
        try {
            System.out.println(label + ": OK=" + operation.get());
        } catch (NullPointerException e) {
            System.out.println(label + ": " + e.getMessage());
        }
    }

    static int loadNullArray() {
        int[] values = null;
        return values[0];
    }

    static int storeNullArray() {
        int[] values = null;
        values[0] = 7;
        return 0;
    }

    static int lengthNullArray() {
        int[] values = null;
        return values.length;
    }

    static int loadNullRow() {
        int[][] grid = new int[1][];
        return grid[0][0];
    }

    static int loadNullField() {
        Inventory inventory = new Inventory(null);
        return inventory.counts[0];
    }

    static int unboxNullLocal() {
        Integer count = null;
        return count;
    }

    static int unboxNullSlot() {
        Integer[] boxed = {null};
        int result = boxed[0];
        return result;
    }

    static int loadNullWrapperArray() {
        Integer[] boxed = null;
        int result = boxed[0];
        return result;
    }

    public static void main(String[] args) {
        check("load", HelpfulNpeArrayDemo::loadNullArray);
        check("store", HelpfulNpeArrayDemo::storeNullArray);
        check("length", HelpfulNpeArrayDemo::lengthNullArray);
        check("nested", HelpfulNpeArrayDemo::loadNullRow);
        check("field", HelpfulNpeArrayDemo::loadNullField);
        check("unbox-local", HelpfulNpeArrayDemo::unboxNullLocal);
        check("unbox-slot", HelpfulNpeArrayDemo::unboxNullSlot);
        check("wrapper-array", HelpfulNpeArrayDemo::loadNullWrapperArray);

        check("null-slot-is-valid", () -> {
            String[] words = {null};
            return words[0] == null;
        });

        check("non-null-array-length", () -> new int[0].length);
    }
}
~~~

### 8.1. Compile and Run

Using **JDK 17 or later**, a HotSpot build supporting the detail option:

~~~bash
javac -g -encoding UTF-8 --release 17 HelpfulNpeArrayDemo.java
java -XX:+ShowCodeDetailsInExceptionMessages HelpfulNpeArrayDemo
~~~

The `-g` option asks `javac` to emit debug information, giving the JVM the chance to display local variable names like `values` and `count` instead of `<local1>`. `-XX:+ShowCodeDetailsInExceptionMessages` enables HotSpot's Helpful NPE mechanism so runs are reproducible.

**Verified stdout on a JDK supporting Helpful NPEs with full variable info:**

~~~text
load: Cannot load from int array because "values" is null
store: Cannot store to int array because "values" is null
length: Cannot read the array length because "values" is null
nested: Cannot load from int array because "grid[0]" is null
field: Cannot load from int array because "inventory.counts" is null
unbox-local: Cannot invoke "java.lang.Integer.intValue()" because "count" is null
unbox-slot: Cannot invoke "java.lang.Integer.intValue()" because "boxed[0]" is null
wrapper-array: Cannot load from object array because "boxed" is null
null-slot-is-valid: OK=true
non-null-array-length: OK=0
~~~

**Reproducibility note:** That is the actual stdout from compiling and running the program. On another JVM or build setup, the details in `e.getMessage()` may differ. Without `-g`, instead of `values` you might see a local slot symbol; if the feature is disabled or metadata is absent, `getMessage()` may even return `null`. This **does not change the error type or language semantics**.

### 8.2. Explaining the 10 Output Lines

1. **`load`:** `int[] values` is null; the JVM cannot read an `int` from the array.
2. **`store`:** `int[] values` is null; the JVM cannot assign `7` into an element.
3. **`length`:** there is no array to read the length of.
4. **`nested`:** `grid` exists, but `grid[0]` is null; the second-level access fails.
5. **`field`:** `inventory` exists; field `inventory.counts` is null. The message names the exact field access path.
6. **`unbox-local`:** `Integer count` is null; the compiler needs to convert it to `int`, and an operation like `intValue()` fails.
7. **`unbox-slot`:** `boxed` exists, but element `boxed[0]` is null; failure happens during unboxing.
8. **`wrapper-array`:** `boxed` itself is a null array; loading the element fails before Java can unbox.
9. **`null-slot-is-valid`:** reading a null `String[]` element **does not automatically throw an NPE** if you only compare `== null`.
10. **`non-null-array-length`:** an empty array still exists and has `length == 0`.

The three messages **`load`**, **`length`**, and **`unbox-slot`** carry distinct diagnostic meanings. Identify them before modifying code, because the fix differs for each.

## 9. Read the Stack Trace Together with the Message, Not the Message Alone

An uncaught error may be printed by the JVM in this form:

~~~text
Exception in thread "main" java.lang.NullPointerException:
    Cannot load from int array because "values" is null
    at HelpfulNpeArrayDemo.loadNullArray(HelpfulNpeArrayDemo.java:<line>)
    at HelpfulNpeArrayDemo.main(HelpfulNpeArrayDemo.java:<line>)
~~~

The snippet above is an **illustrative diagram**, not the stdout of the section 8 program (which explicitly catches NPEs). `<line>` denotes the actual line number in the file; its position depends on how the code is saved and compiled.

Read in order:
1. `NullPointerException`: exception type.
2. `Cannot load from int array`: failing operation.
3. `because "values" is null`: expression identified as null.
4. The `at Class.method(File.java:line)` line near the top of the stack trace: location where the operation executed; open the source there.
5. Frames below it: the call path leading to that code, useful for tracing back where null entered the data.

If the message points to `inventory.counts`, check **where `counts` is initialized/updated**. If it points to `grid[0]`, check **where row 0 is created and populated**. If it points to `boxed[0]` at `intValue()`, check **element 0 itself** and the business requirements around null.

### 9.1. Variable Names in the Message May Differ

Helpful NPEs rely on available bytecode and metadata. Build options such as `-g`/`-g:none`, bytecode transformations, different compilers, different JVMs, or complex expression layouts can affect **displayed names**. If local names are unknown, the message may use symbols like `<local1>` or `<parameter1>`.

**Do not parse `getMessage()` contents to drive business control flow.** It exists for humans and diagnostic tools, not as a stable protocol. For application logic, validate data and use clear exception types / API contracts.

### 9.2. JVM-Generated NPEs vs. Code-Thrown NPEs Differ

~~~java
int[] data = null;
// int x = data.length; // JVM-generated NPE when executing arraylength.

throw new NullPointerException("data must not be null");
~~~

These two lines are **standalone illustrations**; the array access is commented out and the `throw` line only runs when placed inside a method. With `throw new NullPointerException("data must not be null")`, the developer-specified message is `data must not be null`. Do not expect the JVM to prepend `Cannot read the array length` to an exception explicitly thrown this way.

`Objects.requireNonNull(data, "data")` also throws an NPE with the passed-in message. This is an **input contract violation check**, not the same category as bytecode dereference diagnostics.

## 10. How to Prevent Errors by Root Cause

### 10.1. If the Array Must Not Be Null: Reject at the Boundary

~~~java
import java.util.Objects;

static int first(int[] values) {
    Objects.requireNonNull(values, "values");
    if (values.length == 0) {
        throw new IllegalArgumentException("values must not be empty");
    }
    return values[0];
}
~~~

This is an **illustrative method** to place inside a class. It cleanly separates two conditions:
- `values == null`: violates the contract; `Objects.requireNonNull` fails early with message `values`.
- `values.length == 0`: the array exists but has no element 0; reports a clear business error instead of letting `ArrayIndexOutOfBoundsException` occur later.

This improves diagnostics because the error happens **close to the data-receiving boundary**, rather than after many computations.

### 10.2. If Null Is a Valid State: Define a Clear Default

~~~java
static int sizeOrZero(int[] values) {
    return values == null ? 0 : values.length;
}
~~~

This design is only valid **when null truly means "no elements"**. If null means "data failed to load", returning `0` will **hide the bug**; fail fast or use a clearer state representation instead.

An empty array `new int[0]` can often represent "no elements" without needing null. However, do not automatically convert every null to an empty array when the application contract distinguishes the two states.

### 10.3. For Multidimensional Arrays: Initialize Each Row or Check for Null Rows

~~~java
int[][] grid = new int[2][];
grid[0] = new int[]{1, 2};
grid[1] = new int[0];
System.out.println(grid[0][0]);   // 1
System.out.println(grid[1].length); // 0
~~~

The outer array is not enough; each row must be initialized if code will access that row as an array. For data with optional rows, check `grid[row] != null` before using `grid[row][col]` or `grid[row].length`.

### 10.4. For Wrappers and Unboxing: Define a Null Policy

~~~java
Integer count = null;
int safeCount = count == null ? 0 : count.intValue();
~~~

This is only correct when `0` is an **acceptable default value**. You can write `Objects.requireNonNullElse(count, 0)` to select a default wrapper and then unbox, though you must still check whether `0` matches the data semantics.

If null is an error, detect it at the source:

~~~java
Integer count = null;
// int exact = Objects.requireNonNull(count, "count"); // NPE with clear context.
~~~

These snippets are **illustrative code**; import `java.util.Objects` for the second example.

### 10.5. For `Integer[]`: Check Both the Array and Elements

~~~java
import java.util.Objects;

static int sum(Integer[] values) {
    Objects.requireNonNull(values, "values");
    int total = 0;
    for (int i = 0; i < values.length; i++) {
        Integer element = Objects.requireNonNull(
                values[i], "values[" + i + "]"
        );
        total = Math.addExact(total, element);
    }
    return total;
}
~~~

This is an **illustrative method** inside a class. It distinguishes:
1. `values` itself is null: `Objects.requireNonNull(values, "values")` reports immediately.
2. Some `values[i]` is null: the message names the exact index, e.g., `values[3]`.
3. All elements are valid: `Math.addExact` sums the values and throws `ArithmeticException` on `int` overflow, avoiding silent wrong results.

With an `int[]` array, elements cannot be null, so no separate `Integer` check is needed.

### 10.6. Do Not Catch an NPE and Continue with Unverified Data

~~~java
// Not a good fix:
try {
    useData();
} catch (NullPointerException ignored) {
    // Silently ignores the error; data remains invalid.
}
~~~

This is **illustrative code** and `useData()` represents an application method. Swallowing an NPE can hide bugs or leave execution continuing in an inconsistent state. The proper approach is normally to **define the null data contract**, validate at the right boundary, and fix where the data is created/assigned. The demo in section 8 catches NPEs solely to compare messages for learning purposes.

## 11. Comparing Closely Related Error Types

| Expression and State | Error Type / Result | Correct Diagnosis |
| --- | --- | --- |
| `int[] a = null; a[0]` | NPE | Array is null, cannot read element |
| `int[] a = null; a[0] = 1` | NPE | Array is null, cannot write element |
| `int[] a = null; a.length` | NPE | Array is null, cannot read length |
| `int[] a = new int[0]; a.length` | `0` | Empty but valid array |
| `int[] a = new int[0]; a[0]` | `ArrayIndexOutOfBoundsException` | Index out of range |
| `int[] a = new int[1]; a[0]` | `0` | Primitive element has default value |
| `Integer[] a = {null}; Integer x = a[0]` | `x == null` | Not unboxed yet, only copying reference |
| `Integer[] a = {null}; int x = a[0]` | NPE during unboxing | Array exists, but element is null |
| `Integer[] a = null; int x = a[0]` | NPE during array read | Array is null, cannot reach unboxing |
| `int[][] a = new int[1][]; a[0][0]` | NPE | Sub-array at index 0 is null |

You must distinguish all three operations even when they appear on **a single source line**. For instance, `int x = boxed[i]` has at least two steps: **reading the array element** and then **unboxing the element**. Helpful NPE indicates which step failed.

## 12. Self-Check Exercises

### Exercise 1 — Reading an Array Element

~~~java
int[] values = null;
// int x = values[2];
~~~

**Question:** What error occurs if the access line is uncommented? Is it `ArrayIndexOutOfBoundsException`?

**Answer:** `NullPointerException`, because the array reference `values` is null; the JVM cannot read an element. With Helpful NPE, the action part may be `Cannot load from int array`. Index 2 does not overcome a null array.

### Exercise 2 — Array Length

~~~java
int[] a = new int[0];
int[] b = null;
System.out.println(a.length);
// System.out.println(b.length);
~~~

**Question:** Which line works and which fails when uncommented?

**Answer:** `a.length` returns `0`; `b.length` throws an NPE with action `Cannot read the array length`. An empty array and a null array are different.

### Exercise 3 — Null in a Multidimensional Array

~~~java
int[][] matrix = new int[2][];
matrix[0] = new int[]{3};
// int x = matrix[1][0];
~~~

**Question:** Which expression is null when uncommented? What should be fixed if a valid empty row is desired?

**Answer:** `matrix[1]` is null, not `matrix`. You can assign `matrix[1] = new int[0]` so the row exists but is empty; afterwards **do not read `[0]`** without checking `length > 0`.

### Exercise 4 — Element Unboxing

~~~java
Integer[] scores = {8, null};
// int score = scores[1];
~~~

**Question:** Is the array null or is the element null? What will the message say?

**Answer:** The `scores` array is non-null, but `scores[1]` is null. Assigning to `int` requires unboxing, so the NPE may say `Cannot invoke "java.lang.Integer.intValue()" because "scores[1]" is null`.

### Exercise 5 — Distinguishing Before vs. After Unboxing

~~~java
Integer[] values = null;
// int x = values[0];
~~~

**Question:** Why does the message not need to mention `Integer.intValue()`?

**Answer:** The JVM must read the element from the reference array **before** unboxing. `values` itself is already null, so the failure happens at `Cannot load from object array`. There is no element yet to convert.

### Exercise 6 — Designing a Safe Reader Function

**Requirement:** Write a method `int firstOrDefault(Integer[] input, int defaultValue)` with the policy:
- If the array is null or empty: return `defaultValue`.
- If the first element is null: also return `defaultValue`.
- If a value is present: return that value.

**Reference answer:**

~~~java
static int firstOrDefault(Integer[] input, int defaultValue) {
    if (input == null || input.length == 0) {
        return defaultValue;
    }
    Integer first = input[0];
    return first == null ? defaultValue : first.intValue();
}
~~~

Here `||` uses **short-circuiting**: if `input == null`, Java does not evaluate `input.length` on the right-hand side. Only after confirming the array exists and is non-empty do we read `input[0]`, then check for null before unboxing. Only apply this default policy when it truly matches business rules.

## 13. Quick Practical Diagnostic Workflow

When encountering an NPE involving arrays or wrappers, proceed in order:

1. **Read the operation type in the message**: `load/store from ... array`, `read the array length`, or `invoke ... intValue()`.
2. **Read the expression after `because`**. Distinguish `arr`, `arr[0]`, `grid[0]`, and `object.field`.
3. **Open the source line in the stack trace**; if multiple operations sit on one line, split them into intermediate variables to pinpoint the failing step.
4. **Determine the data state**: null array, empty array, null sub-array, or null wrapper? Do not apply the same fix to all cases.
5. **Trace back where the data was created or assigned**: constructor, database result, request mapper, deserialization, API return value, or update path.
6. **Decide the null contract**: reject via validation, substitute an intentional default, or represent absence with a suitable type.
7. **Write regression tests** for null array, empty array, invalid index, null wrapper element, multidimensional arrays, and valid cases.
8. **Do not rely on NPE strings for business logic**; the message is for diagnostics only and may vary by JVM.

## 14. Summary

- `arr[i]` when **`arr == null`** → NPE typically starting with `Cannot load/store from ... array`.
- `arr.length` when **`arr == null`** → NPE with `Cannot read the array length`. An empty array has `length == 0`, completely different from null.
- Null `Integer`/`Boolean`/`Long` during **unboxing** → NPE with a message calling a conversion method such as `Integer.intValue()`.
- `Integer[]` can exist while **an element inside it is null**; reading the reference is valid, and failure only occurs upon unboxing or dereferencing.
- `int[][]` can have a **null row** even though the outer array exists; a message like `grid[0]` pinpoints the exact level.
- Helpful NPEs appeared in **Java 14** and have been enabled by default in HotSpot since **Java 15**; messages may vary by JVM and metadata. Verified examples use Java 17.
- The long-term solution is **clear data contracts, early validation, null checks at the right level, and tests**, not catching and ignoring NPEs.

**Official references:**
- [OpenJDK JEP 358 — Helpful NullPointerExceptions](https://openjdk.org/jeps/358): principles for generating messages from bytecode operations and null expressions.
- [Java SE 17 — `NullPointerException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NullPointerException.html): cases throwing NPE and the non-guaranteed nature of `getMessage()`.
- [Java SE 17 JLS — `5.1.8 Unboxing Conversion`](https://docs.oracle.com/en/java/javase/specs/jls/se17/html/jls-5.html#jls-5.1.8): unboxing a null reference throws an NPE.
- [Java SE 17 JLS — `15.10.4 Run-Time Evaluation of Array Access Expressions`](https://docs.oracle.com/en/java/javase/specs/jls/se17/html/jls-15.html#jls-15.10.4): evaluating array element access, null check, and index check.
- [Java SE 17 JLS — `10.7 Array Members`](https://docs.oracle.com/en/java/javase/specs/jls/se17/html/jls-10.html#jls-10.7): the `length` field of arrays and characteristics of Java arrays.