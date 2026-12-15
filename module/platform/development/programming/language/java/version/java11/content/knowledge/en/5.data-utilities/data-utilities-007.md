# `toArray` Overloads and Ambiguous `null` Calls in Java 11+

## 1. Problem: Why Might `toArray(null)` Fail to Compile?

When converting a `Collection` (for example `List<String>`) into an array, Java offers several `toArray` calls. Since **Java 11**, the `java.util.Collection` interface adds an overload accepting an array generator `IntFunction<T[]>`. Both **single-argument** overloads can accept a `null` literal as a reference type; therefore, the call `collection.toArray(null)` cannot resolve which overload to select.

This is a **compile-time overload ambiguity error**. The compiler cannot tell whether `null` represents a `T[]` array or an `IntFunction<T[]>` array generator. This is not an error about "a list containing `null` values", nor is it the runtime picking the wrong overload.

This knowledge **continues to apply on modern Java versions**. The safe and unambiguous approach is to pass a concrete array like `new String[0]`, or a method reference `String[]::new` — instead of passing `null`.

## 2. Three Current Forms of `Collection.toArray`

| Signature | Input | Returned Array Type | When to Use |
| --- | --- | --- | --- |
| `Object[] toArray()` | No arguments | `Object[]` | When the API uses `Object[]` or no specific component type is needed. |
| `<T> T[] toArray(T[] array)` | An existing array | Array whose runtime type matches the passed-in array type | When you want `String[]`, `Integer[]`, etc., or have a sufficiently sized array to reuse. |
| `<T> T[] toArray(IntFunction<T[]> generator)` | Array generator, e.g. `String[]::new` | Array supplied by the generator | Concise syntax clearly stating the target array type; added in Java 11. |

All three methods belong to `Collection`; because `List` extends `Collection`, you can call them on `List<String>`. For a `List`, the element order in the resulting array matches the order in the list.

Notes on `toArray(T[] array)`:

- If the passed-in array is **large enough**, the method may populate it and return **that same array**.
- If the array is **not large enough**, the method allocates a new array with the same runtime component type and returns the new array.
- If the array is larger than the number of elements, the slot immediately following the last element is set to `null`. Do not assume all remaining slots are cleared.
- A `null` array argument throws `NullPointerException` **if this overload has already been selected**; however, an uncast `toArray(null)` call can be rejected at compile time.

Notes on `toArray(IntFunction<T[]> generator)`: the argument is a function `int -> T[]` that creates an array, not an existing `T[]`. **The default implementation in `Collection` calls `generator.apply(0)`**, and passes the resulting array to `toArray(T[])`. Therefore, do not assume the generator's argument always equals `collection.size()`; use the constructor reference `String[]::new` or `size -> new String[size]` according to the rules.

## 3. Runnable Java Example: Valid Overloads

Save the following program as **`ToArrayOverloadsDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;

public class ToArrayOverloadsDemo {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh", "An");

        Object[] objects = names.toArray();
        String[] typed = names.toArray(new String[0]);
        String[] viaConstructor = names.toArray(String[]::new);
        String[] viaLambda = names.toArray(size -> new String[size]);

        String[] buffer = new String[5];
        String[] reused = names.toArray(buffer);

        System.out.println("objects=" + Arrays.toString(objects));
        System.out.println("typed=" + Arrays.toString(typed));
        System.out.println("constructor=" + Arrays.toString(viaConstructor));
        System.out.println("lambda=" + Arrays.toString(viaLambda));
        System.out.println("objectComponent=" +
                objects.getClass().getComponentType().getSimpleName());
        System.out.println("typedComponent=" +
                typed.getClass().getComponentType().getSimpleName());
        System.out.println("sameContent=" + Arrays.equals(typed, viaConstructor));
        System.out.println("reused=" + (reused == buffer));
        System.out.println("nextIsNull=" + (reused[3] == null));
    }
}
```

Compile and run with JDK 17+ (the code is also Java 11-compatible):

```bash
javac ToArrayOverloadsDemo.java
java ToArrayOverloadsDemo
```

Exact output:

```text
objects=[Lan, Minh, An]
typed=[Lan, Minh, An]
constructor=[Lan, Minh, An]
lambda=[Lan, Minh, An]
objectComponent=Object
typedComponent=String
sameContent=true
reused=true
nextIsNull=true
```

Explanation:

1. `names.toArray()` produces `Object[]`, whereas `names.toArray(new String[0])` produces `String[]`. Their **runtime array types** differ even though the elements look identical.
2. `names.toArray(String[]::new)` selects the `IntFunction<T[]>` overload. The method reference `String[]::new` has the same intent as `size -> new String[size]`.
3. `Arrays.equals(typed, viaConstructor)` returns `true` because both arrays contain the same elements in the same order. That does not mean they are the same object.
4. `buffer` has length 5, large enough for 3 elements, so `toArray(buffer)` returns `buffer` itself (`reused == buffer`). Index 3 sits immediately after the last element and is set to `null`.

Every call in the program above resolves an unambiguous overload at compile time, and the `String[]` results require no cast from `Object[]`.

## 4. Exact Analysis of the `toArray(null)` Error

Suppose:

```java
List<String> names = List.of("Lan", "Minh");
```

The following snippet **intentionally does not compile**:

```java
String[] result = names.toArray(null);
// Compile error: reference to toArray is ambiguous.
// Could match toArray(T[]) or toArray(IntFunction<T[]>).
```

The two candidate signatures are:

```java
<T> T[] toArray(T[] array)
<T> T[] toArray(java.util.function.IntFunction<T[]> generator)
```

In Java, the `null` literal is compatible with any **reference** type. Both the array type `T[]` and `IntFunction<T[]>` are reference types, and neither is a proper subtype of the other to make one overload more specific in this case. Thus Java cannot pick a single method. The target variable type `String[]` **does not resolve** the ambiguity between the two parameter types.

Although the no-argument `Collection.toArray()` exists, it is **not a candidate** when the call passes one `null` argument.

### Recommended Solutions

```java
String[] a = names.toArray(new String[0]);  // Selects toArray(T[])
String[] b = names.toArray(String[]::new);   // Selects toArray(IntFunction<T[]>)
```

Both produce a `String[]` containing the names from the list. The first uses a concrete `String[]` array, while the second uses an array generator. If you already have an array you genuinely want to reuse, you can pass it to the `T[]` overload.

### Casting `null` Only Removes Ambiguity; It Does Not Make the Call Valid Data-Wise

The following two lines **compile**, because the explicit cast identifies the overload:

```java
names.toArray((String[]) null);  // Selects toArray(T[])
names.toArray((java.util.function.IntFunction<String[]>) null);
// Selects toArray(IntFunction<T[]>)
```

However, **both throw `NullPointerException` at runtime** because the first overload requires a non-null array and the second requires a non-null array generator. Therefore **never cast `null` as a real fix**. Supply `new String[0]` or `String[]::new`.

Specifically distinguish these three cases:

| Code | Outcome |
| --- | --- |
| `names.toArray(null)` | **Compile error** because the two one-parameter overloads are ambiguous. |
| `names.toArray((String[]) null)` | Compiles, **throws NullPointerException** at runtime. |
| `names.toArray((IntFunction<String[]>) null)` | Compiles, **throws NullPointerException** at runtime. |

In the third row of the table, writing the short name `IntFunction` requires `import java.util.function.IntFunction;`; writing the fully qualified `java.util.function.IntFunction` requires no import.

## 5. Why Do Some Older Examples Contain `toArray(null)`?

Before `Collection` added the `IntFunction<T[]>` overload in Java 11, a call with a single `null` argument typically matched only the `T[]` overload on `Collection`. Back then, the code could compile and then throw `NullPointerException`.

Once the second overload with the same arity was introduced, an untyped `null` became ambiguous. Consequently, source code relying on `collection.toArray(null)` can encounter a **source compatibility error** when compiled against Java 11+ APIs.

This **does not mean** that bytecode compiled prior to Java 11 stops running. Overload resolution occurs at source compilation time; calls in compiled bytecode are already bound to a specific method signature. When upgrading the JDK, check **recompiled source code** and switch to a non-null argument with an explicit type. This compatibility rule remains practically relevant for modern Java codebases.

There is no reason to preserve `toArray(null)` calls: passing `null` was never a valid way to convert a collection into an array anyway.

## 6. Distinguishing from `Stream.toArray`

Do not confuse `Collection.toArray` with `Stream.toArray`. Both can accept an array-creating constructor reference, for example:

```java
String[] viaCollection = names.toArray(String[]::new);
String[] viaStream = names.stream().toArray(String[]::new);
```

Both return a `String[]` with the elements from the list in this example. However, they belong to **two different APIs**: `Collection.toArray(IntFunction)` was added in Java 11, whereas `Stream.toArray(IntFunction)` has existed since Java 8. Their internal array allocation behavior should also not be assumed identical; with a stream, the generator may be used in ways depending on stream execution, including intermediate arrays.

When you already have a `Collection` and simply want an array, call `collection.toArray(String[]::new)` directly—converting to a stream is unnecessary.

## 7. Notes When Applying This

- **Prefer explicitly typed calls:** `items.toArray(Item[]::new)` or `items.toArray(new Item[0])`. Both are valid syntax supported today.
- **Do not assume `toArray()` returns `String[]`:** the zero-argument overload returns `Object[]`; a direct cast `(String[]) names.toArray()` does not change the array's runtime type and can throw `ClassCastException`.
- **A collection's generic type does not automatically validate every array type passed in:** because `toArray` has its own generic parameter, passing an array type that cannot hold the actual elements can cause `ArrayStoreException` while copying. Use an array with a compatible component type.
- **Do not conclude the two array-creation styles have identical speed or that one is always faster:** JDK implementations and usage scenarios vary. Pick the readable form, and benchmark on the real application if performance is a requirement.
- **Do not confuse `null` as an element with `null` as an argument:** a collection that permits null elements can still be converted to an array. The ambiguity error here happens because `toArray(null)` passes `null` in the **method argument position**.
- **When debugging overload errors, inspect parameter types across all overloads:** Java picks overloads based on compile-time types rather than waiting until runtime to guess what `null` should mean.

## 8. Self-Check

**Question 1:** Given `List<String> words = List.of("A", "B");`, does `words.toArray(null)` compile on Java 17+?

**Answer:** No. Both the `T[]` overload and the `IntFunction<T[]>` overload accept a reference-type argument, so `null` cannot resolve to a specific method.

**Question 2:** Write an unambiguous way to convert `words` to `String[]`.

**Answer:** `words.toArray(new String[0])` or `words.toArray(String[]::new)`.

**Question 3:** Why is `words.toArray((String[]) null)` not a good fix?

**Answer:** Casting lets the compiler choose the `T[]` overload, but the array argument is still `null`, so the call throws `NullPointerException` at runtime.

**Question 4:** Given `List<String> words`, does `words.toArray()` return `String[]` or `Object[]`?

**Answer:** `Object[]`. To get `String[]`, specify the array type via `T[]` or `IntFunction<T[]>`.

**Key takeaway:** Java 11 added `Collection.toArray(IntFunction<T[]>)`. Because `Collection.toArray(T[])` already existed, calling `toArray(null)` became **ambiguous at compile time**. Pass an explicitly typed, non-null argument—typically `new T[0]` or `T[]::new`—to avoid the error and get the desired array.

*Official API reference:* [Java SE 25 — `Collection.toArray`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html).
