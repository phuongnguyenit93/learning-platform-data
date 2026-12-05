# Distinguishing List<Object> from List<String>

> **Chapter:** Generic Types · **Module:** `JAVA_VERSION_JAVA5`  
> **Focus:** Accurately understand the type parameter of `List`, the **invariance** of generics, and how to declare APIs that accept lists of multiple types while remaining safe. This is a foundation introduced in Java 5 and still applies on modern JDKs.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Explain why `String` is a subtype of `Object` yet `List<String>` is **not** a subtype of `List<Object>`.
2. Predict which values can be `add`ed, `get` retrieved, and the result types read from `List<Object>`, `List<String>`, and `List<?>`.
3. Use `? extends T`, `? super T`, or a type parameter `<T>` when designing methods that accept multiple list types.
4. Transfer data between lists properly, avoiding unchecked casts and runtime errors.
5. Compile and run standalone examples on a supported JDK, without needing to install JDK 5.

This lesson selects only generic mechanisms that Java continues to maintain. The examples are compatible with Java 8 in syntax and APIs, and can also be compiled with modern JDKs such as JDK 21 or JDK 25 (depending on the supported distribution).

## 2. Two declarations with different meanings

`List<E>` is a list interface with type parameter `E`. This parameter constrains the **element type** of the list at compile time.

```java
List<String> names = new ArrayList<String>();
names.add("An");
// names.add(2026);              // Lỗi biên dịch: Integer không phải String
String firstName = names.get(0);

List<Object> mixed = new ArrayList<Object>();
mixed.add("Java");               // String là Object
mixed.add(Integer.valueOf(5));   // Integer là Object
mixed.add(Boolean.TRUE);         // Boolean là Object
Object firstItem = mixed.get(0);
```

| Question | `List<String>` | `List<Object>` |
| --- | --- | --- |
| Elements the compiler allows adding | `String` or `null`, if the list implementation permits | Any reference object, or `null`, if the implementation permits |
| Calling `get(index)` returns what static type? | `String` | `Object` |
| Can it hold an `Integer` object as a direct element? | No | Yes |
| Do you need to cast when taking an element to use as `String`? | No | Yes, check type and cast, if the element is actually a `String` |
| Can it be the target of a `List<Object>` variable? | No | Yes |
| Is it automatically a subtype/supertype of the other? | No | No |

In `List<Object>`, `String` objects still keep their actual runtime type; they **are not converted into** a different object type. Only the *static type* of the `get` result is `Object`, because the compiler does not know which class the element at that position actually belongs to.

`Integer` and `Boolean` are wrapper classes for primitive types; `List<Object>` cannot directly hold a primitive `int` variable as a generic argument. The statement `mixed.add(5)` is still valid thanks to **autoboxing** converting `int` to `Integer`. Java generic parameters must be reference types.

### Further distinction with `List<List<String>>`

```java
List<String> names = new ArrayList<String>();
names.add("An");

List<Object> mixed = new ArrayList<Object>();
mixed.add(names);                 // Một phần tử: chính đối tượng List<String>
mixed.addAll(names);              // Thêm từng String có trong names
```

`mixed.add(names)` causes `mixed` to contain a **sublist as a single `Object` element**; `mixed.addAll(names)` adds each `String` element. These are two different operations. The `addAll` call compiles because the signature of `List`/`Collection` uses a wildcard for the source: `addAll(Collection<? extends E>)`.

## 3. Why can't `List<String>` be assigned to `List<Object>`?

In Java, the inheritance relationship `String extends Object` **does not carry over intact** into generic types. `List<T>` is **invariant** in `T`.

The following snippet does not compile:

```java
List<String> names = new ArrayList<String>();
names.add("An");

List<Object> objects = names;  // LỖI: List<String> không thể gán cho List<Object>
```

The reason is to avoid breaking the type contract. If the assignment above were allowed, code below could put an `Integer` into a list that users trust contains only `String`:

```java
// GIẢ SỬ phép gán ở trên hợp lệ (thực tế trình biên dịch chặn)
List<Object> objects = names;
objects.add(Integer.valueOf(42)); // List<Object> cho phép thêm Integer
String text = names.get(1);       // Hợp đồng List<String> bị phá vỡ
```

The reverse direction is also invalid:

```java
List<Object> objects = new ArrayList<Object>();
objects.add("An");
List<String> names = objects;    // LỖI: List<Object> không phải List<String>
```

Even if at one moment `objects` only contains strings, the declared type `List<Object>` still allows non-string elements to be added later. The compiler does not rely on the incidental contents of the list to alter type assignment rules.

**Correct model:**

```text
String là kiểu con của Object             ✅
List<String> là kiểu con của List<Object>  ❌
List<String> gán được cho List<?>          ✅
List<Object> gán được cho List<?>          ✅
```

The invariance of generics differs from Java arrays: `String[]` can be assigned to `Object[]`, but inserting a wrongly typed value into an array whose actual type is `String[]` throws `ArrayStoreException` at runtime. Generics proactively prevent many similar situations at **compile time**.

## 4. Want to accept any kind of list: use `List<?>`

`List<?>` means a list with an **unknown element type**. This is not `List<Object>`.

```java
List<String> names = new ArrayList<String>();
names.add("An");
List<Integer> scores = new ArrayList<Integer>();
scores.add(10);

List<?> first = names;   // Hợp lệ
List<?> second = scores; // Hợp lệ

Object item = first.get(0); // Đọc được như Object
// first.add("Binh");       // LỖI: chưa biết kiểu phần tử
// first.add(10);           // LỖI
```

With `List<?>`, the compiler only knows each element is an `Object` (or `null`). Because the concrete element type is unknown, you **cannot add a non-`null` value** through that reference. `add(null)` is allowed in terms of *type*, though it can still throw `UnsupportedOperationException` or `NullPointerException` depending on the list's implementation/restrictions. Operations such as `size()`, `isEmpty()`, `get()`, and iterating over elements can still be used.

`List<?>` and `List<? extends Object>` basically have the same type constraints for this case because `Object` is the default upper bound for reference types. If you only need to **read and display** elements regardless of kind, choose `List<?>` because it expresses the intent more concisely.

```java
static void printAnyList(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

The method above accepts `List<String>`, `List<Integer>`, `List<Object>`, and many other list types without unsafe casts.

## 5. When to use `? extends T` and `? super T`?

Wildcards allow **relaxing compatibility relationships at the usage site**, while `List<T>` itself remains invariant.

| Declaration | Can accept | Reads elements as | Can add through that reference |
| --- | --- | --- | --- |
| `List<String>` | `List<String>` | `String` | `String`, `null` |
| `List<Object>` | `List<Object>` | `Object` | Objects of any reference class, `null` |
| `List<?>` | A list of any element type | `Object` | Only `null` is accepted by the compiler |
| `List<? extends CharSequence>` | `List<String>`, `List<StringBuilder>`, `List<CharSequence>`,… | `CharSequence` | Only `null` |
| `List<? super String>` | `List<String>`, `List<CharSequence>`, `List<Object>` | `Object` | `String` or `null` |

*Note:* The ability to add in the table above refers to **compile-time type checking**; an immutable/unmodifiable list can still reject the operation at runtime.

### 5.1. `? extends T`: read out at least as `T`

```java
List<String> names = new ArrayList<String>();
names.add("An");

List<? extends CharSequence> texts = names;
CharSequence first = texts.get(0); // An toàn
// texts.add("Binh");               // LỖI biên dịch
```

Why is `texts.add("Binh")` not allowed? Because `texts` could be pointing to a `List<StringBuilder>`; a `String` cannot be validly added to that list. The `? extends CharSequence` type only guarantees that **every element read out** is a `CharSequence`.

### 5.2. `? super T`: add elements of type `T`

```java
List<Object> mixed = new ArrayList<Object>();
List<? super String> sink = mixed;

sink.add("Java");                  // Hợp lệ
// sink.add(Integer.valueOf(5)); // LỖI: kiểu đích có thể là List<String>
Object item = sink.get(0);        // Chỉ được bảo đảm là Object
```

The actual type of the destination list may be `List<String>`, `List<CharSequence>`, or `List<Object>`. Even without knowing the exact type, the compiler is still certain a `String` can be added, because all three lists accept `String`. When reading out, elements cannot be guaranteed to be `String`, so the safest result is `Object`.

### 5.3. The PECS rule

**PECS = Producer Extends, Consumer Super**:

- A source **provides** values of type `T` to read: usually use `List<? extends T>`.
- A destination **receives** values of type `T` to add: usually use `List<? super T>`.

An illustrative copy method:

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Example:

```java
List<String> names = new ArrayList<String>();
names.add("An");
List<Object> objects = new ArrayList<Object>();

appendAll(names, objects); // Hợp lệ; T có thể là String
```

The type parameter `<T>` links the element types of source and destination. This is a more important API pattern than trying to use `List<Object>` for all inputs. If both input and output must keep **the exact same element kind**, a concrete type parameter `<T>` also lets the compiler check that relationship.

## 6. Complete example: observing behavior and output

Create the file **`ListObjectVsString.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class ListObjectVsString {

    static void printAnyList(List<?> values) {
        for (Object value : values) {
            System.out.println("  item = " + value);
        }
    }

    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        for (T value : source) {
            destination.add(value);
        }
    }

    static List<String> selectStrings(List<?> source) {
        List<String> result = new ArrayList<String>();
        for (Object item : source) {
            if (item instanceof String) {
                result.add((String) item);
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<String>();
        names.add("An");
        names.add("Binh");

        List<Object> mixed = new ArrayList<Object>();
        mixed.add("Java");
        mixed.add(Integer.valueOf(5));
        mixed.addAll(names);

        String firstName = names.get(0);
        Object firstMixed = mixed.get(0);

        List<?> unknown = names;
        Object firstUnknown = unknown.get(0);

        List<? extends CharSequence> readable = names;
        CharSequence firstReadable = readable.get(0);

        List<? super String> writable = mixed;
        writable.add("Added");

        List<Object> copied = new ArrayList<Object>();
        appendAll(names, copied);

        List<String> filtered = selectStrings(mixed);

        System.out.println("names = " + names);
        System.out.println("mixed = " + mixed);
        System.out.println("copied = " + copied);
        System.out.println("filtered = " + filtered);
        System.out.println("firstName = " + firstName);
        System.out.println("firstMixed = " + firstMixed);
        System.out.println("firstUnknown = " + firstUnknown);
        System.out.println("firstReadable = " + firstReadable);
        System.out.println("read as Object:");
        printAnyList(names);
    }
}
```

**Meaning of each operation:**

- `mixed.addAll(names)` **copies elements** from `List<String>` to `List<Object>`, without assigning the two list references to each other.
- `List<?> unknown = names` and `List<? extends CharSequence> readable = names` allow **safe reading** at different type levels.
- `List<? super String> writable = mixed` allows **adding String** to a destination with a sufficiently wide type.
- `appendAll(names, copied)` uses both input and output wildcards.
- `selectStrings(mixed)` creates a **new list** containing only elements that are actually `String`; `instanceof` checks each element at runtime instead of casting the entire list.

### Compiling and running

Use a supported JDK, such as a maintained JDK 21/25 distribution. In the directory containing the source file:

```shell
java -version
javac -version
javac -encoding UTF-8 --release 8 -Xlint:all ListObjectVsString.java
java ListObjectVsString
```

`--release 8` selects Java 8-compatible syntax, standard library, and bytecode level while **the actual compiler is still a modern JDK**. The program uses generics mechanisms available since Java 5, so JDK 5 is neither needed nor recommended. If deploying to a different runtime version, choose a JDK-supported `--release` level matching the target system and test on that runtime itself.

Expected output:

```text
names = [An, Binh]
mixed = [Java, 5, An, Binh, Added]
copied = [An, Binh]
filtered = [Java, An, Binh, Added]
firstName = An
firstMixed = Java
firstUnknown = An
firstReadable = An
read as Object:
  item = An
  item = Binh
```

All lists in the example are modifiable `ArrayList`s. Generic types and actual add/modify capability are two separate concerns: a `List<String>` can also be an unmodifiable list.

## 7. Converting `List<Object>` into `List<String>` safely

A method returning `List<Object>` does not automatically return all strings. If a `List<String>` is needed, you must define the data conversion rule.

**Approach 1 — filter for strings:** like `selectStrings` in the example above, use `instanceof String` and cast each checked element. With the list `["Java", 5, "An"]`, the result is `["Java", "An"]`. This approach **skips** non-string elements, including `null`.

**Approach 2 — require every element to be a string:** check each element and reject if an element of the wrong type is encountered:

```java
static List<String> requireStrings(List<?> values) {
    List<String> result = new ArrayList<String>();
    for (Object value : values) {
        if (!(value instanceof String)) {
            throw new IllegalArgumentException("Expected a String: " + value);
        }
        result.add((String) value);
    }
    return result;
}
```

In this option, `null` is also rejected per the method's "every element is String" requirement. If business logic permits `null`, design an explicit rule and handle it separately. Both approaches **create a new list** to preserve type checking; they do not change the declared element type of the original list.

**Do not use a whole-list cast to "convert" data:**

```java
// Ví dụ SAI, chỉ để nhận biết vấn đề:
// List<Object> mixed = ...;
// List<String> texts = (List<String>) (List<?>) mixed;
// Phép ép kiểu không xác minh từng phần tử là String.
```

Because generics undergo **type erasure**, the JVM does not store the full `String` type argument on each `List` object to verify the cast at runtime. Workarounds via raw types or unchecked casts can put invalid data into a list and lead to `ClassCastException` when reading.

## 8. Easily confused situations

| Situation | Conclusion | Reason |
| --- | --- | --- |
| `List<String>` assigned to `Object` | Valid | The list itself is also an object. |
| `List<String>` assigned to `List<Object>` | Invalid | Generics are invariant. |
| `List<Object>` assigned to `List<String>` | Invalid | An object list may contain non-string elements. |
| `List<String>` assigned to `List<?>` | Valid | Wildcard does not require knowing the exact element kind. |
| `List<String>` assigned to `List<? extends Object>` | Valid | `String` is under the upper bound `Object`. |
| `List<Object>` assigned to `List<? super String>` | Valid | `Object` is a supertype of `String`. |
| Calling `add("abc")` on `List<?>` | Invalid | The actual element type could differ from `String`. |
| Calling `add("abc")` on `List<? super String>` | Type-valid | Every possible destination element type accepts `String`. |
| `List<Object>.addAll(List<String>)` | Valid | `addAll` uses `Collection<? extends E>`, accepting a subtype source. |
| `list instanceof List<String>` | Invalid | Type arguments are no longer fully checkable at runtime. |
| `list instanceof List<?>` | Valid | `List<?>` is a wildcard form checkable at runtime. |

### When writing an API, which type should you choose?

- Use **`List<String>`** when the input/output contract is genuinely a list of strings and strings need to be added/read.
- Use **`List<Object>`** when the business logic itself requires a list of differently typed elements, such as a heterogeneous data container; usually prefer clearly typed data models instead of overusing `Object`.
- Use **`List<?>`** when you only need to inspect the list without needing to know its concrete type (printing, counting, iterating).
- Use **`List<? extends T>`** for sources of data of type `T` or subtypes of `T`; use **`List<? super T>`** for destinations receiving data of type `T`.
- Use **`<T>`** in a method when you need to preserve a type relationship between multiple parameters or between input and result.

**Be careful with `List<Object>` in read-only APIs:** declaring `void print(List<Object> items)` **cannot accept** `List<String>`. If only reading and printing, declaring `void print(List<?> items)` is more appropriate.

## 9. Self-practice exercises

1. Predict which lines compile, and explain before running:

   ```java
   List<String> names = new ArrayList<String>();
   List<Object> objects = new ArrayList<Object>();
   List<?> any = names;
   List<? super String> sink = objects;

   // A: objects = names;
   // B: any = objects;
   // C: any.add("Java");
   // D: sink.add("Java");
   // E: objects.addAll(names);
   // F: String text = names.get(0);
   ```

   **Answer:** A is invalid (invariance); B is valid; C is invalid (wildcard with unknown type); D is valid; E is valid; F is type-valid (but `get(0)` will throw `IndexOutOfBoundsException` if run while `names` is still empty).

2. Write a method `countNonNull(List<?> source)` counting non-`null` values and test it with `List<String>`, `List<Object>`, and `List<Integer>`. The method must not modify data.
3. Write a method `addGreetings(List<? super String> destination)` adding three strings; make sure it can be called with `List<Object>` and `List<String>`.
4. Start with `List<Object> mixed` containing `"one"`, `2`, `"three"`. Write two ways to create a `List<String>`: one that filters, and one that checks strictly and throws an error. Explain the different results.
5. Try changing the parameter of `printAnyList` from `List<?>` to `List<Object>`. Why does `printAnyList(names)` no longer compile?

**Self-check:** You should be able to answer the central question: *If `String` is an `Object`, why isn't `List<String>` a `List<Object>`?* The answer must mention the possibility of **adding wrongly typed elements** and how generics check type safety **at compile time**.

## 10. Authoritative references

- [Java Language Specification — Parameterized Types (Section 4.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): meaning of type parameters, bounds, and wildcards.
- [Java Language Specification — Subtyping among Class and Interface Types (Section 4.10.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10.2): subtyping relationships of parameterized types.
- [Java SE 25 — `List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): signatures of `add`, `addAll`, `get`, along with properties of list implementations.
- [Java SE 25 — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): wildcards in `addAll(Collection<? extends E>)`.

**Takeaway:** The parameter `E` in `List<E>` describes the element kind of **a specific list**, and does not mean any `List` containing subtypes of `Object` can be assigned to `List<Object>`. Keep type contracts tight and use wildcards/type parameters when flexibility is needed.
