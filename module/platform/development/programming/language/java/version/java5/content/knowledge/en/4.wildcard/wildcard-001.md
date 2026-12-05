# Unbounded Wildcards with ?

> **Chapter:** Wildcard  
> **Scope:** The unbounded wildcard `?` (*unbounded wildcard*) in Java Generics, introduced in Java 5 and still an essential part of modern Java.

## 1. The Problem to Solve

Suppose an application has the following lists:

```java
List<String> names = new ArrayList<String>();
List<Integer> scores = new ArrayList<Integer>();
```

We want to write a method that can print the elements of **any list**, regardless of the element type. One might try:

```java
static void printAll(List<Object> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Although `String` and `Integer` are both subtypes of `Object`, the following calls **do not compile**:

```java
printAll(names);   // Lỗi: List<String> không phải List<Object>
printAll(scores);  // Lỗi: List<Integer> không phải List<Object>
```

The reason: **Java generic types are invariant** (*invariant*). `List<String>` is not a subtype of `List<Object>`. If `List<String>` were allowed to be treated as `List<Object>`, a method could add an `Integer` to a list that must contain `String` values, breaking type safety.

In cases where a method only observes the elements as `Object`s, we do not need to know the exact element type. The appropriate way to express this is:

```java
static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Now both `printAll(names)` and `printAll(scores)` are valid. That is the primary purpose of the **unbounded wildcard `?`**.

## 2. What Does `?` Mean?

In the type expression `List<?>`, the `?` means:

> This is a `List` with **some element type**, but the code using this reference **does not know that exact type**.

For example:

```java
List<String> words = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

List<?> first = words;
List<?> second = numbers;
```

Both assignments are valid. However:

- `first` still points to **the very same list object** `words`; the assignment does not convert each element into `Object` and does not create a new list.
- The compiler knows `first` is a list of *an unknown type*. It cannot assume that type is `String` just because we are reading through a `List<?>` reference.
- An element can be retrieved from `List<?>` and stored as `Object` because every object type valid as a generic type argument inherits from `Object`.
- A value of type `Object` or `String` cannot be freely added to `List<?>` because the actual element type may be different.

Visual diagram:

```text
List<String>  ─┐
List<Integer> ─┼──>  tham chiếu List<?>  ──> đọc phần tử dưới dạng Object
List<User>    ─┘                              không biết kiểu để thêm phần tử

List<String>  -X->  List<Object>       (không có quan hệ kế thừa như vậy)
```

**Unbounded** means we do not declare an `extends` or `super` bound for the wildcard. The unknown type has an implicit upper bound of `Object`. This is a *type argument* (`type argument`) inside parameterized types such as `List<?>`, **not** the name of an independent type to declare a variable using syntax like `? item`.

The `?` can appear in many places:

| Type | Interpretation | Common Scenarios |
|---|---|---|
| `List<?>` | A list with an unknown element type | Reading, counting, or displaying any list |
| `Collection<?>` | A collection with an unknown element type | Iterating, checking emptiness, computing size |
| `Set<?>` | A duplicate-free collection with an unknown element type | Membership lookup, iteration |
| `Map<?, ?>` | Both key type and value type are unknown | Printing map entries or statistics |
| `Class<?>` | A `Class` object representing a type not known in advance | Reading type name, inspecting class metadata |

Example with `Map<?, ?>`:

```java
static void showMap(Map<?, ?> map) {
    for (Map.Entry<?, ?> entry : map.entrySet()) {
        Object key = entry.getKey();
        Object value = entry.getValue();
        System.out.println(key + " = " + value);
    }
}
```

We can read keys and values as `Object`, but cannot infer that every map passed to this parameter has `String` keys or `Integer` values.

## 3. What Can Be Read and What Can Be Written Through `List<?>`?

### Reading elements safely

```java
static void inspect(List<?> items) {
    int size = items.size();
    boolean empty = items.isEmpty();

    for (Object item : items) {
        System.out.println(item);
    }

    if (!empty) {
        Object first = items.get(0);
        System.out.println("first = " + first);
    }

    System.out.println("size = " + size);
}
```

`get(0)` returns a value of an unknown type, which can still be assigned to `Object`. To call methods specific to `String`, there must be a basis for checking or a list with a sufficiently specific type must be passed; one cannot assume every element is a `String`.

### Cannot add arbitrary elements

```java
static void tryAdd(List<?> items) {
    // items.add("Java");            // Không biên dịch
    // items.add(Integer.valueOf(3)); // Không biên dịch
    // items.add(new Object());       // Không biên dịch
}
```

Why? Suppose the caller passes a `List<Integer>`, then adding `"Java"` would be wrong. The compiler does not know the real type argument, so it rejects values not guaranteed to fit.

**Type-level exception:** `items.add(null)` is a call that is *valid at compile time*, because `null` is compatible with every reference type. Even so, this should not be treated as a normal way to add data: a list implementation may disallow adding elements, disallow `null`, or have its own rules; the call may throw an exception at runtime.

### `List<?>` does not mean an immutable list

Although non-`null` values cannot be added with `add`, a `List<?>` reference can still use operations **that do not require knowing the element type**:

```java
List<String> text = new ArrayList<String>();
text.add("A");
text.add("B");

List<?> unknown = text;

System.out.println(unknown.get(0)); // A
System.out.println(unknown.size()); // 2

unknown.remove("A");  // Hợp lệ với ArrayList mutable
unknown.clear();      // Hợp lệ với ArrayList mutable

System.out.println(text.isEmpty()); // true
```

Both `text` and `unknown` refer to the same object. Removing data through `unknown` modifies the original list. Methods such as `remove(Object)`, `remove(int)`, or `clear()` can work if the implementation supports modification.

Therefore:

- **Write restriction from generics:** the compiler prevents adding non-`null` values when the element type is unknown.
- **Mutability of the object:** depends on the list implementation and the API called. `ArrayList` is mutable, whereas an unmodifiable list may throw `UnsupportedOperationException`.
- **Immutability at the interface level:** `List<?>` is not an immutable `List` type. If data modification must be prevented, use APIs that create unmodifiable lists and design appropriate access rules.

One can write `unknown.set(0, null)` if the list allows replacing elements, though this is usually not a meaningful business operation. Trying `unknown.set(0, unknown.get(0))` can also result in a compile error due to **wildcard capture**; see Section 6.

## 4. Distinguishing `List<?>`, `List<Object>`, and Raw `List`

These three forms have very different meanings:

| Declared Type | Accepts `List<String>`? | Can read element as `Object`? | Can add `"abc"`? | Safety Level |
|---|---:|---:|---:|---|
| `List<?>` | Yes | Yes | No | Type-safe, but element type is unknown |
| `List<Object>` | No | Yes | Yes (when list allows adding) | Type-safe, element declared as `Object` |
| `List` (raw type) | Can be assigned with warnings/limited checks | Yes | Can be called, usually produces unchecked warning | Easy to bypass type checks |

Comparison:

```java
List<String> strings = new ArrayList<String>();
strings.add("hello");

List<?> any = strings;       // Hợp lệ

List<Object> objects = new ArrayList<Object>();
objects.add("hello");        // Hợp lệ: String là Object
objects.add(Integer.valueOf(10));

// List<Object> wrong = strings;   // Không biên dịch
// any.add("world");               // Không biên dịch
```

A `List<?>` reference is the common choice when **the element type does not matter, yet type checking should still be preserved**. The raw type `List` is a syntax for compatibility with legacy code that drops many generic type checks; it should not be used to "quick-fix" the incompatibility between `List<String>` and `List<Object>`.

One detail to remember: `List<Object>` is still useful when **the list itself is designed to hold multiple kinds of objects**. Only use `List<?>` when the element type is allowed to be unknown to the consuming code.

## 5. Complete Java Example

Create the file `UnboundedWildcardDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class UnboundedWildcardDemo {

    // Chỉ đọc phần tử nên không cần biết kiểu T.
    private static void printAll(List<?> items) {
        for (Object item : items) {
            System.out.println(item);
        }
    }

    private static int countNonNull(List<?> items) {
        int count = 0;
        for (Object item : items) {
            if (item != null) {
                count++;
            }
        }
        return count;
    }

    private static void printMap(Map<?, ?> map) {
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            System.out.println(entry.getKey() + " -> " + entry.getValue());
        }
    }

    // Phương thức public dùng wildcard khi không cần biết kiểu phần tử.
    private static void swapFirstTwo(List<?> items) {
        if (items.size() < 2) {
            return;
        }
        swapCaptured(items);
    }

    // Helper generic giúp giữ cùng một kiểu phần tử trong hai lần set().
    private static <T> void swapCaptured(List<T> items) {
        T first = items.get(0);
        items.set(0, items.get(1));
        items.set(1, first);
    }

    public static void main(String[] args) {
        List<String> words =
                new ArrayList<String>(Arrays.asList("Java", "Generics"));
        List<Integer> ids =
                new ArrayList<Integer>(Arrays.asList(10, 20));

        printAll(words);
        printAll(ids);

        System.out.println("non-null = " + countNonNull(words));

        List<?> unknown = words;
        System.out.println("first = " + unknown.get(0));

        swapFirstTwo(unknown);
        System.out.println("after swap = " + words);

        Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
        stock.put("pen", 3);
        stock.put("notebook", 5);
        printMap(stock);
    }
}
```

Output:

```text
Java
Generics
10
20
non-null = 2
first = Java
after swap = [Generics, Java]
pen -> 3
notebook -> 5
```

Meaning of the example:

1. `printAll(List<?>)` accepts both `List<String>` and `List<Integer>`. When iterating, each element only needs to be treated as `Object`.
2. `countNonNull(List<?>)` does not need to know the element type to count; elements can be of any reference type.
3. `Map<?, ?>` allows printing the keys/values of a map with arbitrary generic types.
4. `swapFirstTwo(List<?>)` calls a `<T>` helper to swap two elements of **the same unknown type** without dangerous casts. This is a useful example of *wildcard capture*.
5. `words` changes after calling `swapFirstTwo(unknown)`, showing that a wildcard **does not by itself make data immutable**.

The sample code uses `ArrayList`, so it supports `set`; for a list that does not support replacing elements, the helper may throw `UnsupportedOperationException`. In modern Java, shorter initialization syntax can be used, but the generic principles from Java 5 remain unchanged.

## 6. Wildcard Capture: Why a `<T>` Helper Is Sometimes Needed

When the compiler encounters `List<?>`, it often models the unknown element type using a temporary internal type, frequently seen in error messages as `CAP#1` (*capture of ?*).

Consider the following code:

```java
static void replaceWithItself(List<?> items) {
    // items.set(0, items.get(0)); // Không biên dịch
}
```

A reader might think: "What is wrong with taking an element from the same list and putting it back?" The problem is that the compiler cannot arbitrarily conclude that two expressions using the wildcard match **the same writable type** at the `set` call.

The common approach is to pass the wildcard into a generic method:

```java
static void replaceWithItself(List<?> items) {
    if (!items.isEmpty()) {
        replaceCaptured(items);
    }
}

private static <T> void replaceCaptured(List<T> items) {
    T value = items.get(0);
    items.set(0, value);
}
```

The method `replaceCaptured` declares a type parameter `T`. When calling it with `List<?>`, the compiler performs **capture conversion**: the unknown type is given a temporary name so `get` and `set` both work with that `T`.

This is not a way to "bypass" type safety: the helper **does not invent a wrong-typed element**; it only reuses the element already retrieved from the same list. A generic method with `<T>` differs from the `?` wildcard in that `T` is a type name that can be used to link positions within the same declaration.

**When is a capture helper needed?** When operating between values that must have *the same unknown element type*, such as swapping, reordering, or manipulating elements inside a list. If you only iterate, count, print, or check emptiness, it is usually not needed.

## 7. Choosing Wildcard `?` or Type Parameter `<T>` for an API?

`?` expresses "just accept any generic type". `<T>` expresses "I need to name that type to connect multiple positions".

Read-only example:

```java
static void show(Collection<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Here, declaring `<T> void show(Collection<T> values)` also compiles, but the type parameter `T` appears only once and introduces no useful relationship. `Collection<?>` is shorter and clearly expresses the intent of not caring about the element type.

Conversely, the following method needs the type `T` to express the relationship between the input and the result:

```java
static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(0);
}

List<String> names = Arrays.asList("An", "Bình");
String name = first(names);      // Trả về String
Integer number = first(Arrays.asList(10, 20)); // Trả về Integer
```

If written as `static Object first(List<?> values)`, the method can still read the element, but the caller loses the specific result type information such as `String` or `Integer`.

| API Goal | Usually Appropriate Choice |
|---|---|
| Only iterate, print, count, or inspect any collection | `Collection<?>` |
| Accept any list to inspect metadata | `List<?>` |
| Preserve element type from parameter to return type | `<T> T first(List<T>)` |
| Connect types across multiple parameters | Appropriate named type parameter `<T>` |
| Need to add elements of a specific type | Specific type or suitable bounded wildcard; do not use `List<?>` for arbitrary additions |
| Return a list whose element type the caller must know | Usually use `List<Domain>` or `List<T>` instead of `List<?>` |

**Design note:** Although returning `List<?>` is valid, it restricts the caller to reading elements only as `Object`. Use it when hiding the element type is an intentional design choice; if the element type is an important part of the API contract, declare it specifically.

## 8. Unbounded Wildcards and Bounded Variants

The `?` can appear with bounds, and the three forms serve different purposes:

| Form | Meaning | Example Use Case |
|---|---|---|
| `List<?>` | A list containing elements of an **unknown** type | Printing all elements; only `Object` is needed |
| `List<? extends Number>` | A list whose element type is some subtype of `Number` | Reading elements as `Number` to sum or average |
| `List<? super Integer>` | A list whose element type is `Integer` or one of its supertypes | Writing `Integer` values into a destination that accepts them |

If numeric values need to be retrieved for calculation, `List<?>` is not enough to call `doubleValue()` because read objects are only guaranteed to be `Object`:

```java
static double sum(List<? extends Number> numbers) {
    double result = 0.0;
    for (Number number : numbers) {
        result += number.doubleValue();
    }
    return result;
}
```

This is when the `extends Number` bound has clear domain meaning. Conversely, if a method only counts the number of elements and does not need to know whether they are numbers, `List<?>` is simpler.

Do not use `?` as a blanket replacement for every named type. Choose a bound when the code actually needs the reading/writing capabilities corresponding to that bound.

## 9. `?` Exists at Compile Time, Not Creating a Separate Runtime Type

Generics in Java use **type erasure**. Wildcards help the compiler check assignments and operations; they do not create a separate `List<?>` class when the JVM runs.

```java
List<String> words = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

System.out.println(words.getClass() == numbers.getClass()); // true
```

Both objects above are the same `ArrayList` class at runtime. Similarly, an object referenced by `List<?>` still retains the runtime type of the actual object it points to.

In type checks, `List<?>` can be used with `instanceof` because it is a parameterized type whose type arguments are all unbounded wildcards (*reifiable* according to language rules):

```java
Object candidate = new ArrayList<String>();

if (candidate instanceof List<?>) {
    List<?> values = (List<?>) candidate;
    System.out.println("Kích thước: " + values.size());
}
```

However, this check **only confirms the object is a `List`**; it does not prove the element type is `String`. Therefore:

```java
// if (candidate instanceof List<String>) { } // Không hợp lệ
```

Reflection can read **generic information on certain declarations** (fields, methods) if metadata is present, but from an arbitrary list instance one cannot fully deduce that it contains `String` solely from `getClass()`.

## 10. Common Mistakes

### Mistake A — Equating `List<?>` with `List<Object>`

```java
static void acceptAny(List<?> values) { }

List<String> names = Arrays.asList("Lan", "Minh");
acceptAny(names); // Hợp lệ

// List<Object> wrong = names; // Sai: generics invariant
```

**Fix:** When you do not need the element type, use `List<?>`; when you genuinely need to store `Object`s in a list you own, use `List<Object>`.

### Mistake B — Assuming a wildcard allows adding arbitrary objects

```java
List<?> unknown = new ArrayList<String>();
// unknown.add("A"); // Sai ở compile time
```

**Fix:** If the logic requires adding `String`, keep a reference typed as `List<String>`. Unbounded wildcards are used when the code **does not know** the element type for writing.

### Mistake C — Writing `new ArrayList<?>()`

```java
// List<?> invalid = new ArrayList<?>(); // Sai: không thể dùng wildcard làm đối số khi khởi tạo kiểu

List<?> ok = new ArrayList<String>();
```

**Fix:** Specify a real type argument when instantiating an object, or use the diamond operator `<>` when a type inference context exists (available since Java 7). For example, `List<?> ok = new ArrayList<String>()` is always clear within Java 5 knowledge scope.

### Mistake D — Treating `List<?>` as a mechanism to prevent data modification

```java
List<String> source = new ArrayList<String>();
source.add("A");
List<?> view = source;

view.clear();          // Hợp lệ và làm source rỗng
```

**Fix:** An "unmodifiable" contract must be guaranteed by API design or an unmodifiable list, not by relying on a wildcard.

### Mistake E — Using raw types to avoid generic errors

```java
// List raw = new ArrayList<String>(); // Raw type làm mất kiểm tra kiểu hữu ích
List<?> safe = new ArrayList<String>();
```

**Fix:** Prefer wildcards and properly declared generic methods. Raw types can push type errors from compile time to runtime.

### Mistake F — Unchecked casting

```java
static void unsafe(List<?> values) {
    // List<String> text = (List<String>) values; // Ép kiểu unchecked, không chứng minh phần tử là String
}
```

**Fix:** If `String` is needed, require `List<String>` in the parameter from the start, or inspect/convert each element with a clear contract. Do not rely on unchecked generic casts to "recover" hidden type information.

## 11. Practice Exercises

**Exercise 1 — Iterating any list.** Write `static int countNulls(Collection<?> values)` to count the number of `null` elements. Call it with a `List<String>` and a `List<Integer>` containing `null`. Do not use raw types or casts.

**Exercise 2 — Spot the invalid line.** Identify which line does not compile and explain why:

```java
List<String> strings = new ArrayList<String>();
List<?> any = strings;
Object a = any.get(0);
any.add(null);
any.add("hi");
any.clear();
```

Do not confuse "compiles" with "guaranteed to succeed at runtime" for every kind of list.

**Exercise 3 — Wildcard capture.** Write `static void repeatFirst(List<?> values)` that copies the first element into the second position of **the same list**, when the list has at least two elements. Use a generic helper `<T>` and test with `ArrayList<String>`.

**Exercise 4 — API design.** For the two planned methods below, choose `?` or `<T>`:

1. Accept any `Collection` and return the count of non-`null` elements.
2. Accept any `List` and return the last element so that the caller still receives the corresponding `String`, `Integer`, etc. type.

### Reference Answers

Exercise 1:

```java
static int countNulls(Collection<?> values) {
    int count = 0;
    for (Object value : values) {
        if (value == null) {
            count++;
        }
    }
    return count;
}
```

Exercise 2: `any.add("hi")` **does not compile** because a `String` cannot be added to a list with an unknown element type. `get` and `clear` are type-valid; `add(null)` also compiles, though whether adding actually works depends on the list implementation.

Exercise 3:

```java
static void repeatFirst(List<?> values) {
    if (values.size() >= 2) {
        repeatFirstCaptured(values);
    }
}

private static <T> void repeatFirstCaptured(List<T> values) {
    T first = values.get(0);
    values.set(1, first);
}
```

Exercise 4: Case 1 uses `Collection<?>` because the element type does not need to be known; Case 2 uses `<T> T last(List<T> values)` to preserve the relationship between the input element type and the result type.

## 12. Key Takeaways

- `List<?>` states that a list has **some** element type, but the current code does not know what that type is. It accepts `List<String>`, `List<Integer>`, and many other parameterized lists.
- Reading elements as `Object` is allowed; adding specific values like `String` or `Integer` through a `List<?>` reference is blocked by the compiler. `null` is a type-level exception, though that does not mean the operation always succeeds at runtime.
- Unbounded wildcards **do not create a copy, do not convert element types, and do not make a list immutable**. Operations independent of the element type can still mutate the object if it allows modification.
- Use `<?>` when a method does not need to know the element type; use `<T>` when you need to **link** input types, output types, or multiple parameters.
- When you need to move elements within a `List<?>` and the compiler rejects the write, use a **generic helper** to capture the unknown type instead of an unchecked cast.
- These rules originate from Java 5 and remain valid for generics in modern Java versions.

### References

- [Java Language Specification — Type Arguments and Wildcards (4.5.1)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1).
- [Java Language Specification — Capture Conversion (5.1.10)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10).
- [Java API — `List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html), [`Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html), and [`Map<K, V>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html).
