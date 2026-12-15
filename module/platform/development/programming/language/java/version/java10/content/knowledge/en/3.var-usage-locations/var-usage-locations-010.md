# Restriction on Array Brackets After the Variable Name When Using `var` (Java 10+)

## 1. Rule to Remember

When declaring a local variable using `var`, **you must not place square brackets `[]` directly after the variable name**, even if the initializer expression creates a valid array. This is a **compile-time** check in Java, enforced since Java 10 and still true in current Java releases.

```java
var numbers = new int[3];              // VALID: numbers has type int[]
var scores = new int[]{10, 20, 30};    // VALID: scores has type int[]
// var numbers[] = new int[3];          // WRONG: [] after variable name numbers
// var scores[][] = new int[2][3];      // WRONG: [][] after variable name scores
```

**Key point:** `var` infers the **entire array type** from the expression on the right-hand side of `=`. Thus, the variable name on the left is purely an identifier, carrying no `[]` to add array dimensions.

In the terminology of Java Language Specification (JLS) §14.4, when `LocalVariableType` is `var`, `VariableDeclaratorId` **must not contain any bracket pairs**. If you write `var a[] = ...`, the compiler reports an error even when the right-hand side is `new int[...]`.

Do not assume `var` only works for scalar values. Variables declared with `var` **can certainly have array types** such as `int[]`, `String[][]`, or `long[][][]`; the restriction applies solely to **how the declaration is written**.

## 2. Distinguishing Where `[]` Appears

There are two very different places where array brackets can appear:

1. **In an explicit type declaration**, such as `int[] a` or `String[][] names`. This is part of the Java type.
2. **In an initializer expression**, such as `new int[3]`, `new int[]{1, 2}`, or `new String[2][3]`. This creates the array-typed value for `var` to infer.

With `var`, the standard form is:

```java
var variableName = arrayCreationExpression;
```

Comparison examples:

| Declaration | Valid? | Explanation |
| --- | --- | --- |
| `int[] a = new int[3];` | Yes | Explicit declaration: `int[]` is the type. |
| `var a = new int[3];` | Yes | `var` infers `int[]` from `new int[3]`. |
| `var a = new int[]{1, 2, 3};` | Yes | `new int[]{...}` is an array creation expression of type `int[]`. |
| `var a[] = new int[3];` | **No** | `[]` appears after variable name `a`. |
| `var a[][] = new int[2][3];` | **No** | `[][]` appears after variable name `a`. |
| `var[] a = new int[3];` | **No** | `var[]` cannot be used as an explicit array type name. |
| `var a = {1, 2, 3};` | **No** | `{...}` is a shorthand array initializer requiring an explicit target type; this is a different error from `a[]`. |

Java still accepts the explicit declaration `int a[] = new int[3];`, though `int[] a` is clearer and preferred in modern Java code. `var`'s rule is stricter: even though `int a[]` is accepted, **`var a[]` is rejected**.

## 3. Proper Ways to Write 1D Arrays with `var`

### Arrays Created by Size

```java
var values = new int[4];        // static type: int[], four 0 elements
var names = new String[2];      // static type: String[], two elements initially null
var flags = new boolean[3];     // static type: boolean[], elements initially false
```

The `[4]`, `[2]`, or `[3]` specifies the element count in the `new` expression, **not brackets placed after the variable name**. Regardless of array length, the type of `values` remains `int[]`.

### Arrays Created with Elements

```java
var values = new int[]{4, 5, 6};               // int[]
var words = new String[]{"Java", "10"};        // String[]
var temperatures = new double[]{21.5, 22.0}; // double[]
```

With `var`, keep `new int[]` (or the appropriate type) before `{...}`. The shorthand form below is valid only with an explicit array type declaration:

```java
int[] values = {4, 5, 6};            // VALID: target type is int[]
var inferred = new int[]{4, 5, 6};  // VALID: expression itself has type int[]
// var wrong = {4, 5, 6};           // WRONG: no target type for {...}
```

**Two distinct errors to separate:**

- `var wrong[] = new int[]{4, 5, 6};` fails because of **`[]` after the variable name**.
- `var wrong = {4, 5, 6};` fails because a **shorthand array initializer provides no standalone type** for `var`.

Adding `[]` to the variable name will **not** fix the `{...}` initializer case.

## 4. Two-Dimensional or Multidimensional Arrays

The number of dimensions does not change the rule. Let the initializer expression supply the dimensionality, with no brackets on the variable name.

```java
var matrix = new int[2][3]; // type int[][]: two rows, three elements per row
var lines = new String[][]{
        {"A", "B"},
        {"C"}
};                             // type String[][]
var cube = new long[2][3][4]; // type long[][][]
```

The following forms are all invalid:

```java
// var matrix[][] = new int[2][3]; // WRONG: [][] after variable name
// var lines[] = new String[][]{{"A"}}; // WRONG: [] after variable name
// var[][] matrix = new int[2][3]; // WRONG: var[][] is not an explicit type
```

To observe the types through access operations:

```java
var matrix = new int[][]{{1, 2}, {3, 4}}; // int[][]
var firstRow = matrix[0];                  // int[]
var firstValue = matrix[0][0];             // int
```

The `[0]` in `matrix[0]` is an **element access expression**, completely different from `[]` placed after a variable name in a declaration. `var` does not prohibit array indexing, using `length`, modifying elements, or iterating over arrays.

For multidimensional arrays without all rows allocated yet:

```java
var partial = new int[2][];     // valid, type int[][]
partial[0] = new int[]{1, 2};   // valid
partial[1] = new int[]{3};      // valid
```

The array `partial` holds two `int[]` elements; right after `new int[2][]`, those elements are initially `null`. Each row must be created before accessing inner elements. This is standard array behavior, not a `var` exception.

## 5. Inside Loops, `var` Still Cannot Have `[]` After the Variable Name

In an enhanced `for` loop, the element type is inferred from the iterated array (or `Iterable`):

```java
var values = new int[]{1, 2, 3};
for (var value : values) {     // value has type int
    System.out.println(value);
}
```

When iterating over a 2D array, each element in the outer loop is itself an array:

```java
var grid = new int[][]{{1, 2}, {3, 4}};
for (var row : grid) {         // row has type int[]
    for (var value : row) {    // value has type int
        System.out.println(value);
    }
}
```

Do not write `for (var row[] : grid)`: brackets after the variable name remain forbidden. Also do not write `for (var[] row : grid)`, because `var[]` cannot stand in for an explicit element type. If you want to explicitly state the element type as an array, use `for (int[] row : grid)`.

Similarly, in the initialization part of a standard `for` loop:

```java
for (var i = 0; i < 3; i++) {      // valid: i has type int
    System.out.println(i);
}

// for (var a[] = new int[3]; ... ) // wrong because [] follows variable name a
```

## 6. Related Error: Cannot Declare Multiple Variables with One `var`

Even without `[]` after the names, declaring multiple variables using a single `var` is also invalid:

```java
// var first = new int[2], second = new int[3]; // WRONG: multiple declarators
```

The proper way is to split into two declarations so each variable infers from its own expression:

```java
var first = new int[2];    // int[]
var second = new int[3];   // int[]
```

If you need to declare multiple arrays with an explicit type, `int[] first = new int[2], second = new int[3];` remains valid Java syntax. However, with `var`, **each declaration may introduce only one variable, must have an initializer expression, and the variable name must not carry array brackets**.

## 7. Complete, Compilable, Runnable Example (Java 17+)

Create `VarArrayBracketDemo.java`:

```java
import java.util.Arrays;

public class VarArrayBracketDemo {
    public static void main(String[] args) {
        int[] conventional = {2, 4, 6};          // explicit type int[]
        var inferred = new int[]{2, 4, 6};       // var infers int[]
        var zeros = new int[3];                  // var infers int[]
        var grid = new String[][]{
                {"A", "B"},
                {"C"}
        };                                       // var infers String[][]
        var rows = new int[][]{{1, 2}, {3, 4}};  // var infers int[][]

        System.out.println("conventional=" + Arrays.toString(conventional));
        System.out.println("inferred=" + Arrays.toString(inferred));
        System.out.println("zerosLength=" + zeros.length);
        System.out.println("grid=" + Arrays.deepToString(grid));
        System.out.println("rows=" + rows.length
                + ", firstRow=" + Arrays.toString(rows[0]));

        int sum = 0;
        for (var value : inferred) {  // value is int
            sum += value;
        }
        System.out.println("sum=" + sum);

        for (var row : rows) {        // row is int[]
            System.out.println("row=" + Arrays.toString(row));
        }
    }
}
```

Compile and run commands:

```bash
javac VarArrayBracketDemo.java
java VarArrayBracketDemo
```

Output:

```text
conventional=[2, 4, 6]
inferred=[2, 4, 6]
zerosLength=3
grid=[[A, B], [C]]
rows=2, firstRow=[1, 2]
sum=12
row=[1, 2]
row=[3, 4]
```

In this program, `inferred` and `zeros` have the exact same `int[]` type as `conventional` even though `int[]` is not explicitly written in their declarations. `rows` has type `int[][]`; when iterating with `for (var row : rows)`, `row` has type `int[]`, without writing `[]` after the name.

## 8. Common Errors and How to Fix Them

| Wrong Syntax | Proper Fix | Reason |
| --- | --- | --- |
| `var a[] = new int[3];` | `var a = new int[3];` | Remove `[]` after the variable name; array type comes from `new`. |
| `var a[][] = new int[2][3];` | `var a = new int[2][3];` | Cannot append dimensions after the variable name. |
| `var[] a = new int[3];` | `var a = new int[3];` | `var[]` is not valid type declaration syntax. |
| `var a = {1, 2, 3};` | `var a = new int[]{1, 2, 3};` | Shorthand array initializer requires an explicit target type. |
| `for (var row[] : grid)` | `for (var row : grid)` | Element declaration must not have `[]` after the name. |
| `var a = new int[2], b = new int[3];` | Split into two `var` statements. | One `var` declaration allows only one declarator. |

If your goal is to **state the array type explicitly in source code**, use explicit declarations like `int[] values = ...` or `String[][] grid = ...`. If your goal is to **shorten the declaration via type inference**, use `var values = new int[]{...}`. Never mix explicit type declaration syntax with `var`.

## 9. Self-Check

Determine whether each declaration below is valid, and if valid, the variable's type:

```java
var a = new byte[5];
var b = new String[][]{{"x"}, {"y", "z"}};
// var c[] = new String[2];
// var d = {"x", "y"};
var e = new int[2][];
var f = e[0];
```

**Answers:**

1. `a` is valid, type `byte[]`.
2. `b` is valid, type `String[][]`.
3. `c[]` is invalid because it has `[]` after the variable name in a `var` declaration.
4. `d` is invalid because `{"x", "y"}` is a shorthand array initializer requiring a target type.
5. `e` is valid, type `int[][]`.
6. `f` is valid, type `int[]`. The initial value of `e[0]` is `null`; assigning `null` to a reference variable of type `int[]` is valid, while accessing elements of `f` before assigning an actual array will throw `NullPointerException`.

**Remember:** With `var`, the declaration form is `var name = expression;`. Single- or multidimensional arrays are valid as long as **the array type comes from the initializer expression**; brackets after the **variable name** are invalid.

## Official Sources

- [Java Language Specification (Java SE 25), §14.4 — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4), specifying a compile-time error when `VariableDeclaratorId` contains one or more bracket pairs with `var`.
- [Java Language Specification (Java SE 25), §10.2 — Array Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html#jls-10.2), on array variable types and declarations.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286), the local type inference feature introduced in Java 10.
