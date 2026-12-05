# Helper Methods for Wildcard Capture

When working with generics, Java allows a method to accept `List<?>`, `List<? extends Number>`, or other wildcarded types so the same API can be used across multiple element types. A problem arises when we need to **take an element and put that very element back into the data structure**: the compiler sees the wildcard denoting an unknown type, so it can reject the write even though the programmer knows the operation preserves the type.

**Wildcard capture** is the mechanism by which the compiler temporarily assigns an internal type to a wildcard in a type-checking context. A **helper method** (*helper method*) is how to leverage that mechanism: a public method accepts a wildcard for caller convenience, then forwards the argument to a generic method with its own type parameter. Inside the helper method, positions using the same type parameter are checked consistently.

This technique has existed since **Java 5** and remains useful in modern Java, especially when writing APIs operating on `List<?>`, `Iterable<? extends T>`, and generic libraries. This lesson focuses on mechanisms still applicable today, compilable examples, and type-safety boundaries to respect.

## 1. Why Do Wildcards Cause Trouble When Writing Data?

Suppose we have a method that wants to replace the first element of a list with the exact value currently at that position:

```java
import java.util.List;

public static void resetFirst(List<?> items) {
    if (!items.isEmpty()) {
        // items.set(0, items.get(0)); // Lỗi biên dịch
    }
}
```

With `List<?>`, the compiler only knows elements have **some undetermined reference type**. `items.get(0)` can be read as `Object`, whereas `items.set(0, ...)` requires a value belonging to the exact element type the wildcard represents.

This seems odd because we read and write on the same list. However, at the type-checking level, the result type of one expression and the required type of another expression are not automatically linked like a named type parameter. The compiler may display messages with names like `CAP#1` or `CAP#2`: those are **internal capture types**, not type names declared by the programmer.

In contrast, the following code is valid:

```java
public static <E> void resetFirstTyped(List<E> items) {
    if (!items.isEmpty()) {
        E first = items.get(0);
        items.set(0, first);
    }
}
```

Reason: `E` is **a named type parameter**, used simultaneously for the output of `get` and the input of `set`. The compiler can prove that the value `first` is compatible with the slot expecting `E`.

> The purpose of the `resetFirst` example is to explain type limitations; reassigning the same value produces no business effect. The element-swapping example in the next section demonstrates a practical application.

### Distinguishing `List<?>` and `List<Object>`

`List<?>` can refer to `List<String>`, `List<Integer>`, and many other typed lists. `List<Object>` only accepts a list with type argument `Object`; `List<String>` is **not** a subtype of `List<Object>`.

```java
List<String> names = new java.util.ArrayList<String>();
List<?> anyList = names;        // Hợp lệ
// List<Object> objects = names; // Không hợp lệ
```

With `List<?>`, we can read elements as `Object`, check the number of elements, iterate, or call operations that do not require creating new elements. We cannot arbitrarily add `String`, `Integer`, or an arbitrary `Object`; **`null` is the only value that can be passed to an add position under type rules**, though the actual operation may still be unsupported by the collection.

## 2. Solution: Passing the Wildcard Into a Generic Method

We keep the public interface accepting `List<?>`, then use a `private static <E>` method to link reads and writes:

```java
import java.util.List;

public final class ListHelpers {
    private ListHelpers() {
    }

    public static void swapAny(List<?> items, int i, int j) {
        swapCaptured(items, i, j);
    }

    private static <E> void swapCaptured(List<E> items, int i, int j) {
        E first = items.get(i);
        E second = items.get(j);
        items.set(i, second);
        items.set(j, first);
    }
}
```

Usage example:

```java
List<String> labels = new java.util.ArrayList<String>();
labels.add("A");
labels.add("B");

List<?> unknown = labels;
ListHelpers.swapAny(unknown, 0, 1);
System.out.println(labels); // [B, A]
```

### How does the compiler handle it?

```text
Người gọi có List<String>, List<Integer>, List<?> ...
                       │
                       ▼
     swapAny(List<?> items, int i, int j)
                       │
              wildcard capture
                       ▼
   swapCaptured(List<E> items, int i, int j)
                       │
       get() trả E; set() nhận E
                       ▼
         Hoán đổi đúng hai phần tử
```

1. In `swapAny`, `?` means an unknown element type, so the method accepts many different `List<T>` instances.
2. When passing `items` to `swapCaptured`, **capture conversion** lets the type parameter `E` be inferred as the captured type of the list in that call.
3. Inside `swapCaptured`, both `get` and `set` use **the same `E`**, so the swap is valid without unchecked casts (*unchecked cast*).
4. At runtime, generics primarily operate via **type erasure**. No separate runtime class is generated for each `E`, and the helper method does not transform data types itself.

**Important note:** `swapCaptured` can operate on `ArrayList` and lists allowing `set`. For lists that do not support `set`, the call may throw `UnsupportedOperationException`; a generic helper only resolves **type checking**, without changing the collection's mutability.

In real applications, if you only need to swap two elements, prefer the built-in:

```java
java.util.Collections.swap(unknown, 0, 1);
```

`Collections.swap(List<?>, int, int)` is provided by the standard library. The custom example above is intended to explain how to design an API that needs to manipulate values of an unknown element type.

## 3. A Helper Method Only Needs One Named Type Parameter

A common declaration pattern consists of a wrapper (*wrapper*) and a helper:

```java
public static void operation(List<?> values) {
    operationCaptured(values);
}

private static <T> void operationCaptured(List<T> values) {
    // Các giá trị đọc từ values có kiểu T.
    // Có thể ghi lại chính các giá trị kiểu T vào values,
    // nếu collection hỗ trợ thao tác ghi.
}
```

The two signatures have different responsibilities:

| Component | Signature | Purpose |
| --- | --- | --- |
| Wildcard-accepting API | `operation(List<?>)` | Does not force callers to know or name the concrete element type. |
| Generic helper | `<T> operationCaptured(List<T>)` | Names the captured type so multiple expressions use the same `T`. |
| Internal call | `operationCaptured(values)` | Compiler infers `T` from the capture of the argument. |

**A helper is not always necessary.** When only reading `List<?>`, `Object item = values.get(0)` is enough. When an API could directly declare `<T> void operation(List<T>)`, a public generic method may also fit. Helpers are especially useful when wanting to keep **a clean wildcard signature for callers** while performing internal operations that rely on element-type consistency.

### A generic method is where read values are written back

A more intuitive business example is moving the first element of a list to the end:

```java
public static void moveFirstToEnd(List<?> items) {
    moveFirstToEndCaptured(items);
}

private static <E> void moveFirstToEndCaptured(List<E> items) {
    if (items.size() > 1) {
        E first = items.remove(0);
        items.add(first);
    }
}
```

No new element of an arbitrary type is introduced. `E first` is the very element taken from the list, so adding it back into the same `List<E>` is type-safe.

This example requires the list to support **changing the number of elements**. `Arrays.asList(...)` allows `set` yet does not allow `remove`/`add` that change size; lists from `List.of(...)` (Java 9+) do not support these modification operations. Therefore, `moveFirstToEnd` fits mutable `ArrayList`s, while `swapAny` can work with certain fixed-size lists that still support `set`.

## 4. Capture with Upper-Bounded Wildcards: `? extends T`

`List<? extends Number>` allows reading elements as `Number`, yet forbids arbitrarily adding a new `Number` to the list. Because the actual list could be `List<Integer>` or `List<Double>`:

```java
List<Integer> integers = new java.util.ArrayList<Integer>();
integers.add(10);
integers.add(20);

List<? extends Number> numbers = integers;
Number first = numbers.get(0); // Hợp lệ
// numbers.add(3.5);             // Không hợp lệ: có thể là List<Integer>
// numbers.set(0, 99);           // Không hợp lệ: không biết kiểu chính xác
```

However, it is possible to **swap elements already inside that very list** via a helper:

```java
public static void swapNumbers(List<? extends Number> numbers, int i, int j) {
    swapNumbersCaptured(numbers, i, j);
}

private static <N extends Number> void swapNumbersCaptured(
        List<N> numbers, int i, int j) {
    N first = numbers.get(i);
    numbers.set(i, numbers.get(j));
    numbers.set(j, first);
}
```

At the helper call, `N` is inferred from the captured wildcard and has the constraint `N extends Number`. Thus, a list containing `Integer` continues to be handled according to its own exact element type. Writing back elements of type `N` does not permit arbitrarily mixing `Double` into a `List<Integer>`.

In a pure swap example, the `<E> void swapCaptured(List<E>, ...)` helper from the previous section also works for `List<? extends Number>`. Adding `extends Number` to the helper is only needed if the helper body actually uses `Number`-specific capabilities, such as `doubleValue()`.

### Upper-bounded wildcards are not synonymous with immutable lists

`List<? extends Number>` restricts which values **the current source code is allowed to write through that reference**. It does not guarantee the underlying list is immutable: an `ArrayList<Integer>` can still be mutated through a matching `List<Integer>` reference, and a helper can reorder existing elements. Immutability is a separate property of the collection or API design.

## 5. Capture and Lower-Bounded Wildcards: `? super T`

With `List<? super Integer>`, the compiler knows the list can **receive `Integer` values**:

```java
List<Number> numbers = new java.util.ArrayList<Number>();
List<? super Integer> destination = numbers;

destination.add(10);        // Hợp lệ: Integer được boxing từ int
destination.add(Integer.valueOf(20));
Object item = destination.get(0); // Chỉ đảm bảo đọc thành Object
```

This case **does not need a helper merely to add an `Integer`**: the lower bound itself supplies the required type guarantee. Conversely, when reading from `List<? super Integer>`, we are only guaranteed `Object`, and cannot automatically treat it as `Integer`.

| Reference Type | Guaranteed Read | Guaranteed New Value Write | Common Capture Need |
| --- | --- | --- | --- |
| `List<?>` | `Object` | Only `null` at the type level | Retrieve an element and write it back under the same unknown type. |
| `List<? extends Number>` | `Number` | Only `null` at the type level | Reorder/swap existing elements. |
| `List<? super Integer>` | `Object` | `Integer` or `null` | Usually no helper needed if only adding `Integer`. |
| `List<E>` | `E` | `E` or `null` | Type is already named, so capture step is usually unnecessary. |

The write permissions in the table are only **compile-time type-checking permissions**. A collection may reject updates at runtime, and specific policies like disallowing `null` must still be respected.

## 6. Capture Does Not Allow Pairing Two Different Wildcards

This is the most important limitation to avoid misusing helpers. Two `List<?>` variables **do not automatically have the same element type**:

```java
public static void unsafeCopy(List<?> source, List<?> destination) {
    if (!source.isEmpty()) {
        // destination.add(source.get(0)); // Lỗi biên dịch
    }
}
```

`source` could be `List<String>`, while `destination` could be `List<Integer>`. Passing both into a helper with the same single type parameter `T` also fails to prove the two element types are equal:

```java
private static <T> void copySameType(List<T> source, List<T> destination) {
    if (!source.isEmpty()) {
        destination.add(source.get(0));
    }
}

public static void stillInvalid(List<?> source, List<?> destination) {
    // copySameType(source, destination); // Không đảm bảo cùng T
}
```

Each wildcard can produce a different capture. A helper creates a type relationship **only when the arguments actually satisfy the constraint**; it does not validate writing elements from one list into another list of an unknown type.

### Proper API when copying between related types

When wanting to take an element from a source and add it to a receiver, use the **PECS — Producer Extends, Consumer Super** principle:

```java
public static <T> void appendFirst(
        List<? extends T> source,
        List<? super T> destination) {

    if (!source.isEmpty()) {
        T value = source.get(0);
        destination.add(value);
    }
}
```

Example:

```java
List<Integer> integers = new java.util.ArrayList<Integer>();
integers.add(7);

List<Number> numbers = new java.util.ArrayList<Number>();
appendFirst(integers, numbers); // Hợp lệ: Integer là Number
System.out.println(numbers);    // [7]
```

`source` **produces** values compatible with `T`, while `destination` **consumes** values of type `T`. The two wildcards serve different roles, yet the relationship via `T` lets the compiler verify the data transfer.

With a `List<String>` destination and a `List<Integer>` source, the call has no compatible type relationship to add `Integer` into `String`, so it is rejected. This is a safety boundary that must be preserved.

## 7. When Should You Design an API with Wildcards and Helpers?

Common implementation pattern:

```java
// Cửa vào công khai: chấp nhận danh sách có bất kỳ kiểu phần tử nào.
public static void reorder(List<?> list) {
    reorderCaptured(list);
}

// Chi tiết nội bộ: liên kết mọi lần đọc/ghi bằng cùng một E.
private static <E> void reorderCaptured(List<E> list) {
    // Thuật toán chỉ sắp xếp lại các phần tử E sẵn có.
}
```

Choose this pattern when:

1. The external API **does not need to expose the element type** in the return value or other parameters.
2. The body needs to **move, swap, or write back values taken from that exact collection**.
3. The same wildcard must be used consistently across multiple read/write operations inside the helper scope.

If the element type participates in **relationships between multiple parameters or the return type**, a public generic method usually expresses the contract better:

```java
public static <T> T firstOrDefault(
        List<? extends T> values, T fallback) {
    return values.isEmpty() ? fallback : values.get(0);
}
```

Here `T` links data from the source, the default value, and the result. Writing `List<?>` and trying to cast to `T` loses that type relationship.

**Design principle:** Use wildcards when a type name adds no information for callers; use named type parameters when you need to preserve a type relationship between two or more positions in the API. Helpers act as a bridge for safe internal operations.

## 8. Limitations That Cannot Be Solved by Wildcard Capture

### 8.1. Cannot bypass type erasure

Generics in Java primarily use **type erasure**, so capture cannot recover a concrete type at runtime. For example, you cannot write:

```java
private static <T> void invalid(List<T> list) {
    // T item = new T();       // Sai: không thể khởi tạo T trực tiếp
    // if (list instanceof List<String>) { } // Sai: không kiểm tra được kiểu tham số hóa
}
```

If an API needs to know the actual runtime type, pass appropriate type information such as `Class<T>` or a factory. Capture serves **compile-time type relationship checking**, not element-type identification while the program runs.

### 8.2. Does not allow inventing arbitrary new elements

In a `<E> void process(List<E>)` helper, knowing the type name `E` **does not mean knowing how to construct an `E` object**. You cannot add `new Object()` to a `List<E>` or assume `E = String`.

```java
private static <E> void cannotInventElement(List<E> list) {
    E existing = list.get(0);
    list.set(0, existing); // Hợp lệ nếu danh sách hỗ trợ set

    // list.add(new Object()); // Không hợp lệ: Object không chắc là E
}
```

### 8.3. Does not make a collection modifiable

The `set`, `add`, and `remove` methods can be rejected at runtime. For example:

```java
List<String> fixed = java.util.Arrays.asList("A", "B");
ListHelpers.swapAny(fixed, 0, 1); // Hợp lệ: Arrays.asList hỗ trợ set

// moveFirstToEnd(fixed); // UnsupportedOperationException do remove/add
```

With `List.of(...)` from **Java 9**, lists do not support element or structural modification. Capture does not remove that property. If you need mutations independent of the source, create an appropriate copy, such as `new ArrayList<String>(fixed)`, or use a new result structure.

### 8.4. Does not guarantee thread safety

Capture does not lock data and does not establish *happens-before* relationships between threads. If multiple threads concurrently read/write a collection, you still need an appropriate synchronization solution or concurrent collection contract. This is a matter of the **Java Memory Model** and concurrent design, independent of wildcard capture.

## 9. Complete Example: Operating on Lists with Unknown Element Types

The file `WildcardCaptureDemo.java` below uses **Java 5**-compatible syntax, demonstrating a swap helper, an element-moving helper, and a PECS-based copying API.

```java
import java.util.ArrayList;
import java.util.List;

public final class WildcardCaptureDemo {
    private WildcardCaptureDemo() {
    }

    // API bên ngoài không cần biết kiểu phần tử.
    public static void swapAny(List<?> items, int left, int right) {
        swapCaptured(items, left, right);
    }

    private static <E> void swapCaptured(
            List<E> items, int left, int right) {
        E oldLeft = items.get(left);
        E oldRight = items.get(right);
        items.set(left, oldRight);
        items.set(right, oldLeft);
    }

    public static void moveFirstToEnd(List<?> items) {
        moveCaptured(items);
    }

    private static <E> void moveCaptured(List<E> items) {
        if (items.size() > 1) {
            E first = items.remove(0);
            items.add(first);
        }
    }

    // Liên kết kiểu giữa hai collection bằng T.
    public static <T> void appendFirst(
            List<? extends T> source, List<? super T> destination) {
        if (!source.isEmpty()) {
            destination.add(source.get(0));
        }
    }

    public static void main(String[] args) {
        List<String> labels = new ArrayList<String>();
        labels.add("A");
        labels.add("B");
        labels.add("C");

        List<?> view = labels;
        swapAny(view, 0, 1);
        System.out.println(labels); // [B, A, C]

        moveFirstToEnd(view);
        System.out.println(labels); // [A, C, B]

        List<Integer> integers = new ArrayList<Integer>();
        integers.add(10);
        integers.add(20);

        List<Number> numbers = new ArrayList<Number>();
        appendFirst(integers, numbers);
        System.out.println(numbers); // [10]
    }
}
```

Step-by-step analysis:

1. `view` has type `List<?>` yet actually references `labels`, which is `List<String>`.
2. `swapAny(view, 0, 1)` calls `swapCaptured`. The `E` parameter in the helper is the captured type for that list; swapping two elements preserves the exact type.
3. `moveFirstToEnd(view)` moves the first element to the end by storing it in `E first`, then putting it back into the same `List<E>`. The structural modification succeeds because `labels` is an `ArrayList`.
4. `appendFirst(integers, numbers)` uses `Integer` as a valid type for `T`, safely reading from `List<Integer>` and adding to `List<Number>`.
5. No casts to `String` or `Integer` from `Object` are needed, and there is no `@SuppressWarnings("unchecked")`. Type constraints are expressed directly via generic helpers or PECS.

If the application's task is solely swapping element positions, calling `Collections.swap(...)` is shorter and easier to read; implementing it here serves to illustrate the relationship between wildcard capture and generic methods.

## 10. Common Mistakes

| Scenario | Cause | Resolution |
| --- | --- | --- |
| `list.set(0, list.get(0))` with `List<?>` | Operations through wildcards do not provide a shared type name sufficient to check writes. | Pass the list into a `<E> void helper(List<E>)` helper. |
| `list.add("A")` with `List<?>` | Actual element type is unknown. | Only add new elements when the API knows an acceptable type; do not cast to bypass checks. |
| `source` and `target` both `List<?>`, copying elements directly | Two wildcards can carry two different types. | Use a `<T>` contract with `? extends T` / `? super T` when an appropriate type relationship exists. |
| Using `List<Object>` instead of `List<?>` to resolve an error | `List<String>` cannot be assigned to `List<Object>`. | Keep `List<?>` in the API; use a capture helper internally when needed. |
| `<E> void helper(List<E>)` and calling `new E()` | Erasure and Java do not support instantiating type parameters directly. | Accept a factory, value, or `Class<E>` if data creation is needed. |
| Capture succeeds yet `List.of(...)` throws `UnsupportedOperationException` | Type safety does not decide collection mutability. | Choose a modifiable list or create a copy. |
| Writing a helper for code that only reads `List<?>` | No type linkage needed for ordinary read operations. | Use `Object` or for-each directly. |
| Using raw types and unchecked casts | Can hide type errors until runtime. | Create a generic helper; do not drop type checking. |
| Using `? extends Number` yet adding a `Double` yourself | The actual list could be `List<Integer>`. | Read only, or manipulate existing elements with a helper. |
| Assuming a helper protects against concurrent access | Capture only relates to type checking. | Design synchronization/concurrent collections separately. |

## 11. Self-Check and Application

### Exercise 1: Why is a helper needed?

Does the following code compile?

```java
static void duplicateFirst(List<?> values) {
    if (!values.isEmpty()) {
        // values.add(values.get(0));
    }
}
```

**Answer:** If the `add` call is uncommented, it does not compile, because `List<?>` does not allow writing a value whose type is not explicitly linked. It can be written as:

```java
static void duplicateFirst(List<?> values) {
    duplicateFirstCaptured(values);
}

private static <E> void duplicateFirstCaptured(List<E> values) {
    if (!values.isEmpty()) {
        E first = values.get(0);
        values.add(first);
    }
}
```

The add succeeds at the type level, though the list still must support `add` at runtime.

### Exercise 2: Are two captures the same?

```java
static void transfer(List<?> a, List<?> b) {
    // b.add(a.get(0));
}
```

**Answer:** Two captures cannot be treated as the same type. `a` and `b` could hold `String` and `Integer`, respectively. A `<T>` helper cannot force them into the same type without valid constraints from parameters and arguments. You should design data-transfer APIs with `<T>`, `List<? extends T>`, and `List<? super T>` when source/destination types have an appropriate relationship.

### Exercise 3: Is a helper needed in this case?

```java
static void showAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

**Answer:** No. The loop only reads elements and the `Object` type suffices to print them. A helper only complicates the code if no operation requires preserving type relationships when writing or transferring data.

### Exercise 4: Distinguishing type checking from mutability

```java
List<String> immutable = java.util.Collections.unmodifiableList(
        java.util.Arrays.asList("A", "B"));
ListHelpers.swapAny(immutable, 0, 1);
```

**Answer:** The call is valid at compile time because the helper handles the element type. However, `unmodifiableList` rejects `set` at runtime with `UnsupportedOperationException`. If swapping is needed, create `new ArrayList<String>(immutable)` first.

## 12. Takeaways to Apply

When a wildcard capture error appears, check whether the program is **reading a value and writing it back into the same collection**, or **transferring values between collections with unknown type relationships**. The first case can usually be solved with a helper method `private static <E> ... (List<E>)`: capture makes the same element type get used consistently. The second case needs a real type contract, typically a generic method with `? extends T` for the source and `? super T` for the receiver.

Wildcard capture does not add collection modifiability, does not bypass generic constraints, and does not recover erased types at runtime. Use helpers where type relationships must be preserved, use built-in standard APIs like `Collections.swap` when they fit the requirement, and keep public interfaces simple and easy to understand. That is the practical way to apply Java 5 generics techniques in modern Java.
