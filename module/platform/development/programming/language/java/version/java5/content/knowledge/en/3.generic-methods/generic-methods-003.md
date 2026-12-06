# Generic Constructors and Independent Type Parameter Scope

## 1. Lesson objectives

A **generic constructor** is a constructor that declares one or more of its own **type parameters**, which the compiler infers or checks each time an object is created. This mechanism has existed since Java 5 and remains useful in modern Java, especially when input data has a different type from the type the object needs to store.

This lesson belongs to the **Generic Methods** chapter of module `JAVA_VERSION_JAVA5`. Unlike regular methods, a constructor has no return type and has the same name as the class; nevertheless, it can still declare independent type parameters following the same principles as generic methods.

After this lesson, you will know how to:

- Write the correct syntax `<S> TenLop(S input)` and use type bounds for constructors.
- Distinguish **class** type parameters from **constructor-only** type parameters, even when the class is not generic.
- Understand visibility scope, type inference when calling `new`, and type parameter name *shadowing*.
- Know when to choose a generic constructor, and when to use a generic class or generic factory method.
- Recognize practical limitations of generics due to *type erasure* and how to avoid raw types.

## 2. Syntax and meaning

A regular constructor:

~~~java
final class TextValue {
    private final String text;

    TextValue(String text) {
        this.text = text;
    }
}
~~~

A **generic constructor** places the type parameter list **before the constructor name**:

~~~java
final class DisplayText {
    private final String text;

    public <S> DisplayText(S source) {
        this.text = String.valueOf(source);
    }

    public String text() {
        return text;
    }
}

DisplayText a = new DisplayText(123);
DisplayText b = new DisplayText("Java");
System.out.println(a.text()); // 123
System.out.println(b.text()); // Java
~~~

Here:

- `DisplayText` is a **non-generic** class: no `<T>` is declared after the class name.
- `<S>` after the `public` keyword is the **constructor's type parameter declaration**. It exists to describe the type of `source` in that call.
- `new DisplayText(123)` causes the compiler to infer `S` from the argument (in this case `Integer` due to boxing); `new DisplayText("Java")` infers `S` as `String`.
- The created object always has type `DisplayText`. Having a constructor with a type parameter does not turn the class into `DisplayText<Integer>` or `DisplayText<String>`.

**Correct syntax:**

~~~java
// <S> đứng trước tên hàm tạo, không có kiểu trả về.
public <S> DisplayText(S source) { /* ... */ }
~~~

**Incorrect syntax if intending to declare a constructor:**

~~~java
// public DisplayText<S>(S source) { } // Vị trí <S> sai.
// public <S> void DisplayText(S source) { } // Đây là phương thức, không phải constructor.
~~~

A generic constructor can also declare multiple type parameters:

~~~java
final class PairDescription {
    private final String description;

    public <A, B> PairDescription(A first, B second) {
        this.description = first + " | " + second;
    }

    public String description() {
        return description;
    }
}

PairDescription pair = new PairDescription(100, "đơn hàng");
~~~

When you need to store both values and return them with their **exact types**, declare the class itself as `Pair<A, B>`. The `PairDescription` example only needs to use generic types to produce a string.

## 3. Generic constructors in a generic class: two independent type scopes

A generic class declares type parameters after the class name; a generic constructor declares type parameters before the constructor name. These two lists are **not identical**.

The following example stores a value of type `T`, but allows constructing that value from an input source of type `S`:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class Box<T> {
    private final T value;

    // Constructor thông thường: sử dụng T của lớp, không khai báo T mới.
    public Box(T value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    // Constructor generic: khai báo S độc lập với T của lớp.
    public <S> Box(S source, Function<? super S, ? extends T> converter) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(converter, "converter");
        this.value = Objects.requireNonNull(
                converter.apply(source), "converted value");
    }

    public T get() {
        return value;
    }
}

public class GenericConstructorDemo {
    public static void main(String[] args) {
        Box<String> direct = new Box<>("nội dung");

        // S = String; T = Long.
        Box<Long> parsed = new Box<>("42", Long::valueOf);

        // S = Integer; T = String.
        Box<String> formatted = new Box<>(2026, Object::toString);

        String text = direct.get();
        Long number = parsed.get();
        String output = formatted.get();

        System.out.println(text);   // nội dung
        System.out.println(number); // 42
        System.out.println(output); // 2026
    }
}
~~~

You can save the entire snippet above into `GenericConstructorDemo.java` and run:

~~~bash
javac GenericConstructorDemo.java
java GenericConstructorDemo
~~~

**Type analysis:**

1. In `class Box<T>`, `T` belongs to the **object type**: `Box<Long>` stores and returns `Long`, `Box<String>` stores and returns `String`.
2. `public Box(T value)` **is not a generic constructor**. It only uses the type parameter `T` already declared on the class.
3. `public <S> Box(S source, Function<? super S, ? extends T> converter)` **is a generic constructor**. `S` only describes the input data of that `new` call.
4. `Function<? super S, ? extends T>` can accept `S` and provide a result compatible with `T`. The two wildcards allow accepting a converter function with a more general parameter type or a more specific return type.
5. The `get()` method returns `T` because `T` belongs to the class scope. It cannot automatically return the constructor's `S`: `S` does not exist in this method's signature.

In the example, `Long::valueOf` and `Object::toString` are *method references* available since Java 8. The diamond operator `<>` has existed since Java 7. Both utilities are still widely used today; the foundation of constructor type parameters has existed since Java 5.

> **Core point:** Input type `S` and stored type `T` can differ. However, the constructor must actually be able to convert from `S` to `T`; generics do not perform the conversion automatically.

## 4. Scope of a constructor's type parameter

A constructor's type parameter is in scope within **that constructor's type parameter declaration, signature, and body**. It is not declared for the entire class, and cannot be used as the type of a field or another method in the class.

~~~java
final class InputSummary {
    private final String description;

    // U chỉ được khai báo trong phạm vi constructor này.
    public <U> InputSummary(U input) {
        this.description = String.valueOf(input);
    }

    public String description() {
        return description;
    }

    // private U previousInput; // Sai: U không nằm trong phạm vi field.
    // public U read() { ... }    // Sai: U không nằm trong phạm vi method.
}
~~~

If another method also needs a type parameter, **declare a type parameter on the method itself**:

~~~java
final class Utilities {
    public <S> Utilities(S initialValue) {
        System.out.println(initialValue);
    }

    public <R> R passthrough(R value) {
        return value;
    }
}
~~~

`S` belongs to the constructor, `R` belongs to the `passthrough` method. There is no constraining type relationship between them even though they are in the same class.

### Avoid naming a constructor type parameter the same as the class's

Java allows a constructor's type parameter to **shadow** a class type parameter of the same name. This often makes code hard to understand and can prevent the program from compiling:

~~~java
final class ConfusingBox<T> {
    private T value; // T của lớp.

    // Không nên: T ở đây là T MỚI của constructor.
    public <T> ConfusingBox(T input) {
        // this.value = input;
        // Lỗi biên dịch: T của constructor khác T của lớp.
    }
}
~~~

You can think of them as two different type parameters: `T_class` and `T_constructor`. Having the same name does not make them the same type.

**Clearer way to write it:**

~~~java
// S là nguồn, T là kiểu được lưu.
public <S> Box(S source, Function<? super S, ? extends T> converter) {
    this.value = converter.apply(source);
}
~~~

When the input data is already of type `T`, only the regular constructor `Box(T value)` is needed. Do not declare an extra type parameter just to repeat the name `T`.

## 5. Bounded type parameters for constructors

Not every generic constructor accepts all reference types. You can add a bound with `extends` to require the input type to support certain operations:

~~~java
import java.util.Objects;

final class OrderedRangeDescription {
    private final String text;

    public <N extends Number & Comparable<? super N>>
            OrderedRangeDescription(N lower, N upper) {
        Objects.requireNonNull(lower, "lower");
        Objects.requireNonNull(upper, "upper");
        if (lower.compareTo(upper) > 0) {
            throw new IllegalArgumentException("lower phải <= upper");
        }
        this.text = lower + " đến " + upper;
    }

    public String text() {
        return text;
    }
}

OrderedRangeDescription valid = new OrderedRangeDescription(1, 10);
// new OrderedRangeDescription("a", "z"); // Sai: String không extends Number.
~~~

The bound `N extends Number & Comparable<? super N>` allows using both `Number` and `compareTo` on `N`. When writing multiple bounds, the **class bound** (if any) must precede the interfaces. The `&` here joins type bounds, not a logical AND operation on objects.

Note: the snippet above requires the two arguments to be compatible with **the same** `N` satisfying the bounds. Comparison is only meaningful when they have appropriate ordering semantics; one should not infer numeric comparison rules for every system from an illustrative constructor.

With a single simple bound:

~~~java
public <C extends CharSequence> DisplayText(C source) {
    this.text = source.toString();
}
~~~

`String` and `StringBuilder` both satisfy `CharSequence`. However, this is **an alternative** to the `<S> DisplayText(S source)` constructor illustrated in section 2; if placing both in the same class, consider the overload set and intended behavior.

## 6. Compiler type inference when calling constructors

Usually, there is no need to specify the constructor type parameter. Java infers it based on arguments, type bounds, and call context:

~~~java
DisplayText first = new DisplayText(42);     // S = Integer.
DisplayText second = new DisplayText("abc"); // S = String.

Box<Long> parsed = new Box<>("900", Long::valueOf);
// T = Long do Box<Long>; S = String do "900".
~~~

If needed, Java allows explicitly specifying the constructor's type parameter **right after `new`**:

~~~java
DisplayText text = new <Integer> DisplayText(42);
// new <Integer> DisplayText("42"); // Sai: String không phải Integer.
~~~

Distinguishing the two positions:

| Syntax | Meaning |
| --- | --- |
| `class Box<T>` | `T` is the **class** type parameter |
| `public <S> Box(S source, ...)` | `S` is the **constructor** type parameter |
| `new Box<String>(...)` | Explicitly specifies `T = String` of the class |
| `new Box<>(...)` | Lets the compiler infer `T` of the class (*diamond*) |
| `new <Integer> DisplayText(42)` | Explicitly specifies `S = Integer` of the constructor |

The constructor's type can be inferred differently across calls; **the chosen class type parameter remains consistent on the created object**. When type inference fails, check the compiler message and then add types for variables, use explicitly typed lambdas, or choose a suitable conversion method; do not hide errors with raw types or unchecked casts.

## 7. Generic constructors vs. generic factory methods

A generic constructor is usually suitable when its job is to **turn an input into a valid initial state**. A generic factory method is useful if you need to name the operation, control the returned result, or organize a more readable API.

Example of a factory method inside `Box<T>`:

~~~java
// Đặt bên trong class Box<T> của mục 3.
public static <S, R> Box<R> from(
        S source, java.util.function.Function<? super S, ? extends R> converter) {
    java.util.Objects.requireNonNull(converter, "converter");
    return new Box<>(converter.apply(source));
}
~~~

Usage:

~~~java
Box<Long> parsed = Box.from("42", Long::valueOf);
~~~

Because `from` is **static**, it cannot directly use `T` from `Box<T>`; it declares `<S, R>` itself. The result type `Box<R>` appears clearly in the method signature, making calls convenient when developers want to express the conversion by name.

| Criterion | Generic constructor | Generic factory method |
| --- | --- | --- |
| Declaration | `<S> Box(S source, ...)` | `static <S, R> Box<R> from(...)` |
| Return value | Creates an instance of the constructor's own class | Has an explicitly declared return type |
| How it is called | `new Box<>(...)` | `Box.from(...)` |
| Consider when | Initialization syntax is natural and concise | You want a name expressing the creation/conversion meaning |

Do not use a generic constructor just to make an API look generic. If the constructor requires specifically a `String` or `Long`, declare that exact type: the code will be easier to read and report clearer errors.

## 8. Limitations and common mistakes

### 8.1. Type erasure still applies to constructors

Java generics are checked mainly at compile time. Type parameters are not separate `Class` objects automatically stored with each instance.

~~~java
final class TypeName {
    // S chỉ dùng tại compile time trong constructor này.
    public <S> TypeName(S value) {
        // S created = new S();    // Sai: không thể new tham số kiểu.
        // S[] values = new S[3]; // Sai: không thể tạo generic array như vậy.
        // if (value instanceof S) { } // Sai: không kiểm tra S theo cách này.
    }
}
~~~

If knowing the type at runtime is genuinely needed (for example, to instantiate objects via reflection or check `Class#isInstance`), the API can explicitly accept a `Class<S>` or an appropriate complete type descriptor. A constructor does not automatically preserve the type parameter `S` at runtime.

### 8.2. Overloads with the same signature after type erasure

The two constructors below cannot coexist:

~~~java
// Ví dụ KHÔNG hợp lệ:
// final class InvalidOverloads {
//     <S> InvalidOverloads(S input) {}
//     InvalidOverloads(Object input) {}
// }
~~~

Because `S` has no bound, it is erased to `Object`; both constructors have the same signature after erasure. If you want two different behaviors, use differently named factory methods or design genuinely distinct parameters.

### 8.3. Do not confuse constructor parameters with the object's type

~~~java
DisplayText value = new DisplayText(123); // Đúng.
// DisplayText<Integer> wrong = new DisplayText(123);
// Sai: DisplayText không phải lớp generic.
~~~

Even when a constructor accepts `Integer`, that does not make `DisplayText` a generic class. If API users need to retrieve the value with a compiler-guaranteed type, use a generic class such as `Box<T>`.

### 8.4. Primitive types and null

Java type parameters must be **reference types**. When calling `new DisplayText(123)`, Java uses boxing so `S` can be `Integer`; there is no type parameter `S = int`. With `null`, type inference may lack information and some overloads may become ambiguous. Define a clear `null` policy, such as checking `Objects.requireNonNull` when input must be present.

### 8.5. Raw types and unchecked conversions

If the class is also generic, avoid declaring variables like `Box raw = ...`. Raw types lose part of type checking; unchecked casts can cause `ClassCastException` later. Keep `Box<Long>`, `Box<String>`, or suitable wildcards and let the compiler guide you.

## 9. Practical design rules

1. **Only declare a constructor type parameter when there is a type relationship to express.** If a constructor only formats any input to a string, `<S>` can make sense; if it only needs to call `String.valueOf` and has no type relationship with another parameter, an `Object` parameter can also be simpler.
2. **Distinguish source type and stored type.** Use names `S` (source) and `T` (target) for easy tracking; avoid shadowing the class's `<T>`.
3. **Preserve type safety across conversions.** The signature `Function<? super S, ? extends T>` requires output compatible with `T` without unchecked casts.
4. **Use bounds when specific behavior needs to be called.** `<N extends Number & Comparable<? super N>>` allows calling methods from those bounds.
5. **Prefer readable APIs.** Generic constructors, regular constructors, and factory methods are all valid options; choose the one that expresses the type's public contract properly.
6. **Leverage modern Java tools.** Diamond, lambdas, method references, and `Objects.requireNonNull` make generics introduced since Java 5 more concise and easier to verify.

## 10. Guided practice exercises

**Exercise 1 — Identify scope:** Given the class:

~~~java
final class Holder<T> {
    private final T item;

    Holder(T item) {
        this.item = item;
    }

    <U> Holder(U source, java.util.function.Function<? super U, ? extends T> mapping) {
        this.item = mapping.apply(source);
    }
}
~~~

Identify which scopes `T` and `U` belong to. Why can `mapping.apply(source)` be assigned to the `item` field in the second constructor? **Hint:** `mapping` is declared to return a type compatible with `T`.

**Exercise 2 — Predict types:** With `Box<T>` in section 3:

~~~java
Box<Integer> a = new Box<>("123", Integer::valueOf);
Box<String> b = new Box<>(true, Object::toString);
// Box<Integer> c = new Box<>("abc", Object::toString);
~~~

Point out `T` and `S` in each call. The first two lines are valid; line `c` does not compile because the converter function returns `String`, whereas the object must store `Integer`.

**Exercise 3 — Design:** Write a non-generic class `CanonicalCode` storing an immutable `String code`. Create a generic constructor `<S extends CharSequence> CanonicalCode(S source)` that trims (`trim()`) the input string and rejects empty codes. Test with `String` and `StringBuilder`. Consider whether simply using `CharSequence` instead of a generic constructor would simplify the contract.

**Exercise 4 — Choose a pattern:** You need an API that creates `Result<T>` from input `S` via `Function<S, T>` and returns the result of type `T`. Compare using constructor `<S> Result(S source, Function<? super S, ? extends T> mapper)` with factory `static <S, T> Result<T> from(...)`. Which option makes call-site code easier to understand in your project?

**Remember:** A constructor can be generic even when its enclosing class is not generic. A type parameter declared before the constructor name has scope only within that constructor; the class's type is determined solely by the class declaration and how the class is parameterized. When expressing a conversion from a source type to a target type, coordinating the two scopes explicitly yields a type-safe API that is easy to maintain in modern Java.
