# Arrays Created with `new` vs. Untyped Array Initializers When Using `var`

*Java 10 topic — "`var` and expressions". The rules below belong to current Java syntax and continue to apply in Java 17+ and newer JDKs.*

## 1. Core Rule

When declaring a local variable with `var`, the Java compiler must infer a **static type** from the expression on the right-hand side of `=`. A Java array is a real type, such as `int[]`, `String[]`, or `int[][]`. Therefore, an **array creation expression using `new` with an explicit element type** can be used with `var`:

~~~java
var values = new int[]{1, 2, 3};      // Valid: values has type int[]
var buffer = new byte[16];             // Valid: buffer has type byte[]
var names = new String[]{"An", "Bình"}; // Valid: names has type String[]
~~~

In contrast, the **shorthand array initializer using only curly braces** does not carry a standalone type for `var` to infer:

~~~java
// Invalid: a bare array initializer cannot be used as the initializer for var.
var values = {1, 2, 3};
~~~

Fix it in one of two ways:

~~~java
int[] values = {1, 2, 3};           // Target type int[] is explicitly declared
var values2 = new int[]{1, 2, 3};   // Expression new int[] has type int[]
~~~

**Key point to remember:** `var` does not mean "Java guesses the array type solely from the elements inside curly braces". It is local-variable type inference based on a **typed expression**. The two array forms look similar but appear in different syntactic contexts.

## 2. Distinguishing the Three Ways to Create and Initialize Arrays

### 2.1. Sized Array Creation Expression: `new T[n]`

~~~java
var counts = new int[3];         // int[] of 3 elements, all defaulting to 0
var names = new String[2];      // String[] of 2 elements, all defaulting to null
var matrix = new int[2][4];     // int[][] of 2 rows, each with 4 int elements
~~~

The expression after `=` specifies the element type `T` and the number of dimensions; the compiler can infer the local variable's array type. With `new int[3]`, initial values are `0`; with `new String[2]`, initial references are `null`. Array dimensions and sizes are separate from `var` type inference.

### 2.2. Populated Array Creation Expression: `new T[]{...}`

~~~java
var numbers = new int[]{3, 5, 8};              // int[]
var tags = new String[]{"core", "java"};        // String[]
var points = new double[]{1.5, 2.0};           // double[]
var empty = new long[]{};                      // valid long[], length 0
var rows = new int[][]{{1, 2}, {3}};           // int[][], rows of different lengths
~~~

`new T[]{...}` **is an array creation expression**. The type `T` appears explicitly after `new`; the `[]` pair denotes one dimension and `{...}` supplies the values. Because the expression has a definite array type, `var` can infer it without writing the type on the left.

You cannot both specify a size for that dimension and provide an element list in this form:

~~~java
// Syntax error: cannot combine size and initializer as shown below.
var numbers = new int[3]{1, 2, 3};
~~~

Use `new int[3]` and assign elements afterward, or use `new int[]{1, 2, 3}`.

### 2.3. Shorthand Initializer Form: `{...}`

~~~java
int[] numbers = {3, 5, 8};                      // Valid
String[] tags = {"core", "java"};               // Valid
int[][] rows = {{1, 2}, {3}};                   // Valid
~~~

Here `{...}` is an **array initializer**, used in an array declaration context that already has an **explicit target type**. By itself, it **is not a standalone expression that can be placed arbitrarily after `=`**.

Therefore:

~~~java
// The following three lines are INTENTIONAL COMPILE-ERROR examples.
var numbers = {3, 5, 8};            // Missing target type
var tags = {"core", "java"};        // Missing target type
var rows = {{1, 2}, {3}};           // Missing target type on the outer array as well
~~~

The compiler does not turn `{...}` into `int[]`, `String[]`, or `Object[]` based solely on how the elements look. You must use `new T[]{...}` or declare the array type on the left-hand side.

## 3. Comparison Table of Valid and Invalid Syntax

| Declaration line | Valid? | Type or reason |
| --- | --- | --- |
| `int[] a = {1, 2};` | Yes | `a` is explicitly declared as `int[]` |
| `var a = new int[]{1, 2};` | Yes | Right-hand expression has type `int[]` |
| `var a = new int[2];` | Yes | Right-hand expression has type `int[]` |
| `var a = {1, 2};` | **No** | `{...}` has no standalone type for `var` |
| `var a = new int[]{};` | Yes | `int[]` array of length 0 |
| `var a = {};` | **No** | `{...}` form has no target type |
| `int[] a = {};` | Yes | Empty `int[]`, since a target type is present |
| `var a = new int[0];` | Yes | `int[]` array of length 0 |
| `var a = new int[2]{1, 2};` | **No** | Invalid array creation syntax: size combined with initializer |
| `var a = new int[];` | **No** | Missing both size and initializer |
| `var grid = new int[][]{{1, 2}, {3}};` | Yes | `grid` has type `int[][]` |
| `var grid = {{1, 2}, {3}};` | **No** | Nested array initializer still requires a target type |
| `int[][] grid = {{1, 2}, {3}};` | Yes | Has target type `int[][]` |
| `var a = new String[]{null};` | Yes | Expression has type `String[]`; elements may be `null` |
| `var a = null;` | **No** | Standalone `null` provides no type to infer |

Invalid examples serve to explain syntax/type errors and **must not** be copied together into a runnable file. Duplicate variable names in the table also represent independent alternatives.

## 4. Runnable Demonstration Program on Java 17+

The example below shows that arrays used with `var` remain ordinary Java arrays, and the `{...}` form is allowed only when an explicit declared type is present. The program compiles and runs with `javac`/`java`.

~~~java
// File: VarArrayDemo.java
import java.util.Arrays;

public class VarArrayDemo {
    public static void main(String[] args) {
        var scores = new int[]{10, 20, 30};     // int[]
        var flags = new boolean[3];            // boolean[], defaults to false
        var names = new String[]{"Lan", "Mai"}; // String[]
        var grid = new int[][]{{1, 2}, {3}};    // int[][]
        var empty = new long[]{};              // long[] of length 0

        int[] shorthand = {7, 8};              // Has explicit target type
        var equivalent = new int[]{7, 8};      // Same type and values

        System.out.println("scores = " + Arrays.toString(scores));
        System.out.println("flags = " + Arrays.toString(flags));
        System.out.println("names = " + Arrays.toString(names));
        System.out.println("grid = " + Arrays.deepToString(grid));
        System.out.println("empty length = " + empty.length);
        System.out.println("shorthand = " + Arrays.toString(shorthand));
        System.out.println("equivalent = " + Arrays.toString(equivalent));

        var alias = scores;                    // int[], same reference
        alias[0] = 99;
        System.out.println("scores after alias write = "
                + Arrays.toString(scores));
    }
}
~~~

In the directory containing `VarArrayDemo.java`:

~~~bash
javac VarArrayDemo.java
java VarArrayDemo
~~~

Exact output:

~~~text
scores = [10, 20, 30]
flags = [false, false, false]
names = [Lan, Mai]
grid = [[1, 2], [3]]
empty length = 0
shorthand = [7, 8]
equivalent = [7, 8]
scores after alias write = [99, 20, 30]
~~~

Explanation:

1. `scores`, `flags`, and `equivalent` have **static types `int[]` or `boolean[]`** respectively, fully determined at compile time. They do not change types based on element values.
2. `new boolean[3]` is given no element values, so its values default to `false`.
3. `grid` is `int[][]`. `Arrays.deepToString` formats nested arrays into a readable string; `Arrays.toString` is used for one-dimensional arrays.
4. `shorthand` and `equivalent` are both `int[]`. The difference lies in initialization/declaration syntax, not the created array structure.
5. `alias` uses `var` but does not create a copy. It points to the same `scores` array, so modifying `alias[0]` also changes `scores[0]`. `var` only infers the type; it does not alter reference semantics or array mutability.

## 5. Why Does `{...}` Lack a Type While `new T[]{...}` Has One?

To understand the syntactic boundary, separate two things:

- **Array declaration with a known type:** in `int[] a = {1, 2}`, the left-hand side `int[]` sets the target type; Java allows an *array initializer* `{1, 2}` in that exact context.
- **Type inference from an expression:** in `var a = ...`, there is no type name on the left. The right-hand side must be a suitable expression for the compiler to infer a type. `new int[]{1, 2}` satisfies this; `{1, 2}` alone does not.

The `new int[]` part **is not omitted simply because the compiler sees integers**. It supplies the element type and specifies that Java is processing an array creation expression rather than curly braces lacking type context.

In particular, curly braces are not a general "collection literal" syntax in Java. Constructs like `{1, 2}` do not automatically become `List<Integer>`, `int[]`, or a dynamic type.

### Reassigning an Already-Declared Array Variable

For an existing variable, you cannot assign a bare array initializer:

~~~java
int[] values = {1, 2};
values = new int[]{3, 4}; // Valid: array creation expression
// values = {3, 4};      // Error: cannot use an array initializer as an expression
~~~

This shows the rule does not depend specifically on `var`. The shorthand `{...}` form is valid only in allowed syntactic positions, such as an explicitly typed array declaration or nested array initializers that have a target type.

## 6. Multidimensional and Ragged Arrays

A two-dimensional array type in Java is actually an "array of arrays". For example:

~~~java
var table = new int[][]{
    {1, 2, 3},
    {4},
    {}
}; // Type int[][], three rows of lengths 3, 1, and 0
~~~

`var` infers `int[][]` from `new int[][]`. The inner `{...}` blocks receive the `int[]` element context provided by the outer array creation expression. This does **not** mean `var table = {{1, 2, 3}, {4}, {}};` is valid; removing `new int[][]` leaves the entire outer initializer without a target type.

Another array creation form is also valid:

~~~java
var rows = new int[2][]; // Type int[][]; each element is initially null
rows[0] = new int[]{5, 6};
rows[1] = new int[]{7};
~~~

`new int[2][]` creates an outer array of length 2; the two sub-arrays are created only when assigned on the following lines. Do not confuse `new int[2][]` with `new int[2][0]`: the first form has initial sub-array elements set to `null`; the second pre-creates two sub-arrays of length 0.

### Cannot Infer the Types of Everything Inside Curly Braces

~~~java
// INVALID: missing type for the outer array initializer.
var ragged = {{1, 2}, {3}};

// VALID: outer type and dimensions are explicitly stated.
var raggedArray = new int[][]{{1, 2}, {3}};

// VALID: target type is explicitly declared.
int[][] declaredArray = {{1, 2}, {3}};
~~~

Rows do not all need the same length when using `int[][]`. However, every non-null element of `int[][]` must be an `int[]`, matching the declared array type.

## 7. When an Array Is Produced by Another Expression

`var` does not require `new` on the right-hand side. The actual requirement is that **the initializer expression has a definite type**:

~~~java
import java.util.Arrays;

class ArrayFromExpression {
    static int[] create() {
        return new int[]{2, 4, 6};
    }

    static void demo() {
        var fromMethod = create();              // int[]
        var copied = Arrays.copyOf(fromMethod, 2); // int[]
        var first = fromMethod[0];              // int, not int[]
        var size = fromMethod.length;           // int
        var same = fromMethod;                  // int[], same array
    }
}
~~~

The compiler infers `fromMethod` from the signature of `create()`, `copied` from the return type of `Arrays.copyOf`, `first` from array element access, and `size` from the `length` property. That is, **the type depends on the expression being evaluated**, not merely on an array appearing somewhere in the code.

A conditional expression with two compatible branches can also yield an array type:

~~~java
boolean pickFirst = true;
var selected = pickFirst ? new int[]{1, 2} : new int[]{3}; // int[]
~~~

Conversely, `{1, 2}` and `{3}` cannot be used as standalone expressions in a similar position.

## 8. `null` and Empty Arrays

`null` by itself does not give `var` a usable type to infer:

~~~java
// Error: var unknown = null;

// Valid and clearer when the goal is an initially null array reference:
String[] unknown = null;

// Syntactically valid because the cast expression has type String[],
// but usually less readable if the goal is simply declaring an array:
var casted = (String[]) null;
~~~

In normal cases, write `String[] unknown = null;` or create an actual array if requirements allow. Adding a cast just to make `var` accept `null` rarely improves code readability.

An empty array is **not equivalent** to a `null` reference:

~~~java
var emptyByInitializer = new int[]{}; // int[] of length 0, not null
var emptyBySize = new int[0];         // int[] of length 0, not null
~~~

Both create an array object with `length == 0`. The array still has type `int[]`; only the element count is 0. Thus, even with no elements to "guess" from, `var` still works with `new int[]{}` because the type is written in the array creation expression.

## 9. Specific Rules for `var` in Local Declarations

Beyond requiring a typed expression on the right-hand side, local declarations with `var` have related restrictions:

~~~java
// Error: var data;                        // Missing initializer
// Error: var data = null;                 // Cannot infer type from null alone
// Error: var a = new int[2], b = new int[3]; // var cannot declare multiple variables at once
// Error: var[] data = new int[2];         // Cannot place [] on the var side

var a = new int[2];  // Valid: a has type int[]
var b = new int[3];  // Valid: each var declaration declares a single variable
~~~

If you need a class field, method parameter, or return type, you must write the array type name explicitly:

~~~java
class ArrayHolder {
    private int[] data = {1, 2};       // Field: use int[]

    int[] values() {                   // Return type: use int[]
        return data.clone();
    }

    void update(int[] incoming) {      // Parameter: use int[]
        data = incoming.clone();
    }
}
~~~

Do not replace `int[]` in those three positions with `var`. `var` was designed for **local variables**; declaration position remains decisive. This applies today and does not depend on whether array elements are primitives or references.

## 10. Common Errors and How to Diagnose Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| Writing `var x = {1, 2};` | `{...}` is not a standalone typed expression | `var x = new int[]{1, 2};` or `int[] x = {1, 2};` |
| Writing `var x = {};` | No target type for the empty array | `var x = new int[]{};` or `int[] x = {};` |
| Writing `var grid = {{1}, {2}};` | Missing outer type and array dimensions | `var grid = new int[][]{{1}, {2}};` |
| Writing `var x = new int[2]{1, 2};` | Mixing two incompatible array creation forms | `new int[2]` or `new int[]{1, 2}` |
| Writing `var x = new int[];` | Neither size nor initializer provided | `new int[0]` or `new int[]{}` |
| Writing `var x = null;` | Not enough type information to infer | Write `int[] x = null;` when genuinely needed |
| Thinking `var` turns an array into `Object[]` | Confusing type inference with dynamic typing | Inspect the actual expression type, e.g., `int[]` |
| Thinking `var alias = array;` copies the array | `var` does not copy objects | Use `array.clone()` or `Arrays.copyOf` if a copy is needed |
| Thinking `var` itself allocates the array | `var` only determines variable type; `new`/methods create arrays | Keep declaration, expression, and allocation distinct |

Read the **error location** reported by `javac` carefully and inspect the exact declaration snippet. Exact error wording may vary across compiler versions; rely on the grammar and typing rules above to fix it.

## 11. Self-Check Exercises

**Exercise 1.** Which lines are valid?

~~~java
// Evaluate each line independently:
var a = {10, 20};
var b = new int[]{10, 20};
var c = new int[2];
int[] d = {10, 20};
~~~

**Answer:** `b`, `c`, and `d` are valid and are all `int[]` arrays. `a` is invalid because a shorthand initializer provides no type for `var`.

**Exercise 2.** What does `var names = new String[2];` produce?

**Answer:** `names` has type `String[]`, length 2, with both elements initialized by default to `null`. No empty strings `""` are created automatically.

**Exercise 3.** Is `var grid = new int[][]{{1, 2}, {3}};` valid, and what is the type of `grid[1]`?

**Answer:** Valid. `grid` has type `int[][]`; `grid[1]` has type `int[]` and contains one element with value 3.

**Exercise 4.** Is replacing `int[] values = {};` with `var values = {};` valid?

**Answer:** No. Although both write `{}`, the second lacks a target type. You must write `var values = new int[]{};` or keep `int[] values = {};`.

**Exercise 5.** What does the following print?

~~~java
int[] original = {1, 2};
var alias = original;
alias[0] = 9;
System.out.println(original[0]);
~~~

**Answer:** Prints `9`, because `alias` and `original` reference the same array. `var` does not cause Java to copy elements.

**Exercise 6.** Why is `var empty = new String[]{};` valid even with no elements to infer from?

**Answer:** Because the type of the **array creation expression** is already explicitly written as `String[]`. `var` infers from the expression's type, not from the count or class of elements inside curly braces.

## 12. Official References

- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): scope of `var` since Java 10; excludes bare `{...}` array initializers as initializer expressions for type inference.
- [Java Language Specification — Arrays, §10.6 Array Initializers](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html#jls-10.6): syntax and type context of `{...}`.
- [Java Language Specification — Array Creation Expressions, §15.10](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.10): `new T[n]` and `new T[]{...}` expressions.
- [Java Language Specification — Local Variable Declarations, §14.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): rules for local declarations with `var`.
- [dev.java — Local Variable Type Inference](https://dev.java/learn/language-basics/using-var/): current Java guide on limits and usage of `var`.
- [Java SE API — `java.util.Arrays`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html): official documentation for `toString`, `deepToString`, and `copyOf` demonstrated here.

**Takeaway:** When `var` precedes an array local variable, use a **typed array expression** such as `new int[]{...}`, `new int[n]`, or a method call returning `int[]`. A bare `{...}` works only when **the declaration context already states the array type**; it is insufficient as a direct initializer for `var`.
