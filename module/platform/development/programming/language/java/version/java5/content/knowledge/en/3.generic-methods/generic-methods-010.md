# Distinguishing Generic Methods from Methods Accepting Object

## 1. Why do we need to distinguish them?

In Java, both `Object` and **generic type parameters** can help a method work with many kinds of data. However, the two declarations carry different meanings:

- `Object` is **a concrete reference type**, the superclass of reference classes in Java. A method accepting `Object` takes many argument types, yet specific type information is usually not expressed in the return type.
- `<T>` in a method declaration is a **type parameter**. The compiler infers or checks `T` at each call; as a result, the signature can express relationships like “return the exact type of the argument” or “all elements in the result share the chosen element type”.

This is core knowledge of the **Generic Methods** chapter in module `JAVA_VERSION_JAVA5`. Generic methods appeared in Java 5 and remain an important tool for designing type-safe APIs in modern Java. This lesson focuses only on uses that remain practical today.

**Objective:** After this lesson, you can recognize when `Object` is enough, when a generic method adds value, deduce compilation results, and avoid traps involving casting, wildcards, and *type erasure*.

## 2. Direct comparison: `Object` and `<T>`

Consider two methods with the same purpose: accepting a value and returning that same value.

~~~java
static Object echoObject(Object value) {
    return value;
}

static <T> T echo(T value) {
    return value;
}
~~~

In the first method, both parameter and result are declared as `Object`. In the second method, `T` appears **both in the parameter and the return type**, so the compiler can maintain the link between them.

~~~java
Object first = echoObject("Java");
String text = (String) echoObject("Java"); // Phải ép kiểu.

String second = echo("Java"); // T được suy luận là String.
Integer number = echo(42);   // T được suy luận là Integer (boxing).

// String invalid = echoObject("Java");
// Lỗi biên dịch: Object không thể tự gán cho String.

// Integer invalid2 = echo("Java");
// Lỗi biên dịch: không có T phù hợp với đối số String và kết quả Integer.
~~~

| Criterion | `Object echoObject(Object)` | `<T> T echo(T)` |
| --- | --- | --- |
| Input type declaration | Fixed as `Object` | Uses type parameter `T` |
| Return type visible at call site | `Object` | `T` inferred/checked per call |
| Input – output relationship | Signature does not preserve concrete type | Signature expresses the same `T` |
| When retrieving result into a `String` variable | Usually requires a cast | No cast needed when inference is valid |
| Risk of type mismatch | Casting can cause `ClassCastException` | Type-mismatched assignments are blocked early if implemented safely |
| When the result is unused | May be appropriate | Generics may bring no benefit |

**Key point:** A generic method is not automatically better than every method accepting `Object`. Its main value lies in the **type relationship expressed in the signature**.

## 3. Complete example: receiving and returning data

The following snippet compiles and runs with a modern JDK. It illustrates both passing a single object and retrieving an element from a list.

~~~java
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public class GenericVsObjectDemo {

    static Object echoObject(Object value) {
        return value;
    }

    static <T> T echo(T value) {
        return value;
    }

    static Object firstObject(List<?> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new NoSuchElementException("Danh sách rỗng");
        }
        return values.get(0);
    }

    static <T> T firstTyped(List<T> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new NoSuchElementException("Danh sách rỗng");
        }
        return values.get(0);
    }

    public static void main(String[] args) {
        String typedText = echo("Java");
        String castText = (String) echoObject("Java");

        List<String> languages = List.of("Java", "Kotlin");
        String firstTyped = firstTyped(languages);
        String firstCast = (String) firstObject(languages);

        List<Integer> numbers = List.of(10, 20);
        Integer firstNumber = firstTyped(numbers);

        System.out.println(typedText);   // Java
        System.out.println(castText);    // Java
        System.out.println(firstTyped);  // Java
        System.out.println(firstCast);   // Java
        System.out.println(firstNumber); // 10
    }
}
~~~

Save the file as `GenericVsObjectDemo.java` and run:

~~~bash
javac GenericVsObjectDemo.java
java GenericVsObjectDemo
~~~

In the example:

1. `firstObject(List<?> values)` uses a **wildcard** to accept a list with any element type. It can read elements, yet only promises to return `Object`.
2. `firstTyped(List<T> values)` keeps the relationship: if a list has elements `T`, the retrieved value has type `T`.
3. With `List<String>`, the compiler determines `T = String`, so `String firstTyped = firstTyped(languages)` is valid with no cast required.
4. With `List<Integer>`, it determines `T = Integer`. A single method serves both cases while every call remains type-checked.
5. Both methods still need a convention for an empty list. Using generics does **not** decide the error-handling policy or `null` value policy for you.

`List.of(...)` was added in Java 9; it is used only to create concise sample data. The generic mechanism in method signatures has existed since Java 5.

## 4. Generics express relationships between types

### 4.1. Returning the same type

~~~java
static <T> T requireValue(T value) {
    return java.util.Objects.requireNonNull(value, "value");
}

String name = requireValue("Lan");
Long id = requireValue(12L);
~~~

Here, using `<T> T` is meaningful: the return value has the same static type as the passed-in data. If the result were declared `Object`, callers would lose this type information.

### 4.2. Relationship between input element and output collection

~~~java
static <T> List<T> twice(T value) {
    return List.of(value, value);
}

List<String> words = twice("xin chào");
List<Integer> ids = twice(7);
~~~

`T` appears both in the parameter and inside `List<T>`. Therefore, callers receive the exact collection type desired.

If the method were declared:

~~~java
static List<Object> twiceObject(Object value) {
    return List.of(value, value);
}

List<Object> result = twiceObject("xin chào");
// List<String> strings = twiceObject("xin chào"); // Lỗi biên dịch.
~~~

then the result has type `List<Object>`, regardless of the actual content being strings.

**Why can't `List<Object>` be assigned to `List<String>`?** Because Java generics are **invariant** by default. `List<String>` and `List<Object>` are two distinct parameterized types; the `String extends Object` relationship does not put the two list types into a corresponding inheritance relationship.

### 4.3. Preserving source–destination relationships with generics and wildcards

~~~java
import java.util.Collection;

static <T> void copyAll(
        Iterable<? extends T> source,
        Collection<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}
~~~

Usage example:

~~~java
List<Integer> source = List.of(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>();

copyAll(source, destination);
System.out.println(destination); // [1, 2, 3]
~~~

`? extends T` describes a **producer** supplying elements readable as `T`; `? super T` describes a **consumer** destination able to accept elements of type `T`. This is the **PECS** principle (*Producer Extends, Consumer Super*). An API taking a standalone `Object` cannot express this element-type relationship between two collections on its own. Choosing wildcards should be based on the method's actual behavior, not done out of habit.

## 5. When is using `Object` reasonable?

If a method **only performs an operation applicable to any object**, and does not need to preserve any type relationship among parameters or the result, using `Object` is usually the simple, clear choice.

~~~java
static void logValue(Object value) {
    System.out.println(String.valueOf(value));
}

logValue("Java");
logValue(100);
logValue(null);
~~~

Writing it as:

~~~java
static <T> void logGeneric(T value) {
    System.out.println(String.valueOf(value));
}
~~~

usually **brings no type benefit**: `T` appears only once in the input and constrains neither a return type nor another parameter. `logValue(Object)` also expresses the requirement accurately: the method can print the string representation of any object.

A familiar example is `Objects.equals(Object a, Object b)`: comparing by `equals` semantics accepts two objects that may belong to different classes. Declaring `<T> boolean same(T a, T b)` does not mean the two arguments are forced to have the same runtime class.

### A type parameter `T` used twice does not necessarily enforce the same class

~~~java
static <T> T chooseFirst(T left, T right) {
    return left;
}

String sameKind = chooseFirst("Java", "Kotlin");

// Vẫn hợp lệ: trình biên dịch suy luận một kiểu chung cho String và Integer.
Object mixed = chooseFirst("Java", 42);
~~~

The compiler can infer a **supertype/common type** satisfying both arguments. Thus `<T>` expresses consistency at the **inferred static type level**, rather than checking “exact same class” at runtime. If you need two values to have the same kind at runtime, that condition must be designed and checked separately.

### For read-only collections

Pay attention to three different declarations:

~~~java
// Không nhận List<String>; chỉ nhận đúng List<Object>.
static void printObjects(List<Object> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}

// Nhận List<String>, List<Integer>...; mỗi phần tử đọc ra là Object.
static void printAny(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}

// Cũng có thể nhận List<String>, List<Integer>..., nhưng T không tạo
// thêm quan hệ kiểu hữu ích trong ví dụ chỉ in phần tử.
static <T> void printGeneric(List<T> values) {
    for (T value : values) {
        System.out.println(value);
    }
}
~~~

If only reading to print, `List<?>` expresses the intent more cleanly than `<T> List<T>`. Only when you need to reuse the same `T` in the output or with another parameter does a generic method show its strength.

**Distinguish carefully:** `Object` is the type of **a single element/object**; `List<Object>` is a list whose element type is declared specifically as `Object`; whereas `List<?>` is a list with an **unknown** element type. These three declarations are not arbitrarily interchangeable.

## 6. Bounded generics: describing required type capabilities

A method accepting `Object` can only directly use operations available on `Object` (or must check/cast before using specialized APIs). With generics, an `extends` bound can require a specific capability.

~~~java
static <T extends Comparable<? super T>> T greaterOf(T a, T b) {
    java.util.Objects.requireNonNull(a, "a");
    java.util.Objects.requireNonNull(b, "b");
    return a.compareTo(b) >= 0 ? a : b;
}

String word = greaterOf("Java", "Kotlin");
Integer number = greaterOf(10, 20);
~~~

The bound `T extends Comparable<? super T>` has two effects: the compiler allows calling `a.compareTo(b)`, and it returns a result of type `T`. `Comparable<? super T>` is more flexible than `Comparable<T>` when a type implements comparability against a suitable supertype.

Of course, valid static types do not automatically guarantee the sorting logic is what the user wants. For caller-determined comparison, an API accepting `Comparator<? super T>` is often more appropriate.

~~~java
static <T> T greaterBy(
        T a, T b, java.util.Comparator<? super T> comparator) {
    java.util.Objects.requireNonNull(comparator, "comparator");
    return comparator.compare(a, b) >= 0 ? a : b;
}

String longer = greaterBy(
        "A", "Java", java.util.Comparator.comparingInt(String::length));
System.out.println(longer); // Java
~~~

This is a common pattern in modern Java: **preserve the element type with generics**, while specialized behavior is supplied via parameterized interfaces such as `Comparator<T>`, `Function<T, R>`, and `Predicate<T>`.

## 7. Trap: a method that looks generic yet performs an unsafe cast

Putting `<T>` in a signature does not automatically make a method type-safe. Look at an example **to avoid**:

~~~java
@SuppressWarnings("unchecked")
static <T> T unsafeCast(Object value) {
    return (T) value;
}

// Biên dịch được, nhưng ném ClassCastException khi chạy:
// String wrong = unsafeCast(123);
~~~

This function has no reliable link between the actual type of `value` and `T`. The compiler cannot verify the internal cast. The `@SuppressWarnings` annotation merely hides the warning; it does not make the cast safe.

In an API needing runtime type checking, ask the caller to supply type information **explicitly**:

~~~java
static <T> T checkedCast(Object value, Class<T> type) {
    return java.util.Objects.requireNonNull(type, "type").cast(value);
}

String correct = checkedCast("Java", String.class);

// String invalid = checkedCast(123, String.class);
// Biên dịch được, nhưng Class.cast kiểm tra và ném ClassCastException.
~~~

`Class<T>.cast` checks the value at runtime, yet can still throw `ClassCastException`. Hence, distinguish **compile-time type checking** from **runtime type validation**; these are two distinct needs.

When designing generic methods:

- Keep `T` **constrained by real inputs** or a verifiable type relationship, such as `<T> T echo(T)` or `<T> List<T> twice(T)`.
- Avoid signatures like `<T> T method(Object input)` if `T` is unrelated to input data or a type-describing parameter.
- Minimize unchecked casts; handle type validation right at the boundary receiving untyped data (for example, data read from an external source).

## 8. Type erasure: why don't generics create new types at runtime?

Java performs **type erasure**: most type parameters are used for compile-time checking and are erased/transformed when generating bytecode. For an unbounded type parameter, the erased form is usually `Object`.

Example:

~~~java
static <T> T identity(T value) {
    return value;
}
~~~

After erasure, the signature part involving `T` corresponds to `Object` at the bytecode level; the compiler may insert casts where needed to preserve the caller's static type. That leads to these rules:

1. `<T>` does not guarantee a separate runtime version of the method for each `T`. `identity("a")` and `identity(1)` use the same implementation.
2. You cannot instantiate `new T()`, `new T[10]`, or check `value instanceof T` when `T` is not a type fully determinable at runtime.
3. You cannot distinguish two overloads differing only in generic types after erasure.

An **invalid** example if both declarations are placed in the same class:

~~~java
// static Object normalize(Object value) { return value; }
// static <T> T normalize(T value) { return value; }
// Lỗi name clash: cả hai có danh sách tham số (Object) sau erasure.
~~~

Changing only the return type also does not create a valid overload in Java. When `T extends Number`, the erasure of `T` is `Number` (the first bound), not always `Object`.

**Do not misunderstand:** Because of erasure, two methods may look identical in JVM-level signatures, yet **are not equivalent to a Java programmer**. Generic signatures still carry information for the compiler to check type constraints and protect caller code.

## 9. Choosing between generics and Object when designing APIs

| Need | Declaration to consider | Reason |
| --- | --- | --- |
| Print/log any value without returning a concrete type | `void log(Object value)` | `T` adds no useful type information |
| Return the exact input type | `<T> T identity(T value)` | Preserves input – output type relationship |
| Retrieve an element from `List<T>` | `<T> T first(List<T> list)` | Result retains element type |
| Iterate any collection merely to read as `Object` | `void inspect(List<?> values)` | Wildcard expresses unknown element type |
| Copy from a subtype collection to a suitable supertype collection | `<T> void copy(Iterable<? extends T>, Collection<? super T>)` | Enforces source – destination type compatibility |
| Compare values of the same static type and return one | `<T extends Comparable<? super T>> T greaterOf(T, T)` | Allows only types supporting comparison |
| Validate a type provided by external data at runtime | `<T> T checkedCast(Object, Class<T>)` | Provides a type token for actual runtime checking |

When evaluating a signature, ask yourself:

1. **Is there a type relationship to preserve?** If the same `T` appears in multiple signature positions and helps the compiler enforce constraints, generics are usually helpful.
2. **Is the data merely observed, or must it be returned/copied with a specific type?** Merely observing makes `Object` or wildcards simpler.
3. **Can constraints be checked at compile time, or must they be checked at runtime?** For untyped external data, `Class<T>` / runtime checks may be needed.
4. **Are there unchecked warnings or unprovable casts?** Revisit the API and data sources; avoid letting casts spread across call sites.

## 10. Common misconceptions

### “Generics make code run faster than Object”

There is no such guarantee. Generics were built primarily to improve **type safety, API expressiveness, and reduce manual casting**. Due to erasure, both approaches can result in nearly identical runtime operations. Performance must be evaluated for the specific workload, not inferred solely from declaring `<T>`.

### “Generic methods accept any type, whereas Object does not”

`Object` also accepts any value of a reference type via reference widening; for primitive values like `int`, Java can box them to `Integer`. An unbounded `<T>` also infers reference types and does not accept `T = int` directly. The crucial difference is **the ability to link type positions in the signature**.

### “Having the same T means two arguments must have the same class”

Not necessarily. The compiler can pick a broader common type for two arguments of different classes, such as `chooseFirst("Java", 42)`. If the requirement is genuinely the same logical kind, express that requirement in the data model or via additional checks.

### “Using List<Object> is more general than List<?>”

`List<Object>` only accepts a list whose type argument is `Object`; it does not directly accept `List<String>`. `List<?>` accepts a wider variety of lists when the element type does not need to be known. However, with `List<?>` you usually cannot arbitrarily add non-`null` elements because the real element type is unknown.

### “Once generics are used, ClassCastException can never happen”

False. Untrusted data, raw types, unchecked casts, reflection, or runtime type checks can still trigger `ClassCastException`. Generics drastically reduce type errors in code declared and used safely; they do not replace data validation.

## 11. Self-practice exercises

### Exercise 1 — Predict compilation results

Suppose you have `echoObject` and `echo` from section 2:

~~~java
Object a = echoObject("hello");     // (1)
String b = (String) echoObject("hello"); // (2)
String c = echo("hello");           // (3)
// String d = echoObject("hello");  // (4)
// Integer e = echo("hello");       // (5)
~~~

**Answer:** (1), (2), and (3) are valid. (4) cannot directly assign an `Object` result to `String`. (5) has no inference for `T` that simultaneously satisfies accepting `String` and returning `Integer`.

### Exercise 2 — Distinguish collection types

~~~java
List<String> names = List.of("An", "Bình");

// printObjects(names); // (1)
printAny(names);         // (2)
printGeneric(names);     // (3)
~~~

**Answer:** (1) is invalid because `List<String>` is not `List<Object>`. (2) and (3) are valid; for a print-only task, (2) is usually simpler.

### Exercise 3 — Design list-creation functions

Write two methods:

~~~java
static List<Object> asObjectList(Object first, Object second) { /* ... */ }
static <T> List<T> asTypedList(T first, T second) { /* ... */ }
~~~

Try `List<String> strings = asTypedList("A", "B")` and `Object mixed = asTypedList("A", 1).get(0)`. Explain why the second case still compiles; `T` can be a common type and does not force arguments to share the same class.

### Exercise 4 — Choose types for an API

You need to write methods processing collections of values to:

1. Simply print each value to the screen.
2. Retrieve the first element while preserving the list's exact type.
3. Copy `List<Integer>` into `List<Number>`.
4. Convert an `Object` received from an external source into `String` with runtime type checking.

Choose and explain from `Object`, `List<?>`, `<T> T first(List<T>)`, `<T> copy(Iterable<? extends T>, Collection<? super T>)`, and `Class<T>.cast`. **Hint:** consider `List<?>`, generic `first`, generic `copy` with wildcards, and `Class<String>.cast`, respectively.

## 12. Key takeaways

- **`Object`** is suitable when a method operates on any value without needing to preserve a specific type in the result.
- **`<T>`** is useful when the signature needs to constrain types across parameters, the return type, or collections.
- **Wildcards (`?`, `? extends T`, `? super T`)** express read/write capability and compatibility when working with unknown or inheritance-related element types.
- **Type inference** happens at compile time; the same `T` does not necessarily mean arguments share the same runtime class.
- **Type erasure** does not negate the value of generics: the compiler still checks type relationships, making modern Java APIs clearer and safer.

When writing a new method, start from the **type contract that genuinely needs to be guaranteed to callers**. If the contract involves type relationships, express it with generics; if it only needs to accept any object, `Object` is usually accurate and easy to understand.
