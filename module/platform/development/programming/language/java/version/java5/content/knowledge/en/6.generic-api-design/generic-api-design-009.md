# Documenting Type Parameters and Bounds with Javadoc

> **Chapter:** Designing Generic APIs · **Module:** `JAVA_VERSION_JAVA5`  
> **Scope:** Writing accurate Javadoc for classes, interfaces, methods, and constructors using generics—especially type parameters, upper bounds, wildcards, and relationships between input types and return types. This is a practical skill built upon Java 5 generics and still essential in modern Java libraries. Examples clearly distinguish generic rules originating from Java 5 from APIs or syntax introduced later.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write the **`@param <T>`** tag properly for type parameters and distinguish it from **`@param value`** for value parameters.
2. Explain in Javadoc the practical meaning of `T extends Bound` and multiple bounds such as `T extends Number & Comparable<? super T>`.
3. Document type relationships among source, destination, and result with `? extends T` and `? super T`.
4. Write concrete API contracts regarding `null`, empty lists, exceptions, data mutability, ordering, and state.
5. Use `{@code ...}`, `{@link ...}`, `@return`, `@throws`, `@see`, and specialized tags when needed.
6. Avoid misstating runtime capabilities of generics caused by **type erasure**.
7. Self-check consistency across signatures, documentation, and actual behavior.

**Core mindset:** A Java signature tells **which type arguments the compiler accepts**. Javadoc explains **why that constraint is needed, what callers are guaranteed, and which conditions cannot be inferred from the signature alone**.

## 2. Why Isn't the Generic Signature Alone Enough?

Consider the API:

```java
public static <T extends Number> T select(T left, T right);
```

Readers can deduce that `T` is a subtype of `Number` and the result has the same type `T`. Yet the signature **does not answer**:

- What is the selection criterion between `left` and `right`?
- Is `null` accepted?
- Must the result always be one of the two input references themselves?
- What happens if two values are considered equal?
- Can any exceptions arise from the comparison logic?

Good Javadoc must explain the points that govern how to use the API, especially when they are not obvious from the type system.

Guiding example:

```java
/**
 * Trả về số lớn hơn theo thứ tự tự nhiên do {@code compareTo} xác định.
 * Nếu hai giá trị so sánh bằng nhau, trả về {@code left}.
 *
 * @param <T> kiểu số có thể so sánh với chính nó hoặc kiểu cha của nó
 * @param left giá trị thứ nhất; không được {@code null}
 * @param right giá trị thứ hai; không được {@code null}
 * @return chính {@code left} hoặc {@code right}, giữ nguyên kiểu {@code T}
 * @throws NullPointerException nếu một trong hai giá trị là {@code null}
 */
public static <T extends Number & Comparable<? super T>>
T larger(T left, T right) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    return left.compareTo(right) >= 0 ? left : right;
}
```

The semantic explanation clarifies why `Comparable<? super T>` is needed, how equal values are handled, and the identity of the returned object. That is information a library user genuinely needs.

## 3. Syntax of the `@param <T>` Tag in Javadoc

### 3.1. Distinguishing Type Parameters and Value Parameters

Java allows declaring type parameters on classes, interfaces, records, methods, or constructors. Javadoc uses **the same `@param` tag name in two different forms**:

| Item to Document | Java Declaration | Javadoc Tag |
| --- | --- | --- |
| Type parameter | `<T>` | `@param <T> description...` |
| Second type parameter | `<U>` | `@param <U> description...` |
| Regular parameter | `T value` | `@param value description...` |
| Collection parameter | `List<T> items` | `@param items description...` |

Small, syntactically valid example:

```java
/**
 * Trả về giá trị được truyền vào.
 *
 * @param <T> kiểu của giá trị đầu vào và giá trị trả về
 * @param value giá trị cần trả lại; có thể là {@code null}
 * @return chính tham chiếu {@code value}; có thể là {@code null}
 */
public static <T> T identity(T value) {
    return value;
}
```

**Angle brackets around the type parameter name are crucial:** `@param <T>` has special meaning in Javadoc. `@param T` is interpreted as a tag for a **value parameter named `T`**, not automatically as a type parameter.

Tags must be placed inside a `/** ... */` Javadoc block, not `/* ... */` or `// ...` comments, if the `javadoc` tool is to process them.

### 3.2. Every Declared Type Parameter Needs Its Own Description

```java
/**
 * Tạo một cặp key và value.
 *
 * @param <K> kiểu của khóa trong cặp
 * @param <V> kiểu của giá trị trong cặp
 * @param key khóa; không được {@code null}
 * @param value giá trị; có thể là {@code null}
 * @return cặp chứa các giá trị được cung cấp
 * @throws NullPointerException nếu {@code key} là {@code null}
 */
public static <K, V> Pair<K, V> pair(K key, V value) {
    return new Pair<>(Objects.requireNonNull(key), value);
}
```

`Pair<K,V>` here represents an **application-defined pair type**; this snippet illustrates the Javadoc of a generic method, not a complete program. The full runnable example in Section 12 uses only types defined within the same file.

If a method has multiple type parameters, describe each parameter by its actual role. Do not write multiple tags with the same `@param <T>` name or omit `<V>`.

### 3.3. Describe Meaning, Avoid Repeating the Name

Less helpful description:

```java
/**
 * @param <T> kiểu T
 * @param data dữ liệu
 */
```

More helpful description:

```java
/**
 * @param <T> kiểu phần tử phải hỗ trợ thứ tự tự nhiên để chọn phần tử lớn nhất
 * @param data danh sách các phần tử cần so sánh; không được rỗng hoặc chứa {@code null}
 */
```

The second states constraints and input rules that directly affect how the API is called. Avoid copying the signature verbatim multiple times without adding any contract details.

## 4. Class-Level and Method-Level Type Parameters

Distinguishing declaration scope is important when writing Javadoc.

### 4.1. Generic Class: Document `<E>` in the Class Javadoc

```java
/**
 * Lưu một giá trị có thể truy cập qua giao diện {@link CharSequence}.
 *
 * <p>Giá trị luôn khác {@code null}. Đối tượng không cho phép thay đổi
 * tham chiếu giá trị sau khi khởi tạo.</p>
 *
 * @param <E> kiểu giá trị triển khai {@link CharSequence}; được giữ
 *            nguyên khi đọc lại bằng {@link #value()}
 */
public final class TextBox<E extends CharSequence> {
    private final E value;

    /**
     * Tạo hộp lưu một giá trị văn bản.
     *
     * @param value giá trị cần lưu; không được {@code null}
     * @throws NullPointerException nếu {@code value} là {@code null}
     */
    public TextBox(E value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    /** @return giá trị ban đầu với đúng kiểu {@code E} */
    public E value() {
        return value;
    }
}
```

`@param <E>` goes on **`TextBox`'s Javadoc** because `E` is declared at the class level. Constructor `TextBox(E value)` reuses the class's `E`, so the constructor's Javadoc only needs to document parameter **`value`**. Do not repeat `@param <E>` on the constructor if the constructor **does not declare** a new type parameter.

Immutability in this example applies only to the **`value` reference**. If a concrete `E` is `StringBuilder`, the `StringBuilder` object's contents can still be mutated externally. If an API wants to promise deeper immutability, it must copy or choose appropriate data types and document that contract clearly.

### 4.2. Generic Method: Document the Type Parameter on the Method

```java
/**
 * Chọn phần tử đầu tiên trong danh sách.
 *
 * @param <T> kiểu phần tử được giữ nguyên ở giá trị trả về
 * @param values danh sách đầu vào; không được {@code null} hoặc rỗng
 * @return phần tử đầu tiên, có kiểu {@code T}
 * @throws NullPointerException nếu {@code values} là {@code null}
 * @throws IllegalArgumentException nếu danh sách rỗng
 */
public static <T> T first(List<T> values) {
    Objects.requireNonNull(values, "values");
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values is empty");
    }
    return values.get(0);
}
```

Whether a method is `static` or an instance method does not change the `@param <T>` syntax; what decides is that **`T` is declared on the method**.

### 4.3. Generic Constructor: A Constructor's Own Type Parameter

A constructor can also declare a type parameter independent of the class's type parameters:

```java
/**
 * Hộp lưu văn bản đã chuyển thành {@link String}.
 */
public final class StringValue {
    private final String text;

    /**
     * Sao chép nội dung văn bản thành chuỗi bất biến.
     *
     * @param <C> kiểu nguồn triển khai {@link CharSequence}
     * @param source nguồn để tạo chuỗi; không được {@code null}
     * @throws NullPointerException nếu {@code source} là {@code null}
     */
    public <C extends CharSequence> StringValue(C source) {
        this.text = Objects.requireNonNull(source, "source").toString();
    }

    public String text() {
        return text;
    }
}
```

This is a **generic constructor** because `<C extends CharSequence>` is declared immediately before the constructor name. In this API, generics are not strictly needed: a constructor accepting `CharSequence` directly would suffice if there is no additional type relationship. The example serves to illustrate the valid placement of `@param <C>`; prefer a simpler signature when it expresses the same contract.

## 5. Documenting Upper Bounds `<T extends Bound>`

A bound specifies permitted type arguments. Javadoc should explain **the capability required from the bound** and the limits of that capability, rather than merely repeating the bound's name.

### 5.1. Class Bound

```java
/**
 * Tính tổng xấp xỉ các số bằng cách chuyển về {@code double}.
 *
 * @param <N> kiểu số kế thừa {@link Number}; cần có khả năng
 *            cung cấp giá trị qua {@link Number#doubleValue()}
 * @param numbers danh sách số; không được {@code null} và không chứa
 *                phần tử {@code null}
 * @return tổng tính theo {@code double}, có thể chịu sai số làm tròn
 * @throws NullPointerException nếu danh sách hoặc phần tử là {@code null}
 */
public static <N extends Number> double sum(List<N> numbers) {
    Objects.requireNonNull(numbers, "numbers");
    double total = 0;
    for (N number : numbers) {
        total += Objects.requireNonNull(number, "element").doubleValue();
    }
    return total;
}
```

Points to document because the signature does not guarantee them:

- `doubleValue()` can lose precision for large numbers or certain decimal types.
- `N extends Number` **does not** require `N` to be immutable, does not exclude `null`, and does not guarantee exact addition across every business domain.
- If the algorithm only reads data and keeps no link with `N`, consider the signature `List<? extends Number>` to eliminate an unnecessary type parameter (Section 7).

### 5.2. Interface Bound

```java
/**
 * Lấy độ dài văn bản được cung cấp.
 *
 * @param <C> kiểu triển khai {@link CharSequence}, phải cung cấp
 *            phương thức {@link CharSequence#length()}
 * @param text đối tượng văn bản; không được {@code null}
 * @return số lượng đơn vị {@code char} theo hợp đồng
 *         {@link CharSequence#length()}
 * @throws NullPointerException nếu {@code text} là {@code null}
 */
public static <C extends CharSequence> int length(C text) {
    return Objects.requireNonNull(text, "text").length();
}
```

`extends` is used **for interfaces as well** in bound declarations. Describing "character sequence" does not mean `C` is always `String`: `StringBuilder` and other `CharSequence` implementations are valid too.

Here it is also possible to accept `CharSequence` directly if there is no need to retain the `C` type relationship elsewhere. A good design rule is: **add a type parameter only when it genuinely adds useful expressiveness to the contract**.

### 5.3. Multi-Component Bounds

```java
/**
 * Chọn số lớn hơn theo thứ tự tự nhiên.
 *
 * @param <T> kiểu số đồng thời có thể so sánh theo hợp đồng
 *            {@link Comparable}; cho phép so sánh với {@code T}
 *            hoặc một kiểu cha của {@code T}
 * @param left số thứ nhất; không được {@code null}
 * @param right số thứ hai; không được {@code null}
 * @return một trong hai tham chiếu đầu vào; trả {@code left}
 *         nếu hai số so sánh bằng nhau
 * @throws NullPointerException nếu một đối số là {@code null}
 */
public static <T extends Number & Comparable<? super T>>
T larger(T left, T right) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    return left.compareTo(right) >= 0 ? left : right;
}
```

The clause `Number & Comparable<? super T>` states that `T` satisfies **both** conditions: it has `Number` capabilities and can be compared to `T` via an appropriate `Comparable` contract. Javadoc should state **which capabilities the algorithm uses**: in this example, the method picks the larger one using `compareTo`, not implicitly using `doubleValue()`.

In Java generics, if there is a **class bound**, it must come first, followed by interface bounds separated by `&`. Javadoc should reflect the meaning of **the entire intersection bound**, rather than explaining only `Number` and skipping `Comparable`.

## 6. Accurately Writing Type Relationships Between Inputs and Output

Declaration:

```java
public static <T> T chooseFirst(T left, T right);
```

Two facts must be kept distinct:

1. `T` links **the types** of the arguments and return value within a single call.
2. `T` **does not** mean the two arguments must be the same object, the same runtime class, or the exact same declared type: the compiler may infer a common supertype if the call permits.

Good Javadoc:

```java
/**
 * Trả lại đối số thứ nhất.
 *
 * @param <T> kiểu chung do trình biên dịch suy luận cho các đối số;
 *            giá trị trả về có kiểu {@code T}
 * @param left giá trị được trả về; có thể là {@code null}
 * @param right giá trị phụ để minh họa quan hệ kiểu; không được sử dụng
 * @return chính {@code left}; có thể là {@code null}
 */
public static <T> T chooseFirst(T left, T right) {
    return left;
}
```

The example is pedagogical; in a real production API, an unused `right` is usually a sign of a poor signature. It demonstrates how writing accurate documentation can uncover redundant design.

**Do not write** "`T` is guaranteed to be the runtime class of `left`" or "both parameters must have the exact same class" when the signature provides no such guarantees.

## 7. Documenting Wildcards and PECS in Generic APIs

Wildcards express the direction of data usage, whereas named type parameters allow linking multiple positions within the same signature.

| Type in Signature | Common Meaning | What to Write in Javadoc |
| --- | --- | --- |
| `List<? extends T>` | Source supplying elements readable as `T` | **Source** role; does not require writing elements into the source |
| `List<? super T>` | Destination capable of receiving `T` elements | **Destination** role; must support corresponding write operations |
| `List<?>` | List whose element type need not be known | Only which observational operations are used |
| `<T> T first(List<T>)` | Result retains relationship with element type | Caller receives type `T` matching the input list |
| `Comparator<? super T>` | Comparator able to handle `T` via a supertype | Comparison rule, `null` handling, and consequences if the comparator throws |

This forms the basis for the **PECS** (*Producer Extends, Consumer Super*) rule, which remains useful in modern Java.

### 7.1. Example Transferring Data from Source to Destination

```java
/**
 * Ghi nối các phần tử của nguồn vào cuối danh sách đích.
 *
 * <p>Kiểu phần tử ở nguồn có thể cụ thể hơn kiểu phần tử ở đích.
 * Ví dụ, có thể thêm phần tử từ {@code List<Integer>}
 * vào {@code List<Number>}.</p>
 *
 * <p>Hai danh sách phải là các đối tượng khác nhau, và nguồn không
 * được là một view trực tiếp của cùng dữ liệu mà việc thêm vào đích
 * sẽ làm thay đổi trong lúc duyệt.</p>
 *
 * @param <T> kiểu chung cho phép lấy phần tử từ nguồn và thêm vào đích
 * @param source danh sách cung cấp phần tử; không được {@code null}
 * @param destination danh sách nhận phần tử; không được {@code null},
 *                    phải hỗ trợ thao tác thêm
 * @throws NullPointerException nếu một danh sách là {@code null}
 * @throws IllegalArgumentException nếu nguồn và đích là cùng đối tượng
 * @throws UnsupportedOperationException nếu đích không hỗ trợ thêm
 */
public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(destination, "destination");

    if (source == destination) {
        throw new IllegalArgumentException("source and destination must differ");
    }

    for (T element : source) {
        destination.add(element);
    }
}
```

This Javadoc explains **why** both `<? extends T>` and `<? super T>` are present. Users do not need to know the generic algorithm's internals to understand type safety:

```java
List<Integer> source = List.of(1, 2, 3);
List<Number> destination = new ArrayList<>();
appendAll(source, destination); // destination chứa [1, 2, 3]
```

`List.of` (Java 9+) is a factory creating an unmodifiable list; it works as the **source** because the API only reads the source. The destination uses `ArrayList` because it must support adding elements. For lists that support adding yet have other constraints, the operation may fail after adding some elements: the example **does not promise atomicity**, and documentation must not implicitly promise rollback.

### 7.2. Explain Wildcards by Behavior, Not by Guessing Classes

For `List<? extends Number>`, saying "a list guaranteed to hold `Number`s" easily misleads readers into thinking any `Number` can be written. A more accurate description is "a source with elements readable as `Number`; the specific element kind is unknown to the caller".

For `List<? super Integer>`, describe it as "a destination able to **accept `Integer`**; on read, only the common type permitted by its upper bound (usually `Object` for `List`) can be guaranteed".

Wildcard `?` is an unknown type in the static contract, not a license to write arbitrary `Object`s into a container. Javadoc must preserve that distinction accurately.

## 8. Documenting `null`, Empty Collections, and Exceptions

**Generics do not imply non-null by default.** Bounds like `T extends Number` only constrain type arguments; they do not forbid `null` in passed values.

| Scenario | What Must Be Decided and Documented |
| --- | --- |
| Can `T value` be `null`? | Explicitly state "must not be `null`" or "may be `null`", with consequences |
| Is `List<T>` `null`? | Note in `@param` and `@throws NullPointerException` if rejected |
| Is `List<T>` empty? | Return what, or throw `NoSuchElementException` / `IllegalArgumentException`? |
| Are there `null` elements in the list? | Accepted, skipped, or throws an exception? |
| Does the method mutate collections? | State what changes, ordering, atomicity, and mutability requirements |
| Do source/destination share data? | Rejected, requires snapshot, or unsupported behavior? |
| Can comparison/mapper fail? | State impact, especially if a collection is partially modified |

Empty-check example:

```java
/**
 * Trả về phần tử đầu tiên của danh sách.
 *
 * @param <T> kiểu phần tử được giữ trong giá trị trả về
 * @param values danh sách cần đọc; không được {@code null} hoặc rỗng;
 *               phần tử đầu tiên có thể là {@code null}
 * @return phần tử đầu tiên; có thể là {@code null}
 * @throws NullPointerException nếu {@code values} là {@code null}
 * @throws IllegalArgumentException nếu {@code values} rỗng
 */
public static <T> T first(List<T> values) {
    Objects.requireNonNull(values, "values");

    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    return values.get(0);
}
```

Do not write `@throws NullPointerException` if the implementation intentionally returns `null` when input is `null`; documentation must describe **actual behavior**. If a method has multiple failure modes, document `@throws` for exceptions users need to handle, especially exceptions exposed in the public contract.

For generic APIs, explicitly document which objects **may be mutated** or **must not be mutated**, and whether the result retains an input reference, creates a copy, or returns a view. This is often more important than repeating `T extends Object`.

## 9. Rendering Generic Types Safely in Javadoc

Javadoc uses HTML-based syntax. Writing raw `List<String>` in Javadoc prose can cause `<...>` to be parsed as markup. Use inline tags when describing signatures.

### 9.1. `{@code ...}` for Syntax and Values

```java
/**
 * Nhận {@code List<? extends Number>} làm nguồn dữ liệu.
 *
 * <p>Kết quả không bị thay đổi bởi việc thêm vào một
 * {@code List<String>} hoàn toàn không liên quan.</p>
 *
 * @param <T> kiểu phần tử được giữ trong kết quả
 */
```

`{@code ...}` renders content in code font and escapes special characters within that text. It works well for `<T>`, `List<String>`, `null`, `true`, method names, or short expressions.

Use `{@literal ...}` if you want to display literal characters without necessarily using a monospace code font. Avoid mixing raw HTML inside generic names unless you are intentionally writing markup.

### 9.2. `{@link ...}` for Java Identifiers

```java
/**
 * Tính tổng các giá trị nhận từ {@link java.util.List}.
 * Dựa trên {@link Number#doubleValue()}.
 */
```

`{@link ...}` is used to create links to **Java types/members that the tool can resolve**, such as `{@link java.util.List}` or `{@link Number#doubleValue()}`.

Do not treat `{@link List<String>}` as a reliable way to link to a **specific generic argument**. Typically, link to `{@link java.util.List}` and use `{@code List<String>}` when describing the signature.

`@see` is suitable for supplementary references to a related class, method, or document:

```java
/**
 * Tạo danh sách các giá trị hợp lệ.
 *
 * @see java.util.List
 * @see java.util.Collections
 */
```

### 9.3. Code Blocks and `<`, `>` Characters

For longer Java code in documentation, use Javadoc syntax such as `<pre>{@code ...}</pre>`, or `@snippet` when working on JDKs supporting that tag (JDK 18+). If a project generates Javadoc using an older JDK, check the supported tag set and doclet configuration.

Valid Javadoc text example:

```java
/**
 * <p>Ví dụ:</p>
 * <pre>{@code
 * List<Integer> source = List.of(1, 2);
 * List<Number> target = new ArrayList<>();
 * appendAll(source, target);
 * }</pre>
 */
```

**Note:** `List.of` appeared in Java 9; this example can go in Javadoc of a library targeting JDK 9+, even though the signature's generic mechanics date back to Java 5.

## 10. Documenting Interaction with Type Erasure

When designing generic APIs, Javadoc must not make promises the runtime cannot enforce due to **type erasure**.

### 10.1. Do Not Promise That `T` Is Known at Runtime

```java
/**
 * Trả về giá trị đã lưu.
 *
 * @param <T> kiểu giá trị trong hộp
 * @return giá trị có kiểu {@code T} theo hợp đồng đã khai báo
 */
static <T> T get(Box<T> box) {
    return box.get();
}
```

This Javadoc states only that the type is **guaranteed by the compile-time contract**. Avoid writing "the JVM verifies the value is `T` before returning" unless there is a separate runtime check. With raw types or unchecked casts, *heap pollution* can occur and fail at read time.

### 10.2. APIs Needing Runtime Checks Must Accept Type Data

```java
/**
 * Kiểm tra và ép một giá trị bằng class token.
 *
 * @param <T> kiểu runtime mà {@code type} đại diện
 * @param value đối tượng cần kiểm tra; không được {@code null}
 * @param type lớp hoặc interface đại diện cho {@code T}; không được
 *             {@code null}
 * @return {@code value} được kiểm tra theo {@code type}
 * @throws NullPointerException nếu {@code value} hoặc {@code type}
 *                              là {@code null}
 * @throws ClassCastException nếu {@code value} không tương thích với
 *                            {@code type}
 */
public static <T> T checkedCast(Object value, Class<T> type) {
    Objects.requireNonNull(value, "value");
    return Objects.requireNonNull(type, "type").cast(value);
}
```

`Class<T>` enables runtime checking of a **class or interface**, yet does not automatically validate nested type arguments like `List<String>`. If collection elements need checking, traverse the data or use an appropriate schema/decoder.

Document this boundary in Javadoc when an API accepts `Object` data, uses reflection, or deals with dynamic data. In ordinary end-to-end type-safe generic APIs, there is no need to write lengthy explanations of erasure on every method.

## 11. Inheriting Javadoc and Avoiding Contradictory Documentation

Java supports inheriting method documentation in certain cases; Javadoc also has the inline `{@inheritDoc}` tag to pull corresponding documentation from the overridden/implemented method.

Example:

```java
interface Source<T> {
    /**
     * Đọc giá trị hiện tại.
     *
     * @return giá trị theo kiểu {@code T}
     */
    T get();
}

final class StringSource implements Source<String> {
    private final String value;

    StringSource(String value) {
        this.value = value;
    }

    /** {@inheritDoc} */
    @Override
    public String get() {
        return value;
    }
}
```

With `Source<String>`, the return type has been specialized to `String`. `{@inheritDoc}` is helpful when **the overriding method's contract truly matches the supertype contract**.

If a subclass tightens preconditions, alters `null` handling, rejects previously accepted cases, or adds side effects, revisit the design so **substitutability** is not broken; do not use doc inheritance to mask behavioral differences.

**Scope note:** Javadoc of a generic class that passes a type argument to a superclass should not re-declare `@param <T>` on the subclass unless the subclass itself **declares** a new type parameter `T`. Write Javadoc based on **the signature of the element being documented**.

## 12. Complete Example: A Generic API with Clear Contract Javadoc

The following example runs on **Java 11+** and uses generic mechanisms still applicable from Java 5. Save the entire contents into `GenericApiDocs.java`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/**
 * Các thao tác minh họa cách tài liệu hóa API generic.
 *
 * <p>Mọi phương thức đều mô tả phạm vi của type parameter,
 * tiền điều kiện và hành vi khi lỗi xảy ra.</p>
 */
public final class GenericApiDocs {
    private GenericApiDocs() {}

    /**
     * Trả về phần tử đầu tiên của danh sách.
     *
     * @param <T> kiểu phần tử được giữ ở giá trị trả về
     * @param values danh sách đầu vào; không được {@code null} hoặc rỗng
     * @return phần tử đầu tiên; có thể là {@code null} nếu danh sách
     *         cho phép chứa {@code null}
     * @throws NullPointerException nếu danh sách là {@code null}
     * @throws IllegalArgumentException nếu danh sách rỗng
     */
    public static <T> T first(List<T> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new IllegalArgumentException("values is empty");
        }
        return values.get(0);
    }

    /**
     * Thêm lần lượt các phần tử từ nguồn vào cuối danh sách đích.
     *
     * <p>Nguồn có thể có kiểu phần tử cụ thể hơn kiểu được đích nhận,
     * chẳng hạn {@code List<Integer>} sang {@code List<Number>}.</p>
     *
     * <p>Nguồn và đích phải là hai đối tượng khác nhau; không được
     * cung cấp các view cùng dữ liệu có thể bị thay đổi khi duyệt.
     * Phương thức không cam kết tính nguyên tử khi việc thêm thất bại.</p>
     *
     * @param <T> kiểu phần tử chung dùng để chuyển từ nguồn sang đích
     * @param source danh sách nguồn; không được {@code null}
     * @param destination danh sách đích; không được {@code null}
     * @throws NullPointerException nếu một danh sách là {@code null}
     * @throws IllegalArgumentException nếu hai đối số là cùng đối tượng
     * @throws UnsupportedOperationException nếu đích không cho thêm
     */
    public static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(destination, "destination");
        if (source == destination) {
            throw new IllegalArgumentException("source equals destination");
        }

        for (T element : source) {
            destination.add(element);
        }
    }

    /**
     * Trả về số lớn hơn theo thứ tự tự nhiên của {@code compareTo}.
     *
     * @param <T> kiểu số có khả năng so sánh với {@code T}
     *            hoặc một kiểu cha của {@code T}
     * @param left số thứ nhất; không được {@code null}
     * @param right số thứ hai; không được {@code null}
     * @return chính một trong hai đối số; chọn {@code left} khi bằng nhau
     * @throws NullPointerException nếu một đối số là {@code null}
     */
    public static <T extends Number & Comparable<? super T>>
    T larger(T left, T right) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        return left.compareTo(right) >= 0 ? left : right;
    }

    /**
     * Hộp lưu một tham chiếu văn bản.
     *
     * <p>Tham chiếu của hộp không đổi sau khi khởi tạo, nhưng
     * bản thân đối tượng văn bản vẫn có thể là mutable.</p>
     *
     * @param <E> kiểu triển khai {@link CharSequence}; được giữ
     *            nguyên khi đọc lại giá trị
     */
    public static final class TextBox<E extends CharSequence> {
        private final E value;

        /**
         * Tạo hộp chứa văn bản.
         *
         * @param value văn bản cần lưu; không được {@code null}
         * @throws NullPointerException nếu {@code value} là {@code null}
         */
        public TextBox(E value) {
            this.value = Objects.requireNonNull(value, "value");
        }

        /**
         * @return tham chiếu đã lưu, với kiểu {@code E}
         */
        public E value() {
            return value;
        }

        /**
         * @return độ dài văn bản hiện tại theo {@link CharSequence#length()}
         */
        public int length() {
            return value.length();
        }
    }

    public static void main(String[] args) {
        String word = first(List.of("java", "generic"));
        System.out.println(word); // java

        List<Integer> input = List.of(1, 2, 3);
        List<Number> output = new ArrayList<>();
        appendAll(input, output);
        System.out.println(output); // [1, 2, 3]

        Integer number = larger(12, 20);
        System.out.println(number); // 20

        TextBox<String> box = new TextBox<>("Hello");
        System.out.println(box.length()); // 5
    }
}
```

Compile and run commands when practicing on your own:

```bash
javac GenericApiDocs.java
java GenericApiDocs
```

Expected output:

```text
java
[1, 2, 3]
20
5
```

The example uses `List.of` (Java 9+) and the diamond operator `<>` (Java 7), so pick Java 11+ to run it verbatim. Writing generic classes, generic methods, upper bounds, and wildcards builds on foundations from Java 5.

## 13. Checking Javadoc with Tools and Manual Review

Javadoc is **public API documentation**, so both syntax and semantics must be checked. You can use the `javadoc` tool with `doclint` in a modern JDK to catch several tag and markup issues:

```bash
javadoc -Xdoclint:all -d docs GenericApiDocs.java
```

The command above is only a practice guide for learners, not a required step of the article. Depending on configuration, the tool may warn about missing documentation on exposed members, `@param` mismatches with signatures, unresolved links, or malformed HTML. In Maven/Gradle projects, configure the Javadoc task for the JDK and documentation level supported by the project.

### 13.1. What Tools Can Verify

- Whether a type parameter has a corresponding `@param <T>` tag.
- Whether `@param` parameter names exist in the signature.
- Whether `{@link ...}` points to a resolvable identifier.
- Whether tags or HTML structure inside comments are valid.
- Certain missing `@return` or `@throws` tags under the applied documentation rules.

### 13.2. What Still Needs API Author Review

- Does "must not be `null`" match the implementation and tests?
- Are bounds explained in terms of **behavior**, rather than merely repeating the signature?
- Does `T` establish a genuinely needed type relationship, or can it be removed?
- Do wildcards accurately describe **read/write** directions and data mutability?
- Are there overpromises about immutability, thread safety, or numeric precision?
- Does it state whether references are retained, views returned, copies returned, and whether exceptions partially mutate data?
- Are risks from type erasure overlooked when the API accepts dynamic types or uses unchecked casts?

**Doclint does not replace reviewing the API contract.** It helps detect formatting bugs or missing tags, yet cannot verify that all promises about data and behavior are true.

## 14. Specialized Notes: `@apiNote`, `@implSpec`, and `@implNote`

In modern Java documentation, beyond classic tags there are content tags used to separate documentation purposes. They entered the Javadoc ecosystem in Java 8 and remain useful; tool support may depend on the JDK/doclet version.

| Tag | Content to Put Inside |
| --- | --- |
| `@apiNote` | Guidance, context, or notes for **API callers** |
| `@implSpec` | Normative requirements for **implementers** of a method/interface |
| `@implNote` | Notes on **current implementation details**, not necessarily a contract for all implementations |

Example illustrating roles (documentation illustration snippet):

```java
/**
 * Sao chép các giá trị từ nguồn sang đích.
 *
 * @param <T> kiểu dữ liệu được chuyển
 * @param source nguồn cung cấp giá trị
 * @param destination nơi nhận giá trị
 * @apiNote Dùng {@code List<? extends T>} làm nguồn và
 *          {@code List<? super T>} làm đích để hỗ trợ subtype.
 * @implSpec Implementation phải duy trì thứ tự của các giá trị
 *           được đọc từ nguồn khi thêm vào đích.
 * @implNote Phiên bản hiện tại duyệt nguồn theo thứ tự bằng
 *           vòng lặp enhanced for.
 */
```

This snippet is only an illustrative comment, **without a method body**. In real code, use `@implSpec` only if you truly intend to impose requirements on implementations; do not turn every optimization detail into a binding contract. For simple APIs, `@param` tags and the main description are enough.

## 15. Common Mistakes When Writing Javadoc for Generic APIs

| Mistake | Example | Better Way |
| --- | --- | --- |
| Not using type parameter tag syntax | `@param T data type` | `@param <T> element type...` |
| Documenting a type parameter not declared on that member | Constructor uses class `E` yet writes `@param <E>` | Put `@param <E>` on the class Javadoc; constructor writes `@param value` |
| Merely repeating the type parameter name | "`T` is type `T`" | Describe its role, required capabilities, and how the type is preserved |
| Explaining bounds inaccurately | "`T extends Number` means valid/non-null number" | State the subtype relation and separate value rules |
| Explaining wildcards inaccurately | "`List<? extends Number>` allows adding `Number`" | State ability to read `Number` and write limits |
| Promising the same runtime class for type arguments | "`T` is the class of both values" | Describe the type relationship inferred by the compiler |
| Using `{@link List<String>}` like an ordinary type link | Generic links do not resolve reliably | `{@link java.util.List}` and `{@code List<String>}` |
| Omitting `null`/empty policies | Only saying "returns the first element" | Document preconditions, result, and `@throws` |
| Implicitly promising atomicity when writing multiple elements | "Adds all or nothing" | Promise only when backed by an actual rollback implementation |
| Confusing reference immutability with deep immutability | "`TextBox<StringBuilder>` is completely immutable" | State final reference, mutable contents |
| Relying on type erasure to promise `List<String>` checking | "JVM will validate every element" | Check each element when dynamic data requires validation |
| Forgetting to review docs after changing a signature | Changed `<E>` to `<T>` yet kept `@param <E>` | Update Javadoc together with source/API changes |

## 16. Self-Check Exercises

### Exercise 1 — Writing Type Parameter Tags Correctly

Given the method:

```java
public static <K, V> Map<K, V> singletonMap(K key, V value);
```

**Requirement:** Write the necessary Javadoc tags for the two type parameters, two regular parameters, and return value.

**Suggested solution:**

```java
/**
 * Tạo map có một cặp key và value.
 *
 * @param <K> kiểu khóa của map kết quả
 * @param <V> kiểu giá trị của map kết quả
 * @param key khóa của phần tử duy nhất
 * @param value giá trị được liên kết với khóa
 * @return map chứa một ánh xạ từ {@code key} tới {@code value}
 */
```

This is a tag exercise; in real implementations, add `null` policy and map mutability details matching the chosen factory.

### Exercise 2 — Describing an Upper Bound Completely

Given:

```java
public static <N extends Number & Comparable<? super N>>
N max(N a, N b);
```

**Requirement:** What should a good `@param <N>` description say?

**Answer:** `N` is a numeric type with a natural comparison contract against `N` itself or a supertype of `N`. It should also state that the method picks the value via `compareTo`, how ties and `null` are handled, rather than merely echoing the bound syntax.

### Exercise 3 — Fixing Incorrect Wildcard Javadoc

A method has the signature:

```java
static <T> void appendAll(List<? extends T> source,
                          List<? super T> destination);
```

Yet the Javadoc says: "`source` is a list to which any `T` can be added; `destination` is only used for reading".

**Answer:** Correctly, `source` provides elements readable as `T`, whereas `destination` can accept elements of type `T`. Documentation should also describe the requirement that the destination list supports addition and how errors are handled.

### Exercise 4 — Checking Immutability Promises

Given `final class Holder<T>` with field `private final T value` and a getter returning `value` directly. Should you write "`Holder<T>` guarantees its entire data state never changes"?

**Answer:** No. `final` on the field only prevents reassigning the `value` reference. If `T` is a mutable object, that object can still be mutated via another reference. Javadoc should document the actual immutability level of the design.

### Exercise 5 — Choosing Between `<T>` and a Wildcard

You need a function that only reads each element in `List<Integer>` or `List<Double>` to compute a `double` sum, without returning the element type. Should you choose:

```java
static <T extends Number> double sum(List<T> values);
static double sum(List<? extends Number> values);
```

**Answer:** Both are type-valid if declared individually; the `List<? extends Number>` version is usually cleaner because there is no need to name `T` to connect multiple positions. You cannot declare **both** methods with the same name in one class because they share the same erasure.

### Exercise 6 — Reviewing a Runtime Contract

An API takes `Object input`, internally performs an unchecked cast to `List<String>`, and returns it. Javadoc states "guarantees every element is a String".

**Answer:** The contract is not guaranteed by an unchecked cast. To guarantee the contents, you must check the container and each element, or have a validated data source with explicit rules. Javadoc must match the verification mechanism actually implemented.

## 17. Short Checklist When Reviewing Javadoc for Generic APIs

Before approving changes to a generic public API, check:

1. **Does each declared type parameter have its own `@param <...>` tag**, with the right name and right scope?
2. **Are bounds explained by required behavior**, especially interfaces and `&`?
3. **Are input/output type relationships accurate**, without promising runtime classes or type identity beyond the signature?
4. **Are `? extends`/`? super` described by data direction** and the PECS rule?
5. **Are preconditions and postconditions clear:** null, empty, mutability, ordering, aliasing, and exceptions?
6. **Is Javadoc markup valid** with generics inside `{@code ...}`, and do `{@link ...}` links resolve?
7. **Does actual behavior match the description**, especially after signature changes or overrides?
8. **Are doc build tools run at an appropriate verification stage**, and are meaningful warnings resolved?

Looking at the Javadoc, a library user must know **what data types to pass, what type they get back, and which edge cases to handle** without reading the implementation.

## Authoritative References

- [Javadoc Documentation Comment Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): syntax for `@param`, links, inline tags, and doc comments.
- [Javadoc Tool (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): tool for generating and checking documentation.
- [Java Language Specification — Type Parameters (`4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): type parameter syntax and bounds.
- [Java Language Specification — Parameterized Types (`4.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): type arguments, wildcards, and semantics.
- [Java Language Specification — Generic Methods (`8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): declaring type parameters in methods.
- [Java Language Specification — Type Erasure (`4.6)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): limits of generic information at runtime.
- [Java SE `List<E>` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): standard example of Javadoc, type parameters, and collection contracts.

**Key takeaway:** For generic APIs, `@param <T>` and other Javadoc tags are not mere decoration for signatures. Use them to express **each type parameter's role, the practical meaning of bounds, wildcard relationships, and behavioral guarantees/limitations**. Clear documentation helps callers properly use generics introduced in Java 5 across modern Java systems.
