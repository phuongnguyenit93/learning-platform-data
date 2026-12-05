# Distinguishing a null Array from a null Element

## 1. Common problem

`varargs` (variable-length arguments) was introduced in Java 5 and is still widely used in modern Java to write methods accepting a flexible number of arguments. The syntax `String... values` looks like a list of `String`s, yet inside the method, the variable `values` actually has type **`String[]`**.

For that reason, the following two situations are completely different:

- **`null` array:** the `values` reference equals `null`; there is no array object to read its length or iterate over.
- **`null` element:** there is a valid array object, but one or more positions inside contain a `null` reference.

Being able to distinguish the two cases is necessary to avoid `NullPointerException`, design clear API contracts, and handle inputs from other parts of an application consistently.

## 2. Understanding varargs: calls can pass an entire array

Declaration:

```java
static void printNames(String... names) {
    // Ở đây, names có kiểu String[]
}
```

In the method body, `String... names` is handled just like a `String[] names` parameter. The ellipsis syntax mainly changes **how the method can be called**: callers are allowed to pass individual elements or pass an array of a matching type directly.

```java
printNames("An", "Bình");          // Tạo mảng chứa hai phần tử
printNames();                      // Mảng rỗng, độ dài bằng 0
printNames(new String[] {"An"});   // Truyền trực tiếp mảng
```

From this follow two important points:

1. **Passing no varargs arguments** normally creates an empty array (`length == 0`), rather than passing `null`.
2. **Directly passing a `null` array reference** is still valid at the language level. Java does not automatically replace a `null` array with an empty array.

## 3. Direct comparison of calling styles

The program below can run standalone:

```java
public class VarargsNullDemo {
    static void inspect(String... values) {
        if (values == null) {
            System.out.println("array = null");
            return;
        }

        System.out.println("length = " + values.length);
        for (int i = 0; i < values.length; i++) {
            System.out.println("values[" + i + "] = " + values[i]);
        }
    }

    public static void main(String[] args) {
        inspect();
        inspect(new String[0]);
        inspect((String[]) null);
        inspect((String) null);
        inspect(new String[] {null});
        inspect("A", null, "C");
    }
}
```

| Call | `values == null` | `values.length` | Meaning |
| --- | --- | --- | --- |
| `inspect()` | `false` | `0` | No elements; valid empty array. |
| `inspect(new String[0])` | `false` | `0` | Explicitly passing an empty array. |
| `inspect((String[]) null)` | `true` | Cannot read | The passed **array** is `null`. |
| `inspect((String) null)` | `false` | `1` | Array has **one `null` element**. |
| `inspect(new String[] {null})` | `false` | `1` | Passing a real array containing one `null` element. |
| `inspect("A", null, "C")` | `false` | `3` | Three-element array; element at index `1` is `null`. |

In the call `inspect((String) null)`, casting to `String` forces Java to interpret the argument as **one element** of the varargs list. In the call `inspect((String[]) null)`, casting to `String[]` forces Java to interpret the argument as **the entire array**.

The source of confusion is that `null` has no inherent type showing whether it represents one string or an array of strings. The expression type at the call site determines how Java applies the method.

### What about `inspect(null)`?

When only the method `inspect(String... values)` exists, the call:

```java
inspect(null);
```

is processed as **passing a `String[]` array equal to `null`**, not a one-element array containing `null`. During call resolution, Java can apply the method in fixed-arity array parameter form (`String[]`), so it does not need to pack `null` as a varargs element. The `javac` compiler may warn about an unclear varargs call and suggest a cast.

Therefore, write your intent clearly:

```java
inspect((String[]) null); // Chủ đích: toàn bộ mảng là null
inspect((String) null);   // Chủ đích: một phần tử null
```

With normal data, pass an array or element with an explicit type rather than relying on `inspect(null)`.

## 4. Why does a `null` array fail differently from a `null` element?

Suppose the processing method is written as follows:

```java
static int countNames(String... names) {
    return names.length;
}
```

- `countNames()` returns `0`.
- `countNames((String) null)` returns `1`: the array exists so reading `length` succeeds.
- `countNames((String[]) null)` throws `NullPointerException`: accessing `.length` on a `null` array reference.

Even when the array exists, **using each element** can still cause errors:

```java
static int totalCharacters(String... names) {
    int total = 0;
    for (String name : names) {
        total += name.length();
    }
    return total;
}
```

`totalCharacters((String[]) null)` fails when starting to iterate over the array; `totalCharacters((String) null)` fails when calling `name.length()` on the `null` element. Both can throw the same exception type, yet **the cause and where input validation is needed are different**.

```text
Biểu thức đối số khi gọi
  |
  +-- Không có đối số: f() -------------> mảng []
  |
  +-- Một mảng: f((String[]) null) -----> mảng null
  |
  +-- Một phần tử: f((String) null) ----> mảng [null]
  |
  +-- Nhiều phần tử: f("A", null) ------> mảng ["A", null]
```

Note further: with `int... numbers`, the passed array can still be `null`, yet **an `int` element cannot be `null`**. These examples about `null` elements mainly apply to varargs with reference element types such as `String...`, `Integer...`, or `Object...`.

## 5. The `Object...` case: casting changes the meaning of a call

When the element type is `Object`, an array object can also become **one element** if cast to `Object`:

```java
static void inspectObjects(Object... items) {
    if (items == null) {
        System.out.println("null array");
    } else {
        System.out.println("length = " + items.length);
    }
}

inspectObjects((Object[]) null);           // null array
inspectObjects((Object) null);             // length = 1
inspectObjects(new Object[] {null});       // length = 1

String[] names = {"An", "Bình"};
inspectObjects(names);                     // length = 2
inspectObjects((Object) names);            // length = 1
```

In `inspectObjects(names)`, the `String[]` array is compatible with the `Object[]` parameter due to Java array covariance, so the entire array is passed with two elements. In `inspectObjects((Object) names)`, the array reference is viewed as **a single object**, so the varargs call creates a new `Object[]` containing only one element, and that element is the `names` array.

This is also why when designing an API accepting `Object...`, you should avoid unintentional casts: they can alter the count and structure of elements received by the method.

## 6. API design rules: validate the array and each element separately

Java allows a varargs array to receive `null` at call time; **the application's API** needs to decide whether to accept it or not. Both commonly used policies are valid when clearly documented.

### Policy A: forbid `null` arrays and forbid `null` elements

This is the right choice when every input value is required to have content:

```java
import java.util.Objects;

public final class TagService {
    public static int countTags(String... tags) {
        Objects.requireNonNull(tags, "tags must not be null");

        for (int i = 0; i < tags.length; i++) {
            Objects.requireNonNull(tags[i], "tag at index " + i + " is null");
        }

        return tags.length;
    }
}
```

Notable points:

1. `Objects.requireNonNull(tags, ...)` validates **the array** before reading `length`.
2. The loop validates **each element**; a non-`null` array can still contain multiple `null` elements.
3. Calling `countTags()` is still valid and returns `0` because an empty array contains no elements violating the condition.

If you want to require at least one element, that is **a different rule** requiring a separate check, such as `if (tags.length == 0) throw new IllegalArgumentException(...)`.

### Policy B: treat a `null` array as an empty argument set

Should only be used when the API contract explicitly states `null` means **no data passed**:

```java
static int countNonNull(String... values) {
    if (values == null) {
        return 0;
    }

    int count = 0;
    for (String value : values) {
        if (value != null) {
            count++;
        }
    }
    return count;
}
```

This example also accepts `null` elements and skips them. However, silently ignoring `null` can hide data-submission bugs in APIs that require integrity. Choose the policy from business requirements, without automatically replacing every `null` with an empty array.

### At the call site: prefer passing clear meaning

If you want no elements, call `method()` or `method(new String[0])`. If you need to test an element without a value, pass `method((String) null)` with clear intent. If your code already has a `String[]` variable that could be `null`, validate or normalize that variable **before calling**, according to the receiving method's contract.

Example:

```java
String[] input = getTagsFromRequest(); // Có thể trả về null
String[] safeInput = input == null ? new String[0] : input;

processTags(safeInput); // Truyền mảng rỗng nếu hợp đồng cho phép
```

`getTagsFromRequest()` and `processTags(...)` here are illustrative application method names; this snippet demonstrates data normalization, not built-in JDK APIs.

## 7. Pitfalls when combining varargs with overloading

### Overloads with different array types can cause ambiguity

```java
static void log(String... values) { /* ... */ }
static void log(Integer... values) { /* ... */ }

// log(null);             // Lỗi biên dịch: lời gọi mơ hồ
log((String[]) null);     // Chọn overload String...
log((Integer[]) null);    // Chọn overload Integer...
log((String) null);       // Một phần tử null cho String...
```

The call `log(null)` does not have enough information to choose between `String[]` and `Integer[]`; casting helps determine the exact overload and argument meaning. Additionally, having overloads for both `String` and `String...` can make `method(null)` ambiguous because `String` and `String[]` have no subtype relationship with each other.

Do not use untyped `null` when a method name has multiple overloads accepting reference types. In public APIs, consider clearer method names if overloading makes life difficult for callers.

### Confusion with certain APIs supporting varargs

Many APIs in the JDK accept varargs parameters. When calling those APIs, the `null` policy of the **receiving API** still determines the final result; varargs only determines how arguments are packed.

For example, `List.of(E... elements)` has two different cases at the argument level:

```java
import java.util.List;

List<String> empty = List.of();
// List.of((String) null);   // NullPointerException: không nhận phần tử null
// List.of((String[]) null); // NullPointerException: mảng đối số null
```

Here `List.of` (available since Java 9) does not accept `null` elements per its API contract. Both failing calls throw `NullPointerException`, yet one should not infer that they pass the same data into the method.

## 8. Test scenarios and answers

**Scenario 1.** A method `void send(String... recipients)` has as its first statement `System.out.println(recipients.length)`. What does calling `send()` print? What happens when calling `send((String[]) null)`?

**Answer:** `send()` prints `0`. `send((String[]) null)` throws `NullPointerException` when reading `.length`.

**Scenario 2.** Why can `send((String) null)` read `recipients.length == 1`, yet `recipients[0].length()` still fails?

**Answer:** The array exists and contains exactly one element; that element is `null`, so a `String` method cannot be called on it.

**Scenario 3.** In the method `void audit(Object... values)`, how many elements does `audit((Object) new String[] {"x", "y"})` receive?

**Answer:** One element, and that element is the `String[]` object. Casting to `Object` makes the entire array become a single varargs argument.

**Scenario 4.** `inspect(null)` can be mistaken for passing a `null` element. How should it be fixed so the intent is unambiguous?

**Answer:** Use `inspect((String[]) null)` if you want a `null` array, or `inspect((String) null)` if you want one `null` element. To mean no arguments, use `inspect()`.

**Scenario 5.** Should a `null` array and an empty array be treated as equivalent in every varargs API?

**Answer:** No. An empty array is a valid array object of length `0`, whereas a `null` array does not exist. Only normalize them to the same meaning when the business contract specifies so.

## Key takeaways

- `T... args` is treated as a `T[]` array parameter; **no arguments** normally yields an **empty array**, whereas **passing `null` in array form** still produces a `null` array parameter.
- `method((String[]) null)` is a **`null` array**; `method((String) null)` is an **array containing one `null` element**.
- With a single `String...` method, `method(null)` is interpreted as a call with a **`null` array**; cast when intent needs clarification.
- When processing data, check the **array** before reading `length` or iterating; check each **element** before invoking methods on that element.
- These rules from Java 5 remain fully valid in modern Java; use explicit API contracts, purposeful `null` checks, and avoid ambiguous overloads.

### References

- [Java Language Specification — Variable Arity Method Invocation, §15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): how methods are selected and varargs calls are applied.
- [Java Language Specification — Variable Arity Parameters, §8.4.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): meaning of parameters declared with `...`.
- [Java SE API — `Objects.requireNonNull`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)): validating non-`null` references.
- [Java SE API — `List.of`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#of(E...)): example of a varargs API with a rule rejecting `null` in elements.
