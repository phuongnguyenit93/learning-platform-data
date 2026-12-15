# Array Runtime Types and ArrayStoreException in Java

## 1. Core Problem: A Variable's Declared Type Does Not Replace the Array's Actual Type

An array reference variable can be declared with a broader type than the actual array object. However, **the element type of an array object is determined at array creation time and retained by the JVM at runtime**.

Example:

```java
String[] names = {"Java", "JVM"};
Object[] values = names;

values[0] = "Java 11";        // Valid: String value
// values[1] = Integer.valueOf(42); // Compiles, but throws ArrayStoreException at runtime
```

Here there are two distinct layers of information:

| Component | Type | Role |
| --- | --- | --- |
| Variable `names` | `String[]` (static type) | Compiler only allows writing `String`-compatible values |
| Variable `values` | `Object[]` (static type) | Compiler allows writing `Object` references and subtypes |
| The object both variables reference | **`String[]` (runtime type)** | JVM only accepts `String`-compatible values when storing into slots |

**Assigning `values = names` does not turn the `String[]` object into an `Object[]`.** Both variables point to the same array object; viewing it through an `Object[]` variable does not remove the runtime constraint of the `String[]` array.

`ArrayStoreException` protects that consistency. It is a `RuntimeException` (unchecked exception) thrown when an operation attempts to store a value incompatible with the array's **actual element type**.

These rules continue to apply in Java 11 and current Java versions; they do not depend on a legacy version-specific feature.

## 2. Why Can Code That Compiles Still Fail at Runtime?

### 2.1. Reference Array Covariance

In Java, if `String` is a subtype of `Object`, then `String[]` is also a subtype of `Object[]`. Similarly:

```java
Integer[] integers = {1, 2};
Number[] numbers = integers;  // Valid because Integer[] is a subtype of Number[]
```

This rule is called **array covariance**. It applies to arrays of reference types, allowing a subtype array to be used where a supertype array is expected.

Important point: **covariance does not mean any supertype object can be added to a subtype array**. Example:

```java
Number[] numbers = new Integer[2];

numbers[0] = Integer.valueOf(10);  // Valid
numbers[1] = Double.valueOf(2.5);  // Throws ArrayStoreException at runtime
```

The compiler sees `numbers` as `Number[]`, so it permits a `Double` object because `Double` extends `Number`. The JVM sees the actual object is `Integer[]`, so it refuses to store `Double`. Without this JVM check, reading through the original `Integer[]` reference could receive a non-`Integer` element, breaking type safety.

The check flow can be visualized as:

```text
Number[] numbers = new Integer[2]
          |
          | static type: Number[]
          v
numbers[1] = Double.valueOf(2.5)
          |
          | compiler: Double matches Number -> accepted
          v
JVM checks array object: Integer[]
          |
          | Double cannot be stored in an Integer component
          v
ArrayStoreException
```

### 2.2. Type Checking When Assigning an Element

According to the Java Language Specification §10.5, for an array whose elements are of a **reference type**, every write to an element must ensure the assigned value is compatible with the component type of the **runtime array object**.

The cases:

- Value is an instance compatible with the runtime element type → write succeeds.
- Value is an incompatible instance → `ArrayStoreException`.
- Value is `null` → valid for any reference-type array, since `null` is assignable to any reference type.
- Expression was already rejected at compile time because it did not match the variable's type → no valid program exists to run, and no `ArrayStoreException` arises from that line.

Example clearly distinguishing **compile-time error** and **runtime error**:

```java
String[] a = new String[1];
// a[0] = Integer.valueOf(1); // COMPILE ERROR: Integer cannot be assigned to String

Object[] b = a;                // Valid: covariance
// b[0] = Integer.valueOf(1); // COMPILES, runtime throws ArrayStoreException

b[0] = "text";                 // Valid at both compile time and runtime
b[0] = null;                   // Valid for String[]
```

The failing lines are commented out so the snippet still compiles if run. When you want to intentionally reproduce the exception, uncomment the line labeled runtime (and keep `try/catch` if used in an exercise).

## 3. Distinguishing Static Type and Runtime Type in Code

An array is a Java object, so you can inspect its runtime class and component type:

```java
String[] strings = new String[2];
Object[] objects = strings;

System.out.println(objects.getClass().getTypeName());
System.out.println(objects.getClass().getComponentType().getTypeName());
System.out.println(objects instanceof String[]);
```

Output:

```text
java.lang.String[]
java.lang.String
true
```

`getClass()` reflects the class of the **actual object**, not the type of the `objects` variable. `getComponentType()` returns a `Class<?>` representing the runtime component type; `getTypeName()` displays a readable name.

The following cases can be deduced:

| Initialization | Static Type of Variable | Runtime Type of Array | Accepts `Double` on Element Assignment? |
| --- | --- | --- | --- |
| `Object[] a = new Object[2]` | `Object[]` | `Object[]` | Yes |
| `Object[] a = new String[2]` | `Object[]` | `String[]` | No |
| `Number[] a = new Number[2]` | `Number[]` | `Number[]` | Yes |
| `Number[] a = new Integer[2]` | `Number[]` | `Integer[]` | No |

**Do not infer the runtime type from the current contents.** An `Object[]` containing only strings is still an `Object[]`; a `String[]` currently full of `null` is still a `String[]`. The kind of array object is decided when creating the object with `new String[...]`, `new Object[...]`, or array-creating APIs.

## 4. Three Easily Confused Scenarios: ArrayStoreException, ClassCastException, Compile Error

### Scenario A: Compiles, Writes Incompatible Runtime Type

```java
String[] strings = {"A", "B"};
Object[] objects = strings;

try {
    objects[0] = Integer.valueOf(7);
} catch (ArrayStoreException e) {
    System.out.println("Wrong element type");
}
```

Output:

```text
Wrong element type
```

Because the actual object is `String[]`, the `Integer` value is not stored. The failed line does not alter the previous value at `objects[0]`.

### Scenario B: Casting the Whole Array Object to the Wrong Type

```java
Object[] objects = {"A", "B"};  // Runtime object is Object[]

try {
    String[] strings = (String[]) objects;
} catch (ClassCastException e) {
    System.out.println("Wrong array type");
}
```

Output:

```text
Wrong array type
```

Even though all current elements are `String`, the actual array object is `Object[]`, not `String[]`. Casting **the entire array** does not convert individual elements and does not create a `String[]` array.

Conversely:

```java
Object[] objects = new String[]{"A", "B"};
String[] strings = (String[]) objects;  // Valid: actual runtime type is String[]
```

### Scenario C: Writing Incompatible Type per Declared Type

```java
String[] strings = new String[2];
// strings[0] = Integer.valueOf(7); // Does not compile
```

The compiler rejects the assignment because `Integer` is incompatible with `String`. This compile-time error differs from `ArrayStoreException` because the JVM never gets to execute it.

### Quick Comparison Table

| Phenomenon | Condition | When |
| --- | --- | --- |
| Compile-time type error | Value is incompatible with the **element type of the array expression at compile time** | Before running |
| `ArrayStoreException` | Write/copy operation attempts to store an element incompatible with the **runtime array element type** | At runtime |
| `ClassCastException` | Casting an array reference to an incompatible runtime type | At runtime |
| `ArrayIndexOutOfBoundsException` | Accessing an element with an index outside `0..length - 1` | At runtime |
| `NullPointerException` | Accessing an element through a `null` array reference | At runtime |

Do not handle all errors with `catch (RuntimeException)` or assume the exceptions above are equivalent; they indicate different root causes.

## 5. Arrays.copyOf(): Copying Does Not Automatically Change Runtime Array Type

A common mistake is believing that assigning the result of `Arrays.copyOf` to a `Number[]` variable creates a runtime `Number[]` array. With the two-argument overload `Arrays.copyOf(T[] original, int newLength)`, **the copy's object class is the exact same runtime type as the original array**, even if the receiving variable has a broader type.

```java
import java.util.Arrays;

Integer[] original = {1, 2};
Number[] copy = Arrays.copyOf(original, 3);

System.out.println(copy.getClass().getTypeName()); // java.lang.Integer[]
// copy[2] = Double.valueOf(3.5); // Runtime: ArrayStoreException
```

This is another case where the two type layers differ: `copy` has static type `Number[]`, but the new copy has runtime type `Integer[]`.

When you genuinely want a runtime `Number[]` array capable of holding both `Integer` and `Double`, use the overload accepting `Class<? extends T[]> newType`:

```java
import java.util.Arrays;

Integer[] original = {1, 2};
Number[] widened = Arrays.copyOf(original, 3, Number[].class);

widened[2] = Double.valueOf(3.5);

System.out.println(widened.getClass().getTypeName());
System.out.println(Arrays.toString(widened));
```

Output:

```text
java.lang.Number[]
[1, 2, 3.5]
```

Notes:

- `Arrays.copyOf(original, newLength)` preserves the **runtime class** of the original array.
- `Arrays.copyOf(original, newLength, newType)` creates an array of the exact `newType`.
- If an original element cannot be stored in the requested destination array type, the `newType` overload can throw `ArrayStoreException`.
- Increasing the length of a reference array fills the new slots with `null`; it does not automatically instantiate element objects.

**Changing a variable's static type does not widen the actual array's type**. To change the runtime type, you must actually allocate an array of the right type and copy compatible elements.

## 6. System.arraycopy(): Can Fail After Copying Partially

`System.arraycopy(src, srcPos, dest, destPos, length)` copies between two arrays. For reference-type arrays, each source element must be compatible with the runtime element type of the destination array.

Example:

```java
import java.util.Arrays;

Object[] source = {"first", 17, "third"};
String[] destination = {"old0", "old1", "old2"};

try {
    System.arraycopy(source, 0, destination, 0, 3);
} catch (ArrayStoreException e) {
    System.out.println("Copy failed");
}

System.out.println(Arrays.toString(destination));
```

Output:

```text
Copy failed
[first, old1, old2]
```

What happened:

1. `source[0]` is the string `"first"`, stored validly into `destination[0]`.
2. `source[1]` is an `Integer`, incompatible with the runtime `String[]` array.
3. `ArrayStoreException` occurs; the first element **has already been copied**, while subsequent elements are not copied.

The standard `System.arraycopy` documentation explicitly notes that **partial copying** can occur on an element-incompatibility error between two reference arrays. Therefore, do not assume this operation is atomic (*all-or-nothing*).

Distinguish this from input validation errors: two primitive arrays of different types, or one primitive array and one reference array, trigger `ArrayStoreException` by array-type rules **without copying any elements**. Bad index/length arguments can cause `IndexOutOfBoundsException`, also without copying elements. Specific conditions are defined in the Javadoc of `System.arraycopy`.

### Other APIs Also Encounter Runtime Type Checks

`Arrays.fill(Object[] a, Object value)` can throw `ArrayStoreException` if `a` is actually a narrower subtype array:

```java
import java.util.Arrays;

Object[] view = new String[2];

Arrays.fill(view, "ok");            // Valid
// Arrays.fill(view, Integer.valueOf(5)); // Runtime: ArrayStoreException
```

Similarly, APIs that copy or write data into arrays can fail if the actual element type of the destination array is incompatible. Merely having an `Object[]` variable type does not guarantee accepting every kind of object.

## 7. Primitive Arrays Do Not Behave Like Reference Arrays

Reference array covariance **does not arbitrarily extend to primitive types**.

```java
int[] numbers = {1, 2};
Object asObject = numbers;        // Valid: arrays are Java objects

// Object[] asObjects = numbers; // Does not compile: int[] is not Object[]
// long[] longs = numbers;       // Does not compile: int[] is not long[]
```

Additional runtime check:

```java
Object value = new int[]{1, 2};

System.out.println(value instanceof Object[]); // false
System.out.println(value.getClass().getComponentType().getTypeName()); // int
```

In `int[]`, the elements are `int` values. This array is not an `Object[]` containing boxed `Integer` instances. If you need a reference array capable of holding `null` and working with `Number`, explicitly use `Integer[]` or `Number[]` and understand boxing/unboxing rules.

`System.arraycopy` also requires primitive arrays to have matching primitive component types. There is no automatic conversion from `int[]` to `long[]` via `System.arraycopy`.

## 8. Multidimensional Arrays: Each Array Level Is an Object with Its Own Runtime Type

Multidimensional arrays in Java are **arrays of arrays**. Due to covariance, an `Object[][]` reference can point to a `String[][]` object, but the elements at the outer level must be `String[]` arrays.

```java
Object[][] matrix = new String[1][2];

matrix[0] = new String[]{"A", "B"}; // Valid
// matrix[0] = new Object[]{"A", "B"}; // Runtime: ArrayStoreException

Object[] row = matrix[0];
row[0] = "updated";               // Valid
// row[1] = Integer.valueOf(10);  // Runtime: ArrayStoreException
```

In `matrix[0] = ...`, the JVM checks that the runtime component of the **outer array** is `String[]`. In `row[1] = ...`, the JVM checks that the runtime component of the **inner array** is `String`.

This explains why array type errors can still appear at multiple levels when working with tables, matrices, or nested data. `Object[][]` is only the reference type used to view the array; it does not erase the runtime type at each level.

## 9. Relationship to Generics and Choosing Safe Data Structures

### 9.1. Array Covariance vs. Generics Invariance

Comparison example:

```java
import java.util.ArrayList;
import java.util.List;

Number[] array = new Integer[2]; // Valid: array covariance

// List<Number> list = new ArrayList<Integer>();
// Does not compile: List<Integer> is not a subtype of List<Number>
```

`List<Integer>` and `List<Number>` are two *invariant* generic types. The compiler disallows directly assigning a narrower-element list to a broader-element list, preventing a whole class of type errors at compile time.

If business logic needs to hold multiple subclasses of `Number`, construct the appropriate container:

```java
import java.util.ArrayList;
import java.util.List;

List<Number> values = new ArrayList<>();
values.add(Integer.valueOf(10));
values.add(Double.valueOf(2.5));
```

Or if a fixed-size array is needed:

```java
Number[] values = new Number[2];
values[0] = Integer.valueOf(10);
values[1] = Double.valueOf(2.5);
```

Both have element types matching the actual data range. Choose `List<Number>` when you need to add/remove elements and leverage collection APIs; choose `Number[]` when you must use an array or interface with an API requiring an array.

**Warning:** generics rely on compile-time checks and type erasure; raw types or unchecked casts can still cause other errors at runtime. Never bypass type checking with raw types merely to avoid `ArrayStoreException`.

### 9.2. Why Can't You Directly Create Parameterized Generic Arrays?

```java
import java.util.List;

// List<String>[] items = new List<String>[2];
// Compile error: generic array creation
```

Generic type arguments like `<String>` cannot be fully enforced by the JVM's array store check due to type erasure; creating arrays with non-*reifiable* generic components is restricted by the language. In many cases, `List<List<String>>` is a clearer and safer choice.

Do not write an unchecked cast from `Object[]` to `T[]` and assume the runtime array type has been transformed. `@SuppressWarnings("unchecked")` only silences the warning; it **does not** remove runtime checks and does not create an array of type `T[]`.

### 9.3. Converting a Collection or Stream to a Properly Typed Array

With all-`String` data:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> words = List.of("Java", "11");
String[] a = words.toArray(new String[0]);
String[] b = Stream.of("Java", "11").toArray(String[]::new);
```

Both create a runtime `String[]` object. `Stream.toArray(String[]::new)` uses a generator to determine the kind of array to allocate.

However, `Collection.toArray(T[])` can still throw `ArrayStoreException` if the collection contains elements incompatible with the passed-in array type:

```java
import java.util.List;

List<Object> mixed = List.of("Java", Integer.valueOf(11));
// String[] wrong = mixed.toArray(new String[0]);
// Compiles; runtime throws ArrayStoreException due to the Integer element
```

The solution is to ensure all elements are actually `String`, or explicitly convert them per business rules:

```java
String[] converted = mixed.stream()
        .map(String::valueOf)
        .toArray(String[]::new); // ["Java", "11"]
```

This conversion is intentional and does not rely on an invalid array cast.

## 10. Complete, Runnable Java 11+ Example

Save the program as **`ArrayRuntimeDemo.java`**:

```java
import java.util.Arrays;

public class ArrayRuntimeDemo {
    public static void main(String[] args) {
        String[] words = {"java", "jvm"};
        Object[] view = words;

        System.out.println("runtime=" +
                view.getClass().getTypeName());
        System.out.println("component=" +
                view.getClass().getComponentType().getTypeName());

        view[0] = "Java 11";
        System.out.println("valid=" + Arrays.toString(words));

        try {
            view[1] = Integer.valueOf(42);
        } catch (ArrayStoreException ex) {
            System.out.println("store=" +
                    ex.getClass().getSimpleName());
        }
        System.out.println("after=" + Arrays.toString(words));

        view[1] = null;
        System.out.println("nullable=" + Arrays.toString(words));

        Object[] plain = {"a", "b"};
        try {
            String[] wrong = (String[]) plain;
        } catch (ClassCastException ex) {
            System.out.println("cast=" +
                    ex.getClass().getSimpleName());
        }

        Number[] numbers = new Integer[]{1, 2};
        try {
            numbers[1] = Double.valueOf(3.5);
        } catch (ArrayStoreException ex) {
            System.out.println("numberStore=" +
                    ex.getClass().getSimpleName());
        }
        System.out.println("numbers=" + Arrays.toString(numbers));

        Integer[] original = {1, 2};
        Number[] sameType = Arrays.copyOf(original, 3);
        System.out.println("copyRuntime=" +
                sameType.getClass().getTypeName());

        try {
            sameType[2] = Double.valueOf(3.5);
        } catch (ArrayStoreException ex) {
            System.out.println("copyStore=" +
                    ex.getClass().getSimpleName());
        }

        Number[] widened =
                Arrays.copyOf(original, 3, Number[].class);
        widened[2] = Double.valueOf(3.5);
        System.out.println("widened=" + Arrays.toString(widened));

        Object[] src = {"first", 17, "third"};
        String[] dest = {"old0", "old1", "old2"};
        try {
            System.arraycopy(src, 0, dest, 0, 3);
        } catch (ArrayStoreException ex) {
            System.out.println("arraycopy=" +
                    ex.getClass().getSimpleName());
        }
        System.out.println("partial=" + Arrays.toString(dest));

        Object primitive = new int[]{1, 2};
        System.out.println("primitiveIsObjectArray=" +
                (primitive instanceof Object[]));
        System.out.println("primitiveComponent=" +
                primitive.getClass().getComponentType().getTypeName());

        Object[][] matrix = new String[1][2];
        try {
            matrix[0] = new Object[2];
        } catch (ArrayStoreException ex) {
            System.out.println("nestedStore=" +
                    ex.getClass().getSimpleName());
        }
        matrix[0][0] = "ok";
        System.out.println("nested=" + Arrays.deepToString(matrix));
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 ArrayRuntimeDemo.java
java ArrayRuntimeDemo
```

Exact output:

```text
runtime=java.lang.String[]
component=java.lang.String
valid=[Java 11, jvm]
store=ArrayStoreException
after=[Java 11, jvm]
nullable=[Java 11, null]
cast=ClassCastException
numberStore=ArrayStoreException
numbers=[1, 2]
copyRuntime=java.lang.Integer[]
copyStore=ArrayStoreException
widened=[1, 2, 3.5]
arraycopy=ArrayStoreException
partial=[first, old1, old2]
primitiveIsObjectArray=false
primitiveComponent=int
nestedStore=ArrayStoreException
nested=[[ok, null]]
```

These results demonstrate:

1. The runtime type of `view` is `String[]` even though the variable is declared `Object[]`.
2. Writing an `Integer` fails; the old element `"jvm"` remains intact after `ArrayStoreException` is thrown. Writing `null` succeeds.
3. Casting an actual `Object[]` to `String[]` throws `ClassCastException`; there is no automatic element-converting copy.
4. `Number[]` pointing to `Integer[]` still rejects `Double`.
5. Two-argument `Arrays.copyOf` preserves runtime `Integer[]`; the `Number[].class` overload actually creates `Number[]`.
6. `System.arraycopy` can leave partial copy results when an error happens mid-way.
7. `int[]` can be assigned to `Object`, but it is not an `Object[]`.
8. Multidimensional arrays still check component types at each level.

## 11. Diagnosing Errors and Designing to Avoid ArrayStoreException

When you encounter `ArrayStoreException`, a useful approach is to trace back to the actual array object and the write site:

1. Locate the assignment `array[index] = value` or write/copy API such as `Arrays.fill`, `System.arraycopy`, `Arrays.copyOf(..., newType)`, or `toArray(T[])`.
2. Determine the static type of the array variable/expression and where the array object was allocated via `new ...[]` or an array-creating API.
3. In a debugger, inspect `array.getClass().getTypeName()` and `array.getClass().getComponentType()` (after ensuring the reference is not `null`).
4. Determine the runtime type of the value being written and why it is incompatible with the runtime component type.
5. Fix **container creation, API parameter types, or data conversion flows**. Do not treat `catch (ArrayStoreException)` and skipping the element as a fix for broken type design.

Example of parameter design that can lead to an error:

```java
static void appendDouble(Number[] target) {
    target[0] = Double.valueOf(2.5);
}

// appendDouble(new Integer[1]); // Compiles OK, runtime ArrayStoreException
```

If a method **must** store a `Double`, a `Number[]` parameter can conceal a runtime `Integer[]` array. Design a clearer contract: require callers to pass a genuinely compatible target array, allocate `Number[]` inside the method, return a new data structure, or use a `List<Number>` controlled by the method when appropriate for business logic. You cannot merely add a `(Number[])` cast to change an array's runtime type.

### Distinguishing Errors with Useful Diagnostics

| Symptom | What to Check | Resolution Direction |
| --- | --- | --- |
| `ArrayStoreException` directly at `array[i] = value` | Runtime type of the array and `value` | Create an appropriately broad array or store only compatible types |
| `ClassCastException` at `(String[]) array` | Whether the actual array is `Object[]` or `String[]` | Convert individual elements into a new array if needed |
| `ArrayStoreException` after `Arrays.copyOf` | Two-argument overload preserves the original array's runtime class | Use the overload with `Number[].class` if a broader runtime array is needed |
| `ArrayStoreException` inside `System.arraycopy` | Source and destination components, partial copied data | Validate/convert beforehand; do not rely on atomicity |
| `ArrayIndexOutOfBoundsException` | Negative index or index `>= length` | Check index bounds; do not confuse with a type error |
| `NullPointerException` on element assignment | The array reference is `null` | Initialize/check the reference before using it |
| Cannot do `new List<String>[n]` | Generic element type is not *reifiable* | Use nested collections or an array-creating API matching the model |
| Cannot assign `int[]` to `Object[]` | Primitive array is not an array of `Object` references | Choose `Integer[]` when boxed references are needed, or handle `int[]` separately |

## 12. Practice Questions with Answers

**Question 1.** Which line throws `ArrayStoreException`?

```java
Object[] a = new String[2];
a[0] = "ok";
a[1] = Integer.valueOf(1);
```

**Answer:** The last line. The static type of `a` is `Object[]`, but the runtime type of the array is `String[]`.

**Question 2.** Is `Object[] a = new Object[]{"x", "y"}; String[] b = (String[]) a;` valid?

**Answer:** It compiles, but at runtime throws `ClassCastException` because the actual object is `Object[]`. The fact that the current elements are `String` does not change the array's type.

**Question 3.** Why is `Number[] values = new Integer[2]` valid while `values[0] = Double.valueOf(1.5)` is invalid at runtime?

**Answer:** Array covariance allows a `Number[]` reference to point to an `Integer[]`; the runtime store check still accepts only values compatible with `Integer`.

**Question 4.** Does assigning `null` to an element of `String[]` via `Object[]` throw `ArrayStoreException`?

**Answer:** No. `null` is valid for any reference component type.

**Question 5.** What is the runtime type of `Number[] copy = Arrays.copyOf(new Integer[]{1}, 2);`?

**Answer:** `Integer[]`. The two-argument overload preserves the runtime class of the original array. To get a runtime `Number[]`, call `Arrays.copyOf(original, 2, Number[].class)`.

**Question 6.** When `System.arraycopy` encounters an incompatible element in the middle of a range, is the destination array guaranteed to remain unchanged?

**Answer:** No. With reference arrays and an error on a specific element, elements prior to the invalid position may already have been copied per the API contract.

**Question 7.** Is `Object obj = new int[]{1, 2};` valid? What does `obj instanceof Object[]` return?

**Answer:** Valid because every array is a Java object; `instanceof Object[]` returns `false` because `int[]` is a primitive array.

**Question 8.** Should we use `List<Number> list = new ArrayList<Integer>();` to mirror `Number[] array = new Integer[2]`?

**Answer:** Does not compile: generics are invariant. To hold both `Integer` and `Double`, use `new ArrayList<Number>()` and add elements via the `List<Number>` API.

## Official Documentation Still Applicable

- [Java Language Specification, Java SE 27 — Chapter 10: Arrays](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-10.html) — `10.1` array types, `10.5` runtime array store check, `10.8` array `Class` objects.
- [Java SE 11 — ArrayStoreException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/ArrayStoreException.html) — exception definition and relationship to `RuntimeException`.
- [Java SE 11 — Arrays.copyOf](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Arrays.html) — overload preserving runtime class and overload specifying destination array type.
- [Java SE 27 — System.arraycopy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int)) — error conditions, element compatibility checks, and partial copy rules.
- [Java SE 11 — Collection.toArray](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Collection.html#toArray(T%5B%5D)) — result array and `ArrayStoreException` when elements are incompatible.

**Key takeaway:** The compiler checks assignments against the **variable's static type**, while the JVM checks element stores against the **array object's runtime component type**. Array covariance allows these two views to differ; `ArrayStoreException` is the mechanism preventing wrongly typed data from entering the array object. When you need to widen the allowed element type, allocate a container of the proper type instead of merely casting the reference.
