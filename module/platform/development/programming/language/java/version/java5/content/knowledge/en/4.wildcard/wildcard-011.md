# Combining Wildcards with Multiple Type Parameters

> **Chapter:** Wildcard  
> **Focus:** Reading, writing, and API design when generic types have **multiple type parameters**, such as `Map<K, V>`, `Map.Entry<K, V>`, or nested generics like `List<Map<K, V>>`. The content is based on generics/wildcards introduced in Java 5 and still used in modern Java.

## 1. The Problem: Why Do Multiple Type Parameters Need Wildcards?

A `List<E>` type has one type parameter `E`, whereas `Map<K, V>` has **two independent type parameters**:

- `K` describes the key type.
- `V` describes the value type.

For example:

```java
Map<Integer, String> productNames;
Map<Long, Double> measurements;
Map<String, List<Integer>> scoresByGroup;
```

In a data-processing method, we sometimes need to accept **a family of maps**: keys might be `Integer` or `Long`, and values might be `String` or `StringBuilder`. Writing `Map<Number, CharSequence>` does not solve this requirement because Java generics are **invariant**:

```java
Map<Integer, String> actual = new HashMap<Integer, String>();

// Sai: Map<Integer, String> không phải subtype của Map<Number, CharSequence>.
// Map<Number, CharSequence> wrong = actual;
```

Although `Integer extends Number` and `String implements CharSequence`, that subtyping relationship **does not automatically propagate** to `Map<Integer, String>` and `Map<Number, CharSequence>`.

For a method that only **reads** keys and values within general bounds, declare:

```java
static void printEntries(
        Map<? extends Number, ? extends CharSequence> source) {

    for (Map.Entry<? extends Number, ? extends CharSequence> entry
            : source.entrySet()) {
        Number key = entry.getKey();
        CharSequence value = entry.getValue();
        System.out.println(key + " -> " + value);
    }
}
```

This is a signature with **two wildcards**: the key wildcard and the value wildcard. Each wildcard has its own bound; `extends`, `super`, or `?` can be used depending on the goal.

## 2. Reviewing Wildcards and the PECS Principle

| Form | Meaning | Safe Read | Safe Write |
| --- | --- | --- | --- |
| `?` | An unknown type parameter. | Can be viewed as `Object`. | Cannot insert values of a concrete type other than `null`. |
| `? extends T` | Unknown type that is a subtype of `T`. | Read as `T`. | Cannot insert arbitrary `T` or subtype (aside from `null`). |
| `? super T` | Unknown type that is a supertype of `T`. | Only guaranteed to retrieve `Object`. | Can insert `T` or subtypes of `T`. |
| `T` (named type parameter) | Concrete type constrained across positions where the same `T` appears. | Read as `T`. | Write as `T`. |

Rule of thumb **PECS**: *Producer Extends, Consumer Super*.

- A **Producer** is a source supplying values for us to read: `List<? extends Number>`.
- A **Consumer** is a destination into which we write values: `List<? super Integer>`.
- `Map` holds both keys and values, so the analysis must be applied **per type parameter and per operation**, rather than labeling the entire `Map` as a producer or consumer.

Example:

```java
Map<? extends Number, ? extends CharSequence> reader = /* ... */;
// Number k = reader.keySet().iterator().next(); // Đọc khóa hợp lệ.
// CharSequence v = reader.values().iterator().next(); // Đọc giá trị hợp lệ.
// reader.put(1, "A"); // Lỗi: không biết chính xác kiểu K và V.

Map<? super Integer, ? super String> writer = /* ... */;
writer.put(1, "A");       // Được: ghi Integer và String.
Object value = writer.get(1); // Chỉ bảo đảm Object cho giá trị.
```

In `Map<? extends Number, ? extends CharSequence>`, even though `Integer` and `String` are subtypes of the two bounds, **the actual map could be `Map<Long, StringBuilder>`**; allowing `put(1, "A")` would break type safety. That is why the compiler blocks the operation.

With `Map<? super Integer, ? super String>`, the actual map could be `Map<Integer, String>`, `Map<Number, CharSequence>`, or `Map<Object, Object>`; inserting `Integer`/`String` is safe in all cases. When reading, the concrete type is not guaranteed, so the result is viewed as `Object`.

## 3. Two Wildcards in One Map Are Two Independent Unknown Types

Read the signature carefully:

```java
Map<? extends Number, ? extends CharSequence> data
```

It states: there exists **a concrete key type** that is a subtype of `Number` and **a concrete value type** that is a subtype of `CharSequence`. These two types are independent.

All of the following objects can be passed to a function accepting that signature:

```java
Map<Integer, String> a = new HashMap<Integer, String>();
Map<Long, StringBuilder> b = new HashMap<Long, StringBuilder>();
Map<Number, CharSequence> c = new HashMap<Number, CharSequence>();

printEntries(a);
printEntries(b);
printEntries(c);
```

Wildcards do not say every element in the map shares the exact same runtime class; they ensure every key is compatible with **the map's declared key type**, every value is compatible with **the map's declared value type**, and both are bounded as required.

### Valid wildcard combinations

| Signature | Read Key | Read Value | `put(k, v)` |
| --- | --- | --- | --- |
| `Map<? extends Number, ? extends CharSequence>` | `Number` | `CharSequence` | Cannot write arbitrary concrete keys/values. |
| `Map<? super Integer, ? super String>` | `Object` | `Object` | Can write `Integer`/`String` pairs. |
| `Map<Number, ? extends CharSequence>` | `Number` | `CharSequence` | Cannot write arbitrary concrete `CharSequence` values. |
| `Map<? extends Number, String>` | `Number` | `String` | Cannot write arbitrary concrete `Number` keys. |
| `Map<?, ?>` | `Object` | `Object` | Cannot write pairs with arbitrary concrete values. |

In rows where one key or value parameter is exact, Java still keeps strict constraints on **the parameter with the wildcard**. For instance, `Map<Number, ? extends CharSequence>` allows reading values as `CharSequence`, yet `put(1, "A")` remains invalid because the exact value type is unknown.

**Technical exception:** `null` can be passed through many wildcard positions (depending on whether the API or data structure accepts `null`). When saying "cannot write" in this lesson, we mean **genuinely useful typed values**. Do not rely on `null` to circumvent type-safety boundaries.

## 4. When Source and Destination Types Must Be Linked: Use Named Type Parameters

Wildcards are very useful for accepting diverse input types. However, sometimes a method needs to **link the same type** across multiple positions: source keys must be writable to the destination, and source values must be writable to the destination.

In that case, combine **named type parameters** `<K, V>` with wildcards:

```java
static <K, V> void copyEntries(
        Map<? extends K, ? extends V> source,
        Map<? super K, ? super V> destination) {

    for (Map.Entry<? extends K, ? extends V> entry
            : source.entrySet()) {
        destination.put(entry.getKey(), entry.getValue());
    }
}
```

Analysis:

- `<K, V>`: declares two type parameters used **throughout the signature**.
- `Map<? extends K, ? extends V> source`: keys and values read from the source can be used as `K` and `V`.
- `Map<? super K, ? super V> destination`: the destination can receive values of types `K` and `V`.
- When calling the function, the compiler infers the types so that all **four** relationships above hold simultaneously.

Valid example:

```java
Map<Integer, String> source = new HashMap<Integer, String>();
Map<Number, CharSequence> destination =
        new HashMap<Number, CharSequence>();

copyEntries(source, destination); // Hợp lệ.
```

The source supplies `Integer` and `String`; the destination can hold `Number` and `CharSequence`. No raw types (*raw type*) or uncontrolled casts are needed.

Invalid example:

```java
Map<String, Integer> source = new HashMap<String, Integer>();
Map<Number, CharSequence> destination =
        new HashMap<Number, CharSequence>();

// copyEntries(source, destination); // Không tồn tại quan hệ kiểu phù hợp.
```

The method simply copies entries via `put`, so if the destination already contains an equal key according to `equals` and `hashCode`, the old value may be replaced. Generic bounds ensure type safety, not replacing `Map`'s duplicate-key handling rules.

### Why not write the exact same type for both maps?

```java
static <K, V> void copyExact(
        Map<K, V> source,
        Map<K, V> destination) {
    destination.putAll(source);
}
```

`copyExact` tightly locks both maps to **the same key type `K` and the same value type `V`**. Due to generic invariance, it rejects the pair `Map<Integer, String>` and `Map<Number, CharSequence>`. Using producer/consumer wildcards in `copyEntries` makes the signature more flexible while remaining safe.

## 5. Complete Example: Multiple Wildcards, `Map.Entry`, and Nested Generics

Save the snippet below into the file **`WildcardMultiTypeDemo.java`**. The program uses Java 5 APIs that remain practical in modern Java.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class WildcardMultiTypeDemo {

    private WildcardMultiTypeDemo() {
    }

    // Mỗi tham số kiểu có vai trò producer/consumer riêng.
    static <K, V> void copyEntries(
            Map<? extends K, ? extends V> source,
            Map<? super K, ? super V> destination) {

        for (Map.Entry<? extends K, ? extends V> entry
                : source.entrySet()) {
            destination.put(entry.getKey(), entry.getValue());
        }
    }

    // Wildcard ngoài nhận các danh sách con có kiểu map cụ thể.
    // Wildcard trong ràng buộc kiểu khóa và kiểu giá trị của map.
    static long totalKeyAndTextLength(
            List<? extends Map<? extends Number, ? extends CharSequence>> maps) {

        long total = 0L;

        for (Map<? extends Number, ? extends CharSequence> map : maps) {
            for (Map.Entry<? extends Number, ? extends CharSequence> entry
                    : map.entrySet()) {

                Number key = entry.getKey();
                CharSequence text = entry.getValue();

                if (key == null || text == null) {
                    throw new IllegalArgumentException("Null entry not allowed");
                }

                total += key.longValue() + text.length();
            }
        }

        return total;
    }

    // Cùng một T liên hệ hai collection; wildcard điều khiển hướng dữ liệu.
    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {

        for (T value : source) {
            destination.add(value);
        }
    }

    static void demonstrateSuperMap(
            Map<? super Integer, ? super String> destination) {

        destination.put(2, "B");

        // get chỉ được xem là Object do kiểu giá trị có thể là Object.
        Object savedValue = destination.get(2);
        System.out.println("Read as Object: " + savedValue);
    }

    public static void main(String[] args) {
        Map<Integer, String> codes = new LinkedHashMap<Integer, String>();
        codes.put(1, "A");
        codes.put(3, "CCC");

        Map<Number, CharSequence> display =
                new LinkedHashMap<Number, CharSequence>();
        copyEntries(codes, display);
        System.out.println("Copied: " + display);

        List<Map<Integer, String>> batch =
                new ArrayList<Map<Integer, String>>();
        batch.add(codes);
        System.out.println("Batch total: " + totalKeyAndTextLength(batch));

        List<Integer> ints = new ArrayList<Integer>();
        ints.add(4);
        ints.add(5);

        List<Number> numbers = new ArrayList<Number>();
        appendAll(ints, numbers);
        System.out.println("Numbers: " + numbers);

        Map<Object, Object> flexible = new LinkedHashMap<Object, Object>();
        demonstrateSuperMap(flexible);
    }
}
```

Compile and run with a **maintained JDK**, such as JDK 21 or JDK 25 (no need to use JDK 5):

```sh
javac -version
javac -encoding UTF-8 --release 8 -Xlint:all WildcardMultiTypeDemo.java
java WildcardMultiTypeDemo
```

`--release 8` is a convenient compatibility level for learning syntax introduced since Java 5 on modern tooling. Check `javac --help` to see which `--release` levels your installed JDK supports. Compiling at Java 8 level does not replace real testing on the application's target runtime.

**Expected output:**

```text
Copied: {1=A, 3=CCC}
Batch total: 8
Numbers: [4, 5]
Read as Object: B
```

Explanation:

1. `copyEntries` reads the two pairs `(1, "A")` and `(3, "CCC")` from `Map<Integer, String>` and writes them into `Map<Number, CharSequence>`. `LinkedHashMap` preserves iteration order of entries as shown.
2. `totalKeyAndTextLength` computes `1 + 1` for `"A"`, and `3 + 3` for `"CCC"`, totaling `8`. The method traverses wildcards of **the outer list**, **the inner map**, and **`Map.Entry`**.
3. `appendAll` allows transferring `Integer` values to a `Number` list; this is standard PECS with **the same parameter `T`**.
4. `demonstrateSuperMap` accepts `Map<Object, Object>` because `Object` is a supertype of both `Integer` and `String`. The method can insert the `(2, "B")` pair, while reading the value receives type `Object`.

**Data preconditions:** The summing method rejects entries with `null` keys or values. Generic bounds do not guarantee non-null values and do not guarantee numeric data always obeys domain business rules.

## 6. Nested Wildcards: Distinguishing Levels

A very common issue is misreading the level to which a wildcard applies.

Consider three signatures:

```java
List<Map<Integer, String>> exact;

List<Map<? extends Number, ? extends CharSequence>> innerWildcard;

List<? extends Map<? extends Number, ? extends CharSequence>> outerAndInner;
```

| Signature | What type can elements be viewed as? | Meaning |
| --- | --- | --- |
| `List<Map<Integer, String>>` | `Map<Integer, String>` | List's element type is exact. |
| `List<Map<? extends Number, ? extends CharSequence>>` | `Map<? extends Number, ? extends CharSequence>` | Elements are maps with two wildcards; **outer list remains invariant**. |
| `List<? extends Map<? extends Number, ? extends CharSequence>>` | `Map<? extends Number, ? extends CharSequence>` | Accepts lists of matching concrete map types; **outer list has a wildcard**. |

Example:

```java
List<Map<Integer, String>> listOfIntStringMaps =
        new ArrayList<Map<Integer, String>>();

// Không hợp lệ do list vẫn bất biến:
// List<Map<? extends Number, ? extends CharSequence>> x
//         = listOfIntStringMaps;

// Hợp lệ vì wildcard bên ngoài cho phép subtype của kiểu map:
List<? extends Map<? extends Number, ? extends CharSequence>> y
        = listOfIntStringMaps;
```

In case `y`, you can **read** each map and its entries within bounds. You cannot arbitrarily call `y.add(new HashMap<Integer, String>())`, because the list's actual element type could be another subtype. Modifying the structure of the `List` and modifying the contents of each `Map` are also two separate things: you must inspect both wildcard layers before writing.

### Reading a Map without knowing key/value types

If you only want to log or count entries, use `Map<?, ?>`. Do not force keys/values to carry unused bounds:

```java
static void printUnknownMap(Map<?, ?> map) {
    for (Map.Entry<?, ?> entry : map.entrySet()) {
        Object key = entry.getKey();
        Object value = entry.getValue();
        System.out.println(key + " -> " + value);
    }
}
```

In APIs that only **observe** any kind of map, this expresses intent better than `Map<Object, Object>` because `Map<Object, Object>` does not directly accept `Map<Integer, String>`.

## 7. When to Use Wildcards vs. Declaring Multiple Type Parameters?

Both `?` and `T` allow type abstraction, yet they serve different cases.

| Need | Signature to Consider | Reason |
| --- | --- | --- |
| Only reading `Number` keys and `CharSequence` values from a map | `Map<? extends Number, ? extends CharSequence>` | No need to name the two exact types. |
| Only logging any kind of map | `Map<?, ?>` | No need to know relationships or bounds. |
| Writing `Integer`/`String` into a destination map | `Map<? super Integer, ? super String>` | Both positions are consumers. |
| Copying a source map to a destination map with matching subtypes/supertypes | `<K, V> ... Map<? extends K, ? extends V>, Map<? super K, ? super V>` | `K` and `V` connect positions across both maps. |
| Returning a value type the caller expects preserved | `<T> T identity(T value)` | Named type parameter appears in both input and result. |
| Passing a list of maps with concrete element types to a read-only function | `List<? extends Map<? extends K, ? extends V>>` | The two generic layers need different degrees of flexibility. |

Practical rule: **if a type must be linked across multiple positions in a signature, name it with `T`, `K`, `V`**; if you only need to relax one input or output position according to bounds, wildcards are usually clearer.

Example of the difference between one type variable and two wildcards:

```java
// Quan hệ kiểu giữa nguồn, đích được thể hiện qua cùng một T:
static <T> void transfer(
        List<? extends T> source,
        List<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}

// Hai tham số wildcard riêng trên hai list không tạo tên chung cho
// kiểu phần tử của chúng:
static void inspect(
        List<? extends Number> first,
        List<? extends Number> second) {
    System.out.println(first.size() + second.size());
}
```

`inspect` does not need to know whether both lists are `List<Integer>`, `List<Double>`, or two different types, because the method body only reads sizes. Conversely, `transfer` must guarantee that values read from the source can be written into the destination.

**Do not overuse wildcards in return types.** For instance, `List<? extends Number> readNumbers()` may fit if the API intentionally hides the concrete element type, yet makes it hard for callers to add elements. In many cases, a clear return type like `List<Number>`, or `<T> List<T>` when type preservation is needed, is easier to use. The decision depends on the actual API contract.

## 8. Common Mistakes and Fixes

### Mistake 1 — Treating generics as covariant across all parameters

```java
Map<Integer, String> source = new HashMap<Integer, String>();

// Sai:
// Map<Number, CharSequence> target = source;

// Đúng khi chỉ cần đọc:
Map<? extends Number, ? extends CharSequence> reader = source;
```

**Why:** `Map<K, V>` is invariant in both `K` and `V`. Wildcards change subtype acceptance at each individual position.

### Mistake 2 — Writing where the exact type is unknown

```java
Map<? extends Number, ? extends CharSequence> map =
        new HashMap<Integer, String>();

// map.put(10, "x"); // Không biên dịch.
```

**How to fix:** If writing is the goal, keep the exact type (`Map<Integer, String>`) or use appropriate consumer bounds (`Map<? super Integer, ? super String>`). If only reading is needed, keep `extends` wildcards.

### Mistake 3 — Using raw types to avoid generic errors

```java
// Không nên: mất kiểm tra an toàn kiểu và dễ phát sinh unchecked warning.
// Map raw = new HashMap();
// raw.put(1, "A");
```

**How to fix:** Use `Map<?, ?>` for read-only cases, or declare explicit type parameters. Do not silence warnings with unchecked casts or `@SuppressWarnings("unchecked")` when the API design can be safe from the start.

### Mistake 4 — Forgetting the wildcard on the outer collection layer

```java
List<Map<Integer, String>> actual =
        new ArrayList<Map<Integer, String>>();

// Sai do invariant của List:
// List<Map<? extends Number, ? extends CharSequence>> x = actual;

// Đúng khi đọc:
List<? extends Map<? extends Number, ? extends CharSequence>> x = actual;
```

**Why:** Inner wildcards only apply to `Map`; they do not turn `List` into the desired subtype.

### Mistake 5 — Adding unnecessary wildcards everywhere

```java
// Khó sử dụng nếu phương thức thực sự cần thêm cặp int/string:
// void addDefault(Map<? extends Integer, ? extends String> target);

// Phù hợp khi thao tác ghi là chủ đạo:
static void addDefault(Map<? super Integer, ? super String> target) {
    target.put(0, "unknown");
}
```

Tip: choose bounds based on **actual operations inside the function body**, not just inheritance relationships between classes.

### Mistake 6 — Confusing multi-parameter wildcards with intersection bounds

```java
// Map có hai tham số kiểu độc lập:
Map<? extends Number, ? extends CharSequence> data;

// Dạng này không hợp lệ:
// List<? extends Number & Comparable<?>> values;
```

If **a single type parameter** must simultaneously satisfy multiple interfaces/classes, use a named type parameter with multiple bounds:

```java
static <T extends Number & Comparable<? super T>>
T max(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

In `Map<? extends K, ? extends V>`, the comma separates **two distinct type arguments**. In `<T extends A & B>`, the `&` constrains **the same single type variable** with two bounds. Those are two different mechanisms.

## 9. Practical API Design Scenario

Suppose a service migrates user-identifier data from a source store to a reporting store. On the source side, keys are typically integers and values are strings; on the destination side, keys may be stored under `Number` and values under `CharSequence`.

An overly strict API design:

```java
static void migrate(
        Map<Integer, String> source,
        Map<Integer, String> destination) {
    destination.putAll(source);
}
```

This API only accepts one exact map type, even though the core operation is simply **read then write**. If business requirements allow a broader destination type, you can design:

```java
static <K, V> void migrate(
        Map<? extends K, ? extends V> source,
        Map<? super K, ? super V> destination) {

    for (Map.Entry<? extends K, ? extends V> entry
            : source.entrySet()) {
        destination.put(entry.getKey(), entry.getValue());
    }
}
```

You can immediately call `migrate(source, destination)` with `Map<Integer, String>` as source and `Map<Number, CharSequence>` as destination.

If business rules require **preserving the exact same key and value types** on both ends, the exact signature `Map<K, V>` for both parameters is the better choice. Wildcards should only relax the type contract when the problem requirements genuinely permit it.

At the system level, additional non-generic aspects must be designed, such as duplicate-key policies, value replacement, null handling, synchronization when the map is shared across threads, and resource limits. Wildcards **do not** automatically make `HashMap` or `LinkedHashMap` thread-safe; under concurrent access, consider structures like `ConcurrentHashMap` or appropriate synchronization mechanisms.

## 10. Self-Practice Exercises

### Exercise 1 — Predict read and write capabilities

Given:

```java
Map<? extends Number, ? super String> mixed = /* map phù hợp */;
```

Answer:

1. What is the safest type for keys read from `mixed.keySet()`?
2. What is the safest type for values read from `mixed.values()`?
3. Does `mixed.put(1, "A")` compile? Why?

**Hint:** Keys have safe read type `Number`; values have safe read type `Object`. `put(1, "A")` is blocked because **the key type** is not known exactly, even though the value side allows `String`.

### Exercise 2 — Choose the appropriate signature

You need a method accepting maps whose keys are subtypes of `Number` and values are subtypes of `CharSequence`, only reading and printing all entries. Choose among:

```java
// A
static void show(Map<Number, CharSequence> data) { }

// B
static void show(Map<? extends Number, ? extends CharSequence> data) { }

// C
static void show(Map<? super Number, ? super CharSequence> data) { }
```

**Hint:** B fits read-only usage and accepts `Map<Integer, String>`. A requires exact types; C describes a destination for writing `Number`/`CharSequence` values.

### Exercise 3 — Extending the multi-layer example

Also create:

```java
Map<Long, StringBuilder> another =
        new LinkedHashMap<Long, StringBuilder>();
another.put(5L, new StringBuilder("Hi"));
```

Write a function taking **a list containing maps that may differ in key and value types**, and summing each key's `longValue()` plus the length of the `CharSequence` value. Consider the difference between:

- `List<? extends Map<? extends Number, ? extends CharSequence>>`: helps accept a list already having a concrete element type, such as `List<Map<Integer, String>>`.
- `List<Map<? extends Number, ? extends CharSequence>>`: allows adding maps of different key/value types into **this very list**, within the bounds.

**Suggested solution:** Use `List<Map<? extends Number, ? extends CharSequence>>` when you construct a list holding both `Map<Integer, String>` and `Map<Long, StringBuilder>` yourself; use the outer-wildcard parameter form when wanting to accept lists declared with different concrete element types.

### Exercise 4 — Explaining type relationship requirements

Why can the following function copy data between `List<Integer>` and `List<Number>`?

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Try replacing `List<? super T> destination` with `List<? extends T> destination` and read the compile error at `destination.add(value)`. Explain using PECS.

### Exercise 5 — Reading multi-parameter syntax

Explain the meaning of the following signature:

```java
static <K extends Number, V extends CharSequence>
void inspect(List<? extends Map<? extends K, ? extends V>> data) {
    for (Map<? extends K, ? extends V> map : data) {
        System.out.println(map.size());
    }
}
```

Distinguish:

- `<K extends Number, V extends CharSequence>`: **two named type variables**, each with one bound.
- `Map<? extends K, ? extends V>`: **two wildcards** to accept subtypes of the two type variables.
- `List<? extends Map<...>>`: wildcard at the **`List` layer**, allowing elements to be read with matching types.

## 11. Knowledge Checklist

After this lesson, you should be able to explain on your own:

1. Why `Map<Integer, String>` is not a subtype of `Map<Number, CharSequence>`.
2. Why **two wildcards** must be used when wanting to independently relax key and value types.
3. Why `Map<? extends K, ? extends V>` fits **reading**, whereas `Map<? super K, ? super V>` fits **writing**.
4. When `<K, V>` is needed to link the same types across two method parameters.
5. The difference between wildcards **inside `Map`** and wildcards **outside `List`**.
6. Why raw types or unchecked casts must not be used to bypass ordinary invariance errors.
7. Why generic type safety does not mean data is valid, non-null, or thread-safe.

### Official Reference Materials

- [Java Language Specification, `4.5 Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5) — parameterized types, compatibility, and type checking.
- [Java Language Specification, `4.5.1 Type Arguments](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1) — wildcards and containment relationships.
- [Java Language Specification, `5.1.10 Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10) — how the compiler handles unknown types from wildcards.
- [Java Language Specification, `8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4) — declaring method type parameters.
- [API `Map<K, V>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html) — `Map` and `Map.Entry` contracts.
- [API `List<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html) — read, write, and generic element operations.

**Core point:** A multi-parameter generic type like `Map<K, V>` lets you pick wildcards **independently for each position**. When positions must coordinate across multiple method arguments, name type parameters `<K, V>` and combine `? extends` and `? super` according to data direction. This design approach remains valuable in modern Java.
