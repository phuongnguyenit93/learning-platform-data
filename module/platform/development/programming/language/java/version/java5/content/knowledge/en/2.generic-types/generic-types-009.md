# Inheriting Generic Classes with Fixed or Forwarded Type Arguments

> **Chapter:** Generic Types · **Module:** `JAVA_VERSION_JAVA5`  
> **Focus:** Understand how a subclass inherits a generic class by **fixing type arguments** or **declaring new type parameters and forwarding them to the superclass**. This is a generics mechanism introduced in Java 5, still frequently used in modern Java. The lesson only uses principles and APIs that remain relevant today; syntax/API utilities introduced after Java 5 will be noted with their versions when needed.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **type parameters** (`T`, `E`, `K`, `V`) from **type arguments** (`String`, `Integer`, `List<String>`).
2. Write a subclass `extends Parent<String>` when you want to fix the data type that the superclass handles.
3. Write a subclass `class Child<T> extends Parent<T>` when you want to preserve reusability with many data types.
4. Forward a **bounded** type or **transform it into a compound type**, such as `Parent<List<E>>`.
5. Understand inherited method types, *invariance*, wildcards, method overriding, and the effects of *type erasure*.
6. Choose API structures that are readable, type-safe, and meaningful in inheritance relationships.

**Main idea:** When inheriting from a generic class, you must specify **which type** the superclass will receive. That type can be specified right in the subclass declaration or depend on the type argument that users pass to the subclass.

## 2. Knowledge framework: generic superclass and two inheritance branches

Consider a base class storing a value of type `T`:

```java
public class Box<T> {
    private T value;

    protected Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public void set(T value) {
        this.value = value;
    }
}
```

`T` is the **type parameter** of `Box`. When using `Box<String>`, `String` is the **type argument** substituted for `T` in the relevant members.

There are two basic inheritance directions:

```text
                     Box<T>
                    /      \
                   /        \
     StringBox extends       TaggedBox<E> extends
          Box<String>                 Box<E>
       [cố định T]               [truyền tiếp T]
```

| Declaration | Type received by the superclass | Is the subclass still generic? |
| --- | --- | --- |
| `class StringBox extends Box<String>` | Fixed to `String` | No, if the subclass does not declare its own type parameter |
| `class TaggedBox<E> extends Box<E>` | The exact `E` supplied by the user | Yes |
| `class Batch<E> extends Box<List<E>>` | A type constructed from `E`: `List<E>` | Yes |
| `class IntegerBox extends NumericBox<Integer>` | Fixes `Integer` for a bounded superclass | No |

This is a **compile-time checking** mechanism. It helps avoid manual casts and reduces errors from using the wrong data type.

## 3. Fixing type arguments: `extends Box<String>`

The following subclass always handles strings:

```java
public final class StringBox extends Box<String> {
    public StringBox(String value) {
        super(value);
    }

    public int length() {
        return get().length();
    }
}
```

When writing `extends Box<String>`, in terms of type checking, every `T` position in the inherited methods of `Box<T>` is **substituted with `String`** for `StringBox`:

| In `Box<T>` | Seen from `StringBox` |
| --- | --- |
| `protected Box(T value)` | Calling `super(...)` requires a `String` |
| `public T get()` | `get()` returns a `String` value |
| `public void set(T value)` | `set(...)` takes a `String` |

Usage example:

```java
StringBox box = new StringBox("Java");
String text = box.get();       // Không cần ép kiểu
box.set("Generics");           // Hợp lệ
System.out.println(box.length());

// box.set(123);               // LỖI BIÊN DỊCH: cần String
Box<String> parentView = box;  // Hợp lệ: StringBox là một Box<String>
```

**Point to remember:** `StringBox` inherits from `Box<String>`, not from a "generic `Box` in general". Nor does the subclass **automatically have a type parameter named `T`**: `T` is declared in the superclass scope, while in the subclass, the corresponding type has already been locked to `String`.

**When should you fix the type?**

- The subclass has behavior specific to a concrete type, such as `StringBox.length()`.
- The API wants to clearly express one kind of value or a specialized contract.
- Users of the subclass do not need to choose an extra data type during instantiation.

Do not create lots of subclasses just to swap `String` for `Integer`, `Long`, etc. if there is no distinct behavior or domain meaning. In those cases, using `Box<T>` directly or a generic subclass is usually simpler.

## 4. Forwarding type parameters: `class TaggedBox<E> extends Box<E>`

A subclass can also declare its own type parameter and pass it to the superclass:

```java
public class TaggedBox<E> extends Box<E> {
    private final String tag;

    public TaggedBox(String tag, E value) {
        super(value);
        this.tag = tag;
    }

    public String tag() {
        return tag;
    }
}
```

Here:

- `<E>` after `TaggedBox` **declares** a new type parameter in the subclass's scope.
- `Box<E>` **uses** that parameter `E` as the type argument for the superclass.
- With `TaggedBox<Integer>`, both the subclass's value and the value managed by the superclass are `Integer`.
- The name `E` does not have to match the superclass's `T`. What matters is the type forwarding relationship, not the letter name.

```java
TaggedBox<Integer> count = new TaggedBox<>("requests", 42);
Integer value = count.get();
count.set(43);

TaggedBox<String> title = new TaggedBox<>("page-title", "Home");
String text = title.get();

Box<Integer> parentView = count; // Đúng: E được thế bằng Integer
// count.set("wrong");           // LỖI BIÊN DỊCH
```

Both instances of `TaggedBox` share the implementation of `tag`, `get()`, and `set()`, while the compiler still checks the type of the value.

**Important syntax rule:** If you want to use `U` in `extends Box<U>`, you must declare `U` on the subclass (or use a valid type parameter name already in scope):

```java
class Correct<U> extends Box<U> {
    Correct(U value) {
        super(value);
    }
}

// class Incorrect extends Box<U> { }
// LỖI: U chưa được khai báo trong phạm vi lớp Incorrect.
```

Do not write `extends Box` missing type arguments. That is using a **raw type**, which reduces type safety and can trigger `unchecked` warnings; modern Java code should use explicit type arguments or meaningful generic parameters.

## 5. Forwarding composed types: `extends Box<List<E>>`

It is not mandatory to pass a single type parameter unchanged to the superclass. You can construct the superclass's type argument from the subclass's type parameter.

For example, a `Batch<E>` stores **a list of `E` elements** inside `Box`:

```java
import java.util.List;

public class Batch<E> extends Box<List<E>> {
    public Batch(List<E> items) {
        super(List.copyOf(items));
    }

    public int size() {
        return get().size();
    }
}
```

`List.copyOf` (Java 10+) creates a copy of the list that cannot be modified through that list itself; the example uses it to avoid depending on later changes to the input list. Note that `Box` in the example still has a `set` method, so the entire `Batch` object is **not immutable** solely because of calling `List.copyOf`.

How the compiler resolves types:

```java
Batch<String> names = new Batch<>(List.of("An", "Bình"));
List<String> values = names.get();
Box<List<String>> parentView = names;

// Box<String> wrong = names; // LỖI: kiểu cha thực tế là Box<List<String>>
```

`List.of` was introduced in Java 9; the diamond operator `<>` at object creation has existed since Java 7. **The generic relationship `Batch<E> extends Box<List<E>>` itself is still based on semantics available since Java 5.**

You can organize multi-level inheritance chains; the compiler substitutes types step by step:

```java
class NamedBatch<E> extends Batch<E> {
    NamedBatch(List<E> items) {
        super(items);
    }
}

final class UserNames extends NamedBatch<String> {
    UserNames(List<String> names) {
        super(names);
    }
}
```

Deduction:

```text
UserNames
  -> NamedBatch<String>
  -> Batch<String>
  -> Box<List<String>>
```

Each level must supply **all** type arguments required by its superclass; parameters passed across levels can have different names, but must be consistent with the declared types.

## 6. Forwarding bounded types: `<N extends Number>`

Suppose a subclass is only for numeric types:

```java
public class NumericBox<N extends Number> extends Box<N> {
    public NumericBox(N value) {
        super(value);
    }

    public double asDouble() {
        return get().doubleValue();
    }
}

public final class IntegerBox extends NumericBox<Integer> {
    public IntegerBox(Integer value) {
        super(value);
    }
}
```

In `NumericBox<N extends Number>`:

- `N` is forwarded to `Box<N>`.
- The `extends Number` bound allows calling `Number` methods, such as `doubleValue()`, on the retrieved value.
- `NumericBox<Integer>` and `NumericBox<Double>` are valid; `NumericBox<String>` is blocked right at compile time.
- `IntegerBox` fixes `Integer` and inherits `asDouble()`.

```java
NumericBox<Double> price = new NumericBox<>(12.5);
double amount = price.asDouble();

IntegerBox quantity = new IntegerBox(8);
double count = quantity.asDouble();
```

If **the superclass itself** requires a type bound, the forwarding subclass must also satisfy that bound:

```java
class NumberParent<N extends Number> {
    N value;
}

class ValidChild<N extends Number> extends NumberParent<N> { }

// class InvalidChild<T> extends NumberParent<T> { }
// LỖI: T chưa được bảo đảm là subtype của Number.
```

The `extends` bound in generic declarations only expresses a subtype relationship; it does **not** mean the subclass must use a data type "created via class inheritance" (an appropriate interface can also serve as a bound). Primitive types like `int` are not generic type arguments; use wrappers like `Integer`.

## 7. Subclasses with multiple type parameters: only some are passed to the superclass

A subclass can declare multiple type parameters while passing only one of them to the superclass:

```java
public class KeyedBox<K, V> extends Box<V> {
    private final K key;

    public KeyedBox(K key, V value) {
        super(value);
        this.key = key;
    }

    public K key() {
        return key;
    }
}
```

`K` serves the subclass's `key` member, while `V` is the value type stored by `Box`:

```java
KeyedBox<Long, String> record = new KeyedBox<>(1001L, "active");

Long id = record.key();
String state = record.get();

Box<String> asBox = record; // Hợp lệ
// Box<Long> wrong = record; // LỖI: Box nhận V, không phải K
```

A subclass **can still be generic even when the superclass's type argument is fixed**:

```java
class DescribedStringBox<M> extends Box<String> {
    private final M metadata;

    DescribedStringBox(String value, M metadata) {
        super(value);
        this.metadata = metadata;
    }

    M metadata() {
        return metadata;
    }
}
```

`DescribedStringBox<Integer>` and `DescribedStringBox<Boolean>` both have `Box<String>` as their superclass type. Parameter `M` only controls the metadata type of the subclass itself.

## 8. Polymorphism, invariance, and wildcards in generic inheritance

Do not confuse **class inheritance** with **relationships between type arguments**.

Example:

```java
StringBox text = new StringBox("Hello");

Box<String> a = text;  // ĐÚNG: StringBox extends Box<String>
// Box<Object> b = text; // SAI: Box<String> không phải Box<Object>
```

Even though `String` inherits from `Object`, `Box<String>` does **not** inherit from `Box<Object>`. This is **invariance** of Java type parameters. If converting `Box<String>` to `Box<Object>` were allowed, one side could insert a non-`String` `Object` into the same box, breaking the type guarantee.

When an API needs to work with many kinds of `Box`, use wildcards according to **usage**:

```java
Box<String> strings = new StringBox("hello");

// Đọc giá trị là một CharSequence:
Box<? extends CharSequence> reader = strings;
CharSequence result = reader.get();
// reader.set("new"); // Không hợp lệ: không biết kiểu cụ thể bên trong

// Cho phép ghi String:
Box<? super String> writer = strings;
writer.set("updated");
Object received = writer.get(); // Chỉ bảo đảm kiểu Object khi đọc
```

| Declaration | View of data | Typical safe operations |
| --- | --- | --- |
| `Box<String>` | Exact type `String` is known | Read and write `String` |
| `Box<? extends CharSequence>` | Only knows inner type is an unspecified subtype of `CharSequence` | Read as `CharSequence`; cannot write non-`null` values |
| `Box<? super String>` | Only knows inner type is `String` or a supertype of `String` | Write `String`; read as `Object` |
| `Box<?>` | Argument type is unknown | Read as `Object`; cannot write non-`null` values |

This is a practical application of the **PECS** (*Producer Extends, Consumer Super*) principle: if the object provides data for us to read, prefer `? extends T`; if it receives data for us to write, prefer `? super T`. That is a behavioral guideline for APIs and does not alter the declared inheritance relationship of classes.

**Be careful with wildcards:** `Box<? extends Number>` is not necessarily `Box<Number>`; it can represent `Box<Integer>`, `Box<Double>`, etc. Therefore, write operations are restricted to protect the actual type.

## 9. Overriding methods after the superclass is specialized

When a subclass fixes `T = String`, inherited method signatures are viewed with the substituted type; you can override them using `String`:

```java
public class TrimmedTextBox extends Box<String> {
    public TrimmedTextBox(String text) {
        super(text);
    }

    @Override
    public String get() {
        return super.get().strip();
    }

    @Override
    public void set(String text) {
        super.set(text.strip());
    }
}
```

`String.strip()` appeared in Java 11. With this class, the compiler confirms that `get(): String` and `set(String)` are valid overrides for the corresponding methods of `Box<String>`. `@Override` helps catch errors if the signature does not actually override.

**Why does this work properly despite Java using type erasure?** After compilation, most generic parameters are erased to their *erasure* (`Object` for an unbounded `T`). To preserve polymorphism for specialized methods, the compiler may generate **bridge methods** in bytecode. Programmers do not need to write bridge methods themselves; what is needed is declaring generics properly and overriding with the right signatures.

Avoid manually adding a method taking `Object` to "catch" any value in a subclass of `Box<String>`; doing so can cause signature collisions after erasure and weaken the type contract.

## 10. Generic inheritance and implementing generic interfaces

The rules for passing type arguments apply similarly to `implements`. A class can extend one class and implement one or more interfaces:

```java
import java.util.function.Supplier;

public class SuppliedBox<T> extends Box<T> implements Supplier<T> {
    public SuppliedBox(T value) {
        super(value);
    }
}
```

`Supplier<T>` is a Java 8 interface with the method `T get()`. The `public T get()` method inherited from `Box<T>` already satisfies that contract, so `SuppliedBox<T>` does not need to rewrite `get()`:

```java
Supplier<String> supplier = new SuppliedBox<>("ready");
String value = supplier.get();

Box<String> asBox = new SuppliedBox<>("ready");
```

A note about Java generics: **a class cannot become a subtype of the same generic interface with two different type arguments**, such as both `Comparable<String>` and `Comparable<Integer>`. This restriction is related to erasure and consistency of the type system.

## 11. Type erasure and limitations to understand

Java generics provide strong compile-time type safety, yet the type argument of an ordinary generic instance does not become a separate runtime class:

```java
TaggedBox<String> first = new TaggedBox<>("name", "Mai");
TaggedBox<Integer> second = new TaggedBox<>("age", 25);

boolean sameClass = first.getClass() == second.getClass(); // true
```

This explains several rules:

| What you want to write | Conclusion | Alternative |
| --- | --- | --- |
| `new Box<String>(...)` | Valid if constructor is accessible, but runtime does not create a separate `Box` version for `String` | Use ordinary generic APIs |
| `new T()` in `class Child<T>` | Invalid: constructor of `T` is unknown | Pass a factory, `Supplier<T>`, or `Class<T>` when appropriate |
| `value instanceof Box<String>` | Invalid: cannot check concrete type arguments this way | Check `instanceof Box<?>` and validate data according to contract |
| `static T cached;` in `class Child<T>` | Invalid: static field belongs to the class, not tied to a parameterized instance | Use an instance field or design static state with an independent type |
| `Box<int>` | Invalid: generics do not accept primitives | Use `Box<Integer>` |

Type erasure does **not** mean every generic declaration vanishes completely from class files: generic signatures declared on classes/methods can be retained for reflection to read. However, `getClass()` on two objects `TaggedBox<String>` and `TaggedBox<Integer>` does not tell you the type parameter of each instance.

**Avoid raw types** (`Box box = ...`). Raw types can allow calling `set` with a wrong value type and then blow up at read or cast time later. If the type argument is unknown, `Box<?>` expresses that uncertainty much more safely.

## 12. Choosing a design in real projects

| Need | Design to consider | Reason |
| --- | --- | --- |
| Need a dedicated name and behavior for a string box | `class StringBox extends Box<String>` | Type is fixed, specific behavior can be added |
| Need to add metadata while keeping any value type | `class TaggedBox<T> extends Box<T>` | Forwards the data type to the superclass |
| Need to represent a group of elements and keep the element type | `class Batch<E> extends Box<List<E>>` | Superclass type argument is a compound type built from `E` |
| Only allow numeric types | `class NumericBox<N extends Number> extends Box<N>` | Constrained at compile time and can use `Number` methods |
| Need to add a key with a type different from the value | `class KeyedBox<K,V> extends Box<V>` | Passes only `V` up to the superclass; `K` is used in the subclass |
| Want to add a capability that is not truly "a kind of Box" | Use **composition**: keep `Box<T>` as a field | Avoid forcing an inheritance relationship when the "is-a" contract does not fit |

**How to reason before writing `extends`:**

1. The superclass is `Parent<P>`. What kind of data does `P` need to represent in the subclass?
2. If it is always one type: write `extends Parent<ConcreteType>`.
3. If it depends on the user: declare `class Child<T> extends Parent<T>`.
4. If transformation is needed: write `extends Parent<Container<T>>` or another valid type expression.
5. If the superclass has a bound, check that all passed parameters satisfy the bound.
6. Check whether the inheritance contract is sound: can the subclass be used as a `Parent<...>` without surprising behavior?

**Do not inherit merely to reuse a few lines of code** when the relationship model between the two classes is unclear. Generics enable type reuse; placing an `extends` relationship must still make sense in object-oriented design.

## 13. Complete example that compiles and runs

Save the following snippet to `GenericInheritanceDemo.java` and run it on **Java 11+**. All classes in the example share one set of definitions, so there are no name conflicts with the snippets above.

```java
import java.util.List;

public class GenericInheritanceDemo {

    static class Box<T> {
        private T value;

        protected Box(T value) {
            this.value = value;
        }

        public T get() {
            return value;
        }

        public void set(T value) {
            this.value = value;
        }
    }

    // Cố định T của Box thành String.
    static final class StringBox extends Box<String> {
        StringBox(String value) {
            super(value);
        }

        int length() {
            return get().length();
        }
    }

    // Truyền tiếp E.
    static class TaggedBox<E> extends Box<E> {
        private final String tag;

        TaggedBox(String tag, E value) {
            super(value);
            this.tag = tag;
        }

        String tag() {
            return tag;
        }
    }

    // Biến đổi E thành List<E> khi truyền cho Box.
    static class Batch<E> extends Box<List<E>> {
        Batch(List<E> items) {
            super(List.copyOf(items));
        }
    }

    // Truyền tiếp kiểu có bound.
    static class NumericBox<N extends Number> extends Box<N> {
        NumericBox(N value) {
            super(value);
        }

        double asDouble() {
            return get().doubleValue();
        }
    }

    public static void main(String[] args) {
        StringBox title = new StringBox("Generics");
        Box<String> titleAsBox = title;
        System.out.println(titleAsBox.get());      // Generics
        System.out.println(title.length());         // 8

        TaggedBox<Integer> retries = new TaggedBox<>("retries", 3);
        retries.set(4);
        System.out.println(retries.tag() + "=" + retries.get()); // retries=4

        Batch<String> names = new Batch<>(List.of("An", "Bình"));
        Box<List<String>> asListBox = names;
        System.out.println(asListBox.get().size()); // 2

        NumericBox<Double> amount = new NumericBox<>(12.5);
        System.out.println(amount.asDouble());      // 12.5

        Box<? extends CharSequence> readable = title;
        CharSequence text = readable.get();
        System.out.println(text.length());          // 8
    }
}
```

Compile/run commands from the directory containing the file:

```bash
javac GenericInheritanceDemo.java
java GenericInheritanceDemo
```

Expected output:

```text
Generics
8
retries=4
2
12.5
8
```

The example uses `List.of` (Java 9) and `List.copyOf` (Java 10), but all **generic inheritance rules** illustrated have existed since Java 5 and still work in modern JDKs.

## 14. Common mistakes and how to fix them

| Mistake | Example | Fix |
| --- | --- | --- |
| Using an undeclared type parameter | `class Child extends Box<T>` | `class Child<T> extends Box<T>` or fix `Box<String>` |
| Forgetting to pass a type argument | `class Child extends Box` | Specify `Box<String>`, `Box<T>`, `Box<?>` depending on the contract; do not rely on raw types |
| Confusing type relationships | Assigning `Box<String>` to `Box<Object>` | Keep the same type argument or use wildcards based on the operation |
| Violating a bound | `class Child<T> extends NumericBox<T>` when `T` is unbounded | Write `class Child<T extends Number> extends NumericBox<T>` |
| Assuming a specialized subclass still has the superclass's `T` | Writing a `T value` field inside `StringBox` | Use `String` or declare a new type parameter if truly needed |
| Overriding using the erased type | Writing `set(Object)` to replace `set(String)` | Override with `set(String)` and use `@Override` |
| Believing runtime remembers each generic object's `T` | Checking `instanceof TaggedBox<String>` | Design data checks based on explicit contracts/factories/type tokens |
| Creating pointless subclasses | `IntBox`, `LongBox` just to call `get()` | Use `Box<Integer>`, `Box<Long>` directly if there is no distinct behavior |

## 15. Self-check exercises

**Exercise 1 — Identify the actual type.** Given:

```java
class A<T> extends Box<List<T>> {
    A(List<T> value) {
        super(value);
    }
}

class B extends A<String> {
    B(List<String> value) {
        super(value);
    }
}
```

Question: Does `B` have an inheritance relationship with `Box<String>` or `Box<List<String>>`? What type does `B.get()` return?

**Answer:** `B extends A<String> extends Box<List<String>>`; `get()` returns `List<String>`, not `String`.

**Exercise 2 — Fix the generic declaration.** Fix this subclass so it accepts any `Number` type and can still access `doubleValue()`:

```java
// Sai:
class Metric<T> extends NumericBox<T> {
    Metric(T value) {
        super(value);
    }
}
```

**Answer:**

```java
class Metric<T extends Number> extends NumericBox<T> {
    Metric(T value) {
        super(value);
    }
}
```

**Exercise 3 — API design.** You want a generic `Result<T>` and a specialized `TextResult` class; users of `TextResult` always receive `String` when calling `get()`. Should you write `class TextResult extends Result<String>` or `class TextResult<T> extends Result<T>`?

**Answer:** If specialized for strings, use `class TextResult extends Result<String>`. Only use `<T>` and forward it when the subclass needs to let users choose the type.

**Exercise 4 — Wildcards.** Why does `Box<? extends Number> x` allow reading a `Number` but does not allow `x.set(1)`?

**Answer:** `x` might be pointing to `Box<Double>`, `Box<Long>`, etc. Because the concrete type is unknown, adding `Integer` is unsafe; reading as `Number` is safe because all valid types extend `Number`.

## Standard references

- [Oracle Java Tutorials — Generics: Inheritance and Subtypes](https://docs.oracle.com/javase/tutorial/java/generics/inheritance.html): relationship between instances of generic classes and subclasses.
- [Oracle Java Tutorials — Bounded Type Parameters](https://docs.oracle.com/javase/tutorial/java/generics/bounded.html): declaring and applying type bounds.
- [Java Language Specification — Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): language contract of types with generic arguments.
- [Java Language Specification — Type Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): how to declare type parameters and bounds.
- [Java Language Specification — Erasure of a Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): meaning of type erasure.

**Takeaway:** `extends Parent<ConcreteType>` **fixes** the type argument; `class Child<T> extends Parent<T>` **forwards** the type parameter; `extends Parent<List<T>>` **transforms** the type parameter before passing it to the superclass. All three are type-checked at compile time and are foundational tools for building generic APIs in modern Java.
