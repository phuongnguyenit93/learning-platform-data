# Method References: Array Constructor References in Java

An **array constructor reference** takes the form `ArrayType::new`, such as `String[]::new`, `int[]::new`, or `String[][]::new`. This syntax appeared in Java 8 and is still used in modern Java to **pass array-creation capability as a function**, rather than instantiating the array on the spot.

The most common use case is `Stream.toArray(String[]::new)`: a Stream of strings terminates by producing a properly typed `String[]`. Even though it contains `new`, `String[]::new` **does not immediately allocate an array**; it is a *method reference expression* bound to a functional interface, and the array is created when the function is invoked.

This lesson focuses on target typing mechanics, `IntFunction<T[]>`, Streams/Collections, primitive arrays, multidimensional arrays, generic types, common pitfalls, and examples compilable with Java 17+.

## 1. Syntax and Equivalence to Lambdas

The following two expressions represent the same array-creation operation:

```java
IntFunction<String[]> byLambda = length -> new String[length];
IntFunction<String[]> byReference = String[]::new;

String[] a = byLambda.apply(3);
String[] b = byReference.apply(3);
```

**Illustrative snippet**, requiring `import java.util.function.IntFunction;` and placement inside a valid method or declaration context. Both `a` and `b` are new `String[]` arrays, each of length `3` with three default `null` elements. The two calls allocate **two independent arrays**. Think of it as:

```text
String[]::new
    is behaviorally equivalent to
length -> new String[length]
```

The `::new` syntax here does not point to a constructor declared on an array class like an ordinary class. Per the Java Language Specification (JLS), the compiler uses a *notional* array-creation method compatible with the target functional interface's signature.

Unlike `new String[3]`, the method reference does not yet specify a concrete length. **The input parameter of the target function is the array length**. This array-creation method takes an `int` size and returns an array object of the type specified to the left of `::new`.

**Do not confuse with a class constructor reference:**

```java
Supplier<StringBuilder> builderFactory = StringBuilder::new;
IntFunction<String[]> arrayFactory = String[]::new;
```

These are two illustrative snippets requiring `java.util.function.Supplier` and `IntFunction`. `StringBuilder::new` can match the no-argument constructor of `StringBuilder` when the target is `Supplier`; `String[]::new` needs a size parameter when the target is `IntFunction`. Although both use method reference syntax, the kind of object created and signature inference differ.

## 2. Why Is `IntFunction<T[]>` the Natural Target Type?

The functional interface `java.util.function.IntFunction<R>` has the abstract method:

```java
R apply(int value);
```

This is an **illustrative signature**, not the entire interface definition. Setting `R = String[]`, the contract is:

```text
int (length)  ->  String[] (new array)
```

Practical examples:

```java
IntFunction<String[]> newStrings = String[]::new;
IntFunction<Integer[]> newIntegers = Integer[]::new;
IntFunction<int[]> newInts = int[]::new;

String[] names = newStrings.apply(2);
Integer[] boxedNumbers = newIntegers.apply(4);
int[] primitiveNumbers = newInts.apply(4);
```

These are **illustrative snippets** requiring `IntFunction` to be imported. All three take an `int` size yet have **different element types**:

| Reference | Suitable target | Result of `apply(3)` |
| --- | --- | --- |
| `String[]::new` | `IntFunction<String[]>` | `String[3]`, elements are `null` |
| `Integer[]::new` | `IntFunction<Integer[]>` | `Integer[3]`, elements are `null` |
| `int[]::new` | `IntFunction<int[]>` | `int[3]`, elements are `0` |
| `boolean[]::new` | `IntFunction<boolean[]>` | `boolean[3]`, elements are `false` |
| `String[][]::new` | `IntFunction<String[][]>` | `String[3][]`, three rows initially `null` |

The `int` in `IntFunction` describes the **length parameter type**, not that the array elements must be `int`. Confusing those two is a very common naming pitfall.

**Target typing is semantically required.** `String[]::new` is a *poly expression*: its type comes from assignment, parameter passing, or casting context. Thus `IntFunction<String[]> factory = String[]::new;` is valid, whereas `var factory = String[]::new;` is **not** valid because `var` provides no target type for a method reference.

## 3. Most Important Use Case: `Stream.toArray(generator)`

`Stream<T>` has two overloads to distinguish:

```java
Object[] toArray();
<A> A[] toArray(IntFunction<A[]> generator);
```

These are **abbreviated API signatures** for comparison, not standalone compilable code. With the second overload, Java can accept `String[]::new` as the generator:

```java
String[] names = Stream.of("An", "Binh", "Chi")
        .toArray(String[]::new);
```

This is an illustrative snippet requiring `import java.util.stream.Stream;`. `names` has type **`String[]` at both compile time and runtime** and holds the elements in the encounter order of this ordered Stream source.

A transformation before creating the array:

```java
String[] normalized = Stream.of("  Java ", " Lambda  ")
        .map(String::trim)
        .toArray(String[]::new);
// ["Java", "Lambda"]
```

`String[]::new` does not transform elements on its own: `map(String::trim)` does that. The generator merely creates **an empty array shell of the exact type and size requested by the Stream**; the Stream is responsible for populating the array with results.

### Why Not Simply Call `toArray()`?

```java
Object[] objects = Stream.of("A", "B").toArray();
String[] strings = Stream.of("A", "B").toArray(String[]::new);
```

Both are **valid illustrative snippets** requiring `Stream`. The no-argument `toArray()` returns `Object[]`, while `toArray(String[]::new)` returns `String[]`. You cannot write `String[] strings = stream.toArray();` because the no-arg overload's return type is `Object[]`.

Nor should you **cast** as follows:

```java
// INVALID at runtime: toArray() creates Object[], not String[].
// String[] strings = (String[]) Stream.of("A", "B").toArray();
```

This is an error example commented out so it does not run. Even when every element is a `String`, the runtime type of the **array object** is still `Object[]`. Casting to `String[]` throws `ClassCastException`. Use the overload accepting `String[]::new` to obtain an array of the right runtime type.

### Streams May Call the Generator Multiple Times

Per the contract of `Stream.toArray(IntFunction)`, the generator may be used to allocate the result array **and intermediate arrays** during partitioning or resizing. Therefore, **there is no guarantee the generator is called only once**, especially in complex execution strategies.

```java
String[] values = dataStream.toArray(String[]::new);
```

This is an **API illustration**; `dataStream` must be an already defined `Stream<String>`. Pass a simple generator without mandatory logging, business counter increments, or shared-state mutations. Do not assume the number of generator calls equals the element count.

`toArray` is a terminal operation: when invoked, the Stream runs the pipeline and collects results. For an **ordered Stream**, the output follows encounter order; this does not mean lambdas in every step of a parallel Stream run sequentially in that order.

## 4. `Collection.toArray(String[]::new)`: Same Syntax, Different Overload

Since **Java 11**, `java.util.Collection` has the overload:

```java
default <T> T[] toArray(IntFunction<T[]> generator)
```

This is an **abbreviated API signature**, not a declaration snippet to copy into a project. On JDK 17+ you can use it directly:

```java
List<String> colors = List.of("red", "blue");
String[] result = colors.toArray(String[]::new);
```

This illustrative snippet requires `import java.util.List;`. `result` is a `String[]` containing `"red"` and `"blue"`. This avoids turning the collection into a Stream.

**Distinguish when each appeared:** `Stream.toArray(IntFunction)` has existed since Java 8; `Collection.toArray(IntFunction)` was added in Java 11 and remains the modern choice. If truly targeting Java 8, collections already have the `toArray(T[] a)` overload, such as `colors.toArray(new String[0])`; on modern JDKs, `colors.toArray(String[]::new)` is very expressive.

More importantly, **do not assume `Collection.toArray(IntFunction)` calls the generator with the collection's size**. The default implementation is documented to invoke the generator with size `0` and pass that array to `toArray(T[])`. Therefore, the generator is **not** a callback for observing the actual size. Keep `String[]::new` simple; the collection method decides the appropriate allocation.

## 5. Primitive Arrays and Differences from `Stream<Integer>`

Array constructor references are not just for object arrays:

```java
IntFunction<int[]> intArrayFactory = int[]::new;
int[] values = intArrayFactory.apply(3);
// values = [0, 0, 0] (default elements)
```

This illustration requires `IntFunction`. An `int[]` stores primitive `int` values directly; `Integer[]` holds references to `Integer` wrappers. The two types are **not equivalent**.

Example when you need a primitive array from numeric data:

```java
int[] squares = IntStream.rangeClosed(1, 4)
        .map(n -> n * n)
        .toArray();
```

This illustration requires `import java.util.stream.IntStream;`. The result is an `int[]` containing `[1, 4, 9, 16]`. **You do not need** `int[]::new` here because `IntStream.toArray()` already returns a properly typed `int[]`.

When the source is `Stream<Integer>`:

```java
Integer[] boxed = Stream.of(1, 2, 3)
        .toArray(Integer[]::new);

int[] primitive = Stream.of(1, 2, 3)
        .mapToInt(Integer::intValue)
        .toArray();
```

This illustration requires `Stream`. `Stream<Integer>.toArray(Integer[]::new)` produces a wrapper array; `mapToInt` moves the numbers into an `IntStream`, and then `toArray()` produces `int[]`. `Stream<Integer>.toArray(int[]::new)` is **not a valid alternative**: generic `Stream.toArray(IntFunction<A[]>)` requires an array whose element type is a reference type compatible with `A`, whereas `int[]` has primitive elements.

**Note:** for data that may contain `null`, `mapToInt(Integer::intValue)` will fail when unboxing a `null` element. Specify filtering, rejection, or null substitution per business requirements before converting.

## 6. Multidimensional Arrays: Only One Length Parameter in the Reference

Java supports the following syntax:

```java
IntFunction<String[][]> rowSlots = String[][]::new;
String[][] rows = rowSlots.apply(2);
```

This illustration requires `IntFunction`. Equivalent to `n -> new String[n][]`: the outer array has length `2`; `rows[0]` and `rows[1]` **are both `null`**, because the inner arrays have not been allocated yet.

This **differs** from a rectangular array with both rows and columns allocated:

```java
IntFunction<String[][]> rectangular = rowCount ->
        new String[rowCount][3];

String[][] matrix = rectangular.apply(2);
// matrix has 2 rows, each with 3 String elements defaulting to null.
```

This is an illustration. `String[][]::new` accepts **one dimension size**, not two dimensions directly like `new String[rows][columns]`. When both row count and column count must vary, use a lambda or a two-parameter functional interface.

```java
@FunctionalInterface
interface IntMatrixFactory {
    int[][] create(int rows, int columns);
}

IntMatrixFactory factory = (rows, columns) ->
        new int[rows][columns];
int[][] data = factory.create(2, 3);
```

This is an **illustrative definition fragment**; place the interface and statements in valid positions within a Java file. A custom interface with two `int` parameters avoids boxing the dimensions. There is no need to force `BiFunction<Integer,Integer,int[][]>` when you want to express a primitive contract for both parameters.

## 7. Combining Array Constructor References with Generic APIs

`String[]::new` is also especially useful when writing reusable helpers:

```java
static <T> T[] collect(Stream<T> source,
                       IntFunction<T[]> generator) {
    return source.toArray(generator);
}
```

This is an **illustrative method** requiring `Stream` and `IntFunction` imports inside a class. Usage:

```java
String[] names = collect(Stream.of("An", "Binh"), String[]::new);
Integer[] counts = collect(Stream.of(2, 4, 6), Integer[]::new);
```

These call lines require the `collect` method above and `Stream` imported.

Why does the helper accept `IntFunction<T[]>` instead of writing `new T[size]` or `T[]::new` itself?

- Java uses **type erasure** for type parameter `T`; a type variable like `T` is generally not a *reifiable type*.
- The JLS requires the array type preceding `::new` to be *reifiable*. Therefore, inside an ordinary generic method, `T[]::new` is **invalid** when `T` is a type variable.
- Passing a concrete generator like `String[]::new` to the helper lets the caller supply the proper **runtime array type** information without unsafe casts.

An **invalid** example in a generic helper:

```java
// INVALID: type variable T is not reifiable to create T[] directly.
// static <T> IntFunction<T[]> makeFactory() {
//     return T[]::new;
// }
```

Require the caller to pass `IntFunction<T[]>` or an array-creation mechanism carrying full runtime type information, rather than forcing the generic type system to allocate an array whose component type is unknown at runtime.

## 8. Target Typing and Common Syntax Mistakes

### a) Cannot Assign a Method Reference to a `var` Variable Without a Target

```java
// INVALID: Java has no target type in the initializer expression.
// var factory = String[]::new;

// VALID:
IntFunction<String[]> factory = String[]::new;
```

This illustration requires `IntFunction`. A method reference has no standalone type independent of its target functional interface. When passed directly to `Stream.toArray(...)`, the compiler infers the type from the called method's parameter signature.

### b) Target Mismatches Parameter Count

```java
// INVALID: Supplier.get() has no length parameter.
// Supplier<String[]> factory = String[]::new;

// VALID: for a fixed size, use a lambda.
Supplier<String[]> emptyFactory = () -> new String[0];

// VALID: size supplied by caller.
IntFunction<String[]> sizedFactory = String[]::new;
```

This illustration requires importing `Supplier` and `IntFunction`. `String[]::new` corresponds to array creation taking exactly **one** length, which does not match `Supplier`'s zero-parameter signature.

### c) Confusing the Result Array Type

```java
// Does not compile: no-arg toArray() returns Object[].
// String[] bad = Stream.of("A").toArray();

// Valid:
String[] good = Stream.of("A").toArray(String[]::new);
```

This illustration requires `Stream`. The goal of the array constructor reference is to let the caller supply the **target array type**. If you only need `Object[]`, the no-arg `toArray()` works.

### d) Confusing Element Count with Dimensions

```java
IntFunction<int[][]> rowsOnly = int[][]::new;
int[][] a = rowsOnly.apply(3);
// a has 3 elements of type int[], initially all null.

IntFunction<int[][]> fixedColumns = n -> new int[n][2];
int[][] b = fixedColumns.apply(3);
// b has 3 rows, each containing 2 zeros.
```

This illustration requires `IntFunction`. Multidimensional arrays in Java are arrays of arrays; they are not a 2D block whose inner rows are always allocated automatically.

## 9. Runtime Array Types, Type Safety, and Error Cases

### `NegativeArraySizeException`

Because size is supplied as an `int`, a negative value causes an array allocation error:

```java
IntFunction<String[]> factory = String[]::new;
// factory.apply(-1); // Throws NegativeArraySizeException.
```

This is an illustration. If the size comes from user input, external data, or calculations that could overflow, validate it before invoking the generator. Excessively large sizes can cause `OutOfMemoryError`. Do not catch `OutOfMemoryError` as a normal conditional branch.

### `ArrayStoreException` When Element Types Do Not Match

An object array has a **runtime element type**. If code tries to store an incompatible object into that array, the JVM may throw `ArrayStoreException`. The `Stream.toArray(generator)` overload likewise only succeeds when the actual elements can be stored into the array type produced by the generator.

```java
Object[] objects = new String[1];
// objects[0] = Integer.valueOf(10); // ArrayStoreException.
```

This is an illustrative example with the failing line commented out. A `String[]` can be viewed through `Object[]` due to array covariance, yet runtime still enforces the component type. Do not try to "circumvent" generic types with casts or a generator returning the wrong array type.

### Do Not Use a Generator to Hide Side Effects

```java
// DO NOT: no guarantee this callback runs exactly once.
// stream.toArray(size -> {
//     auditLog.add("allocated " + size);
//     return new String[size];
// });

// DO: generator solely handles allocation.
String[] values = Stream.of("A", "B").toArray(String[]::new);
```

The first lines are an **anti-pattern illustration** with `stream` and `auditLog` undefined; the last line is runnable with `Stream` imported. A generator's responsibility is creating an array of the right size and type. Audits, metrics, or business logic belong in steps with clear contracts, not tied to how many times a Stream requests array creation.

### Array Constructor References Are Not Magic Optimizations

`String[]::new` and `size -> new String[size]` solve the same allocation requirement semantically. Method references mainly offer **concise syntax, direct expression of intent, and type inference**. They do not automatically reduce memory allocations or speed up code. Optimize performance only after measuring the actual workload.

## 10. Complete Program Runnable on JDK 17+

The example below covers: direct factory, `Stream.toArray`, `Collection.toArray`, primitive arrays, multidimensional arrays, and a generic helper. Each part is separated to clearly distinguish **array creation functions** from **populating elements**.

Save as **ArrayConstructorReferenceDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.IntFunction;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class ArrayConstructorReferenceDemo {

    static <T> T[] collect(Stream<T> source,
                           IntFunction<T[]> factory) {
        return source.toArray(factory);
    }

    public static void main(String[] args) {
        IntFunction<String[]> newStrings = String[]::new;
        String[] emptySlots = newStrings.apply(3);
        System.out.println("Allocated: " + emptySlots.length
                + ", first=" + emptySlots[0]);

        String[] names = Stream.of("An", "Binh", "Chi")
                .toArray(String[]::new);
        System.out.println("Stream: " + Arrays.toString(names));

        Integer[] lengths = Stream.of("Java", "Lambda")
                .map(String::length)
                .toArray(Integer[]::new);
        System.out.println("Lengths: " + Arrays.toString(lengths));

        List<String> colors = List.of("red", "blue");
        String[] colorsArray = colors.toArray(String[]::new);
        System.out.println("Collection: "
                + Arrays.toString(colorsArray));

        String[] generic = collect(Stream.of("X", "Y"),
                String[]::new);
        System.out.println("Generic: " + Arrays.toString(generic));

        IntFunction<int[]> newInts = int[]::new;
        int[] zeros = newInts.apply(2);
        System.out.println("Primitive: " + Arrays.toString(zeros));

        int[] squares = IntStream.rangeClosed(1, 4)
                .map(n -> n * n)
                .toArray();
        System.out.println("Squares: " + Arrays.toString(squares));

        IntFunction<int[][]> rowSlots = int[][]::new;
        int[][] rows = rowSlots.apply(2);
        System.out.println("Rows: " + rows.length
                + ", firstNull=" + (rows[0] == null));

        IntFunction<int[][]> fixedWidth =
                count -> new int[count][3];
        int[][] matrix = fixedWidth.apply(2);
        matrix[0][1] = 7;
        System.out.println("Matrix: " + Arrays.deepToString(matrix));
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac ArrayConstructorReferenceDemo.java
java ArrayConstructorReferenceDemo
```

**Expected output (stdout):**

```text
Allocated: 3, first=null
Stream: [An, Binh, Chi]
Lengths: [4, 6]
Collection: [red, blue]
Generic: [X, Y]
Primitive: [0, 0]
Squares: [1, 4, 9, 16]
Rows: 2, firstNull=true
Matrix: [[0, 7, 0], [0, 0, 0]]
```

**Output explanation:**

1. `newStrings.apply(3)` allocates a new array of length `3`; no strings are assigned, so the first element is `null`.
2. `Stream.of(...).toArray(String[]::new)` collects three strings in the order of the ordered Stream.
3. `map(String::length)` converts strings into `Integer` in `Stream<Integer>`, so `Integer[]::new` fits to collect `[4, 6]`.
4. `List.toArray(String[]::new)` runs on JDK 17+ since the collection overload has existed since Java 11; the result is a new `String[]`.
5. The generic helper accepts a generator from the caller, avoiding trying to create `T[]` directly.
6. `int[]::new` creates a primitive array initialized to `0`, whereas `IntStream.toArray()` directly returns an array of the computed numbers.
7. `int[][]::new` allocates only the outer array, so the first row is `null`. The lambda `count -> new int[count][3]` allocates both the outer array and row arrays of three `0`s; position `[0][1]` is then set to `7`.

## 11. Making the Right Choice in Real Code

| Scenario | Preferred form | Why |
| --- | --- | --- |
| Creating an array with caller-determined length | `IntFunction<String[]> factory = String[]::new` | Transparent `int -> String[]` contract |
| Collecting `Stream<String>` into a string array | `stream.toArray(String[]::new)` | Provides the exact runtime component type |
| Converting `List<String>` to an array on JDK 11+ | `list.toArray(String[]::new)` | No intermediate Stream needed |
| Converting `IntStream` to an int array | `intStream.toArray()` | The API already returns `int[]` |
| Converting `Stream<Integer>` to `int[]` | `stream.mapToInt(Integer::intValue).toArray()` | Unboxes into a primitive stream first |
| Creating a multidimensional array, outer array only | `int[][]::new` | Inner rows start as `null` |
| Creating a 2D array with fixed column count | `rows -> new int[rows][3]` | Lambda expresses the extra column size |
| Two dynamic dimensions | Custom functional interface or two-parameter lambda | Array constructor reference takes only one dimension |
| Generic helper needing the right array type | Accept `IntFunction<T[]>` from caller | Caller supplies the runtime array type |
| Uncertain size | Validate value before allocating the array | Avoids negative, oversized, or overflowing lengths |

**Checklist before using `ArrayType::new`:**

1. Does the target functional interface have **one `int` parameter** and return the right array type?
2. Do you need `String[]`, `Integer[]`, or `int[]`? They are not interchangeable.
3. Is the source `Stream<T>`, `Collection<T>`, or a primitive Stream? Each API has its own overload.
4. Have you specified the array type **at runtime**, without casting from `Object[]`?
5. For multidimensional arrays, do you need only the outer array or all inner rows?
6. If writing a generic method, are you passing a generator instead of attempting `new T[n]` or `T[]::new`?
7. Does the generator strictly perform allocation without hiding audits or once-only side effects?
8. Are the size and elements valid for the array being created?

### Practice Exercises

**Exercise 1.** Declare an `IntFunction<String[]>` using `String[]::new` and call `apply(4)`. What is element `[0]`? Answer: `null`, because that is the default value of reference array elements.

**Exercise 2.** Convert `Stream.of("one", "two", "three")` into a `String[]` without casting. Suggested answer: `Stream.of("one", "two", "three").toArray(String[]::new)`.

**Exercise 3.** Convert `IntStream.rangeClosed(1, 5)` to `int[]` and then to `Integer[]`. Hint: the first branch uses `toArray()`; the second creates a new Stream and calls `boxed().toArray(Integer[]::new)`, because each Stream cannot be consumed more than once.

**Exercise 4.** Predict the outcome of `IntFunction<String[][]> f = String[][]::new; String[][] a = f.apply(2);`. Why does `a[0].length` throw `NullPointerException`? Answer: both outer array elements are still `null`; assign inner arrays or use a lambda that allocates columns.

**Exercise 5.** Write a generic method `static <T> T[] collect(Stream<T> stream, IntFunction<T[]> factory)`, then use it with `String[]::new` and `Integer[]::new`. Explain why the factory cannot be replaced by `T[]::new`.

**Exercise 6.** Distinguish `Stream.toArray(String[]::new)` (since Java 8) and `Collection.toArray(String[]::new)` (since Java 11). Why must you not assume their generator callbacks always receive the final length, and why must you not use them to count processing invocations?

### Official Documentation

- [Java Language Specification — §15.13 Method Reference Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.13)
- [Java Language Specification — §15.10 Array Creation and Access](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.10)
- [Java SE 26 — IntFunction](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/IntFunction.html)
- [Java SE 26 — Stream.toArray(IntFunction)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toArray(java.util.function.IntFunction))
- [Java SE 26 — Collection.toArray(IntFunction)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html#toArray(java.util.function.IntFunction))
- [Java SE 26 — IntStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)