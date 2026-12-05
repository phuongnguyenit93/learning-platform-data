# Implicit Array Packing of Varargs Arguments

## 1. Varargs makes syntax flexible, yet the parameter is still an array

Java 5 introduced *variable arity parameters*, commonly called **varargs**, with the syntax `T...`. A method can accept a flexible number of arguments like `printTags("java")`, `printTags("java", "api")`, or `printTags()`, yet inside the method, the `T...` parameter **is used as an array `T[]`**. When a call uses varargs form, the compiler prepares an array to hold the arguments and passes that array to the method.

This is foundational knowledge in the `JAVA_VERSION_JAVA5` module because varargs continues to appear in modern Java APIs, from string formatting methods to utility functions accepting multiple values. Properly understanding array creation, passing an existing array, and reference sharing helps write APIs consistent with collections, generics, boxing, and data-safety rules.

After this lesson, you will be able to:

- Explain how `T...` becomes `T[]` in the method body and at the call site.
- Distinguish between **the compiler creating a new array** and **passing an existing array directly**.
- Handle zero-argument calls, `null` arguments, and `null` arrays properly.
- Explain why an existing array can be modified when a varargs method mutates elements.
- Identify temporary array overhead, boxing/unboxing costs, and generic varargs risks.

## 2. `T...` syntax and declaration rules

~~~java
public final class Tags {
    public static void printTags(String prefix, String... tags) {
        System.out.println(prefix + ": " + tags.length + " tags");
        for (String tag : tags) {
            System.out.println(tag);
        }
    }

    public static void main(String[] args) {
        printTags("none");                   // 0 phần tử
        printTags("one", "api");             // 1 phần tử
        printTags("many", "api", "java");     // 2 phần tử
        printTags("array", new String[]{"a", "b"}); // Truyền mảng có sẵn
    }
}
~~~

`String... tags` is declared in the parameter list as one parameter, while inside the method `tags` is `String[]`. Therefore you can use `tags.length`, access `tags[i]`, and iterate with `for-each`. There is no special runtime data type named "varargs list".

Important syntax constraints:

1. A method is allowed to have **at most one** varargs parameter.
2. The varargs parameter **must be at the end** of the parameter list; mandatory parameters come before it.
3. The number of arguments corresponding to the varargs part can be **0 or more**.
4. The element type can be primitive (`int...`), a reference type (`String...`), an array (`String[]...`), or a generic type complying with Java's rules.
5. `String...` and `String[]` correspond to the same array parameter form at the method signature level; **you cannot** declare two overloads differing only in `...` and `[]`.

For example, `send(String topic, String... messages)` requires at least one `topic` argument, while allowing zero `messages`. Unlike some other languages, Java varargs is an **array**-based mechanism and does not automatically convert into a `List` or collection.

## 3. How does the compiler pack arguments?

Consider the method:

~~~java
static int sum(int... numbers) {
    int total = 0;
    for (int number : numbers) {
        total += number;
    }
    return total;
}
~~~

At the call-semantics level, the **variable arity** calls below are equivalent to passing an array:

| Call syntax | How packing at the call site is modeled |
| --- | --- |
| `sum()` | `sum(new int[0])` |
| `sum(4)` | `sum(new int[]{4})` |
| `sum(4, 7, 9)` | `sum(new int[]{4, 7, 9})` |
| `sum(new int[]{4, 7})` | Directly passes the created `int[]` array, without wrapping it in another array |
| `int[] input = {4, 7}; sum(input)` | Passes the `input` array reference, without repacking |

The lines on the right serve to **explain the transformation rule**, not to require every JVM version to always allocate a physical array object: the compiler/JIT can optimize allocations away when proven safe. From a programming standpoint, a varargs call has array-passing semantics; code should not rely on predicting optimizations for correctness.

Diagram:

~~~text
sum(4, 7, 9)
    |
    | lời gọi variable arity
    v
new int[]{4, 7, 9}
    |
    | truyền tham chiếu mảng
    v
sum(int[] numbers)
    |
    +--> numbers.length == 3
    +--> numbers[0] == 4
    +--> numbers[1] == 7
    +--> numbers[2] == 9
~~~

There are two important points:

- **Packing happens on the caller side**, when a discrete list of arguments needs to be converted into an array; it is not re-executed each time the method reads `numbers`.
- The method receives an actual `int[]`. If the caller already has a matching array, Java can invoke it in **fixed arity** form and pass that array reference directly.

Varargs is simply a syntactic form that allows more flexible calls; it does not change how a Java method uses arrays internally.

## 4. Two different call paths: separate arguments vs. an existing array

This is the easiest place to introduce bugs when writing a method capable of modifying array contents.

~~~java
public final class ArraySharingDemo {
    static void setFirstToZero(int... numbers) {
        if (numbers.length > 0) {
            numbers[0] = 0;
        }
    }

    public static void main(String[] args) {
        setFirstToZero(5, 6);       // Mảng cho lời gọi này do Java đóng gói
        int[] source = {5, 6};
        setFirstToZero(source);     // Nhận trực tiếp chính mảng source
        System.out.println(source[0]); // 0: phương thức đã sửa mảng của caller
    }
}
~~~

For `setFirstToZero(5, 6)`, the array is prepared for the varargs call. The caller does not hold a separate array reference to observe changes. For `setFirstToZero(source)`, the method receives the `source` reference itself, so `numbers[0] = 0` mutates the array owned by the caller.

This distinction directly affects the API contract:

| Behavior | Consequence |
| --- | --- |
| Only reading the varargs array in the method | Usually most predictable; does not mutate the caller's array argument |
| Writing array elements | May mutate the array passed directly by the caller |
| Retaining the varargs reference for later use | May observe later changes by the caller and cause internal state to be mutated unintentionally |
| Returning the varargs reference directly outside | The recipient may modify array contents; other parties sharing the array will see changes |
| Copying the array when independent ownership is needed | Reduces the risk of unintended content sharing |

If an API needs to store elements long-term or modify them without affecting the caller, consider a **defensive copy**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class TagConfig {
    private final String[] tags;

    public TagConfig(String... tags) {
        Objects.requireNonNull(tags, "tags must not be null");
        this.tags = Arrays.copyOf(tags, tags.length);
    }

    public String[] tags() {
        return Arrays.copyOf(tags, tags.length);
    }
}
~~~

Here copying protects the array structure, yet it is only a **shallow copy**: reference elements still point to the same objects. With immutable `String`s that is usually fine; if elements are mutable objects, ownership contracts and immutability must be examined more deeply.

## 5. Zero arguments, one `null`, and a `null` array are three different cases

With reference-type varargs such as `String...`, the calls below can have completely different meanings:

~~~java
public final class NullVarargsDemo {
    static void inspect(String... values) {
        if (values == null) {
            System.out.println("Null array");
        } else {
            System.out.println("Array length: " + values.length);
        }
    }

    public static void main(String[] args) {
        inspect();                  // Array length: 0
        inspect((String) null);     // Array length: 1 (phần tử duy nhất là null)
        inspect((String[]) null);   // Null array
    }
}
~~~

- `inspect()`: a call passing no elements; Java packs an empty array; the `values` parameter **is not `null`**.
- `inspect((String) null)`: one argument of type `String`, packed into a `String[]` array containing **one `null` element**.
- `inspect((String[]) null)`: the argument is a `null` array reference itself, passed straight to the method.

In particular, `inspect(null)` without a cast can be interpreted by the compiler as a fixed-arity call with a `null` `String[]` array, accompanied by a warning because the syntax easily causes confusion. Therefore, **cast explicitly** when intentionally passing `null` for a single element or for the entire array. Naturally, an API can actively specify that it does not accept a `null` array and check using `Objects.requireNonNull`.

Note further: `inspect((String) null)` does not guarantee all elements in the array are non-`null`. If the contract disallows `null` elements, the method still needs to validate each element before use.

## 6. Passing a subarray of a reference type and the primitive case

Varargs with reference types has an important detail: **arrays are objects and have their own type rules**. For example, `String[]` is a form of `Object[]`, whereas `int[]` is not an `Object[]` (even though `int[]` itself is still an `Object`).

~~~java
public final class ObjectVarargsDemo {
    static void inspect(Object... items) {
        System.out.println("length = " + items.length);
    }

    public static void main(String[] args) {
        String[] strings = {"a", "b"};
        int[] ints = {1, 2};

        inspect(strings);           // length = 2: String[] dùng trực tiếp như Object[]
        inspect((Object) strings);  // length = 1: một phần tử là String[]
        inspect(ints);              // length = 1: một phần tử là int[]
    }
}
~~~

With `inspect(strings)`, the compiler may warn of an ambiguous/confusing varargs call if the parameter is declared `Object...`; this does not change the fact that `String[]` is compatible with `Object[]` and is passed as the varargs array. If you **want to treat the whole array as exactly one element**, use `inspect((Object) strings)` or `inspect(new Object[]{strings})`.

If `inspect(Object... items)` tries to assign an `Integer` element into an array whose actual runtime type is `String[]`, the JVM can throw `ArrayStoreException`. That is the runtime array type-check rule; varargs does not remove it.

Case related to collections:

~~~java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("a", "b");
List<int[]> oneArray = Arrays.asList(new int[]{1, 2});
~~~

`Arrays.asList` accepts `T...`. With two strings, the arguments are packed into an array of `String`s. With `int[]`, the entire primitive array is a single element object of the list, so the result has one element of type `int[]`. Do not confuse `int[]` with automatically converting to `Integer[]`: Java **does not** automatically box a whole primitive array into a wrapper array.

## 7. Varargs, boxing, and overload resolution

Arguments must also obey Java's type conversion rules. With `int...`, calls like `add(1, 2)` can pack integers into `int[]`, without requiring creating an `Integer` for each element. With `Integer...` or `Object...`, passing primitives can lead to **boxing** before placing elements into the reference array.

~~~java
static void addAll(int... values) { /* đọc int[] */ }
static void collect(Integer... values) { /* đọc Integer[] */ }
static void report(Object... values) { /* đọc Object[] */ }

// Bên trong phương thức bất kỳ:
addAll(1, 2, 3);    // Thành int[] cho lời gọi varargs
collect(1, 2, 3);   // Boxing int thành Integer, rồi đưa vào Integer[]
report(1, true);    // Boxing thành Integer và Boolean trong Object[]
~~~

Do not treat `...` as a mechanism that "automatically understands every array": `addAll(ints)` can accept `int[]` directly, but `collect(ints)` does not accept `int[]` directly if `ints` has type `int[]`, because `int[]` does not convert to `Integer[]`.

**Overload selection:** A call is first checked for applicability as a normal (fixed-arity) method; only when needed is the varargs method considered in the variable-arity phase. Thus adding an overload can change which method is invoked:

~~~java
public final class OverloadDemo {
    static void emit(Object item) {
        System.out.println("one object");
    }

    static void emit(Object... items) {
        System.out.println("varargs array");
    }

    public static void main(String[] args) {
        emit("x");                   // one object
        emit("x", "y");              // varargs array
        emit(new Object[]{"x"});    // varargs array (đối số Object[] có sẵn)
    }
}
~~~

`emit("x")` finds the `emit(Object)` overload in the fixed-arity phase, whereas `emit("x", "y")` needs a method accepting multiple arguments. Therefore, when designing public APIs, consider overloads that may cause confusion and avoid relying on an assumption that "having `...` means Java always picks that method".

## 8. Varargs with generics: beware of arrays whose type cannot be fully checked

A parameter such as `List<String>... groups` has array type `List<String>[]` in the method body. However, generic parameterization information undergoes *type erasure*, so this generic array can cause **heap pollution** if the program writes values of the wrong type into it.

Example illustrating an **unsafe** method:

~~~java
import java.util.List;

static void unsafe(List<String>... groups) {
    Object[] array = groups;            // Mảng có tính hiệp biến
    array[0] = List.of(123);            // Ghi List<Integer> vào vị trí mảng
    String value = groups[0].get(0);    // Có thể ném ClassCastException
}
~~~

The example uses `List.of` from Java 9 onward to illustrate a situation still relevant in modern Java. The array only checks the `List[]` type at runtime and does not verify that the `List`'s elements are `String`; hence the method can cause `ClassCastException`. The compiler usually warns when declaring or calling generic varargs if safety cannot be proven.

If the method **only reads** the passed lists, does not write values of the wrong type, and does not leak the varargs array where it could be mutated, it can be designed safely:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class Lists {
    @SafeVarargs
    public static <T> List<T> concatenate(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }
}
~~~

`@SafeVarargs` is a **promise about the safety of the method body**, not a mechanism that makes a method safe by itself. It can be used on appropriate static, final methods, and constructors; Java 9 onward also permits it on private instance methods. Do not use this annotation to hide warnings if the method writes into the generic array, returns the array for others to mutate, or forwards the array where heap pollution can occur.

If the API already has a collection, using `Collection<T>` or `List<T>` directly can be clearer than going through a generic varargs array.

## 9. Cost, API choices, and defensive contracts

The cost of varargs comes from both **the array holding elements** and possibly **element boxing/objects**; the difference depends on element type and call form.

| Scenario | What to consider |
| --- | --- |
| `sum(int... values)` with several separate `int`s | Has an `int[]` array for the variable-arity call; no per-number boxing needed |
| `log(Object... args)` with primitive numbers/booleans | Has an `Object[]` array; each primitive may be boxed before insertion |
| Passing an existing `int[]` to `sum(int...)` | Directly passes the existing array; watch out for reference sharing |
| Calling varargs inside a very hot loop | Temporary arrays or boxing can cost overhead; measure with a profiler/benchmark before optimizing |
| Method retains the varargs reference | Needs ownership control and copying if the contract requires it |
| API with many elements or frequent reuse | Consider accepting `List<T>`/`Collection<T>` or an explicit array instead of a varargs convenience |

The JIT can eliminate some allocations if it proves no observable effect on the outcome; therefore do not claim every varargs call allocates a physical new array. When optimizing a frequently called API, **measure actual cost** before changing the design.

For public varargs methods, state three things in the contract:

1. **Is a `null` array valid?** For example, reject with `Objects.requireNonNull(values)`.
2. **Are `null` elements valid?** If not, check each element.
3. **Does the method modify or retain the array?** If not, keep read-only behavior and do not let the reference escape; if so, explain or copy explicitly.

Example of a read-only API that rejects `null` in the right places:

~~~java
import java.util.Objects;

public final class MessageJoiner {
    public static String join(String separator, String... parts) {
        Objects.requireNonNull(separator, "separator");
        Objects.requireNonNull(parts, "parts");

        StringBuilder builder = new StringBuilder();
        for (int i = 0; i < parts.length; i++) {
            String part = Objects.requireNonNull(parts[i], "part");
            if (i > 0) {
                builder.append(separator);
            }
            builder.append(part);
        }
        return builder.toString();
    }

    public static void main(String[] args) {
        System.out.println(join("/"));               // ""
        System.out.println(join("/", "api", "java")); // "api/java"
    }
}
~~~

Java methods like `String.format(...)` also use varargs. The convenience when calling `format("%s=%d", "count", 3)` relies on a reference-type argument array and appropriate boxing; formatting correctness still depends on the receiving method's own rules.

## 10. Exercise: observing packing behavior

Given the following standalone code snippet:

~~~java
public final class VarargsQuestions {
    static void inspect(Object... args) {
        if (args == null) {
            System.out.println("null-array");
        } else {
            System.out.println(args.length);
        }
    }

    public static void main(String[] args) {
        inspect();
        inspect(1, 2, 3);
        inspect(new String[]{"a", "b"});
        inspect((Object) new String[]{"a", "b"});
        inspect((Object[]) null);
        inspect((Object) null);
    }
}
~~~

Predict the output of each line, explain which part is the **varargs array**, which part is **a single element of array type**, which part is a **`null` array**, and identify where `int` boxing occurs.

### Self-check hints

- `inspect()` prints `0`: zero arguments -> empty array.
- `inspect(1, 2, 3)` prints `3`: three numbers are boxed into `Integer` and placed into `Object[]`.
- `inspect(new String[]{"a", "b"})` prints `2`: `String[]` is compatible with `Object[]`, so it is passed directly as the varargs array.
- `inspect((Object) new String[]{"a", "b"})` prints `1`: casting to `Object` makes the whole array become a single element of `Object[]`.
- `inspect((Object[]) null)` prints `null-array`: the entire array is `null`.
- `inspect((Object) null)` prints `1`: there is only one `null` element.

## 11. Takeaways when designing programs

`T...` lets callers pass arguments flexibly, while on the method side it remains `T[]`. With separate arguments, Java performs array packing at a variable-arity call; with a compatible existing array, the array is normally passed as the same reference. This very difference gives rise to bugs involving `null`, array sharing/mutation, overloads, boxing, and generic varargs. Designing APIs with clear contracts, reading arrays safely, and only optimizing temporary arrays when backed by measurements is the right way to apply varargs in modern Java.
