# Runtime Array Type and Type Error Risks

## 1. Two Layers of Information to Distinguish

When working with arrays, there are two different questions:

- **What is the declared type of the variable?** The compiler uses this information to type-check expressions.
- **What actual type does the array object have at runtime?** The JVM uses this information to check whether an element is allowed to be stored in the array and whether a cast is valid.

Illustrative example:

```java
String[] words = {"north", "south"};
Object[] values = words;
```

The `values` variable has the declared type `Object[]`, yet it still points to the same `String[]` object. The assignment statement does not create a new array and does not turn that array into an `Object[]`.

The relationship that allows assigning `String[]` to `Object[]` is called **array covariance**: if `String` is a subtype of `Object`, `String[]` can also be used where `Object[]` is expected.

This flexibility comes with runtime checking. If you later write `values[0] = Integer.valueOf(5);`, the code compiles, but is rejected by the JVM with an `ArrayStoreException`, because the actual array object can only hold `String` references or `null`.

These rules still apply in modern Java, per [JLS §10.5 on Array Store Exception](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html#jls-10.5). The complete examples in this lesson run on Java 17+.

## 2. Copying Does Not Automatically Widen the Type to Match the Receiving Variable

With the two-parameter overload for reference arrays:

```java
Object[] copied = Arrays.copyOf(values, 3);
```

If the actual source object is `String[]`, the resulting object is also `String[]`. The `Object[]` declared type of the receiving variable does not make the result an array capable of holding arbitrary objects.

That is the contract of `Arrays.copyOf(T[], int)`: the new array has the same runtime class as the source. The `copyOfRange(T[], int, int)` overload without a target type parameter also preserves the source's class. See the [Arrays documentation on copy overloads](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html).

You can visualize this:

```text
Source variable type:  Object[]
Source object:         String[]

Arrays.copyOf(...):
Target variable type:  Object[]
Resulting object:      String[]   <- preserves actual source type
```

The extended portion of a reference array is filled with `null`. `null` is valid in `String[]`, whereas an integer or another object is not.

When you actually want to change the resulting array type, use the overload with a type parameter:

```java
Object[] copied = Arrays.copyOf(values, 3, Object[].class);
```

This time the resulting array has the runtime type `Object[]`, so it can hold both strings and boxed integers.

The third parameter is the class of the **array**, such as `Object[].class`, `Number[].class`, or `String[].class`; not the element class such as `Object.class`.

## 3. Complete Runnable Example: Preserving Type, Changing Type, and Casting

Save as `RuntimeArrayCopyDemo.java`:

```java
import java.util.Arrays;

public class RuntimeArrayCopyDemo {
    public static void main(String[] args) {
        String[] directions = {"north", "south"};
        Object[] viewedAsObjects = directions;

        Object[] preserved = Arrays.copyOf(viewedAsObjects, 3);
        System.out.println("source type: "
                + viewedAsObjects.getClass().getTypeName());
        System.out.println("copy type: "
                + preserved.getClass().getTypeName());

        try {
            preserved[2] = Integer.valueOf(5);
        } catch (ArrayStoreException e) {
            System.out.println("store rejected by String array");
        }

        Object[] widened =
                Arrays.copyOf(viewedAsObjects, 3, Object[].class);
        widened[2] = Integer.valueOf(5);
        System.out.println("widened type: "
                + widened.getClass().getTypeName());
        System.out.println("widened values: " + Arrays.toString(widened));

        Object[] plainObjects = {"left", "right"};
        try {
            String[] invalidCast = (String[]) plainObjects;
            System.out.println(Arrays.toString(invalidCast));
        } catch (ClassCastException e) {
            System.out.println("cast rejected by Object array");
        }

        String[] realStrings =
                Arrays.copyOf(plainObjects, plainObjects.length,
                        String[].class);
        System.out.println("new String array: "
                + Arrays.toString(realStrings));

        Object[] mixed = {"ok", Integer.valueOf(42)};
        String[] prefix = Arrays.copyOf(mixed, 1, String[].class);
        System.out.println("compatible prefix: " + Arrays.toString(prefix));

        try {
            Arrays.copyOf(mixed, 2, String[].class);
        } catch (ArrayStoreException e) {
            System.out.println("incompatible copied element rejected");
        }

        String[] destination = {"old0", "old1"};
        try {
            System.arraycopy(mixed, 0, destination, 0, mixed.length);
        } catch (ArrayStoreException e) {
            System.out.println("arraycopy destination: "
                    + Arrays.toString(destination));
        }
    }
}
```

Compile and run:

```shell
javac RuntimeArrayCopyDemo.java
java RuntimeArrayCopyDemo
```

Stdout:

```text
source type: java.lang.String[]
copy type: java.lang.String[]
store rejected by String array
widened type: java.lang.Object[]
widened values: [north, south, 5]
cast rejected by Object array
new String array: [left, right]
compatible prefix: [ok]
incompatible copied element rejected
arraycopy destination: [ok, old1]
```

The checks are placed inside `try/catch` so the program continues demonstrating each case. In business code, design the data types properly instead of using exceptions for routine checks.

## 4. Why Are There Two Kinds of Exceptions?

### ArrayStoreException: The Element Is Incompatible with the Target Array

A write into an array must obey that array's actual element type.

In the program:

```java
preserved[2] = Integer.valueOf(5);
```

The `preserved` variable is declared `Object[]`, so the compiler allows the right-hand expression. However, the actual array is `String[]`, so the JVM rejects the store.

The same exception can occur during copying into a narrower target array:

```java
Object[] mixed = {"ok", Integer.valueOf(42)};
String[] copied = Arrays.copyOf(mixed, 2, String[].class);
```

This snippet illustrates an error, not a standalone program. The string `"ok"` can be stored in `String[]`; `Integer` cannot. The copy does not complete to return a resulting array.

If only the first element is requested to be copied, the operation succeeds. The compatibility condition applies to the elements **actually being copied**, not to every element that may exist outside the taken range.

The method does not automatically convert `Integer` into the string `"42"`. Value conversion is a separate step requiring explicit rules.

### ClassCastException: The Array Object Itself Is Not of the Cast Target Type

In the program:

```java
Object[] plainObjects = {"left", "right"};
String[] invalidCast = (String[]) plainObjects;
```

The created object is `Object[]`. Even though every current element is a string, that does not change the array's class into `String[]`.

A cast checks the array object itself; it does not walk the slots to build another array. Because the object is not a `String[]`, the cast fails with `ClassCastException`.

Conversely, when an `Object[]` variable actually points to a `String[]`, casting it back to `String[]` is valid. What decides is the actual type, not just the variable's type name.

| Situation | Kind of check | Typical error |
| --- | --- | --- |
| Storing an `Integer` into a `String[]` object | Can the element fit in the array? | `ArrayStoreException` |
| Copying an incompatible element into a target array of a narrow type | Can the copied element fit? | `ArrayStoreException` |
| Casting an actual `Object[]` object to `String[]` | Is the array object of the right type? | `ClassCastException` |
| Directly assigning `new Object[2]` to a `String[]` variable without a cast | Static type checking | Compile error |

## 5. Choosing an Explicit Target Type Instead of Blind Casting

When you need a `String[]` array from a source declared as `Object[]`, there are two very different problems.

### Copying Elements That Are Already Strings

If every element to keep is already a `String` or `null`, use:

```java
String[] strings =
        Arrays.copyOf(objects, objects.length, String[].class);
```

This is a usage pattern, assuming the `objects` variable already exists. The method creates an actual `String[]` array and checks compatibility while copying.

A `null` element can be stored in a reference array. However, accepting `null` at the type level does not mean all downstream processing accepts it at the business level.

### Converting Other Objects to Strings

If the source contains integers, dates, or business objects that you want to represent as text, you need a per-element conversion step. Illustrative example:

```java
Object[] objects = {"count", Integer.valueOf(42)};
String[] strings = new String[objects.length];

for (int i = 0; i < objects.length; i++) {
    strings[i] = String.valueOf(objects[i]);
}
```

The result is `["count", "42"]`. This is content conversion, not merely copying references. `String.valueOf(Object)` turns `null` into the string `"null"`; if that is unsuitable, choose a different handling rule.

Do not add a cast just to silence the compiler. Decide whether you want to **keep compatible values** or **produce converted values**.

## 6. Trap in Generic Array-Expanding Methods

A method with a type parameter `T` must still respect the actual type of the array. A caller choosing `T = Object` cannot turn a previously created `String[]` into an `Object[]`.

Save as `GenericArrayAppendDemo.java`:

```java
import java.util.Arrays;

public class GenericArrayAppendDemo {
    static <T> T[] appendKeepingRuntimeType(T[] source, T value) {
        T[] result = Arrays.copyOf(source, source.length + 1);
        result[source.length] = value;
        return result;
    }

    static Object[] appendAsObjects(Object[] source, Object value) {
        Object[] result =
                Arrays.copyOf(source, source.length + 1, Object[].class);
        result[source.length] = value;
        return result;
    }

    public static void main(String[] args) {
        String[] words = {"red"};

        try {
            Object[] result =
                    GenericArrayAppendDemo.<Object>appendKeepingRuntimeType(
                            words, Integer.valueOf(9));
            System.out.println(Arrays.toString(result));
        } catch (ArrayStoreException e) {
            System.out.println("generic append still kept String array");
        }

        Object[] result = appendAsObjects(words, Integer.valueOf(9));
        System.out.println("explicit result type: "
                + result.getClass().getTypeName());
        System.out.println("explicit result: " + Arrays.toString(result));
        System.out.println("source: " + Arrays.toString(words));
    }
}
```

Compile and run:

```shell
javac GenericArrayAppendDemo.java
java GenericArrayAppendDemo
```

Stdout:

```text
generic append still kept String array
explicit result type: java.lang.Object[]
explicit result: [red, 9]
source: [red]
```

Why did the first call still compile?

1. The caller explicitly specified the type argument as `Object`.
2. `String[]` can be passed to an `Object[]` parameter due to covariance.
3. An `Integer` value is also an `Object`.
4. However, two-parameter `copyOf` still creates a `String[]` based on the actual source.
5. Writing the integer into the new element slot causes `ArrayStoreException`.

The `appendAsObjects` version expresses a different contract: the result is always an actual `Object[]`. It is suitable when the result is allowed to contain multiple object types.

If the requirement is to keep `String[]`, the right fix is to only append `String` or `null`, rather than widening the array arbitrarily. API design must decide which array type is required.

## 7. What Can an Error During Copying Leave Behind?

With `Arrays.copyOf` or `copyOfRange`, the new target array is created by the method. If a type error occurs during copying, the call does not return a completed array to the caller. The copy operation itself does not modify slots in the source array.

Assignment of the result only happens when the right-hand side finishes. Illustrative example:

```java
String[] current = {"previous"};
Object[] incoming = {"ok", Integer.valueOf(42)};

try {
    current = Arrays.copyOf(incoming, incoming.length, String[].class);
} catch (ArrayStoreException e) {
    // current still holds the {"previous"} array.
}
```

With `System.arraycopy`, the target is an existing array. If the source and target are reference arrays, some leading elements may already have been copied before an incompatible element is encountered.

In `RuntimeArrayCopyDemo`, the target went from `["old0", "old1"]` to `["ok", "old1"]` when the exception was caught. Do not treat that copy call as an "all-or-nothing" transaction.

The prefix-copying behavior before a type error is specified in [System.arraycopy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int)). Do not generalize that every kind of `arraycopy` error partially modifies the target; distinguish incompatible-element errors from other argument-validation errors.

## 8. Primitive Arrays Do Not Convert Types as a Whole Array

Numeric widening rules for a single value do not automatically apply to an entire array:

```java
int[] source = {1, 2};
// long[] invalid = source; // Does not compile.
```

Even though an `int` value can be assigned to a `long` variable, `int[]` is not a subtype of `long[]`.

Every array is an object, so `int[]` can be assigned to an `Object` variable. However, `int[]` is not `Object[]`; the element type `int` is not the reference type `Object`.

Practical consequences:

- `Arrays.copyOf(intArray, n)` returns `int[]`, not `long[]` or `Integer[]`.
- Do not use the three-parameter overload for reference arrays to convert an `int[]` into `Integer[]`.
- Casting an `Object` pointing to an `int[]` to `Object[]` causes `ClassCastException`.
- `System.arraycopy` from `int[]` to `long[]` does not automatically widen each number; different primitive types are a type error.

If you need a `long[]`, create the target array and convert each value according to numeric rules. If you need an `Integer[]`, you must box each element individually.

## 9. How to Inspect Before Deciding How to Copy

When encountering a type error, you can observe:

```java
System.out.println(array.getClass().getTypeName());
System.out.println(array.getClass().getComponentType().getTypeName());
```

This diagnostic snippet assumes `array` is a non-`null` array. For a `String[]` object, the two lines print `java.lang.String[]` and `java.lang.String`, respectively.

Then check:

1. What is the actual source array, not just how the variable is declared?
2. Do you want to preserve the source type or create a target array of a different type?
3. Are the elements in the range to be copied compatible with the target type?
4. Is value conversion needed instead of merely copying references?
5. Is the target a new array or an existing array that could be partially modified?
6. Is generic code assuming that type `T` widened the actual type of the array?

Self-check:

- What does `Number[] x = new Integer[2]; x[0] = Double.valueOf(1.5);` cause? **`ArrayStoreException`; the actual array is `Integer[]`.**
- Is `Object[] x = {"A"}; (String[]) x` valid just because every element is a string? **No; the actual array is `Object[]`, so the cast fails.**
- Does copying from a `String[]` with two arguments and receiving into `Object[]` change the actual type? **No; the copy is still `String[]`.**
- What must you specify if you want the actual copy to be `Object[]`? **Specify the target type explicitly, such as the `Object[].class` argument.**
- Does an `arraycopy` encountering an incompatible element always leave the entire target untouched? **No; compatible elements before it may already have been copied.**
