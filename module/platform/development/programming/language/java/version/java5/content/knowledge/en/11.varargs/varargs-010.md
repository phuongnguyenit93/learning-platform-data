# Consequences of Mutating or Exposing the Varargs Array

Since Java 5, **varargs** (variable-length arguments) allows a method to accept a flexible number of arguments with the `T...` syntax. This style is very convenient for methods processing a group of values, yet inside the method, the varargs parameter **is still a mutable `T[]` array**. If code modifies array elements or retains/returns the array reference, those changes can directly affect the caller's data.

This is an API design issue that remains important in modern Java: whether a method's contract allows mutating input data, whether an object is protected from external modification, and how to prevent unintended reference sharing. With generic varargs, exposing the array can also lead to **heap pollution** and runtime type errors.

**Lesson goals:** understand how arrays are created and passed when calling varargs; recognize input array mutation, array exposure, and reference retention; apply **defensive copying** when needed; use collections appropriately; and identify safety conditions for `@SafeVarargs`.

> Scope: varargs is a feature from Java 5; this lesson focuses on usages still relevant today. Supporting APIs introduced after Java 5, such as `Objects.requireNonNull` (Java 7), `@SafeVarargs` (Java 7), and `List.copyOf` (Java 10), are explicitly noted where used.

## 1. Varargs is a real array, not a special collection

Method:

```java
static void show(String... values) {
    System.out.println(values.getClass().isArray()); // true nếu values != null
    System.out.println(values.length);
}
```

It can be called in multiple ways:

```java
show();                              // 0 phần tử
show("A");                           // 1 phần tử
show("A", "B", "C");                 // 3 phần tử
show(new String[] {"A", "B", "C"});  // 3 phần tử
```

In the method body, `values` always has **declared type `String[]`**. What matters is the origin of the array:

| Calling style | Array received by the method | Relationship with the caller |
| --- | --- | --- |
| `show()` | An empty array serving the varargs call | Caller did not pass an existing array |
| `show("A", "B")` | An array created to hold the varargs arguments | Usually a temporary array dedicated to this call |
| `show(existing)` where `existing` is `String[]` | The `existing` array itself is passed in | Caller and callee hold the same array reference |
| `show((String[]) null)` | A `null` array reference | No array to read or modify |
| `show((String) null)` | A one-element array containing `null` | Different from passing the whole array as `null` |

In Java's semantics, a call with multiple individual arguments is executed through the corresponding varargs array. The JVM/JIT may optimize away certain allocations, so you should not infer from syntax alone that a specific runtime allocation cost always occurs. **Reference sharing mechanics** must still be evaluated according to how arguments are passed.

### Example demonstrating two different calling styles

```java
class VarargsArrayDemo {
    static void replaceFirst(String... values) {
        if (values.length > 0) {
            values[0] = "REPLACED";
        }
    }

    public static void main(String[] args) {
        String[] source = {"A", "B"};
        replaceFirst(source);
        System.out.println(source[0]); // REPLACED

        String first = "A";
        replaceFirst(first, "B");
        System.out.println(first);     // A
    }
}
```

The call `replaceFirst(source)` passes the reference to `source` directly. Assigning `values[0]` mutates that exact array. The call `replaceFirst(first, "B")` uses a varargs array created for the call; the variable `first` only holds a reference to the original string, not a slot in the varargs array. Assigning to an array element **does not reassign the variable `first`**.

## 2. Mutating an element differs from reassigning the parameter

In Java, method parameters are passed **by value**. For reference types, the value copied into the parameter is the **reference to the object**. Consequently:

- Modifying an element `values[i]` affects the **contents of the array** pointed to by the parameter.
- Assigning `values = new String[] {...}` only changes the **local reference inside the method**; it does not change the caller's variable reference.

Example:

```java
static void tryChanges(String... values) {
    values[0] = "changed element";    // Sửa mảng ban đầu.
    values = new String[] {"local"};  // Chỉ đổi tham chiếu cục bộ.
    values[0] = "changed local";       // Sửa mảng mới.
}

String[] items = {"original"};
tryChanges(items);
System.out.println(items[0]); // changed element
```

If `values[0]` is changed to another value before reassignment, the caller will see that value when passing an existing array. These two operations cannot be treated as equivalent.

**Note on element objects:** even without replacing an array element, a method can still mutate **the object that the element points to** if that object is mutable.

```java
static void appendSuffix(StringBuilder... builders) {
    for (StringBuilder builder : builders) {
        builder.append("-done");
    }
}

StringBuilder task = new StringBuilder("task");
appendSuffix(task);
System.out.println(task); // task-done
```

Here, even though `task` is placed into a temporary varargs array, the **`StringBuilder` object itself** is shared between caller and callee. Copying an array only copies **element references**, without deep-copying the objects.

## 3. Exposing the parameter array: aliasing and encapsulation bugs

**Aliasing** occurs when multiple places hold references to the same mutable object. With varargs, a common bug is storing the input array directly into an object's field or returning the internal array directly outside.

Consider a configuration class:

```java
final class UnsafeTagConfig {
    private final String[] tags;

    UnsafeTagConfig(String... tags) {
        this.tags = tags; // Giữ nguyên tham chiếu của bên gọi.
    }

    String[] tags() {
        return tags; // Làm lộ mảng nội bộ.
    }
}
```

Calling code can change the configuration **after the object has been constructed**:

```java
String[] input = {"read", "export"};
UnsafeTagConfig config = new UnsafeTagConfig(input);

input[0] = "delete";
System.out.println(config.tags()[0]); // delete

config.tags()[1] = "admin";
System.out.println(input[1]);         // admin
```

Both mutation paths exist:

1. **Input:** the constructor retains the `input` reference, so mutating `input` afterward changes the internal state of `config`.
2. **Output:** the getter returns `tags` itself, so mutating the getter's result changes the state of `config`.

In particular, the `final` keyword on the `tags` field **only prevents reassigning the field reference**. It does not stop anyone from modifying the contents of the referenced array.

Sharing diagram:

```text
Caller: input ---------+
                       |
UnsafeTagConfig.tags --+----> String[] { "read", "export" }
                                 ^           ^
                                 |           |
                     input[0] = ...    tags()[1] = ...
```

This bug is very hard to trace if the configuration object is assumed to be immutable or shared across multiple components.

## 4. Defending by copying the array at both ends

A class that only needs to store a set of **immutable strings** (`String` is immutable) can protect its state by **copying the array on receipt and on return**.

```java
import java.util.Objects;

public final class TagConfig {
    private final String[] tags;

    public TagConfig(String... tags) {
        Objects.requireNonNull(tags, "tags");
        this.tags = tags.clone(); // Sao chép mảng khi nhận.

        for (String tag : this.tags) {
            Objects.requireNonNull(tag, "tag");
        }
    }

    public String[] tags() {
        return tags.clone(); // Trả bản sao, không lộ mảng nội bộ.
    }

    public boolean hasTag(String tag) {
        Objects.requireNonNull(tag, "tag");
        for (String current : tags) {
            if (current.equals(tag)) {
                return true;
            }
        }
        return false;
    }
}
```

Usage:

```java
String[] original = {"read", "export"};
TagConfig config = new TagConfig(original);

original[0] = "delete";
System.out.println(config.hasTag("read"));   // true
System.out.println(config.hasTag("delete")); // false

String[] returned = config.tags();
returned[1] = "admin";
System.out.println(config.hasTag("export")); // true
System.out.println(config.hasTag("admin"));  // false
```

The two `clone()` calls create **two new arrays** respectively, yet do not clone individual elements. With `String`, this suffices for the example because string contents cannot be changed after creation. With mutable element types like `StringBuilder` or a mutable POJO, consider **copying the elements**, using immutable types, or disallowing callers from modifying elements.

### When should you copy?

| Boundary | Copy when | Purpose |
| --- | --- | --- |
| **On input** | An array is passed to a constructor or setter and will be retained | Prevent callers from altering internal state later |
| **On output** | A getter or API returns internal array data | Prevent callers from mutating state through the returned reference |
| **Before mutating operations** | A method wants to sort, normalize, overwrite, or filter elements | Avoid mutating data owned by the caller |
| **Mutable element data** | When objects that can change state are still shared | Copying the array is insufficient; deeper consideration is needed |

For pure data-processing methods, you only need to create a copy **before operations that mutate data**; it is not necessary to copy every input if the method only reads and retains no reference. The choice rests on **data ownership and the API contract**.

## 5. Avoid mutating the input array when sorting or normalizing

Operations like `Arrays.sort` or assigning `values[i]` alter the passed array. If the parameter is varargs, callers may not expect their existing array to be mutated.

### Example with unintended side effects

```java
import java.util.Arrays;

static String joinSorted(String... words) {
    Arrays.sort(words);            // Sửa mảng nhận vào.
    return String.join(",", words);
}

String[] names = {"zeta", "alpha"};
String result = joinSorted(names);

System.out.println(result);              // alpha,zeta
System.out.println(Arrays.toString(names)); // [alpha, zeta]
```

`String.join` is from Java 8; the array-mutation effect comes from `Arrays.sort` and how varargs is passed, independent of the `String.join` version.

### Version that does not modify caller data

```java
import java.util.Arrays;
import java.util.Objects;

static String joinSortedSafely(String... words) {
    Objects.requireNonNull(words, "words");

    String[] copy = words.clone();
    for (String word : copy) {
        Objects.requireNonNull(word, "word");
    }

    Arrays.sort(copy);
    return String.join(",", copy);
}

String[] names = {"zeta", "alpha"};
String result = joinSortedSafely(names);

System.out.println(result);             // alpha,zeta
System.out.println(Arrays.toString(names)); // [zeta, alpha]
```

This is an example of a **defensive copy at the point of data mutation**. If an API intentionally sorts the caller's array in place to avoid extra memory, express that behavior in its name/contract like `sortInPlace` or explicitly accept a `String[]` parameter.

## 6. `null`: a null array and a single null element are two different cases

Varargs does not guarantee that the array parameter is non-`null`:

```java
static void inspect(String... values) {
    if (values == null) {
        System.out.println("null array");
    } else {
        System.out.println("length=" + values.length);
    }
}

inspect();                    // length=0
inspect((String[]) null);     // null array
inspect((String) null);       // length=1
inspect(new String[] {null}); // length=1
```

`inspect(null)` without a cast is normally interpreted as an **array-style call** with a `null` array parameter; the compiler may warn to cast to clarify intent.

If a method calls `values.clone()` or `values.length` on a null array, it throws `NullPointerException`. Contract design should choose consistently:

- **Forbid null arrays:** `Objects.requireNonNull(values, "values")` at the start of the method.
- **Allow empty arrays:** `inspect()` or passing `new String[0]` are clear calls.
- **Allow null elements:** decide clearly how to handle each element. They can be allowed or rejected; this rule is independent of whether the array itself is null.

The `TagConfig` example in section 4 rejects **both a null array and null elements**. This policy avoids hard-to-interpret states when a tag set must contain valid strings.

## 7. Returning a read-only view does not necessarily create an independent snapshot

With reference-type varargs, a method can convert an array into a list using `Arrays.asList`:

```java
import java.util.Arrays;
import java.util.List;

static List<String> toListView(String... values) {
    return Arrays.asList(values);
}

String[] input = {"A", "B"};
List<String> view = toListView(input);

input[0] = "CHANGED";
System.out.println(view.get(0)); // CHANGED

view.set(1, "UPDATED");
System.out.println(input[1]);   // UPDATED
```

`Arrays.asList(values)` creates a **fixed-size list backed by the input array**. You cannot `add` or `remove` to change size, yet `set` still changes array elements. This is neither an independent copy nor an immutable collection.

### Why is merely wrapping with an unmodifiable view insufficient?

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

static List<String> readOnlyView(String... values) {
    return Collections.unmodifiableList(Arrays.asList(values));
}

String[] input = {"A"};
List<String> view = readOnlyView(input);

// view.set(0, "X"); // UnsupportedOperationException.
input[0] = "Y";
System.out.println(view.get(0)); // Y
```

`Collections.unmodifiableList(...)` blocks mutation operations **through the view**, yet does not detach it from the source array. If the caller still holds that array, the view still reflects changes from the source.

### Creating an independent list

One approach that works with Java 5 APIs is **copying via `ArrayList`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

static List<String> snapshot(String... values) {
    if (values == null) {
        throw new NullPointerException("values");
    }
    return Collections.unmodifiableList(
            new ArrayList<String>(Arrays.asList(values))
    );
}
```

The returned list is independent of the **source array** at the element-reference level, and the caller cannot add, remove, or replace elements of the list. It is still a **shallow copy**: if elements are mutable objects, object contents can still change from elsewhere.

On Java 10 and above, it can be written concisely:

```java
import java.util.Arrays;
import java.util.List;

static List<String> immutableSnapshot(String... values) {
    return List.copyOf(Arrays.asList(values));
}
```

`List.copyOf` returns an unmodifiable list, rejects null elements, and does not retain the caller's array as backing storage. It still does not deep-copy element objects. Choose how to handle null according to the actual contract; do not replace a view with a snapshot while overlooking null requirements or list-modification capabilities.

## 8. Varargs with subtype arrays: risk of `ArrayStoreException`

Java reference arrays are **covariant**: `String[]` is a subtype of `Object[]`, even though each element can actually only hold `String`.

```java
static void overwrite(Object... values) {
    values[0] = Integer.valueOf(42);
}

String[] words = {"hello"};

// Có thể biên dịch, nhưng ném ArrayStoreException lúc chạy:
overwrite(words);
```

`overwrite(words)` passes **`String[]` itself** into the method's `Object[]` parameter (the compiler may warn about the varargs call). At runtime, `values` still points to an array whose actual type is `String[]`. The JVM rejects writing an `Integer` into this array and throws `ArrayStoreException`.

A parameter type of `Object...` does not mean the callee has the right to replace any element with any object when callers can pass a subtype array.

If you need to replace elements freely, work on an independent `Object[]` array with an appropriate runtime type:

```java
static Object[] changedCopy(Object... values) {
    if (values == null) {
        throw new NullPointerException("values");
    }
    Object[] copy = new Object[values.length];
    System.arraycopy(values, 0, copy, 0, values.length);
    if (copy.length > 0) {
        copy[0] = Integer.valueOf(42);
    }
    return copy;
}
```

In this example, creating `new Object[]` guarantees the runtime type of the resulting array is `Object[]`. If you merely called `values.clone()` when `values` was actually `String[]`, the cloned array would still have runtime type `String[]`; replacing an element with `Integer` could still throw `ArrayStoreException`.

## 9. Generic varargs, heap pollution, and `@SafeVarargs`

The problem becomes more serious when the varargs parameter has a generic type, such as `List<String>...`. Java cannot fully create an array with a reifiable element type of `List<String>` due to **type erasure**; the compiler must deal with erased type information and warn about possible **heap pollution**.

**Heap pollution** occurs when a variable of a parameterized type refers to an object that does not match the data type declared by the variable, usually due to interactions among generics, arrays, or raw/unchecked operations.

Example illustrating an **unsafe** method:

```java
import java.util.Arrays;
import java.util.List;

static void unsafe(List<String>... groups) {
    Object[] array = groups;
    array[0] = Arrays.asList(Integer.valueOf(123));

    // Lúc đọc, trình biên dịch kỳ vọng String:
    String value = groups[0].get(0);
    System.out.println(value);
}

// unsafe(Arrays.asList("A"));
// Có thể ném ClassCastException khi đọc phần tử.
```

Because the runtime array holds `List`s, assigning a `List<Integer>` to an array element can pass the runtime array check. However, the call `groups[0].get(0)` statically has result type `String`; retrieving an `Integer` causes a `ClassCastException`.

### Exposing a generic array causes loss of control

Even a method that does not write wrong-type elements itself can be dangerous if it **returns the varargs array outside**:

```java
import java.util.List;

static <T> T[] expose(T... values) {
    return values; // Làm lộ mảng tham số.
}

// Lời gọi với generic container có thể phải dựa vào array type bị xóa.
// Không nên dùng phương thức này để bảo đảm mảng trả về có kiểu
// runtime chính xác cho mọi T.
```

The caller or other code can hold and mutate the same array that the method is using or storing. With non-reifiable generic varargs, the array's runtime type may also differ from expectations due to erasure. **Do not attach `@SafeVarargs` just to hide warnings when a method exposes an array that can be mutated out of control.**

### When `@SafeVarargs` is appropriate

`@SafeVarargs` (Java 7) lets the author pledge that the method body uses generic varargs safely. An example that only **reads the input lists** and copies elements into its own result list:

```java
import java.util.ArrayList;
import java.util.List;

@SafeVarargs
static <T> List<T> merge(List<? extends T>... groups) {
    List<T> result = new ArrayList<T>();
    for (List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}
```

This method does not assign elements into the `groups` array, does not write values of another type into the lists, and does not expose the `groups` array to the caller. It creates a new list containing **references to the elements** of the source lists. If the elements themselves are mutable, `merge` does not promise deep copying of elements.

**Do not misunderstand the annotation:** `@SafeVarargs` only affects certain compiler warnings; it does not change array writability, does not enforce runtime type safety, and does not automatically copy data. Only use it after confirming yourself that the body is safe. This annotation applies to eligible constructors and `static`/`final` methods; Java 9 added the ability to use it on `private` instance methods. Do not use it on overridable instance methods.

When varargs syntax is unnecessary, accepting `List<T>` or `Collection<T>` directly usually helps APIs avoid many generic array issues.

## 10. Should you copy on every varargs call?

**No.** Copying is meant to prevent unintended data interaction, while copying also requires array allocation and element copying operations. Distinguish among:

| Method behavior | Is defense needed? | Approach |
| --- | --- | --- |
| Read-only `int...` to sum and return a `long` | Normally no copy needed | Do not mutate and do not store the array reference |
| Receive array and sort in place per contract | Intentionally mutates input | Document in-place behavior; suitable when caller permits it |
| Receive array and normalize while contract forbids mutating input | Yes | Clone/copy before modifying |
| Constructor retains array for later use | Usually yes | Defensive copy on receipt |
| Getter returns mutable internal array | Yes | Return a copy or appropriate data interface |
| Return unmodifiable view backed by array caller still holds | Yes if an independent snapshot is needed | Copy data before wrapping |
| Generic varargs that writes/leaks array | Type safety risk | Redesign API or remove unsafe operations |

### Read-only loops can use varargs simply

```java
static long sum(int... values) {
    long total = 0L;
    for (int value : values) {
        total += value;
    }
    return total;
}

int[] numbers = {2, 4, 6};
System.out.println(sum(numbers)); // 12
```

`sum` does not modify the array and does not keep the reference. In this situation, copying the array just to protect the caller usually provides no benefit. You still need to handle `null` if the contract can receive that input.

### How do signature changes between `T[]` and `T...` affect an API?

Because `T...` is represented as `T[]` in JVM signatures, you cannot simultaneously declare `f(String[])` and `f(String...)` to create two overloads. Changing a declaration from `f(String[])` to `f(String...)` still uses the same parameter form at the bytecode level, yet changes what source syntax callers can write:

```java
// Khai báo dùng mảng:
static void sendArray(String[] items) { }

// Khai báo dùng varargs:
static void sendVarargs(String... items) { }

sendArray(new String[] {"A", "B"});
sendVarargs(new String[] {"A", "B"});
sendVarargs("A", "B"); // Chỉ cú pháp varargs cho phép cách gọi này.
```

If you replace varargs with a regular array parameter, **source calls currently expanding multiple arguments will no longer compile**; they must switch to passing an array. For libraries with other overloads of the same name, adding an overload can also change resolution results upon **recompilation**. Check API compatibility when changing contracts, in addition to checking whether the method mutates or exposes the array.

## 11. Practice exercises

### Exercise 1 — Predict side effects

```java
static void change(String... values) {
    values[0] = "X";
}

String[] source = {"A", "B"};
change(source);
System.out.println(source[0]);

String first = "A";
change(first, "B");
System.out.println(first);
```

**Answer:** prints `X` then `A`. The call with `source` shares the same array; the call with two separate arguments uses a varargs array for that call and does not reassign the `first` variable.

### Exercise 2 — Find two encapsulation bugs

```java
final class Settings {
    private final String[] flags;

    Settings(String... flags) {
        this.flags = flags;
    }

    String[] flags() {
        return flags;
    }
}
```

**Prompt:** identify two paths by which the caller can mutate state; suggest a fix when elements are `String`.

**Answer:** caller modifies the array passed to the constructor, or modifies the array returned from the getter. Fix by using `flags.clone()` on receipt and `this.flags.clone()` on return, along with a clear null policy.

### Exercise 3 — Why is an unmodifiable list insufficient?

```java
String[] items = {"one"};
List<String> view =
        Collections.unmodifiableList(Arrays.asList(items));

items[0] = "two";
System.out.println(view.get(0));
```

**Answer:** prints `two`. Even though the caller cannot call `view.set(...)`, the view is still backed by the `items` array. For an independent snapshot at the element-reference level, use `new ArrayList<>(Arrays.asList(items))` and wrap it as unmodifiable, or `List.copyOf(...)` on modern JDKs when data contains no nulls.

### Exercise 4 — Why can `ArrayStoreException` occur?

```java
static void setFirst(Object... values) {
    values[0] = 10;
}

String[] names = {"A"};
// setFirst(names);
```

**Answer:** `names` is a `String[]` array and is passed directly through the `Object[]` parameter. Writing an `Integer` into a runtime `String[]` array is illegal. How to resolve depends on the contract: read-only, or create an independent `Object[]` array before writing.

### Exercise 5 — Generic varargs

**Question:** should a method `static <T> T[] expose(T... items)` that directly returns `items` be annotated with `@SafeVarargs` to suppress warnings? When is accepting `List<T>` clearer?

**Hint:** Do not use `@SafeVarargs` as a tool to hide warnings on a method that exposes a generic array unsafely. When data is naturally a collection or needs to be stored/exchanged as a collection, using `List<T>` with explicit ownership and mutability contracts is easier to control.

## Key takeaways

- `T...` is a `T[]` array. Passing an **existing array** to varargs can make caller and callee share **the same array**; a method mutating elements can mutate the caller's data.
- Reassigning the **parameter** and mutating **array elements** are two different operations. Array copying is a **shallow copy**, which does not copy mutable element objects.
- Do not directly store an array that can be mutated externally or directly return an internal array if you want to preserve state. Use defensive copies at necessary boundaries.
- `Arrays.asList` is a view backed by an array, and an unmodifiable wrapper does not create a snapshot by itself. Choose a copy or immutable collection suited to your null policy and ownership rules.
- With `Object...` or generic varargs, watch out for `ArrayStoreException`, heap pollution, and array exposure risks; `@SafeVarargs` is the author's promise, not a runtime protection mechanism.
- Design APIs based on clear contracts: **whether input is modified, whether references are retained, and whether copies are returned**. Measure costs if hot paths need optimization, yet always prioritize correctness at data boundaries.
