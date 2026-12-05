# Type Parameter Scope and Restrictions in Static Contexts

> **Chapter:** Generic Types  
> **Context:** Java 5 introduced generics into the language. Accurately determining the scope of type parameters (`T`, `E`, `K`, `V`, ...) is foundational knowledge still needed when writing modern Java, especially when combining generic classes, generic methods, nested classes, and `static` members.

## 1. What is a type parameter and what does "scope" mean?

Consider a generic class:

```java
public class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

- `T` in `class Box<T>` is a **type parameter** declared by the class.
- `String` in `Box<String>` is a **type argument** passed at the usage site.
- `T` can appear in members associated with an instance of `Box<T>`: the `value` field, constructor parameter, return type of `get()`, and instance methods.
- When writing `Box<String> box = new Box<String>("hi")`, the compiler checks `value` and `get()` against `String`. Generics provide **compile-time type checking**, without creating an extra separate runtime class for each `T`.

A type parameter can only be used in places where its declaration is in effect **and** the Java context permits referring to that parameter. Two questions must be separated:

1. **Who declares the type parameter?** A class, interface, method, or constructor?
2. **What context are we in?** An instance member, `static`, a non-`static` inner class, or a `static` nested class?

This is why the same name `T` can be used in `public T get()` but cannot be used in `public static T create()` if `T` is only declared by the outer class.

## 2. Scope of type parameters declared by a class or interface

In the following `Repository<T>`, `T` belongs to the generic class and can be used in positions that depend on the instance type of the class:

```java
interface Repository<T> {
    void save(T item);
    T findById(String id);
}

final class MemoryRepository<T> implements Repository<T> {
    private T current;

    public void save(T item) {
        current = item;
    }

    public T findById(String id) {
        return current;
    }
}
```

When using `Repository<String>`, both methods work with `String`; with `Repository<Integer>`, they work with `Integer`. Implementing a generic interface with a generic class does not turn `T` into a global variable: each declaration defines its own type parameter scope.

A class can declare multiple parameters:

```java
final class Entry<K, V> {
    private final K key;
    private final V value;

    Entry(K key, V value) {
        this.key = key;
        this.value = value;
    }

    K key() { return key; }
    V value() { return value; }
}
```

Type parameter names are just identifiers in source code. `T` is not a special keyword and does not represent a concrete runtime class. Common conventions: `T` (type), `E` (element), `K` (key), `V` (value), `R` (result).

### Typical positions of `T` in a generic class

| Position | Can use `T` from `class Box<T>`? | Example |
|---|---:|---|
| Instance field | Yes | `private T value;` |
| Class constructor | Yes | `Box(T value)` |
| Return type/parameter of instance method | Yes | `T get()`, `void set(T value)` |
| Generic type used in instance field/method | Yes | `List<T> values;` |
| `static` method | **No** | `static T get()` invalid |
| `static` field | **No** | `static T current;` invalid |
| `static` initializer block | **No** | Cannot use the class's `T` in this block |
| `static` nested class | **No** | A `static` nested class must declare its own parameter if needed |
| Non-`static` inner class | Yes | `class Reader { T read() { ... } }` |

According to the language rules, a class's type parameter has scope throughout the class declaration, but **Java forbids referencing an outer class's type parameter in a `static` context**. Saying "`T` is no longer in scope" is an intuitive shorthand, though not completely precise: distinguish *declaration scope* from *usage restriction in a static context*.

## 3. Why can't `static` directly use the class's `T`?

`static` members belong to **the class**, not to a specific instance. Meanwhile, type arguments such as `String` or `Integer` are used to check types of individual generic expressions and instances at compile time.

If we have:

```java
Box<String> words = new Box<String>("hello");
Box<Integer> count = new Box<Integer>(10);
```

both objects belong to the same runtime class `Box`. Java generics rely primarily on **type erasure** (erasing type parameter information from the corresponding runtime representation). Two independent `static` slots dedicated separately to `Box<String>` and `Box<Integer>` do not exist.

The snippet below **does not compile**:

```java
class Box<T> {
    static T lastValue;         // Sai: dùng T của lớp ở trường static

    static T identity(T value) { // Sai: cả kiểu trả về và tham số
        return value;
    }
}
```

Suppose `static T lastValue` were allowed: the expressions `Box<String>.lastValue` and `Box<Integer>.lastValue` would point to the same class field, while the writer expects two incompatible types. The rule forbidding the use of the class's `T` here maintains consistency and type safety.

**Distinction:** Java does not forbid *all* `static` members in a generic class. It only forbids using **type parameters declared by the enclosing class** in a `static` context. A `static int count` field and a `static void reset()` method are completely valid.

## 4. A static method can still be a generic method

The solution for a method needing a type parameter is to **declare a type parameter directly on the method**, placing `<U>` before the return type:

```java
final class Box<T> {
    private final T value;

    private Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public static <U> Box<U> of(U value) {
        return new Box<U>(value);
    }

    public static <U> U echo(U value) {
        return value;
    }
}
```

Here:

- `T` is declared by `Box<T>`, used by the constructor and `get()`.
- `U` is declared **separately** by each `static` method. `U` does not depend on the enclosing class's `T`.
- `<U>` must appear before **the return type**. `public static Box<U> of(U value)` is invalid because `U` has not been declared.
- The compiler usually infers `U` from the passed argument or call context.

```java
Box<String> a = Box.of("Java");
Box<Integer> b = Box.of(Integer.valueOf(5));

String text = Box.echo("ok");
Integer number = Box.<Integer>echo(Integer.valueOf(7));
```

`Box.<Integer>echo(...)` demonstrates the syntax for explicitly passing **a type argument to a method**. In most calls, type inference makes writing this part unnecessary.

### Bounded type parameters in static methods

A `static` method can also place bounds on its type parameter:

```java
public static <U extends Number> double twice(U value) {
    return value.doubleValue() * 2.0;
}
```

`U extends Number` allows calling `doubleValue()` on `U`. This is a bound **on the method**, without requiring the enclosing class to be generic. The `extends` syntax is also used with interface bounds (for example, `<U extends Comparable<U>>`).

Do not confuse these two declarations:

```java
class Holder<T> {
    T instanceValue(T input) {       // T của lớp
        return input;
    }

    static <U> U staticValue(U input) { // U của phương thức
        return input;
    }
}
```

Sometimes code writes `static <T> T staticValue(T input)`; this is **valid**, but the method's `T` is a *different* type parameter that shadows the class's `T`. Using a name like `U` or `R` in this case is usually easier to read.

## 5. Generic methods, generic constructors, and differences in scope

Not only `static` methods can have their own type parameters. An instance method can declare a type parameter independent of the class's type parameter:

```java
class Pair<A, B> {
    private final A first;
    private final B second;

    Pair(A first, B second) {
        this.first = first;
        this.second = second;
    }

    A first() { return first; }
    B second() { return second; }
}

class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    <U> Pair<T, U> attach(U other) {
        return new Pair<T, U>(value, other);
    }
}
```

With `Holder<String> h = new Holder<String>("id")`, calling `h.attach(123)` returns `Pair<String, Integer>`. `T` is tied to the `Holder<String>` instance; `U` is declared by the `attach` method and inferred at the call site.

A constructor can also declare its **own** type parameter, placed before the constructor name:

```java
class TaggedValue<T> {
    private final T value;

    <U extends CharSequence> TaggedValue(T value, U label) {
        this.value = value;
        System.out.println("Độ dài nhãn: " + label.length());
    }

    T get() { return value; }
}

TaggedValue<Integer> x =
        new TaggedValue<Integer>(42, new StringBuilder("mã"));
```

`U` belongs only to the constructor here. A generic constructor does not make the entire class generic if the class has not declared a type parameter. Conversely, `<U>` on the constructor does not replace the class's `T`.

**Quick identification rule:** look for the `<...>` pair right after the class/interface name, or right before a method's return type, or right before a constructor name. The declaration position tells you whom the type parameter belongs to.

## 6. Nested classes: `static nested class` and `inner class`

A common misconception is thinking every class placed inside `Outer<T>` can use `T`. That depends on the kind of nested class.

```java
class Outer<T> {
    private final T item;

    Outer(T item) {
        this.item = item;
    }

    // Inner class: gắn với thể hiện Outer<T>.
    class Reader {
        T read() {
            return item; // Hợp lệ: tham chiếu T của Outer<T>
        }
    }

    // Static nested class: không mang theo một Outer<T> cụ thể.
    static class Holder<U> {
        private final U item;

        Holder(U item) {
            this.item = item;
        }

        U read() {
            return item;
        }

        // T readOuter() { ... } // Sai: T thuộc Outer<T>
    }
}
```

Usage:

```java
Outer<String> outer = new Outer<String>("abc");
Outer<String>.Reader reader = outer.new Reader();

Outer.Holder<Integer> holder =
        new Outer.Holder<Integer>(10);

System.out.println(reader.read()); // abc
System.out.println(holder.read()); // 10
```

- `Outer<String>.Reader` is the type of the inner class associated with `Outer<String>`; a `Reader` instance is created from a specific `outer` object.
- `Outer.Holder<Integer>` is a `static` nested class with parameter `U` declared by **`Holder` itself**. Do not write `Outer<String>.Holder<Integer>`: a `static` class does not use the outer class's type argument.
- When code inside a `static nested class` needs a value of the outer type `T`, **declare its own type** or **receive the object/data through parameters**, rather than assuming an `Outer<T>` is available.

These two kinds of nested classes remain common design choices in modern Java: an inner class when you genuinely need the enclosing instance's context; a static nested class when you want to encapsulate an auxiliary type independent of that instance.

## 7. Complete example: a generic class with instance and static members

Save the following code in `GenericScopeDemo.java`. The example uses features available since Java 5 and continues to work on modern JDKs.

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class GenericScopeDemo<T> {
    // static: một bộ đếm chung cho mọi GenericScopeDemo<...>.
    private static final AtomicInteger CREATED = new AtomicInteger();

    // instance: kiểu T do từng đối số kiểu của lớp xác định.
    private final T value;

    private GenericScopeDemo(T value) {
        this.value = value;
        CREATED.incrementAndGet();
    }

    public T get() {
        return value;
    }

    // Phương thức instance dùng cả T của lớp và U riêng của phương thức.
    public <U> Pair<T, U> attach(U extra) {
        return new Pair<T, U>(value, extra);
    }

    // Phương thức static khai báo U riêng; không dùng T của lớp.
    public static <U> GenericScopeDemo<U> of(U value) {
        return new GenericScopeDemo<U>(value);
    }

    public static int createdCount() {
        return CREATED.get();
    }

    // Inner class sử dụng T của GenericScopeDemo<T>.
    public class Reader {
        public T read() {
            return value;
        }
    }

    // Static nested class khai báo U riêng.
    public static final class Label<U> {
        private final U data;

        public Label(U data) {
            this.data = data;
        }

        public U get() {
            return data;
        }
    }

    // Static nested class khác, có hai tham số kiểu riêng.
    public static final class Pair<A, B> {
        private final A first;
        private final B second;

        private Pair(A first, B second) {
            this.first = first;
            this.second = second;
        }

        public A first() { return first; }
        public B second() { return second; }
    }

    public static void main(String[] args) {
        GenericScopeDemo<String> text = GenericScopeDemo.of("hello");
        GenericScopeDemo<Integer> count =
                GenericScopeDemo.of(Integer.valueOf(42));

        GenericScopeDemo<String>.Reader reader = text.new Reader();
        Pair<String, Integer> pair =
                text.attach(Integer.valueOf(7));
        Label<Boolean> label = new Label<Boolean>(Boolean.TRUE);

        System.out.println("reader = " + reader.read());
        System.out.println("count = " + count.get());
        System.out.println("pair = " + pair.first() + " / " + pair.second());
        System.out.println("label = " + label.get());
        System.out.println("created = " + createdCount());
        System.out.println(
                "same class = " + text.getClass().equals(count.getClass()));
    }
}
```

Expected output:

```text
reader = hello
count = 42
pair = hello / 7
label = true
created = 2
same class = true
```

Read the output across three layers of meaning:

1. **Compile-time types:** `Reader.read()` returns `String` because `text` has type `GenericScopeDemo<String>`; `attach(...)` combines `T = String` and `U = Integer`.
2. **Shared static member:** both object creations increment `CREATED`. `AtomicInteger` here makes incrementing the counter safe when multiple threads create objects concurrently; `static` itself does not automatically make concurrent access safe.
3. **Runtime type:** the two instances have equal `getClass()` because they share the same runtime class, even though the type arguments used at compile time differ.

This example does not need to use the raw type `GenericScopeDemo` and does not need unchecked casts. That is the organization to prefer in modern Java code.

## 8. Other restrictions related to `T` and type erasure

Do not attribute every error involving `T` to `static`. Several restrictions occur **even inside instance methods**, because generic types do not always exist as types that can be fully inspected at runtime.

| Expression | Valid? | Reason/alternative |
|---|---|---|
| `static T cached;` in `class Box<T>` | No | The class's `T` cannot be used in a static context |
| `static <U> U copy(U value)` | Yes | `U` is declared by the method itself |
| `static List<?> values;` | Yes | Uses a wildcard, does not reference the class's `T`; shared state must be managed carefully |
| `new T()` | No | Cannot directly instantiate an object from a type variable |
| `T.class` | No | No class literal exists for a type variable |
| `new T[10]` | No | Cannot directly create an array whose component type is a type variable |
| `value instanceof T` | No | `T` is not a type checkable with `instanceof` after type erasure |
| `value instanceof List<String>` | No | `List<String>` is not a reifiable type; usually check `instanceof List<?>` |
| `Class<T> type` as an **instance** field | Yes | Can accept `String.class`, `Integer.class` from outside and store a type token |
| `Box.class` | Yes | This is the class literal of the common runtime `Box`, without type arguments |

Example of storing `Class<T>` to check types at runtime when necessary:

```java
final class TypedValue<T> {
    private final Class<T> type;
    private final T value;

    TypedValue(Class<T> type, T value) {
        this.type = type;
        this.value = value;
    }

    T cast(Object candidate) {
        return type.cast(candidate);
    }

    T get() {
        return value;
    }
}

TypedValue<String> v =
        new TypedValue<String>(String.class, "Java");

String result = v.cast("hello"); // Hợp lệ lúc chạy
// v.cast(123);                 // ClassCastException lúc chạy
```

`Class<T>` is a *type token* of a class representable by `Class`. It does not automatically preserve all nested generic information: for example, there is no class literal `List<String>.class` to distinguish accurately from `List<Integer>` at runtime.

Distinguish another related restriction with a different origin: parameterized types may be recorded in metadata of **declarations** (such as a `List<String>` field) and sometimes read via reflection, whereas `new ArrayList<String>()` and `new ArrayList<Integer>()` objects use the same runtime class. Therefore, the full type arguments of arbitrary objects cannot be inferred solely from `getClass()`.

## 9. Common mistakes and how to fix them

### Mistake 1 — Assuming `static` can automatically use the class's `T`

```java
class Cache<T> {
    // static T latest;       // Lỗi biên dịch
    // static T lookup() {    // Lỗi biên dịch
    //     return latest;
    // }
}
```

**Fix:** If data is tied to a specific `Cache<T>`, use **instance** fields and methods. If a `static` utility usable for any type is needed, let the method declare its own `<U>`. If shared state is needed, design that state's data type independently of the class's `T` and consider thread safety.

### Mistake 2 — Placing `<U>` in the wrong spot

```java
class Util {
    // static U first(U value) { return value; } // Sai
    static <U> U first(U value) { return value; } // Đúng
}
```

**Fix:** The method's type parameter declaration must go **before the return type**. `<U>` is not the return type, but the type parameter declaration list.

### Mistake 3 — Thinking a generic static method uses the same `T` as the class

```java
class Container<T> {
    static <T> T echo(T value) {
        return value;
    }
}
```

This snippet **compiles**. However, `T` in `echo` is the method's own type; it **shadows the name `T`** of the class. For example, `Container.echo(123)` can return `Integer` even while you are also using `Container<String>` objects elsewhere. Rename the method's type parameter to `U` or `R` to make the intent clearer.

### Mistake 4 — Thinking each type argument gets its own static field

```java
class Counter<T> {
    static int total = 0;
}

// Counter<String> và Counter<Integer> đều chia sẻ Counter.total.
```

**Fix:** If separate counters per business type are needed, design an appropriate map or manager object; do not rely on `Counter<String>` and `Counter<Integer>` to have separate `static` storage. Supplying type arguments when using a class does not duplicate the runtime class.

### Mistake 5 — Confusing inner class with static nested class

```java
class Outer<T> {
    class Inner {
        T get(T value) { return value; } // Hợp lệ
    }

    static class Nested<U> {
        U get(U value) { return value; } // Hợp lệ
        // T bad(T value) { return value; } // Không hợp lệ
    }
}
```

**Fix:** If a `static` nested class needs its own generic type, declare it on that class itself; if the outer class's instance context is needed, consider a non-`static` inner class.

## 10. Design guidelines when using modern Java

- **Prefer instance state for data tied to `T`.** If a value must always be the `T` of each `Box<T>`, an instance field is the direct choice.
- **Prefer static generic factories for object creation.** The `static <U> Box<U> of(U value)` pattern makes call-site code shorter while retaining type checking and type inference.
- **Keep static utilities independent of the class's type parameter.** If an algorithm does not need instance state, declare the type parameters on the method itself or move it to an appropriate utility class.
- **Choose a static nested class when the nested type does not need the outer object.** It can have its own type parameters and avoids unnecessary dependency on the outer instance.
- **Do not use raw types or unchecked casts to bypass static restrictions.** Those approaches skip the type-checking benefits of generics and easily lead to `ClassCastException` elsewhere.
- **Distinguish type safety from thread safety.** Generics help the compiler check types; `static` creates shared state; if multiple threads update state concurrently, proper synchronization design is still needed, such as `AtomicInteger` for a counter.

Even though the examples use Java 5 syntax to show the original foundation, the rules on scope and `static` still apply on modern JDKs. Syntax added in later versions, such as the diamond operator `<>` and `var`, can make code shorter but **do not change** the rule that `static` cannot directly reference an enclosing class's type parameter.

## 11. Practice exercises and verification hints

**Exercise 1 — Fix the static error.** Given the snippet:

```java
class Response<T> {
    private final T body;

    Response(T body) { this.body = body; }

    static Response<T> wrap(T body) {
        return new Response<T>(body);
    }
}
```

Fix `wrap` so you can call `Response.wrap("ok")` and `Response.wrap(200)` without using raw types. **Hint:** declare a separate type parameter before the return type.

**Exercise 2 — Identify whom each `T` belongs to.**

```java
class Sample<T> {
    T instance(T input) { return input; }
    static <T> T echo(T input) { return input; }
    <U> U convert(U input) { return input; }
}
```

Determine whether `T` in `instance` and `T` in `echo` have the same meaning. Then try renaming `T` in `echo` to `R` without changing behavior.

**Exercise 3 — Distinguish two nested classes.** Create `Store<T>` with an inner class `Reader` returning `T`, and a static nested class `Record<U>` holding `U`. Write the exact type declarations to read `String` from `Store<String>.Reader` and `Integer` from `Store.Record<Integer>`.

**Exercise 4 — Verify shared static state.** Use `GenericScopeDemo<String>` and `GenericScopeDemo<Integer>` from section 7. Create another instance `GenericScopeDemo<Boolean>` and explain why `createdCount()` increases to 3 and why there is no separate counter per type argument.

**Reference answer for exercise 1:**

```java
class Response<T> {
    private final T body;

    Response(T body) { this.body = body; }

    static <U> Response<U> wrap(U body) {
        return new Response<U>(body);
    }
}
```

In the call `Response.wrap("ok")`, `U` is inferred as `String`; in `Response.wrap(200)`, `U` is inferred as `Integer` thanks to autoboxing. The right fix is to put the type parameter on the `static` method, without needing to change the `T` type of individual `Response<T>` instances.

### Key takeaway

**A type parameter belongs to where it is declared.** A generic class's `T` serves instance-bound members; `static` members cannot directly use that `T`. When a `static` member needs genericity, it declares its **own** type parameter, such as `static <U> U identity(U value)`. For nested classes, an inner class can use the enclosing instance's type, whereas a static nested class must use its own type parameters.

### References

- [Java Language Specification — Type Parameters (Section 8.1.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.2): scope and bounds of class type parameters.
- [Java Language Specification — Generic Methods (Section 8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): syntax and scope of method type parameters.
- [Java Language Specification — Nested Classes (Section 8.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.5): kinds of member classes and static contexts.
- [`Class<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html) and [`AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): type token and thread-safe counter.
