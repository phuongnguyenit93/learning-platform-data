# Restrictions on Instantiating Objects with new T()

## 1. Purpose and context

In Java, **generics** allow writing a class or method that works with many types while still being checked by the compiler. However, a type parameter like `T` **is not the name of a concrete class that can be instantiated**. Thus, even though the code below looks reasonable, `new T()` is a **compilation error**:

~~~java
class Box<T> {
    // T value = new T(); // Lỗi: không thể tạo đối tượng bằng tham số kiểu T.
}
~~~

This restriction is tied to the **type erasure** mechanism, a core part of generics since Java 5 and still fully relevant in modern Java. This lesson belongs to the **Type Erasure** chapter of module `JAVA_VERSION_JAVA5`, focusing on the reasons and the solutions that should be used today.

After studying, you will be able to:

- Explain why `new T()` is forbidden in both generic classes and generic methods.
- Distinguish a **type parameter** from a **concrete class** used in a `new` expression.
- Understand why a bound `T extends SomeClass` does not solve the problem.
- Instantiate objects with proper types using `Supplier<? extends T>`, `Function<? super A, ? extends T>`, or `Class<T>` when reflection is truly needed.
- Choose type-safe designs, control instantiation errors, and avoid unverified casts.

## 2. Phenomenon: the compiler does not accept `new T()`

### 2.1. In a generic class

~~~java
final class Container<T> {
    private T value;

    // Container() {
    //     value = new T(); // KHÔNG BIÊN DỊCH.
    // }

    Container(T value) {
        this.value = value; // Hợp lệ: nhận một T đã được tạo.
    }

    T get() {
        return value;
    }
}
~~~

`T` could be `String`, `User`, an interface, an abstract class, or a class without a no-arg constructor. The compiler has no basis to create a `T` object solely from the type parameter name.

### 2.2. In a generic method

~~~java
final class Helpers {
    // static <T> T create() {
    //     return new T(); // KHÔNG BIÊN DỊCH.
    // }

    static <T> T identity(T value) {
        return value; // Hợp lệ: trả lại đối tượng đã có.
    }
}
~~~

Writing `Helpers.<User>create()` at the call site **does not turn** `T` into a class name that a `new T()` expression can use. Explicit type arguments only support type checking at compile time.

### 2.3. In a generic class constructor

A constructor can use `T` to declare parameters or fields, but cannot instantiate `T` with `new T()`:

~~~java
final class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value; // Đúng.
    }

    // Holder() {
    //     this.value = new T(); // Sai.
    // }
}
~~~

**Key point to remember:** The question "does the method accept/return type `T`?" is completely different from the question "which class constructor must runtime call to create `T`?".

## 3. How does type erasure explain this restriction?

When compiling generics, Java uses **type erasure**:

1. The compiler checks type constraints at declarations and usage sites.
2. In bytecode, type parameters are normally replaced by their **first upper bound**, or `Object` if unbounded.
3. The compiler can insert necessary type conversions to maintain the type contract at call sites and generate *bridge methods* for polymorphism when needed.

Source code example:

~~~java
final class Slot<T> {
    private T value;

    Slot(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
~~~

With unbounded `T`, the storage type and return type in bytecode descriptors correspond to `Object`. Callers can still write `Slot<String>` and be checked by the compiler:

~~~java
Slot<String> slot = new Slot<>("Java");
String text = slot.get(); // Kiểu tĩnh của biểu thức là String.
~~~

Yet the `Slot` object itself does not carry a "constructor of `String`" to allow calling `new T()`. Java may keep **generic information in declaration metadata** for reflection APIs to read generic signatures; that does not mean each instance knows the exact type arguments to create new objects.

If bounded:

~~~java
class Animal {
    public Animal() {}
}

class Dog extends Animal {
    public Dog(String name) {}
}

class AnimalBox<T extends Animal> {
    // T create() {
    //     return new T(); // Vẫn không biên dịch.
    // }
}
~~~

An upper bound lets the compiler know `T` has usable members from `Animal`; after erasure, `T` has upper bound `Animal`. **It does not guarantee** `T` is always exactly `Animal`: an `AnimalBox<Dog>` object must handle `Dog`, yet `Dog` only has a constructor taking `String`. Even if `Animal` has a public no-arg constructor, there is no `new T()` mechanism that automatically picks the right constructor of every subclass.

| Expression | Valid? | Why |
| --- | --- | --- |
| `new Animal()` | Yes | `Animal` is a concrete class name with a usable constructor |
| `new Dog("Bông")` | Yes | Exact class and constructor argument are known |
| `new T()` | No | `T` is a type parameter; the concrete class to instantiate is unknown |
| `new ArrayList<T>()` | Yes | Instantiates concrete class `ArrayList`; `T` is just a type argument |
| `new ArrayList<>()` | Yes | Diamond operator infers the type argument of `ArrayList` |

## 4. Preferred solution: pass `Supplier<? extends T>`

When needing to create a `T` **without initialization arguments at the call point**, accept a **factory** via `Supplier`. `Supplier<T>` is a functional interface with method `T get()`, added in Java 8 and still widely used.

~~~java
import java.util.Objects;
import java.util.function.Supplier;

static <T> T create(Supplier<? extends T> factory) {
    Objects.requireNonNull(factory, "factory");
    return Objects.requireNonNull(factory.get(), "factory result");
}
~~~

Illustrative calls:

~~~java
User a = create(User::new);
User b = create(() -> new User("Lan"));
~~~

Assume `User` has both a no-arg constructor and a constructor taking `String`. Then:

- `User::new` supplies a call to the no-arg constructor.
- `() -> new User("Lan")` is a lambda creating an object using the constructor with a fixed argument.
- `factory.get()` returns an object of a type compatible with `T`; the method does not have to guess a class name from `T`.
- `? extends T` allows passing a factory creating a subclass of `T` when appropriate, because the factory acts as a **producer** of values.

Example in a generic class:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class ObjectPool<T> {
    private final Supplier<? extends T> factory;

    ObjectPool(Supplier<? extends T> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    T createOne() {
        return Objects.requireNonNull(factory.get(), "factory result");
    }
}
~~~

Usage:

~~~java
ObjectPool<User> pool = new ObjectPool<>(User::new);
User user = pool.createOne();
~~~

The `ObjectPool<T>` class can create `T` multiple times because **the pool initializer supplied how to create the object**. `Supplier` only provides the ability to produce; it does not automatically guarantee a new object on each call. If the factory returns a singleton or reused object, `createOne()` may receive the same reference again. This contract must be defined according to need.

### Advantages and limitations of `Supplier`

**Advantages:** Compile-time type safety; no reflection required; constructor chosen explicitly at configuration site; supports lambdas, method references, and external injection.

**Limitations:** A factory can return `null` or throw an exception; the example uses `requireNonNull` to enforce a non-`null` contract. If instantiation needs data that varies per call, pass input via a transformation function like `Function` in the next section.

## 5. When the constructor needs arguments: use `Function` or `BiFunction`

If each object is created from a different input, a parameterless `Supplier` is often less clear. Pass a parameterized factory:

~~~java
import java.util.Objects;
import java.util.function.Function;

static <A, T> T createFrom(
        A input,
        Function<? super A, ? extends T> constructor) {
    Objects.requireNonNull(constructor, "constructor");
    return Objects.requireNonNull(
            constructor.apply(input), "constructor result");
}
~~~

Using a constructor reference:

~~~java
User user = createFrom("Lan", User::new);
Invoice invoice = createFrom(123L, Invoice::new);
~~~

Here assume `User(String)` and `Invoice(long)` exist. In the signature `Function<? super A, ? extends T>`:

- `A` is the source data type; the factory can **accept** an `A` or a supertype of `A` (`? super A`).
- `T` is the output object type; the factory can **return** `T` or a subclass (`? extends T`).
- This is an application of the **PECS** rule: *Consumer Super, Producer Extends* according to the roles of receiving and supplying values.

If the constructor takes two arguments, `BiFunction<A, B, T>` can be used:

~~~java
import java.util.function.BiFunction;

static <A, B, T> T createFromTwo(
        A first,
        B second,
        BiFunction<? super A, ? super B, ? extends T> constructor) {
    Objects.requireNonNull(constructor, "constructor");
    return Objects.requireNonNull(
            constructor.apply(first, second), "constructor result");
}
~~~

For example, with `Order(String code, int quantity)`:

~~~java
Order order = createFromTwo("DH-01", 3, Order::new);
~~~

These examples require classes `User`, `Invoice`, and `Order` to have matching constructors; the standalone runnable example in section 7 will declare the first two classes in full.

## 6. When class info is only known at runtime: `Class<T>` and reflection

In some applications, the class to instantiate is determined **at runtime**, such as via configuration, a validated plugin kind, or a factory registry. In that case, `Class<T>` can be passed to provide concrete class information:

~~~java
import java.util.Objects;

static <T> T createWithPublicNoArg(Class<T> type) {
    Objects.requireNonNull(type, "type");
    try {
        return type.getConstructor().newInstance();
    } catch (ReflectiveOperationException e) {
        throw new IllegalArgumentException(
                "Không tạo được đối tượng " + type.getName(), e);
    }
}
~~~

Usage:

~~~java
User user = createWithPublicNoArg(User.class);
~~~

**Mechanism:** `User.class` is a *class token* passed from outside. `getConstructor()` looks up a **public, no-argument** constructor, and `newInstance()` invokes that constructor. The return value from `Constructor<T>.newInstance()` has type `T` per the generic signature of the reflection API.

### Conditions and errors to understand

| Situation | Result / point to handle |
| --- | --- |
| Concrete class has an available `public User()` constructor | Object can be created |
| Class only has parameterized constructors | `getConstructor()` does not find a no-arg constructor |
| Constructor is non-public | `getConstructor()` does not see that constructor |
| Type is an interface or abstract class | Cannot be instantiated directly |
| Constructor throws an exception | The error from the constructor may be wrapped in `InvocationTargetException` |
| Constructor inaccessible due to access/module restrictions | Access errors may occur |

`ReflectiveOperationException` covers many reflection errors to handle, such as missing constructor, access failure, instantiation failure, and wrapped constructor errors. Other unchecked errors, class initialization errors, or environment issues may also occur; the example method only translates the reflection error group into `IllegalArgumentException` to report inability to instantiate.

Do not arbitrarily bypass access checks with `setAccessible(true)`. In modular Java applications, reflective access also depends on module configuration and package openness. For classes known at compile time, **constructor references or explicit factories are usually easier to maintain than reflection**.

One important point: `Class<T>` identifies a **runtime class** but does not fully represent parameterized types such as `List<String>`. You can use `ArrayList.class`, yet there is no valid `List<String>.class` expression. If storing nested generic types for decoding data is required, an appropriate model representing `Type` is needed; passing `Class<T>` does not solve that automatically.

## 7. Complete, runnable Java example

The example below places three ways of creating objects side by side, from the simple case to the case needing a class token. It is a standalone program requiring no libraries outside the JDK.

~~~java
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Supplier;

public class TypeErasureInstantiationDemo {

    static <T> T create(Supplier<? extends T> factory) {
        Objects.requireNonNull(factory, "factory");
        return Objects.requireNonNull(factory.get(), "factory result");
    }

    static <A, T> T createFrom(
            A input,
            Function<? super A, ? extends T> constructor) {
        Objects.requireNonNull(constructor, "constructor");
        return Objects.requireNonNull(
                constructor.apply(input), "constructor result");
    }

    static <T> T createWithPublicNoArg(Class<T> type) {
        Objects.requireNonNull(type, "type");
        try {
            return type.getConstructor().newInstance();
        } catch (ReflectiveOperationException e) {
            throw new IllegalArgumentException(
                    "Không tạo được đối tượng " + type.getName(), e);
        }
    }

    public static final class User {
        private final String name;

        public User() {
            this("anonymous");
        }

        public User(String name) {
            this.name = Objects.requireNonNull(name, "name");
        }

        public String name() {
            return name;
        }
    }

    public static final class Invoice {
        private final long number;

        public Invoice(long number) {
            this.number = number;
        }

        public long number() {
            return number;
        }
    }

    public static void main(String[] args) {
        // Không cần biết T là User như thế nào ở trong create().
        User first = create(User::new);
        User second = create(() -> new User("Lan"));

        // Constructor có tham số: ánh xạ từ nguồn sang đối tượng đích.
        User third = createFrom("Minh", User::new);
        Invoice invoice = createFrom(123L, Invoice::new);

        // Class token: yêu cầu constructor public không tham số.
        User fourth = createWithPublicNoArg(User.class);

        System.out.println(first.name());    // anonymous
        System.out.println(second.name());   // Lan
        System.out.println(third.name());    // Minh
        System.out.println(invoice.number()); // 123
        System.out.println(fourth.name());   // anonymous

        // createWithPublicNoArg(Invoice.class);
        // Dòng trên biên dịch được nhưng sẽ ném IllegalArgumentException
        // do Invoice không có constructor public không tham số.
    }
}
~~~

Save to `TypeErasureInstantiationDemo.java`, compile, and run with a modern JDK:

~~~bash
javac TypeErasureInstantiationDemo.java
java TypeErasureInstantiationDemo
~~~

Output:

~~~text
anonymous
Lan
Minh
123
anonymous
~~~

Quick analysis:

1. In `create(User::new)`, Java infers `T` is `User` from the factory and desired result type.
2. In `createFrom("Minh", User::new)`, source type `A` is `String`, result type `T` is `User`.
3. In `createFrom(123L, Invoice::new)`, the method reference points to the constructor taking `long`. The `Long` argument is unboxed as needed, and the returned object is `Invoice`.
4. In `createWithPublicNoArg(User.class)`, `Class<User>` provides real class info at runtime, so reflection finds the matching constructor.
5. With `Invoice.class`, the compiler still accepts the call, yet **runtime can fail** due to lacking a public no-arg constructor. `Class<T>` preserves the return type, without guaranteeing the required constructor exists.

## 8. Things `new T()` cannot do and things that are still valid

Several other expressions are affected by restrictions on type parameters:

~~~java
final class GenericRules<T> {
    // T value = new T();                // Sai.
    // Class<T> type = T.class;          // Sai.
    // T[] elements = new T[10];        // Sai.

    java.util.List<T> list = new java.util.ArrayList<>(); // Đúng.

    T keep(T value) {                    // Đúng.
        return value;
    }

    void describe(T value) {             // Đúng.
        System.out.println(value);
    }
}
~~~

Explanation:

- `new T()` needs a real class to instantiate; `T` does not meet this requirement.
- `T.class` is invalid because `T` is a type parameter, not a class literal.
- `new T[10]` is invalid because Java does not allow directly creating an array whose component type is a type parameter. Arrays and generics have different type-checking mechanisms; for storing a collection of `T` elements, `List<T>` is usually the appropriate choice.
- `new ArrayList<>()` is **valid** because the class being instantiated is `ArrayList`, a concrete class with a valid constructor. The list's type argument is inferred from context.
- Declaring fields, parameters, and return types as `T` remains valid: that is the primary function of generics.

### Do not fix errors with ungrounded casts

~~~java
// Ví dụ cần tránh:
// @SuppressWarnings("unchecked")
// static <T> T fakeCreate() {
//     return (T) new Object();
// }
~~~

The cast `(T)` with an unbounded type parameter can just be an unchecked cast. It **does not turn** an `Object` into the type of object the caller requests:

~~~java
// String s = fakeCreate();
// Có thể biên dịch nhưng gây ClassCastException tại điểm sử dụng.
~~~

To create a genuine `T`, obtain a verifiable way to instantiate: a factory, constructor reference, or class token within permitted reflection boundaries.

## 9. Which solution to choose in real projects?

| Need | Preferred choice | Reason |
| --- | --- | --- |
| Object already exists, only need to store and return it | Accept `T value` directly | No extra instantiation needed |
| Create new without input data each time | `Supplier<? extends T>` | Clear contract, compile-time type checking |
| Create from one input | `Function<? super A, ? extends T>` | Describes source–target type relationship |
| Create from two inputs | `BiFunction<? super A, ? super B, ? extends T>` | Maps directly to two constructor parameters |
| Multiple creation options based on configuration | Factory map or dependency injection | Does not force generic code to guess constructors |
| Class only known at runtime and public no-arg constructor required | `Class<T>` + `getConstructor().newInstance()` | Has runtime class info, must handle reflection errors |
| Create collection storing `T` | `new ArrayList<T>()` or `new ArrayList<>()` | Instantiates concrete collection class; element type is still checked |

Some principles to apply:

- **Let calling code decide how to create objects.** Generic code accepts a factory or existing object, thus remaining independent of each `T`'s constructors.
- **Separate instantiation from business processing.** For example, a repository does not necessarily need to create new entities; it can accept entities created by a factory or application layer.
- **Do not infer constructors from bounds.** `T extends Base` only talks about types and allowed operations, not requiring specific constructors on subclasses.
- **Specify error contracts clearly.** Factories can throw exceptions or return `null`; reflection additionally has access errors, missing constructors, and invocation errors.
- **Use reflection when truly needing runtime class selection.** Passing a factory directly is usually easier to read, test, and less dependent on module access configuration.

## 10. Common misconceptions

### "Having written `<T extends User>`, `new T()` must be valid"

Incorrect. An upper bound only permits using `User`'s API on values of type `T`. `T` can still be a subclass with a different set of constructors. Java has no generic type constraint like "`T` must have a public no-arg constructor" in generics syntax.

### "Type parameters provided by the caller will exist completely at runtime"

Not in the way needed for `new T()`. The compiler may save generic signatures in declaration metadata, yet an instance of a generic class does not automatically carry class tokens for each type argument. If runtime needs to know the class, pass `Class<T>` or a factory.

### "`Class<T>` can always create a `T`"

No. `Class<T>` represents a class, but the class may be abstract, an interface, lack a matching constructor, or not be accessible. Reflection can also fail due to the constructor throwing an exception.

### "Using reflection is the only way to instantiate generic types"

No. `Supplier`, `Function`, `BiFunction`, and factory methods pass instantiation in from outside in a type-safe manner. For classes known at compile time, they are usually simpler.

### "`new ArrayList<T>()` will also fail because it has `T`"

No. The expression instantiates **`ArrayList`**, not `T` directly. The type parameter `T` only describes the kind of elements the list will hold according to compiler checks.

## 11. Practice exercises

### Exercise 1 — Spot compilation errors

Given the class:

~~~java
final class Holder<T> {
    // T item = new T();                    // (1)
    java.util.List<T> items = new java.util.ArrayList<>(); // (2)
    // Class<T> runtimeType = T.class;      // (3)
    // T[] buffer = new T[5];               // (4)
}
~~~

**Answer:** (1), (3), (4) are invalid; (2) is valid because the concrete collection class being instantiated is known.

### Exercise 2 — Choose an appropriate factory

Write `static <T> T make(Supplier<? extends T> factory)`; callable with `User::new` and `() -> new User("Hà")`. Explain why the second case can use `Supplier` even though constructor `User(String)` needs a parameter: the lambda has **captured** the data `"Hà"` from context.

### Exercise 3 — Create an object from a value

Write `static <A, T> T from(A input, Function<? super A, ? extends T> factory)`. Create `User` from `String` and `Invoice` from `Long`. Why must the input and output types be two independent type parameters?

### Exercise 4 — Analyze runtime error

~~~java
// Invoice chỉ có constructor public Invoice(long number).
// Invoice invoice = createWithPublicNoArg(Invoice.class);
~~~

Does the call above compile? If so, where does the error happen? **Answer:** It compiles, because the method accepts `Class<Invoice>`. At runtime, `getConstructor()` fails to find a public no-arg constructor and causes `NoSuchMethodException`, which the example code wraps in `IllegalArgumentException`. When input data is already known, `createFrom(123L, Invoice::new)` is clearer.

### Exercise 5 — Design a generic component

Design `MessageFactory<T>` holding a `Supplier<? extends T>` in a field, with method `T newMessage()`. Explain how to handle when the factory returns `null` or throws an exception. Then try replacing `Supplier` with `Function<String, ? extends T>` if each creation needs a message code.

## 12. Takeaways

- `new T()` is **invalid**: `T` is only a type parameter, not identifying a constructor callable at runtime.
- Type erasure means operations relying on the actual class cannot rely solely on `T`. An `extends` bound still does not establish which constructor to use.
- **`Supplier<? extends T>`** is suitable when wanting to accept how to create an object without needing arguments at the `get()` call.
- **`Function<? super A, ? extends T>`** (or `BiFunction`) is suitable when creation depends on input data.
- **`Class<T>` with reflection** fits when a class token is genuinely available at runtime; always handle missing or uncallable constructors.
- `new SomeConcreteClass<T>()` is valid because `SomeConcreteClass` is a concrete class; what is forbidden is trying to directly instantiate the type parameter `T`.

Modern Java design typically solves object creation needs with **explicitly passed factories**, preserving compile-time type checking and keeping generic code independent of individual concrete classes' constructor details.
