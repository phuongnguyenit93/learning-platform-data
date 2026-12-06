# Compile-Time Type Error Checking

Generics were introduced in Java 5 and remain the primary mechanism for **detecting type errors right at compile time** in modern Java. Instead of waiting until runtime to encounter `ClassCastException`, programmers declare in advance the element type, key/value types, or data type that a class and method handle. The compiler relies on these declarations to check assignments, method calls, and return values.

This lesson belongs to the **Generic Types** section of Java 5 and focuses only on rules still applicable today: static type checking, compile errors, `unchecked` warnings, invariance of generic types, wildcards, and limitations of *type erasure*.

## 1. What is compile-time type checking?

*Compile time* is when the `javac` compiler analyzes source code before producing bytecode. *Static type checking* means the compiler decides whether an operation fits the **declared and inferable types** of expressions before executing the program.

Consider a list of usernames:

```java
import java.util.ArrayList;
import java.util.List;

public class TypeCheckDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<String>();
        names.add("An");
        names.add("Binh");

        String first = names.get(0);

        // Lỗi biên dịch nếu bỏ dấu //:
        // names.add(123);
        // Integer number = names.get(0);
    }
}
```

With `List<String>`, the compiler knows:

- `add(E)` of `List<E>` must take a `String` in this case.
- `get(int)` returns a `String`, so the result can be assigned directly to a `String` variable.
- `names.add(123)` is invalid: `123` is an `int`, boxed into `Integer`, but `Integer` is incompatible with `String`.
- `Integer number = names.get(0)` is invalid because the result has type `String`, not `Integer`.

The invalid lines are commented out so the example program still compiles. When uncommented, `javac` reports errors and refuses to build the program from that invalid source.

**Key point:** generic types constrain how data is used **right where the code is written**. Concrete values inside the list do not need to be read at compile time for the compiler to catch wrongly typed calls.

## 2. Which errors do generics help detect?

### 2.1. Passing the wrong element type

```java
List<Integer> scores = new ArrayList<Integer>();

scores.add(90);      // Hợp lệ: int được boxing thành Integer
scores.add(100);     // Hợp lệ

// Lỗi biên dịch:
// scores.add("95");
```

`List<Integer>` only accepts elements compatible with `Integer`. Java 5's support for *autoboxing* makes passing `int` convenient, but does not turn `String` into `Integer`.

### 2.2. Receiving a value into an incompatible variable

```java
List<String> codes = new ArrayList<String>();
codes.add("P-001");

String code = codes.get(0); // Hợp lệ

// Lỗi biên dịch:
// Long id = codes.get(0);
```

The return type of `get` depends on the declared `String` type argument. The compiler rejects incompatible assignments without needing to run `get(0)`.

### 2.3. Assigning two incompatible generic types

```java
List<String> titles = new ArrayList<String>();
List<Integer> quantities = new ArrayList<Integer>();

// Lỗi biên dịch:
// titles = quantities;
```

Both variables have type `List<...>`, yet their type arguments differ. Java does not allow treating a list of integers as a list of strings.

### 2.4. Calling methods or instantiating with bounded type parameters

If a type parameter is declared with an upper bound, the compiler also checks the type argument when creating an object:

```java
public final class NumberBox<T extends Number> {
    private final T value;

    public NumberBox(T value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }
}
```

Usage:

```java
NumberBox<Integer> a = new NumberBox<Integer>(10);
NumberBox<Double> b = new NumberBox<Double>(2.5);

// Lỗi biên dịch vì String không kế thừa Number:
// NumberBox<String> c = new NumberBox<String>("10");
```

The `T extends Number` bound both allows the class body to call `doubleValue()` and restricts the types callers are allowed to pass to `NumberBox`.

## 3. The compiler also checks generic classes we write ourselves

Generics are not limited to `List` and `Map`. For classes declared by our own application, type constraints are checked both when **writing methods inside the class** and when **calling from outside**.

```java
public final class Holder<T> {
    private T value;

    public Holder(T value) {
        this.value = value;
    }

    public void set(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

```java
Holder<Long> orderId = new Holder<Long>(1001L);

orderId.set(1002L);       // Hợp lệ
Long id = orderId.get();  // Hợp lệ

// Lỗi biên dịch:
// orderId.set("1003");
// String text = orderId.get();
```

In `Holder<T>`, `T` links the types of the constructor, the `set` parameter, and the return value of `get`. When using `Holder<Long>`, the compiler checks all of those positions against `Long`; the same class can be used with `Holder<String>` elsewhere.

When writing code inside `Holder<T>`, the compiler **does not** assume `T` is `String`, `Number`, or any concrete class. For example, calling `value.length()` will be invalid because an unbounded `T` is not guaranteed to have a `length()` method.

## 4. Type checking across multiple parameters `K`, `V`

A class storing data by key can declare `K` for the key type and `V` for the value type:

```java
import java.util.HashMap;
import java.util.Map;

public final class TypedStore<K, V> {
    private final Map<K, V> values = new HashMap<K, V>();

    public void save(K key, V value) {
        values.put(key, value);
    }

    public V find(K key) {
        return values.get(key);
    }
}
```

Business usage:

```java
TypedStore<String, Integer> inventory =
        new TypedStore<String, Integer>();

inventory.save("BOOK-001", 25);
Integer remaining = inventory.find("BOOK-001");

// Lỗi biên dịch nếu bỏ chú thích:
// inventory.save("BOOK-001", "25");
// inventory.save(1001L, 25);
// String wrongType = inventory.find("BOOK-001");
```

These errors are detected from the signatures `save(K, V)` and `find(K)` after substituting `K` with `String` and `V` with `Integer`.

**A detail to distinguish:** `java.util.Map.get` in the standard library has a signature accepting `Object` as the key, so `map.get(123)` can still compile even if `map` is `Map<String, Integer>`; the lookup simply won't find a matching entry. The `TypedStore.find(K)` method in the example above intentionally requires a key of type `K`, thus enabling stricter checking at the call site. Do not assume all operations on a generic API constrain types in the exact same way: always check **the actual method signature**.

## 5. Invariant generic types: do not infer inheritance relationships

Even though `Integer` is a subclass of `Number`, that **does not mean** `List<Integer>` is a subclass of `List<Number>`:

```java
List<Integer> integers = new ArrayList<Integer>();

// Lỗi biên dịch:
// List<Number> numbers = integers;
```

If the assignment above were allowed, a `Double` could be added via `numbers` into a list declared to hold only `Integer`. Therefore, types like `List<T>` and `Holder<T>` are normally **invariant** in their type parameter.

When wanting to accept multiple related list types, Java provides *wildcards*:

```java
List<Integer> integers = new ArrayList<Integer>();
integers.add(10);
integers.add(20);

List<? extends Number> numbers = integers;
Number first = numbers.get(0); // Đọc được như Number

// Lỗi biên dịch:
// numbers.add(30);
```

With `? extends Number`, the compiler knows every element read out is a `Number`, yet does not know exactly which subtype the list holds. Therefore, you cannot arbitrarily add an `Integer` or `Double` (except `null`).

On the write side, `? super Integer` allows adding `Integer` to a list whose element type is `Integer` or a supertype of it:

```java
List<Number> numbers = new ArrayList<Number>();
List<? super Integer> destination = numbers;

destination.add(10);     // Hợp lệ
Object value = destination.get(0); // Chỉ biết chắc là Object
```

The point to remember is that the compiler checks **read/write permissions based on the declared type**, not based on whatever elements you happen to know the list currently contains.

## 6. Generic methods are also checked by inferred types

A generic method declares its type parameter right before the return type:

```java
import java.util.List;

public final class ListUtil {
    private ListUtil() {
    }

    public static <T> T first(List<T> values) {
        return values.get(0);
    }
}
```

```java
List<String> names = new ArrayList<String>();
names.add("An");

String firstName = ListUtil.first(names); // Suy ra T = String

// Lỗi biên dịch:
// Integer firstNumber = ListUtil.first(names);
```

In the call `first(names)`, the compiler infers `T` from the argument's `List<String>` type and checks the result type. There is no need to write `ListUtil.<String>first(names)`, though that explicit type witness syntax is also valid.

Note that type inference reduces how much you must write, and **does not remove** type-checking rules.

## 7. Distinguish **compile errors** from **`unchecked` warnings**

Generics protect best when type information is preserved throughout the codebase. APIs using *raw types* (generic types omitting the `<...>` part) or unverified casts can weaken this guarantee.

| Situation | Typical compiler feedback | Consequence |
| --- | --- | --- |
| `List<String>.add(123)` | Compile error | Disallows wrongly typed calls |
| Assigning `List<Integer>` to `List<String>` | Compile error | Prevents mixing incompatible types |
| Assigning raw `List` to `List<String>` | `unchecked conversion` warning | The compiler cannot verify the elements |
| Casting `Object` to `List<String>` | Usually an `unchecked cast` warning | Actual element type is not guaranteed |
| Reading a wrongly typed element after data was mixed via a raw type | Can throw `ClassCastException` at runtime | Static type checking was bypassed |

An example showing why warnings deserve attention:

```java
import java.util.ArrayList;
import java.util.List;

public class UncheckedExample {
    public static void main(String[] args) {
        List raw = new ArrayList();    // Raw type
        raw.add("An");                 // Có thể có cảnh báo unchecked
        raw.add(Integer.valueOf(42));  // Có thể có cảnh báo unchecked

        List<String> names = raw;      // Cảnh báo unchecked conversion

        String first = names.get(0);  // Chạy được
        String second = names.get(1); // ClassCastException lúc chạy
    }
}
```

The snippet can compile with warnings, yet the second element is actually an `Integer`. When retrieved as `String`, the cast generated by the compiled code fails.

**Warnings do not equal compile errors.** Under standard `javac` settings, `unchecked` warnings do not stop bytecode generation; depending on project configuration, warnings can be treated as build errors. In new code, eliminate the root cause of warnings instead of ignoring them.

### How to avoid losing type information

Prefer:

```java
List<String> names = new ArrayList<String>();
names.add("An");
String name = names.get(0);
```

Avoid:

```java
List names = new ArrayList();
names.add("An");
String name = (String) names.get(0);
```

If you only need to read a list while **not knowing** its element type, `List<?>` is safer than raw `List`:

```java
List<?> unknown = names;
Object element = unknown.get(0);

// Không thể thêm một String tùy ý qua tham chiếu này:
// unknown.add("Binh");
```

`List<?>` preserves type checking for restricted operations: the compiler prevents adding non-`null` elements when the actual element type is unknown. This is why `List<?>` and `List<Object>` are **not equivalent**.

Only use `@SuppressWarnings("unchecked")` in the smallest possible scope when you have a verified basis for safety that the compiler cannot prove on its own; this annotation **performs no data checking** and does not fix an unsafe cast.

## 8. Why can runtime errors still happen even with generics?

Java generics use *type erasure*. The compiler checks generic constraints and produces compatible bytecode; most information about concrete type arguments does not exist as a separate runtime class.

Example:

```java
List<String> strings = new ArrayList<String>();
List<Integer> integers = new ArrayList<Integer>();

boolean sameClass = strings.getClass() == integers.getClass();
// true: cả hai đều là đối tượng ArrayList lúc chạy
```

Therefore:

```java
Object value = strings;

// Không hợp lệ: runtime không kiểm tra được List<String>
// boolean typed = value instanceof List<String>;

// Hợp lệ: kiểm tra có phải một List thuộc kiểu phần tử bất kỳ
boolean isList = value instanceof List<?>;
```

Information about type parameters in **some declarations** can still be accessed via reflection, yet you cannot rely on `instanceof List<String>` to verify the elements of a list object at runtime.

Static type checking also does not replace validating external data: JSON data, configuration, user input, or data from libraries using raw types still need to be converted and checked before being treated as properly typed. With unguaranteed casts, `ClassCastException` can still occur.

## 9. Checking with `javac` in practice

Save the example program from section 1 into `TypeCheckDemo.java` and compile:

```shell
javac TypeCheckDemo.java
```

To reveal warnings related to unsafe type operations, you can use:

```shell
javac -Xlint:unchecked UncheckedExample.java
```

With the example in section 7, this command will show warnings from calling methods on raw types and assigning raw `List` to `List<String>`. When resolving warnings, prefer full type declarations and validating data at API boundaries.

If a project wants to treat every compiler warning as an error, `javac` provides the `-Werror` option. This setting should be chosen in line with the project's code quality policy, because `-Werror` applies to **all** emitted warnings, not just generics.

### Java 5 syntax and modern Java

The main examples use syntax that works since Java 5:

```java
List<String> names = new ArrayList<String>();
```

Since **Java 7**, type arguments on the instantiation side can be replaced with the diamond operator:

```java
List<String> names = new ArrayList<>();
```

The `<>` operator makes code shorter via compile-time type inference; it does not change type-checking rules, and **does not exist in Java 5**.

## 10. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "With `List<String>`, `ClassCastException` can never happen." | Raw types, `unchecked` casts, or unverified data can still cause runtime errors. |
| "`List<Integer>` can be assigned to `List<Number>`." | No; generic type parameters are normally invariant. Use wildcards if a more flexible API is needed. |
| "The compiler checks types by inspecting the values inside the list." | The compiler checks based on static types and method signatures, before runtime data exists. |
| "Without declaring `<String>`, Java will automatically check the right type." | Raw types lose type information; usually only warnings appear on unsafe operations. |
| "`List<?>` and `List<Object>` can be used interchangeably." | `List<?>` accepts a list of any element type but restricts adding data; `List<Object>` allows adding `Object` references to that list itself. |
| "Every method of `Map<K, V>` requires passing `K`." | Check the signature: for example `Map.get(Object)` accepts `Object`, even though `Map.put(K, V)` constrains the types of key and value. |

## 11. Checklist and self-practice exercises

When using or building a generic API, check for yourself:

1. Are type arguments declared explicitly, such as `List<Order>`, `Map<String, Integer>`, or `Holder<Long>`?
2. Are method parameter types, return types, and assignments compatible with the type arguments?
3. If using inheritance relationships, have you distinguished `List<Number>` from `List<? extends Number>`?
4. Are there any raw types or `unchecked` warnings? If so, where is the data verified?
5. Are you expecting the compiler or `instanceof` to detect runtime contents that generics cannot guarantee?

**Exercise 1:** Create a `List<Long>` storing order IDs and try `add(1001L)`, `add("1002")`, `Long id = get(0)`, and `String s = get(0)` in turn. Predict which lines will not compile before running `javac`.

**Exercise 2:** Write a `Pair<K, V>` class with a constructor and two methods `getKey()`, `getValue()`. Create a `Pair<String, Integer>` and intentionally try assigning the result of `getValue()` to a `String` variable to observe the compiler error.

**Exercise 3:** Create a `List<Integer>`, pass it to a method accepting `List<? extends Number>` to read values; try adding a number through the wildcard reference and explain why the compiler rejects it.

**Exercise 4:** Compile the raw type example in section 7 with `-Xlint:unchecked`, explain each warning, and then fix it using full type declarations.

**Conclusion:** The direct benefit of generics is shifting many type errors from runtime back to **compile time**. This is strongest when type information is preserved across the codebase; places using raw types, `unchecked` casts, or external data handling must still be controlled separately.
