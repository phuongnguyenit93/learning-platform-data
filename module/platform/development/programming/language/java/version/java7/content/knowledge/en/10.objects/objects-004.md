# Java 7 — Objects: Deep Comparison of Nested Arrays with `deepEquals`

## Objectives

When a Java value is a multidimensional array, an array containing other arrays, or an `Object[]` mixing primitive arrays with regular elements, using `==` or `Objects.equals` usually **does not** inspect the entire contents as intended.

Java 7 introduced the `java.util.Objects` utility, in which `Objects.deepEquals(Object a, Object b)` compares **nested array structures element by element**, using appropriate comparisons for object arrays and primitive array types. This API **is still supported in modern Java**. Do not confuse it with `Arrays.deepEquals(Object[], Object[])` or `Objects.equals(Object, Object)`.

This lesson focuses on the question: **When does `deepEquals` return `true`, when does it return `false`, and what important limitations cannot be ignored?**

After studying this lesson, you will be able to:

1. Distinguish **same reference**, **equality via `equals`**, and **deep equality for arrays**.
2. Write `Objects.deepEquals` properly for `int[]`, `int[][]`, `String[][]`, and nested mixed-type `Object[]` arrays.
3. Explain why `Objects.equals` and `Arrays.equals` produce different results from `Objects.deepEquals` when sub-arrays are distinct objects.
4. Recognize cases of `null`, differing lengths/structures, differing primitive array types, and floating-point comparison exceptions.
5. Avoid confusing `Objects.deepEquals` with arbitrary deep comparison of `List`, `Map`, object graphs, or deep cloning.
6. Use `Arrays.deepHashCode` and `Arrays.deepToString` when appropriate, while understanding the limitations of using arrays as keys in hash collections.
7. Write tests for nested data, avoid reference cycles/cyclic arrays, and evaluate the impact of mutable arrays.

The programs can be run with **JDK 17+** and are compatible with current syntax. Each file includes a `javac --release 17` command along with directly verified stdout.

## 1. Why aren't `==` and `Objects.equals` enough?

In Java, arrays are **objects**. Calling `new int[]{1, 2}` twice creates two distinct objects even if the elements are identical. Arrays do not override `Object.equals` to compare element by element, so:

```java
int[] first = {1, 2};
int[] second = {1, 2};

System.out.println(first == second);               // false
System.out.println(Objects.equals(first, second)); // false
System.out.println(Objects.deepEquals(first, second)); // true
```

This is an **illustrative snippet placed inside a method**, with `import java.util.Objects;`. The three results are explained as follows:

- `first == second` asks whether both variables reference **the exact same object**. The two arrays were created separately, so `false`.
- `Objects.equals(first, second)` is null-safe, but for distinct arrays it relies on the array's regular `equals`, which does not traverse elements, so `false`.
- `Objects.deepEquals(first, second)` has special logic for **arrays**, comparing `int[]` by content, so `true`.

You must distinguish **same reference** from **same contents**. Same reference always denotes the same object at the moment of comparison; two different objects can still hold equivalent contents.

### 1.1. API selection table

| API | Arguments | What does it compare? | Use for |
| --- | --- | --- | --- |
| `a == b` for objects | Two references | Same object or not | Checking identity, singletons, aliases |
| `Objects.equals(a, b)` | Two `Object`s | Null-safe and regular `equals` | Objects/values with a proper `equals` contract |
| `Objects.deepEquals(a, b)` | Two `Object`s | Recognizes arrays and compares elements recursively when appropriate; outside arrays uses `equals` | Primitive arrays, multidimensional/mixed arrays, potentially null |
| `Arrays.equals(int[], int[])` | Two primitive arrays of the same type | Each element at one level | One-dimensional primitive arrays |
| `Arrays.equals(Object[], Object[])` | Two reference arrays | Each element using regular `equals`, **does not recurse** into sub-arrays | One-dimensional arrays not containing nested arrays needing deep comparison |
| `Arrays.deepEquals(Object[], Object[])` | Two `Object[]`s | Deeply compares array elements | Nested arrays viewable as `Object[]` |

`Arrays.equals` has multiple overloads by element type. Only two common forms are shown in the table. Do not confuse "an array containing primitive arrays" with "a one-dimensional primitive array": `int[][]` **is an `Object[]`** because each element is an `int[]`, whereas `int[]` **is not an `Object[]`**.

### 1.2. Null-safe rules of `Objects.deepEquals`

`Objects.deepEquals(a, b)` returns:

- `true` if `a` and `b` are the exact same reference, including when **both are `null`**.
- `false` if only one argument is `null`.
- If both arguments are non-`null`, uses `Arrays` deep comparison logic when they are matching arrays; if they are not corresponding arrays, comparison still depends on regular `equals`.

There is no need to write `if (a == null)` in the caller solely to avoid a `NullPointerException` from `Objects.deepEquals`. However, being null-safe **does not mean comparing every arbitrary object graph correctly** — this limitation will be discussed separately.

## 2. Two-dimensional arrays: different references but deeply equal

A two-dimensional array such as `int[][]` can be understood as an array holding `int[]` references. If contents are copied into new sub-arrays, outer-level `Arrays.equals` compares **sub-array references** via regular `equals`, so it can fail even when the integers are identical.

### Complete Program A — `NestedArraysDemo.java`

```java
import java.util.Arrays;
import java.util.Objects;

public final class NestedArraysDemo {
    public static void main(String[] args) {
        int[][] left = {{1, 2}, {3, 4}};
        int[][] right = {{1, 2}, {3, 4}};

        System.out.println("sameReference=" + (left == right));
        System.out.println("objectsEquals=" + Objects.equals(left, right));
        System.out.println("arraysEquals=" + Arrays.equals(left, right));
        System.out.println("objectsDeepEquals=" + Objects.deepEquals(left, right));
        System.out.println("arraysDeepEquals=" + Arrays.deepEquals(left, right));
        System.out.println("deepHashEqual="
                + (Arrays.deepHashCode(left) == Arrays.deepHashCode(right)));

        right[1][1] = 5;
        System.out.println("afterMutation=" + Objects.deepEquals(left, right));
        System.out.println("right=" + Arrays.deepToString(right));
    }
}
```

Save with the exact filename and run:

```bash
javac --release 17 -encoding UTF-8 NestedArraysDemo.java
java NestedArraysDemo
```

**Exact stdout:**

```text
sameReference=false
objectsEquals=false
arraysEquals=false
objectsDeepEquals=true
arraysDeepEquals=true
deepHashEqual=true
afterMutation=false
right=[[1, 2], [3, 5]]
```

### 2.1. Reading the output step by step

- `sameReference=false`: the two outer `int[][]` arrays were created separately.
- `objectsEquals=false`: `Objects.equals` does not descend into arrays.
- `arraysEquals=false`: `Arrays.equals(Object[], Object[])` compares each outer-level element, but corresponding elements are distinct `int[]` objects, so they are not considered equal.
- `objectsDeepEquals=true`: `Objects.deepEquals` descends through sub-arrays to compare each integer.
- `arraysDeepEquals=true`: `int[][]` can be passed to `Arrays.deepEquals(Object[], Object[])`, so this API also descends into `int[]` arrays.
- `deepHashEqual=true`: two deeply equal structures produce the same `Arrays.deepHashCode` value at that point in time.
- After `right[1][1] = 5`, changing one value causes `Objects.deepEquals(left, right)` to become `false`.
- `Arrays.deepToString(right)` displays readable nested contents instead of the identity string such as `[[I@...` typically seen when printing arrays directly.

**Key takeaway:** Deep equality is a **result at the time of comparison**, not a permanent state or binding relationship between two arrays. Mutating one array afterward can immediately change the comparison result.

### 2.2. Why does `int[][]` work with `Arrays.deepEquals` while `int[]` does not?

Regarding Java types:

```java
int[][] matrix = {{1, 2}, {3, 4}};
Object[] outer = matrix; // VALID: each element is an int[]
```

However:

```java
int[] numbers = {1, 2};
// Object[] wrong = numbers; // INTENTIONALLY INVALID type-wise
```

Both snippets are **illustrative**, not standalone programs. `int[]` is an object, but it is not an `Object[]`. Conversely, `int[][]` is an array whose elements are `int[]` — a reference type — so it can be viewed as an `Object[]`.

Because `Arrays.deepEquals` only accepts two `Object[]` arguments, you cannot call it directly with two `int[]` arrays. For `int[]`, use `Arrays.equals(int[], int[])` or `Objects.deepEquals(Object, Object)` depending on your needs.

## 3. Mixed arrays: Object[] containing int[], long[], Object[], and null

Applications may use heterogeneous nested data structures: an `Object[]` containing an `int[]`, then another `Object[]` containing both a `String` and a `long[]`, followed possibly by a `null` element.

`Objects.deepEquals` handles **arrays inside arrays** when the sub-arrays are compatible reference arrays or primitive arrays. You do not need to manually unpack every leaf array into a uniform array type at the call site.

### Complete Program B — `MixedAndPrimitiveDemo.java`

```java
import java.util.Arrays;
import java.util.Objects;

public final class MixedAndPrimitiveDemo {
    public static void main(String[] args) {
        Object[] left = {
            new int[]{1, 2},
            new Object[]{"ready", new long[]{4L, 5L}},
            null
        };
        Object[] right = {
            new int[]{1, 2},
            new Object[]{"ready", new long[]{4L, 5L}},
            null
        };

        System.out.println("mixed=" + Objects.deepEquals(left, right));
        System.out.println("text=" + Arrays.deepToString(left));
        System.out.println("primitiveDeep="
                + Objects.deepEquals(new int[]{1, 2}, new int[]{1, 2}));
        System.out.println("primitiveShallow="
                + Objects.equals(new int[]{1, 2}, new int[]{1, 2}));
        System.out.println("differentPrimitiveType="
                + Objects.deepEquals(new int[]{1, 2}, new long[]{1L, 2L}));
        System.out.println("bothNull=" + Objects.deepEquals(null, null));
        System.out.println("oneNull=" + Objects.deepEquals(null, new int[]{1}));
        System.out.println("differentLength="
                + Objects.deepEquals(new int[]{1}, new int[]{1, 2}));
        System.out.println("sameReference="
                + Objects.deepEquals(left, left));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 MixedAndPrimitiveDemo.java
java MixedAndPrimitiveDemo
```

**Exact stdout:**

```text
mixed=true
text=[[1, 2], [ready, [4, 5]], null]
primitiveDeep=true
primitiveShallow=false
differentPrimitiveType=false
bothNull=true
oneNull=false
differentLength=false
sameReference=true
```

### 3.1. Why is `mixed=true`?

The two outer arrays match at every position:

1. Index 0 holds two `int[]` arrays with contents `1,2`; deep comparison logic compares each `int[]` element by element.
2. Index 1 holds two `Object[]` arrays. They contain the string `"ready"`, compared via `String.equals`, and two `long[]` arrays, compared by content.
3. Index 2 is `null` on both sides; corresponding `null` elements are considered equal.
4. Lengths and structures match, so it returns `true`.

Even though `left` and `right` contain newly allocated sub-arrays, they do not need to be the **same object** to be deeply equal. This is the practical value of `deepEquals` when testing matrices, parser outputs, or nested array structures.

### 3.2. Primitive arrays are not "auto-cast" during deep comparison

`Objects.deepEquals(new int[]{1,2}, new long[]{1L,2L})` returns `false`, even though the numeric values look identical. `int[]` and `long[]` are **two different primitive array types**, and the overloads comparing each type do not automatically widen `int` to `long`.

Similarly, `byte[]` compared against `short[]` does not become equal merely because they represent the same list of values. To treat them as equivalent under a business conversion rule, you must **normalize the data** before comparing rather than expecting `deepEquals` to interpret domain semantics.

### 3.3. `null` and length

- Both references `null` → `true`.
- One side `null`, the other an array → `false`.
- Two arrays with different element counts → `false`.
- Two empty arrays of compatible structures can yield → `true` even if different objects.
- Two multidimensional arrays with different shapes (e.g., `{{1,2}}` and `{{1},{2}}`) → `false`.

When writing parser tests, check **shape** as well, not just total element count or a few boundary values.

## 4. Comparison traversal: deep means "descend into arrays", not arbitrary objects

An approximate and useful mental model of `Objects.deepEquals(a,b)` is:

```text
objectsDeepEquals(a, b):
    if a and b are the same reference -> true
    if one side is null -> false
    if a, b are Object[] -> compare elements recursively
    if a, b are the same primitive array type -> Arrays.equals(matching overload)
    otherwise -> use the object's regular equals
```

This is an **explanatory model**, not source code copied from the JDK. The specialized comparisons for primitive arrays cover `boolean[]`, `byte[]`, `short[]`, `char[]`, `int[]`, `long[]`, `float[]`, and `double[]`.

There are three notable limitations:

1. If an element **is an array**, the algorithm can descend further.
2. If an element **is not an array**, the algorithm uses the object's existing `equals` — it does not reflectively inspect every internal field to compare.
3. If the structure contains **array reference cycles** (an array pointing directly or indirectly to itself), `Arrays.deepEquals` does not define a general useful behavior; do not casually use `deepEquals` for cyclic object graphs.

**Common point of confusion:** a Java `List` is not an array. A `List` can contain arrays, but calling `Objects.deepEquals(listA, listB)` does not automatically step into each array inside the list using `Arrays.deepEquals` rules. It relies on `List.equals`, and array elements retain regular identity semantics.

## 5. Boundaries with List, Map, and arrays as keys

### Complete Program C — `CollectionBoundaryDemo.java`

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class CollectionBoundaryDemo {
    public static void main(String[] args) {
        List<int[]> left = List.of(new int[]{1, 2});
        List<int[]> right = List.of(new int[]{1, 2});
        System.out.println("listOfArrays=" + Objects.deepEquals(left, right));
        System.out.println("arrayOfArrays="
                + Objects.deepEquals(
                    new Object[]{new int[]{1, 2}},
                    new Object[]{new int[]{1, 2}}));

        List<List<Integer>> a = List.of(List.of(1, 2));
        List<List<Integer>> b = List.of(List.of(1, 2));
        System.out.println("listOfLists=" + Objects.deepEquals(a, b));

        Map<String, int[]> mapA = Map.of("scores", new int[]{1, 2});
        Map<String, int[]> mapB = Map.of("scores", new int[]{1, 2});
        System.out.println("mapWithArrayValue=" + Objects.deepEquals(mapA, mapB));

        Map<int[], String> byArray = new HashMap<>();
        byArray.put(new int[]{1, 2}, "value");
        System.out.println("arrayAsKeyLookup=" + byArray.get(new int[]{1, 2}));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CollectionBoundaryDemo.java
java CollectionBoundaryDemo
```

Output:

```text
listOfArrays=false
arrayOfArrays=true
listOfLists=true
mapWithArrayValue=false
arrayAsKeyLookup=null
```

### 5.1. Why aren't lists containing arrays deeply equal?

`List<int[]> left` and `right` are two lists, each holding a separately allocated `int[]` array. `Objects.deepEquals(left,right)` does not see top-level arguments as arrays, so it uses `List.equals`. `List.equals` compares elements by their `equals`; the two `int[]` arrays have different references, so `false`.

Switching the top level to `Object[]{new int[]{...}}` in the `arrayOfArrays` experiment yields `true` because **deep array semantics** are now triggered.

**Do not conclude** that all nested lists compare by identity. With `List<List<Integer>>`, the inner lists implement `equals` element by element, so two lists with the same integers return `true` without needing special `Objects.deepEquals` handling. The outcome depends on the `equals` contract of the **element type**.

### 5.2. Why does a Map with array values return false?

Both `Map<String,int[]>` instances have the key `"scores"`, but their values are two different `int[]` arrays. `Map.equals` compares key/value pairs according to the map contract; array values do not automatically have content equality, so `false`. `Objects.deepEquals(mapA,mapB)` does not change that.

If **deep equality for a Map containing arrays** is required, you can:

- Normalize the value into a value type with proper `equals`/`hashCode`.
- Convert the array value into an immutable `List<Integer>` per domain rules **if** changing representation is appropriate and intentionally designed.
- Write a specialized comparator checking the key set and using `Objects.deepEquals` for **each array value**.
- Choose a domain data model with a consistent equality definition; do not "force" `Objects.deepEquals` to act as a general object-graph comparison tool.

### 5.3. Why is using an array as a HashMap key error-prone?

`HashMap`/`HashSet` use the **key object's** `equals` and `hashCode`. Arrays default to identity semantics, so a key created with `new int[]{1,2}` **will not** be found simply by passing a new array with identical contents. The line `arrayAsKeyLookup=null` illustrates this exact behavior.

Even though `Objects.deepEquals(new int[]{1,2},new int[]{1,2})` returns `true`, that **does not fix** the array's `equals/hashCode` contract inside a `HashMap`. If content-based keys are needed, use an immutable value object with proper `equals`/`hashCode`, or another application-defined key model.

**Avoid designing** a mutable key whose `hashCode` changes after being inserted into a hash collection. That is a separate hash-key stability bug to consider when wrapping arrays.

## 6. Edge cases: different shapes, inner nulls, component types

Not every difference between two arrays causes `deepEquals` to return false. For **two object arrays** whose corresponding elements are equal, the **runtime component class** of the two outer arrays can differ while contents remain deeply equal, because comparison focuses on the elements.

### Complete Program D — `DeepEqualsEdgeDemo.java`

```java
import java.util.Arrays;
import java.util.Objects;

public final class DeepEqualsEdgeDemo {
    public static void main(String[] args) {
        System.out.println("empty=" +
                Objects.deepEquals(new Object[0], new Object[0]));
        System.out.println("nestedNull=" +
                Objects.deepEquals(new Object[]{null, new int[]{2}},
                                   new Object[]{null, new int[]{2}}));
        System.out.println("shape=" +
                Objects.deepEquals(new int[][]{{1, 2}},
                                   new int[][]{{1}, {2}}));
        System.out.println("componentTypes=" +
                Objects.deepEquals(new Object[]{"x"}, new String[]{"x"}));
        Object[] same = {new int[]{4}};
        System.out.println("self=" + Objects.deepEquals(same, same));
        System.out.println("nestedHash=" +
                (Arrays.deepHashCode(new Object[]{new int[]{4}})
                 == Arrays.deepHashCode(new Object[]{new int[]{4}})));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DeepEqualsEdgeDemo.java
java DeepEqualsEdgeDemo
```

Output:

```text
empty=true
nestedNull=true
shape=false
componentTypes=true
self=true
nestedHash=true
```

### 6.1. Explaining the cases

- `empty=true`: two different empty object arrays are still deeply equal because there are no differing elements.
- `nestedNull=true`: positions containing `null` in both arrays are considered equal; the remaining `int[]` element has matching contents.
- `shape=false`: an outer array of length 1 with row `{1,2}` is not equal to an outer array of length 2 with rows `{1}` and `{2}`. Having the same total element count of 2 does not make the shapes equal.
- `componentTypes=true`: `new Object[]{"x"}` and `new String[]{"x"}` are two **reference arrays** whose corresponding elements are both the string `"x"`; deep comparison accepts them even though the outermost array component types differ. Therefore, do not describe `deepEquals` as "comparing exact array classes first and then comparing elements".
- `self=true`: the same object compared against itself. This is a same-reference check; there is no need to descend into each element to prove anything.
- `nestedHash=true`: structures containing an `int[]` with identical contents produce identical deep hash values.

### 6.2. Shape comparison is not set comparison

If data is matrix-shaped, two matrices may have the same sum and the same multiset of values yet differ in order/shape; `deepEquals` still returns `false`. It compares **corresponding positions**, without sorting, normalizing, or treating arrays as multisets.

For example:

```java
Objects.deepEquals(new int[]{1, 2}, new int[]{2, 1}) // false
```

This is an illustrative expression; if the domain treats two unordered collections of elements as equivalent, choose a different representation/algorithm. Do not mutate the original data by sorting in place if the caller still depends on the initial ordering.

## 7. Floating-point arrays: NaN and the sign of zero

When an array contains `float` or `double`, the comparison rules of `Arrays.equals` for primitive floating-point arrays have a few details that **differ from manually applying `==` element by element**:

- `NaN` values are considered equivalent according to floating-point array content rules, even though `Double.NaN == Double.NaN` evaluates to `false` at the numeric operator level.
- `+0.0` and `-0.0` are **distinguished** in floating-point array comparison, even though `+0.0 == -0.0` evaluates to `true` at the numeric operator level.
- This rule is tied to how `Arrays.equals` defines equality for `float[]`/`double[]`. When `Objects.deepEquals` encounters those primitive arrays, it follows the same semantics.

### Complete Program E — `FloatingAndHashDemo.java`

```java
import java.util.Arrays;
import java.util.Objects;

public final class FloatingAndHashDemo {
    public static void main(String[] args) {
        double[] a = {Double.NaN, +0.0d};
        double[] b = {Double.NaN, +0.0d};
        double[] c = {Double.NaN, -0.0d};

        System.out.println("nanAndSameZero=" + Objects.deepEquals(a, b));
        System.out.println("nanAndDifferentZero=" + Objects.deepEquals(a, c));

        Object[] left = {new int[]{2, 3}, new String[]{"ok"}};
        Object[] right = {new int[]{2, 3}, new String[]{"ok"}};
        System.out.println("deepEquals=" + Objects.deepEquals(left, right));
        System.out.println("deepHashMatch="
                + (Arrays.deepHashCode(left) == Arrays.deepHashCode(right)));
        System.out.println("shallowEquals=" + Arrays.equals(left, right));
        System.out.println("deepToString=" + Arrays.deepToString(left));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FloatingAndHashDemo.java
java FloatingAndHashDemo
```

Output:

```text
nanAndSameZero=true
nanAndDifferentZero=false
deepEquals=true
deepHashMatch=true
shallowEquals=false
deepToString=[[2, 3], [ok]]
```

**Application:** If a system handles scientific computing or measurement data and has domain-specific rules for `double` tolerance, `Objects.deepEquals` performs an **exact comparison per Java's array semantics**, not an approximate comparison. To accept two numbers differing by at most a threshold, you need a tolerance-aware comparator that explicitly accounts for `NaN`/infinities and specific numerical requirements.

## 8. Deep equality and hash codes

These two concepts often go hand in hand in Java's `equals/hashCode`. For **two cycle-free `Object[]` arrays** that are equal under `Arrays.deepEquals`, `Arrays.deepHashCode` provides a compatible hash function in principle: deeply equal structures produce equal deep hash codes.

```java
Object[] a = {new int[]{1, 2}, new String[]{"ok"}};
Object[] b = {new int[]{1, 2}, new String[]{"ok"}};

boolean same = Objects.deepEquals(a, b); // true
boolean sameHash = Arrays.deepHashCode(a) == Arrays.deepHashCode(b); // true
```

This is an illustrative snippet requiring `import java.util.Arrays` and `java.util.Objects`, verified by the programs above.

### 8.1. What must not be inferred from hashes

- **Equal deep hashes do not prove two structures are deeply equal**, because hash collisions can occur.
- `Arrays.deepHashCode(Object[])` only accepts `Object[]` at the outer level. For a 1D `int[]` use `Arrays.hashCode(int[])`; for `int[][]`, `Arrays.deepHashCode(int[][])` works because `int[][]` is an `Object[]`.
- `Objects.hashCode(a)` on an array does not turn into a deep hash. It invokes the object's `hashCode` contract, and arrays do not have content hashing by default.
- `Objects.hash(a)` is also not a general deep-hash mechanism for every array level; do not pick it simply because "Objects" is in its name.
- **`HashMap` still uses `key.equals` and `key.hashCode` per the key's own contract.** Calling `Objects.deepEquals` elsewhere does not turn an array into a content-based key.
- If defining a custom value wrapper that treats array fields as deeply equal, define both `equals` and `hashCode` consistently, and protect data from mutation after using it as a key if the key is mutable.

### 8.2. When is `Arrays.deepToString` needed?

`System.out.println(matrix)` typically prints an identity type/hash string for an array rather than showing its structural contents. For nested arrays whose outer level is `Object[]`, `Arrays.deepToString(matrix)` provides a readable string form. However, this is a **display/diagnostic tool**, not an equality definition, and its string output should not be used for content comparison in production.

Do not use `Arrays.deepToString(a).equals(Arrays.deepToString(b))` in place of `deepEquals`: text representation is meant for reading/logging, may not be unique, or may be affected by sub-objects' `toString`. Comparing **values/types** with an API carrying the right contract is clearer.

## 9. Design limitations to recognize

### 9.1. Does not handle arbitrary object graphs

Suppose a `record` or POJO class contains an `int[]`. `Objects.deepEquals(recordA,recordB)` does not automatically open fields to compare arrays: it uses that object type's `equals` contract. If that type's `equals` only compares the array by identity, `deepEquals` at the object level still returns `false` when the two array fields were allocated separately.

If you want **value equality for a domain object with array fields**, explicitly define how to compare them in the domain type's `equals` and `hashCode`. You may need `Arrays.equals` or `Objects.deepEquals` directly on **the fields**, rather than calling `Objects.deepEquals` once on the whole object and expecting it to infer the entire tree.

### 9.2. Cyclic structures (cyclic arrays)

An `Object[]` array can contain itself or contain another array pointing back to it:

```java
Object[] cyclic = new Object[1];
cyclic[0] = cyclic;
```

This is an **illustrative snippet**, not a standalone program. The `Arrays.deepEquals` specification states that behavior is undefined for an array that contains itself directly or indirectly through other arrays. Comparing two different cyclic structures can cause non-terminating recursion or a `StackOverflowError` on concrete implementations.

**Do not use `Objects.deepEquals` as a graph-isomorphism algorithm** or assume it detects and handles cycles in all cases. If data contains cycles, design a comparator with **visited identity pairs** and domain-specific equivalence rules.

### 9.3. Large or deeply nested arrays

Complexity depends on the number of elements inspected and the cost of `equals` on leaf objects. For large structures, the cost can be substantial; very deeply nested arrays also incur recursion overhead. Do not assume `deepEquals` is always cheap just because the call is a single line.

Do not draw performance conclusions from un-warmed microbenchmarks. When performance actually matters, benchmark on the application's structures, sizes, and usage patterns; consider short-circuiting and data characteristics. Adding ad-hoc caching/hashing can be wrong if arrays are mutable.

### 9.4. Mutability and concurrent modification

Arrays are mutable. `Objects.deepEquals` inspects values read during the comparison; it **does not take a consistent snapshot** and does not automatically synchronize across threads. If another thread mutates elements mid-comparison, results may be unstable or fail to reflect an intended business snapshot.

For data requiring consistent comparison, design appropriate ownership, synchronization, immutable snapshots, or defensive copies. **Do not** treat `deepEquals` as a concurrency solution.

### 9.5. Not a deep copy

Deep equality **does not** imply two structures are completely independent, nor does it clone anything. Two arrays can share sub-arrays or leaf object references; `Objects.deepEquals` still simply returns a boolean. If you need to copy a data structure to prevent mutation, perform cloning/copying separately at the appropriate depth.

## 10. Choosing a function by scenario

| Data to compare | Usually suitable API | Reason |
| --- | --- | --- |
| 1D `int[]` | `Arrays.equals(int[], int[])` or `Objects.deepEquals` | Compares integers element by element |
| `int[][]` | `Arrays.deepEquals(int[][], int[][])` or `Objects.deepEquals` | Compares each sub-array |
| 1D `String[]` | `Arrays.equals(String[], String[])` or `Objects.deepEquals` | Compares `String.equals` at each position |
| `Object[]` with nested `int[]`, `long[]`, `Object[]` | `Objects.deepEquals` or `Arrays.deepEquals` | Compares both primitive arrays and object arrays |
| Two objects that may be `null` or unsure if arrays | `Objects.deepEquals` when special array handling is desired | Null-safe, falls back to non-array `equals` |
| Two `List<Integer>` | `List.equals`/`Objects.equals` | Lists have element-wise value equality |
| Two `List<int[]>` | Custom domain comparator | `List.equals` does not deep-compare array elements |
| Two `Map<String,int[]>` | Custom domain comparator / proper value type | `Map.equals` does not deep-compare array values |
| Array as a `Map` key | Not recommended when content-key is wanted | Array keys default to identity semantics |
| Cyclic array structures | Cycle-tracking comparator | `Arrays.deepEquals` has no general contract for cycles |
| `double[]` arrays needing tolerance | Dedicated numeric comparator | `deepEquals` is exact per `Arrays.equals` rules |

### 10.1. Short decision workflow

1. **Are both variables arrays?** If not, understand the object type's `equals` first.
2. **1D array or nested?** 1D primitive uses explicit `Arrays.equals`; nested considers `Objects.deepEquals`, or `Arrays.deepEquals` if top-level is `Object[]`.
3. **Are there primitive arrays at any level?** Primitive overloads are used during deep comparison; element types are not automatically converted.
4. **Are arrays inside a List/Map/record?** Do not assume recursive equality crosses non-array object boundaries.
5. **Are there cycles, concurrent mutation, or time limits?** Define dedicated algorithms/ownership.
6. **Is `equals/hashCode` needed for a domain key?** Keep both contracts consistent rather than using `deepEquals` outside the object as a substitute.

## 11. Minimum test suite to include

When using `Objects.deepEquals` to verify parser outputs, data tables, matrices, or an API returning nested arrays, write tests for at least these cases:

| Case | A | B | Expected |
| --- | --- | --- | --- |
| Same reference | `int[][] x` | `x` | `true` |
| Two separate sub-arrays with same data | `{{1,2},{3,4}}` | `{{1,2},{3,4}}` | `true` |
| One element changed | `{{1,2}}` | `{{1,9}}` | `false` |
| Different lengths | `{1}` | `{1,2}` | `false` |
| Different shapes | `{{1,2}}` | `{{1},{2}}` | `false` |
| Both null | `null` | `null` | `true` |
| One null | `null` | `new int[]{1}` | `false` |
| Different primitive array types | `new int[]{1}` | `new long[]{1L}` | `false` |
| Mixed array with null | `Object[]{int[], null}` | Matching contents | `true` |
| Lists containing separately created arrays | `List<int[]>` | `List<int[]>` same numbers | `false` with `Objects.deepEquals` |
| Floating NaN | `double[]{NaN}` | `double[]{NaN}` | `true` |
| Sign of zero | `double[]{+0.0}` | `double[]{-0.0}` | `false` |

If no automated testing library is available, you can write a helper `require(boolean condition, String label)` throwing `AssertionError` when the condition is false. With JUnit, `assertArrayEquals` also has suitable overloads for arrays; however, read the exact contract of the assertion and nested data types carefully. Do not confuse an assertion that only compares 1D arrays with deep comparison for arbitrary structures.

### 11.1. Compile-time negative test: `Arrays.deepEquals` does not accept `int[]` directly

Save into `BadDeepEquals.java` (a file **intentionally failing to compile**):

```java
import java.util.Arrays;

public final class BadDeepEquals {
    public static void main(String[] args) {
        int[] a = {1, 2};
        int[] b = {1, 2};
        System.out.println(Arrays.deepEquals(a, b));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BadDeepEquals.java
```

Expected: **FAIL**, because `Arrays.deepEquals` requires `Object[]` at the outer level and does not accept a 1D `int[]`. This is a **compile-time error**, not a `false` result of a runtime comparison. Fix with:

```java
System.out.println(Arrays.equals(a, b));  // true
// Or:
System.out.println(Objects.deepEquals(a, b)); // true
```

The two fixed lines are **illustrative snippets** requiring `import java.util.Arrays` and `java.util.Objects`, placed in the same scope where `a` and `b` are declared.

### 11.2. Contract test when an array is mutated

Start from two identical matrices and verify `true`. Mutate one element on one side and verify `false`. Restore the old value and verify `true`. This confirms the comparison relies on **contents at runtime**, without creating a snapshot or caching the result.

### 11.3. Checking hash results properly

If you use `Arrays.deepHashCode(Object[])` to generate a hash value on a valid structure:

- For two deeply equal arrays, check that their hashes are equal.
- **Do not** use equal hashes as confirmation of `deepEquals` because collisions can occur.
- If the structure is mutable, the hash can change with contents; do not use it as a fixed hash key while data is still being modified.
- Do not replace `Arrays.deepHashCode` with `Objects.hashCode` when deep hashing of arrays is needed.

## 12. Common mistakes and fixes

### 12.1. Comparing two matrices with `Objects.equals`

Problem: two new `int[][]` matrices have identical contents, yet `Objects.equals` returns `false` because of array identity semantics.

Fix: use `Objects.deepEquals(a,b)` or `Arrays.deepEquals(a,b)` with the appropriate types.

### 12.2. Using `Arrays.equals` for nested matrices

Problem: the `Arrays.equals(Object[],Object[])` overload compares outer-level elements with regular `equals`; two separate `int[]` sub-arrays are not equal.

Fix: if comparing nested contents, use `Arrays.deepEquals`/`Objects.deepEquals`.

### 12.3. Trying to cast `int[]` to `Object[]`

Problem: `int[]` is not an `Object[]`; a forced cast cannot solve it.

Fix: call the `Arrays.equals(int[], int[])` overload or use `Objects.deepEquals` directly.

### 12.4. Thinking deepEquals deeply compares List/Map as well

Problem: for non-array objects, the mechanism uses that type's `equals`. `List<int[]>` and `Map<String,int[]>` may not be equal by array contents.

Fix: design a dedicated comparator or convert data into value types with proper equality.

### 12.5. Using an array as a content-based HashMap key

Problem: HashMap does not switch to `Objects.deepEquals`; it uses the array's default `equals/hashCode`.

Fix: use an immutable value key or a wrapper with consistent `equals/hashCode`.

### 12.6. Using equal hashes as the final check

Problem: hash collisions can happen; matching hashes are only a consistency signal, not proof of equality.

Fix: use `Objects.deepEquals` when comparison results are needed, and use hashing as a supporting mechanism per contract.

### 12.7. Using `deepToString` for comparison

Problem: this is a representation helper for diagnostics and carries no equality contract. Strings may fail to distinguish distinct objects.

Fix: use an appropriate equality method.

### 12.8. Thinking `deepEquals` checks sets/multisets

Problem: arrays preserve **order and shape**. `{1,2}` differs from `{2,1}`; `{{1,2}}` differs from `{{1},{2}}`.

Fix: if the problem is order-independent, define dedicated normalization rules.

### 12.9. Ignoring cycles in the input

Problem: an array can reference itself. `Arrays.deepEquals` does not guarantee deterministic behavior for cyclic structures.

Fix: avoid using it for cyclic graphs; use a comparator with a visited-pair policy when genuinely needed.

### 12.10. Assuming an equality result cannot change

Problem: arrays are mutable; the `deepEquals` result can change after an assignment or due to concurrent thread mutation during comparison.

Fix: manage ownership/synchronization or compare immutable snapshots when consistency is required.

### 12.11. Using `deepEquals` as an approximate `double` comparison

Problem: the API has no epsilon parameter; and it has specific rules for `NaN`, `+0.0`, and `-0.0`.

Fix: if the domain allows tolerance, use a dedicated comparator with clearly defined `NaN`/infinity/tolerance rules.

## 13. Practice exercises

**Exercise 1 — Trace without running:** Given `int[][] a={{1,2},{3,4}}` and `b` with identical elements allocated separately, predict `a==b`, `Objects.equals(a,b)`, `Arrays.equals(a,b)`, `Objects.deepEquals(a,b)` and explain which level is being compared.

**Exercise 2 — Write a matrix test:** Create two jagged `String[][]` matrices with differing row lengths but identical structure and contents. Verify `true`; modify one string in a row and verify `false`.

**Exercise 3 — Mixing primitive arrays:** Write two `Object[]` arrays containing `byte[]`, `double[]`, and an `Object[]` with `null` inside. Use `deepEquals` and `deepToString`; then change one leaf `byte`.

**Exercise 4 — Shape:** Compare `int[][]{{1,2}}` and `int[][]{{1},{2}}`. Both sides have the same total element count, so why does `deepEquals` return `false`?

**Exercise 5 — Lists containing arrays:** Prove that `Objects.deepEquals(List.of(new int[]{1}), List.of(new int[]{1}))` yields a different result from comparing `new Object[]{new int[]{1}}` on both sides. Propose a suitable comparator for `List<int[]>`.

**Exercise 6 — Map keys:** Insert `new int[]{1,2}` into a `HashMap<int[],String>` as a key, then look it up with a new array having the same contents. Why is it not found? If a content-key is desired, propose an immutable value object.

**Exercise 7 — Hashing:** Given two `Object[]` arrays containing matching sub-arrays, check that `Arrays.deepHashCode` values match. Why must `hashA==hashB` not be used in place of `Objects.deepEquals(a,b)`?

**Exercise 8 — Floating-point edge cases:** Predict the outcome when comparing `double[]{Double.NaN,+0.0}` against an identical copy, and then against `double[]{Double.NaN,-0.0}`. Why can using `==` on each leaf yield different semantics?

**Exercise 9 — Cycles:** Create a self-referencing `Object[]` to observe the hazard, while **not running deep comparison of two different cycles** in a production program. Write pseudocode for a comparator with a visited reference-pair set and define the required equivalence criterion.

**Exercise 10 — API review:** A public method accepts `Object payload` from users and calls `Objects.deepEquals(payload, expected)`. List questions about data types, mutability, size limits, cycles, and the `equals` contract of non-array leaves before considering that comparison sufficient.

### Checklist when using in production code

- [ ] Verified that the data is genuinely nested arrays, not List/Map or POJOs.
- [ ] Selected `Objects.deepEquals` or `Arrays.deepEquals` matching the top-level type.
- [ ] Understood that `int[][]` is an `Object[]` while `int[]` is not an `Object[]`.
- [ ] Included tests for null, empty, different shapes, different leaf values, and different primitive types.
- [ ] Included tests for `String[]` and object leaves with custom `equals`.
- [ ] Did not assume deep comparison automatically handles collections containing arrays.
- [ ] Did not use arrays as content keys without a wrapper providing proper equals/hashCode.
- [ ] Did not infer deep equality from equal hashes.
- [ ] Did not use `deepToString` as a comparator.
- [ ] Established policies for cyclic, overly deep/large, or concurrently mutated data.
- [ ] Did not replace deep comparison with "string comparison" or an invalid cast.
- [ ] Ran examples on a supported JDK and checked stdout.

## Official documentation that still applies

- [Java SE 17 — `java.util.Objects` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html): `deepEquals(Object,Object)`, `equals`, and null semantics.
- [Java SE 17 — `java.util.Arrays` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html): `deepEquals(Object[],Object[])`, `equals`/`hashCode` overloads, `deepHashCode`, and `deepToString`; note the caveat regarding arrays containing cycles.
- [Java Language Specification 17 — Arrays, Chapter 10](https://docs.oracle.com/javase/specs/jls/se17/html/jls-10.html): array types, multidimensional arrays, and the relationship between primitive arrays and reference arrays.
- [Java Language Specification 17 — `4.3 Reference Types and Values](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.3): arrays as reference types, meaning of reference values.
- [Java SE 17 — `java.util.List` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html): `List.equals` contract to understand why `List<int[]>` is not deep-compared like arrays.
- [Java SE 17 — `java.util.Map` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html): `Map.equals` and key/value contracts.

**In summary:** `Objects.deepEquals` is a solid choice when you want to **compare the contents of nested arrays**, including arrays containing primitive arrays and `null`. It does not turn Java into a language with default deep equality for every List, Map, or object graph. Always identify array boundaries, distinguish equality from hashing, and pay attention to shape, mutation, cycles, and data-type contracts before applying it.