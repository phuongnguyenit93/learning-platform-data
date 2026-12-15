# `asSpreader()`: Converting an Array Argument Into Target Handle Parameters

## 1. Context and Objectives

This lesson belongs to the **Lookup and Adapters** chapter of module **JAVA_VERSION_JAVA18**. A `java.lang.invoke.MethodHandle` is a typed reference to an executable operation. When an application already holds a handle accepting multiple individual parameters while input data arrives packed in **an array**, `asSpreader()` creates a new handle that distributes each array element into the corresponding parameter positions.

For example, the target function accepts `(int, int, int)`, while the dispatcher has one standalone integer and an `int[]` array holding the remaining two integers. The adapter transforms the invocation signature from `(int, int, int)int` into `(int, int[])int`.

After this lesson, you will be able to:

- Predict the exact `MethodType` before and after calling `asSpreader()`.
- Use both the overload spreading **trailing arguments** and the overload specifying a **starting spread position**.
- Explain how to choose `arrayType`, `arrayLength`, element positions, and their relation to `invokeExact()`.
- Distinguish adapter-creation errors, wrong-array-length errors, missing-argument errors, and call-site type errors.
- Choose among `asSpreader()`, `asCollector()`, and `invokeWithArguments()` depending on actual data shapes.

**Java 18 and modern JDK scope:** `MethodHandle` existed prior to Java 18; Java 18 introduced JEP 416, reimplementing core reflection on top of method handles and variable handles. The `asSpreader()` API covered here is a **supported public API**, not a brand-new feature introduced in Java 18. We use only `java.lang.invoke` and standard Java APIs, without relying on internal classes or legacy mechanisms.

## 2. What Does `asSpreader()` Do?

Consider the method:

```java
public static int sum3(int a, int b, int c) {
    return a + b + c;
}
```

The handle is looked up with:

```java
MethodHandle target = MethodHandles.lookup().findStatic(
        Demo.class,
        "sum3",
        MethodType.methodType(
                int.class, int.class, int.class, int.class));
```

In this snippet, `Demo` is the class declaring `sum3`; the full example below uses `SpreaderDemo`. Since this is a `static` method, `target.type()` is:

```text
(int,int,int)int
```

To collapse the **last two parameters** into a single parameter of type `int[]`, call:

```java
MethodHandle adapted = target.asSpreader(int[].class, 2);
System.out.println(adapted.type()); // (int,int[])int
```

Invocation now looks like:

```java
int result = (int) adapted.invokeExact(10, new int[] {20, 30});
// sum3(10, 20, 30) -> 60
```

Value flow:

```text
Original handle:  sum3(int a, int b, int c)  -> int
                      ^        ^      ^
                      |        |      |
Adapter call:        10      int[] {20, 30}
                      |        |      |
                      +--------+------+
                              |
                              v
                        sum3(10,20,30)
                              |
                              v
                             60
```

`asSpreader()` **does not mutate the original handle**: `target.type()` remains `(int,int,int)int`. It returns a different `MethodHandle` with a new invocation type that distributes array elements before invoking the target.

The name "spreader" describes what happens **when the adapter is invoked**: an array from the caller is spread out into multiple arguments of the target handle.

## 3. Two Overloads to Know

Public signatures:

```java
MethodHandle asSpreader(Class<?> arrayType, int arrayLength);

MethodHandle asSpreader(
        int spreadArgPos, Class<?> arrayType, int arrayLength);
```

| Parameter | Meaning |
| --- | --- |
| `arrayType` | The **array** type accepted by the adapter, e.g. `int[].class`, `long[].class`, or `String[].class`. This is the type of the array itself, not the element type. |
| `arrayLength` | **Number of elements to spread** to fill the target handle's parameter slots. This is a configuration value on the adapter, not an instruction for Java to inspect `array.length` dynamically to decide parameter count. |
| `spreadArgPos` | Starting position of the parameter group replaced by the array; needed only when spreading in the middle or at the front instead of the default trailing position. |

The two-argument overload spreads the **last `arrayLength` parameters** of the target handle's parameter list. The three-argument overload selects a contiguous slice of `arrayLength` parameters starting at `spreadArgPos`.

Examples for a `target` of type `(int,int,int)int`:

| Adapter | Adapted Type | How to Invoke |
| --- | --- | --- |
| `target.asSpreader(int[].class, 3)` | `(int[])int` | `invokeExact(new int[]{1,2,3})` |
| `target.asSpreader(int[].class, 2)` | `(int,int[])int` | `invokeExact(1, new int[]{2,3})` |
| `target.asSpreader(0, int[].class, 2)` | `(int[],int)int` | `invokeExact(new int[]{1,2}, 3)` |
| `target.asSpreader(1, int[].class, 1)` | `(int,int[],int)int` | `invokeExact(1, new int[]{2}, 3)` |

Every row in the table describes **the invocation type**; when placing an invocation directly in Java code, you must expect the exact return type, such as `int value = (int) handle.invokeExact(...);`. Calling `invokeExact` as a statement discarding the result requests return type `void`, causing a type error for an `int`-returning handle.

**Type calculation rule:** A group of `arrayLength` parameters is replaced by **one** parameter of type `arrayType`; other parameters retain their relative positions; the original handle's return type is unchanged.

## 4. Example: Spreading a Middle Slice of Parameters

An array does not always correspond to trailing parameters. Suppose the target method takes four parameters:

```java
public static String surround(
        String prefix, String left, String right, String suffix) {
    return prefix + left + "|" + right + suffix;
}
```

The original handle has type:

```text
(String,String,String,String)String
```

Suppose the caller wants to pass three arguments: `prefix`, an array containing `left` and `right`, and `suffix`. Use the overload with `spreadArgPos = 1`:

```java
MethodHandle middle = original.asSpreader(1, String[].class, 2);
System.out.println(middle.type());
// (String,String[],String)String

String text = (String) middle.invokeExact(
        "(", new String[] {"A", "B"}, ")");
// (A|B)
```

Position `1` is the **starting index of the parameter group in the original handle**, zero-based: `prefix` is `0`, `left` is `1`, `right` is `2`, and `suffix` is `3`.

This is a classic pattern in formatter, router, or dispatch adapters: keep contextual parameters (`prefix`, `suffix`) separate while spreading an array-backed group of values into a middle parameter slice.

## 5. Choosing the Array Type and Element Conversions

`arrayType` must be an **array type**. For a target taking two `int`s, `int[].class` is the most direct choice:

```java
MethodHandle spread = target.asSpreader(int[].class, 2);
```

When invoking `spread`, each element of `int[]` is fed into the corresponding `int` parameter of the target. If the parameter group has types differing from the array's element type, the JDK can build the adapter only when **conversions permitted by the `MethodHandle` contract** apply; never assume you can arbitrarily convert between reference and primitive types.

Several scenarios:

- **Primitive array:** `int[]` holds `int` elements; when calling an `(int[])int` adapter with `invokeExact`, the call site passes `int[]` directly. Callers do not need to box each element into `Integer`.
- **Reference array:** `String[]` can supply `String` target parameters. Reference checks and conversions follow method handle type rules.
- **Mismatched array type at call site:** If the adapter takes `int[]` yet the caller passes `long[]` to `invokeExact`, the call-site type mismatches. `invokeExact` does not convert `long[]` into `int[]`.
- **`Object[]` data:** Do not assume `Object[]` is equivalent to `int[]`; check what conversions the adapter supports or normalize data into the properly typed array upfront.
- **`null` argument:** On an adapter spreading a positive element count, a `null` array reference cannot supply elements; validate inputs before invoking.

In application code, choose `arrayType` to match your actual input format and the target handle's parameter types. If you need to handle a dynamic `List<?>` of `Object` values, `invokeWithArguments(List<?>)` may read more clearly, with conversion semantics governed by that API.

## 6. `arrayLength` Is Part of the Contract, Not Dynamic From the Array

`arrayLength` specifies **exactly how many elements** the adapter will spread. For example:

```java
MethodHandle spreadTwo = target.asSpreader(int[].class, 2);
// target: (int,int,int)int
// spreadTwo: (int,int[])int

int ok = (int) spreadTwo.invokeExact(10, new int[] {20, 30});
```

Passing an array with only one element or three elements fails to match `arrayLength = 2`. On this kind of adapter, invocation throws **`IllegalArgumentException`** due to wrong array length:

```java
int invalid = (int) spreadTwo.invokeExact(10, new int[] {20});
// IllegalArgumentException: array length does not match requirement.
```

Additionally, passing `null` as the array when two elements must be spread cannot read elements and throws `NullPointerException`.

Errors to keep distinct:

| Phase | Situation | Symptom |
| --- | --- | --- |
| **Adapter creation** | `arrayType` is not an array type; `arrayLength` or spread position is invalid; parameter group cannot be adapted. | Typically `IllegalArgumentException` or `WrongMethodTypeException` per specific API conditions. |
| **`invokeExact` call site** | Caller passes `String[]` while adapter expects `int[]`, or omits a remaining parameter. | `WrongMethodTypeException` due to wrong call-site signature. |
| **Adapter reading array** | Array length differs from `arrayLength`. | `IllegalArgumentException`. |
| **Adapter reading array** | Array is `null` when elements must be spread. | `NullPointerException`. |
| **Target execution** | Target method itself throws an exception. | Target exception propagates to caller per `MethodHandle` contract. |

**Note:** `MethodHandle` and adapters do not open access to methods or fields. Finding a handle via `MethodHandles.Lookup` must still obey Java and JPMS access rules; `asSpreader()` changes only **the handle's parameter shape**, not access privileges.

## 7. Complete Standalone Runnable Java Example

Save `SpreaderDemo.java` in your practice directory:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class SpreaderDemo {

    public static int sum3(int a, int b, int c) {
        return a + b + c;
    }

    public static String surround(
            String prefix, String left, String right, String suffix) {
        return prefix + left + "|" + right + suffix;
    }

    public static void main(String[] args) throws Throwable {
        System.out.println("JDK: " + Runtime.version());

        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodHandle target = lookup.findStatic(
                SpreaderDemo.class,
                "sum3",
                MethodType.methodType(
                        int.class, int.class, int.class, int.class));

        System.out.println("target: " + target.type());
        // (int,int,int)int

        MethodHandle lastTwo = target.asSpreader(int[].class, 2);
        System.out.println("lastTwo: " + lastTwo.type());
        // (int,int[])int
        int firstResult = (int) lastTwo.invokeExact(
                10, new int[] {20, 30});
        System.out.println("lastTwo result: " + firstResult); // 60

        MethodHandle allThree = target.asSpreader(int[].class, 3);
        System.out.println("allThree: " + allThree.type());
        // (int[])int
        int secondResult = (int) allThree.invokeExact(
                new int[] {1, 2, 3});
        System.out.println("allThree result: " + secondResult); // 6

        MethodHandle firstTwo = target.asSpreader(
                0, int[].class, 2);
        System.out.println("firstTwo: " + firstTwo.type());
        // (int[],int)int
        int thirdResult = (int) firstTwo.invokeExact(
                new int[] {1, 2}, 3);
        System.out.println("firstTwo result: " + thirdResult); // 6

        MethodHandle text = lookup.findStatic(
                SpreaderDemo.class,
                "surround",
                MethodType.methodType(
                        String.class, String.class, String.class,
                        String.class, String.class));

        MethodHandle middle = text.asSpreader(
                1, String[].class, 2);
        System.out.println("middle: " + middle.type());
        // (String,String[],String)String
        String formatted = (String) middle.invokeExact(
                "(", new String[] {"A", "B"}, ")");
        System.out.println("middle result: " + formatted); // (A|B)

        System.out.println("original target: " + target.type());
        // Remains (int,int,int)int

        try {
            int unused = (int) lastTwo.invokeExact(
                    10, new int[] {20});
            throw new AssertionError("Expected IllegalArgumentException: "
                    + unused);
        } catch (IllegalArgumentException expected) {
            System.out.println("wrong array length: "
                    + expected.getClass().getSimpleName());
        }

        try {
            int unused = (int) lastTwo.invokeExact(
                    10, (int[]) null);
            throw new AssertionError("Expected NullPointerException: "
                    + unused);
        } catch (NullPointerException expected) {
            System.out.println("null array: "
                    + expected.getClass().getSimpleName());
        }

        try {
            int unused = (int) lastTwo.invokeExact(
                    10, new long[] {20L, 30L});
            throw new AssertionError("Expected WrongMethodTypeException: "
                    + unused);
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong call-site type: "
                    + expected.getClass().getSimpleName());
        }
    }
}
```

Compile and run on **the exact JDK you want to verify**:

```shell
java -version
javac -version
javac -encoding UTF-8 SpreaderDemo.java
java SpreaderDemo
```

Expected output lines:

```text
target: (int,int,int)int
lastTwo: (int,int[])int
lastTwo result: 60
allThree: (int[])int
allThree result: 6
firstTwo: (int[],int)int
firstTwo result: 6
middle: (String,String[],String)String
middle result: (A|B)
original target: (int,int,int)int
wrong array length: IllegalArgumentException
null array: NullPointerException
wrong call-site type: WrongMethodTypeException
```

The program also prints `JDK: ...` before those lines. Exception messages and stack traces may vary across JDK versions; in tests, assert **the exception class** and `MethodType` rather than hardcoding full message text.

In this example, `lookup` finds `public static` methods of `SpreaderDemo` itself, keeping focus on the adapter. When targeting methods in another module, verify `Lookup` access permissions during handle lookup before considering `asSpreader()`.

## 8. How Does `asSpreader()` Differ From `asCollector()`?

The two adapters operate in **opposite argument directions**:

```text
asSpreader:
  caller side:   (int[])
                         |
                         v
  target handle: (int, int)

asCollector:
  caller side:   (int, int)
                         |
                         v
  target handle: (int[])
```

| Adapter | Input Shape of **Original Handle** | Input Shape After Adaptation | Suitable Case |
| --- | --- | --- | --- |
| `asSpreader(int[].class, 2)` | Two separate `int` parameters. | One `int[]` parameter. | Caller holds an array; target expects individual arguments. |
| `asCollector(int[].class, 2)` | One `int[]` parameter. | Two separate `int` parameters. | Caller wants to pass individual arguments; target handles an array. |

Example showing the reverse direction:

```java
public static int sumArray(int[] values) {
    return values[0] + values[1];
}
```

If `arrayTarget` has type `(int[])int`, then:

```java
MethodHandle twoInts = arrayTarget.asCollector(int[].class, 2);
// twoInts.type() == (int,int)int
```

`asSpreader()` is **not** an alias of `asCollector()`. Nor should the two transformations be viewed as guaranteed inverses preserving all behaviors in every situation: you must account for element types, conversions, parameter counts, and how the original handle was constructed.

## 9. Comparison With `invokeWithArguments()` and Direct Invocation

Suppose `target` has type `(int,int,int)int`:

```java
int direct = (int) target.invokeExact(1, 2, 3);

MethodHandle spread = target.asSpreader(int[].class, 3);
int viaArray = (int) spread.invokeExact(new int[] {1, 2, 3});

Object viaObjects = target.invokeWithArguments(1, 2, 3);
```

The difference lies in the **argument contract presented at the call site**:

| Invocation Form | Caller Input | Caller Result Type | Key Point |
| --- | --- | --- | --- |
| `target.invokeExact(1,2,3)` | Three individual `int`s. | `int` matching exact signature. | Matches `target`'s `MethodType` directly. |
| `spread.invokeExact(int[])` | One `int[]` of required length. | `int` matching adapter signature. | Spreads a strongly typed array before invoking target. |
| `target.invokeWithArguments(1,2,3)` | Values via `Object...` interface. | `Object` (`int` result boxed to `Integer`). | Convenient for dynamic dispatchers, with different conversions and type checks. |

Do not mistakenly think `invokeWithArguments(new int[]{1,2,3})` equals `spread.invokeExact(new int[]{1,2,3})`. For a target accepting three `int`s, an `int[]` is only **a single array-typed argument**, whereas the target still demands three separate parameters. `asSpreader()` performs the array spreading that ordinary `invokeWithArguments` does not do in that manner.

### Performance and Purpose

`asSpreader()` is well suited when the array type and element count are known, especially if a handle is constructed **once** and invoked many times. It clarifies the call-site signature and can avoid routing primitive elements through an `Object[]` as in generic argument-list interfaces.

However, **do not** claim `asSpreader()` is always faster than every alternative: the JIT can optimize many paths, and performance depends on the target operation itself, call-site stability, array allocation, warmup, and JDK version. When speed is a design requirement, benchmark with JMH and data representative of real workloads.

## 10. Common Design Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Calling `asSpreader(int.class, 2)` | `int.class` is a primitive type, not an **array type**. | Use `int[].class`. |
| Calling `asSpreader(int[].class, 2)` on a handle lacking enough parameters to spread | `arrayLength` does not match available parameter slots. | Print `target.type()` and pick a valid count. |
| Wrong `spreadArgPos` | Choosing the wrong starting position of the parameter slice in the original handle. | Number parameters from `0` and print `adapter.type()`. |
| Passing an array of different length than declared | `arrayLength` is a **strict** element count, not dynamic. | Check `array.length` before calling or build a matching adapter. |
| Calling `invokeExact` with `Object[]` when handle expects `int[]` | Call-site parameter type mismatch. | Normalize to the exact array type or redesign the adapter. |
| Calling `invokeExact` while ignoring the result of an `int`-returning handle | Call site is treated as having return type `void`. | Receive/cast the `int` result in an expression. |
| Assuming the adapter grants access to private members | `asSpreader()` changes only the invocation signature. | Obtain handles through a valid `Lookup` and respect `exports`/`opens`. |

Implementation errors in the adapter and in the target method can raise different exception types. During diagnostics, always log `target.type()`, `adapter.type()`, `arrayLength`, the actual runtime array type, and the failing call.

## 11. Practice Exercises

1. Run `SpreaderDemo.java` on your current JDK, recording `java -version` and the types of `target`, `lastTwo`, `allThree`, `firstTwo`, and `middle`.
2. Create adapter `target.asSpreader(1, int[].class, 1)`, predict its `MethodType`, then invoke it with `new int[]{2}` to compute `sum3(1,2,3)`.
3. Change `arrayLength = 2` to `3` in the trailing adapter of `sum3` and verify why the signature becomes `(int[])int`.
4. Pass arrays shorter and longer than the required length, catching `IllegalArgumentException` specifically. Try `null` for an adapter with `arrayLength > 0` and observe `NullPointerException`.
5. Change one `invokeExact` call from `int[]` to `long[]` and explain the error in terms of **adapter types**, not whether the numeric values fit in `int`.
6. Write `sumArray(int[])int`, apply `asCollector(int[].class, 2)`, and compare the parameter transformation direction with `asSpreader()`.
7. Describe a dispatcher receiving `List<?>` inputs. Explain when to normalize the data into `int[]` and call a spreader versus when to use `invokeWithArguments(List<?>)`.

### Self-Check Questions

**Question 1:** Does `asSpreader()` modify the original handle's signature?

**Answer:** No. It creates a new `MethodHandle` whose signature accepts an array parameter; the original handle keeps its type and behavior.

**Question 2:** Given `target.type() == (int,int,int)int`, what is `target.asSpreader(int[].class,2).type()`?

**Answer:** `(int,int[])int`. The last two `int` parameters are replaced by a single `int[]` parameter.

**Question 3:** Does `arrayLength = 2` accept a three-element array and silently ignore the extra element?

**Answer:** No. The adapter requires the exact configured element count, and any mismatched array length throws `IllegalArgumentException`.

**Question 4:** Can you call `asSpreader(1, String[].class, 2)` to spread parameters in the middle?

**Answer:** Yes, if the parameter group starts at position `1` and conversions from `String[]` elements to the target parameters are valid.

**Question 5:** What is the main advantage over `invokeWithArguments()`?

**Answer:** The adapter yields a strongly typed array signature so callers can use `invokeExact` while still spreading an array across a group of target parameters. `invokeWithArguments` is more suitable when inputs are represented dynamically via `Object...` or `List<?>`.

## 12. References

- Java SE API — `MethodHandle.asSpreader`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html
- Java SE API — `MethodType`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html
- Java SE API — `MethodHandles.Lookup`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- OpenJDK JEP 416 — *Reimplement Core Reflection with Method Handles*: https://openjdk.org/jeps/416

When verifying the `asSpreader()` contract, read the Javadoc for **the exact JDK version you are running**, especially details regarding element type conversions, argument limits, and exceptions.
