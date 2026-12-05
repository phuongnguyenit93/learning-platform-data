# Erasure of Unbounded and Bounded Type Parameters

## Learning Objectives

**Type erasure** is the foundational rule of generics, introduced in Java 5 and still applied in modern Java. When compiling generic code, Java checks type constraints at the source level and then maps many generic types to JVM signatures based on the **erased type** (*erasure*). Two cases need to be clearly distinguished:

- **Unbounded** type parameter: `<T>` → when erased, `T` becomes `Object`.
- **Bounded** type parameter: `<T extends B>` → when erased, `T` becomes the **erasure of the first bound** (`B`), such as `Number`, `CharSequence`, or `Comparable`.

After this lesson, you will be able to explain and predict post-erasure signatures; recognize consequences for method overloading, generic classes, compiler-inserted casts, and bridge methods; and use `javap` along with reflection to verify while still distinguishing **static type** and **runtime type**.

> **Scope:** The *Type Erasure* chapter belongs to module **JAVA_VERSION_JAVA5**. Only generic mechanisms and APIs/tools still used today are presented. Code samples run with Java 17 or higher; type erasure rules have existed since Java 5. You do not need to write raw types in new application code to understand erasure.

## 1. Generics are checked at compile time

Consider two variables:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
names.add("Java");

List<Integer> counts = new ArrayList<>();
counts.add(5);

// names.add(10); // Không biên dịch: Integer không phù hợp String
```

In **source code**, `List<String>` differs from `List<Integer>` and the compiler prevents mixing elements of the wrong type. However, at **runtime**, both `ArrayList`s use the same class:

```java
System.out.println(names.getClass() == counts.getClass()); // true
```

That happens because Java generics use **type erasure**, not creating a separate `ArrayList<String>` class and an `ArrayList<Integer>` class. Type erasure serves the bytecode compatibility model and linking between generic code and the JVM.

Important point: **type erasure does not mean skipping type checking**. The compiler has checked the validity of operations such as `names.add("Java")`, the constraint `T extends Number`, and can insert casts at necessary positions. Runtime signatures do not reflect the full static type relationships that the compiler used.

## 2. Standard rules in the Java Language Specification

According to the [Java Language Specification (JLS) §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6):

1. **The erasure of a type variable** is the erasure of its **leftmost bound**.
2. For a type variable **without a specified bound**, the implicit bound is `Object`.
3. For parameterized types such as `List<String>`, `List<? extends Number>`, or `Map<K,V>`, the erasure result is the corresponding raw type: `List` or `Map`.
4. For an array type `T[]`, erasure is applied to the component type: `T[]` may become `Object[]` or `Number[]`, depending on the bound of `T`.
5. Complex type components are processed recursively according to the JLS definition.

Quick reference table:

| Source declaration | Erased type | Reason |
| --- | --- | --- |
| `<T>` | `Object` | Implicit bound is `Object` |
| `<T extends Object>` | `Object` | First bound is `Object` |
| `<T extends Number>` | `Number` | First bound is `Number` |
| `<T extends CharSequence>` | `CharSequence` | An interface can also be the first bound |
| `<T extends Number & Comparable<T>>` | `Number` | Takes the **first bound** |
| `<T extends CharSequence & Comparable<T>>` | `CharSequence` | Two interfaces, takes the leading interface |
| `<T extends Comparable<? super T>>` | `Comparable` | The bound is a parameterized type; it is further erased |
| `List<T>` or `List<? super Number>` | `List` | Erases the type arguments of the parameterized type |
| `T[]` with unbounded `T` | `Object[]` | Erases the component type of the array |
| `T[]` with `T extends Number` | `Number[]` | Erases the component type to `Number` |

**Distinguish two questions:**

- "What is the erasure of **type variable `T`**?" → look at the first bound of `T`.
- "What is the erasure of **`List<T>`**?" → always the type `List` (not `List<Object>` or `List<Number>`), regardless of whether `T` has a bound or not.

A generic type may still have declaration information in the **generic signature metadata** of the `.class` file and be accessed by reflection; erasure does not mean all generics-related metadata is wiped clean.

## 3. Unbounded type parameters: `T` is erased to `Object`

### 3.1. Unbounded generic method

```java
public static <T> T identity(T value) {
    return value;
}
```

Seen from source code, `T` links the input type with the output. For example:

```java
String text = identity("Java"); // T được suy luận là String
Integer number = identity(42);  // T được suy luận là Integer
```

But because `T` has no bound, the **post-compilation method descriptor** corresponds to:

```java
// Mô phỏng descriptor sau xóa kiểu, KHÔNG phải mã nguồn thay thế:
public static Object identity(Object value) {
    return value;
}
```

When needing to retrieve the result as a specific type, the compiler may insert `checkcast` on the caller side. For the call `String text = identity("Java")`, conceptually the bytecode receives an `Object` and then casts to `String`. This is a **cast grounded in static type checking**; it is not advice to write unchecked casts manually.

Strictly speaking, the code above is only an interpretation of the **erased form of the descriptor**, not describing all the bytecode `javac` generates. Type variable names, generic signatures, and casts are handled by the compiler according to the usage site.

### 3.2. Unbounded generic class

```java
public class Box<T> {
    private T value;

    public Box(T value) {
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

In the bytecode of `Box<T>`, because `T` has no bound:

- Field `private T value` has a **descriptor** of type `Object`.
- The constructor takes a parameter with descriptor type `Object`.
- `get()` returns `Object` according to the descriptor.
- `set(T)` takes `Object` according to the descriptor.

Nevertheless, in source code:

```java
Box<String> title = new Box<>("Java");
String value = title.get();

// title.set(123); // Không biên dịch: Box<String> yêu cầu String
```

The compiler still uses `Box<String>` information to reject `set(123)`. Where needed, it inserts a cast from `Object` to `String` when calling `get()`.

**Key point to remember:** erasure of a class-level type variable does not create "multiple versions of Box" at runtime. Erasure only determines the bytecode representation of places where `T` is used.

## 4. Single-bounded type parameters: erasure follows the bound

Example of a generic method accepting only types inheriting `Number`:

```java
public static <N extends Number> N echoNumber(N input) {
    return input;
}
```

When calling:

```java
Integer count = echoNumber(10);
Double price = echoNumber(19.5);

// String invalid = echoNumber("abc"); // Không biên dịch
```

The compiler infers `N = Integer` or `N = Double` and requires that type to be compatible with `Number`.

Because the first bound of `N` is `Number`, the post-erasure descriptor corresponds to:

```java
// Chỉ minh họa dạng erasure:
public static Number echoNumber(Number input) {
    return input;
}
```

The erasure is `Number`, **not `Object`** and not `Integer` either. The type argument is inferred individually at each call site; the bound defines the minimum capability that the method body can use.

A practical method can call the bound's API:

```java
public static <N extends Number> double asDouble(N value) {
    return value.doubleValue();
}
```

Valid because any `N` satisfying `N extends Number` has `doubleValue()`. In the bytecode descriptor, parameter `N` becomes `Number` and the method returns `double`, equivalent to:

```java
// Chỉ minh họa dạng erasure:
public static double asDouble(Number value) {
    return value.doubleValue();
}
```

### 4.1. A bound that is an interface

```java
public static <C extends CharSequence> int lengthOf(C value) {
    return value.length();
}
```

With `C extends CharSequence`, the erasure of `C` is **`CharSequence`**, because that interface itself is the first bound:

```java
// Mô phỏng chữ ký sau erasure:
public static int lengthOf(CharSequence value) {
    return value.length();
}
```

For instance, `lengthOf("Java")` is valid: `String` implements `CharSequence`. But `lengthOf(123)` is invalid because `Integer` does not implement that interface.

**No concrete superclass is needed:** an interface can be the sole bound, and still becomes the erasure type of the type variable.

## 5. Multiple bounds: bound order determines erasure

With syntax:

```java
<T extends ClassBound & InterfaceA & InterfaceB>
```

Java requires that if there is a **class bound**, it must come **first**; subsequent bounds are interfaces. If there are only interfaces, the interface written first is the leftmost bound.

For example:

```java
public static <N extends Number & Comparable<N>> N greater(
        N first,
        N second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

`N` must both be a subtype of `Number` and implement `Comparable<N>`. `Integer` and `Long` can satisfy the condition; `Number` in general does not declare implementing `Comparable<Number>`.

Because the first bound is `Number`, the erasure type of `N` is still `Number`:

```java
// Dạng descriptor minh họa sau erasure:
public static Number greater(Number first, Number second) {
    // ...
}
```

Note: the actual method body also needs the comparison operation via the `Comparable<N>` bound. The compiler uses appropriate types in bytecode to call `compareTo`. **The erased signature of the method is `Number`**, but that does not mean only methods of `Number` can be used in the generic method body; the compiler has checked **all the bounds** before lowering the code to bytecode.

### 5.1. First bound is an interface

```java
public static <C extends CharSequence & Comparable<C>> C longer(
        C first,
        C second) {
    return first.length() >= second.length() ? first : second;
}
```

The erasure of `C` is `CharSequence`, not `Comparable`. Having the return type and parameters take the `CharSequence` descriptor does not remove the source-level requirement that `C` must also implement `Comparable<C>`.

If the method design only needs `length()`, the `Comparable<C>` constraint in the example above is **redundant**; `<C extends CharSequence>` should be used. The two-bound example here aims to clarify the erasure rule, not to encourage declaring unused constraints.

### 5.2. First bound is a generic type

```java
public static <T extends Comparable<? super T>> T larger(
        T first,
        T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

For this `T`:

1. The first bound is `Comparable<? super T>`.
2. The erasure of the **parameterized type** `Comparable<? super T>` is **`Comparable`**.
3. Therefore, the erasure of `T` is **`Comparable`**.

This is why you should not mechanically apply a rule "`T extends ...` erases verbatim to the expression after `extends`". You must **erase the bound itself** according to the JLS rules.

In Java libraries, bounds of the form `Comparable<? super T>` remain very useful for algorithms that pick the largest element or sort by natural order.

### 5.3. Erasure and bound order relate to ABI

In a public API, changing the **first bound** can change the **bytecode descriptor**, even if the source expression appears equivalent in terms of type constraints.

Theoretical example:

```java
<T extends CharSequence & java.io.Serializable>
<T extends java.io.Serializable & CharSequence>
```

Both lines require a type implementing both interfaces, but the erasures are **`CharSequence`** and **`Serializable`**, respectively. If a public method signature uses `T`, changing this order can affect the binary linking capability of already-compiled code.

**Practical guideline:** when changing bounds of a public generic class/method in a library, check source compatibility **and** binary compatibility; do not treat reordering bounds as merely a code-formatting change.

## 6. Distinguishing erasing a type variable and erasing a parameterized type

A common misunderstanding is "`T extends Number` so `List<T>` is erased to `List<Number>`". That is **incorrect**.

Consider:

```java
public static <N extends Number> void inspect(
        java.util.List<N> values,
        N fallback) {
    // ...
}
```

Erasure result for **each position**:

| Position in source code | Bytecode form after erasure |
| --- | --- |
| `N` | `Number` |
| `List<N>` | `List` |
| `N[]` (if declared as parameter or return type) | `Number[]` |
| `Map<String, N>` | `Map` |
| `List<? extends Number>` | `List` |

Thus the descriptor of `inspect(List<N>, N)` corresponds to `inspect(List, Number)`. There is no JVM descriptor like `List<Number>`, because object descriptors use the class/interface name with type arguments erased.

**Raw type** is an important concept to describe the erasure result of a parameterized type; it is **not advice to declare `List` or `Map` without type arguments in new Java code**. Application code should continue using `List<N>`, `List<? extends N>`, `List<?>` according to the required type contract.

## 7. Complete example: predicting and verifying descriptors with reflection

The following example uses standard features and APIs still applicable in modern Java, compiling on **Java 17**. Create a single file named `ErasureBoundsDemo.java`:

```java
import java.lang.reflect.Method;

public class ErasureBoundsDemo {

    public static <T> T identity(T value) {
        return value;
    }

    public static <N extends Number> N echoNumber(N value) {
        return value;
    }

    public static <N extends Number & Comparable<N>> N greater(
            N first, N second) {
        return first.compareTo(second) >= 0 ? first : second;
    }

    public static <C extends CharSequence & Comparable<C>>
    int textLength(C value) {
        return value.length();
    }

    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    static final class NumberBox<N extends Number> {
        private final N value;

        NumberBox(N value) {
            this.value = value;
        }

        N get() {
            return value;
        }
    }

    public static void main(String[] args) throws Exception {
        String text = identity("Java");
        Integer count = echoNumber(42);
        Long max = greater(10L, 20L);
        int length = textLength("hello");

        System.out.println(text + ", " + count + ", " + max + ", " + length);

        Box<String> words = new Box<>("abc");
        Box<Integer> numbers = new Box<>(5);
        NumberBox<Integer> boxedNumber = new NumberBox<>(7);

        System.out.println(words.getClass() == numbers.getClass());
        System.out.println(words.get() + ", " + boxedNumber.get());

        Method plain = ErasureBoundsDemo.class
                .getDeclaredMethod("identity", Object.class);
        Method oneBound = ErasureBoundsDemo.class
                .getDeclaredMethod("echoNumber", Number.class);
        Method multiBound = ErasureBoundsDemo.class
                .getDeclaredMethod("greater", Number.class, Number.class);
        Method interfaceBound = ErasureBoundsDemo.class
                .getDeclaredMethod("textLength", CharSequence.class);

        System.out.println(plain.getReturnType().getSimpleName());
        System.out.println(oneBound.getReturnType().getSimpleName());
        System.out.println(multiBound.getParameterTypes()[0].getSimpleName());
        System.out.println(interfaceBound.getParameterTypes()[0].getSimpleName());
        System.out.println(plain.getGenericReturnType().getTypeName());
    }
}
```

Compile and run with a JDK supporting `--release 17`:

```sh
javac --release 17 -Xlint:unchecked,rawtypes ErasureBoundsDemo.java
java ErasureBoundsDemo
```

Expected output:

```text
Java, 42, 20, 5
true
abc, 7
Object
Number
Number
CharSequence
T
```

Explanation:

1. `identity("Java")` infers `T = String` in source, but the return descriptor is `Object`.
2. `echoNumber(42)` infers `N = Integer`; the return descriptor is `Number`.
3. `greater(10L, 20L)` uses `Long`, yet both bytecode parameters have type `Number` because the first bound is `Number`.
4. `textLength("hello")` accepts `String` with two interface bounds; the parameter descriptor is `CharSequence`.
5. `Box<String>` and `Box<Integer>` have the same runtime class. `NumberBox<N extends Number>` instead uses erasure type `Number` for `N`.
6. `getReturnType()` reflects the **erased return type** of the method at runtime, while `getGenericReturnType()` can read generic declaration metadata such as `T`.

### 7.1. Direct verification with `javap`

In the compiled directory, run:

```sh
javap -s -p ErasureBoundsDemo
```

Look for the key descriptors (other lines in the output may vary by JDK):

```text
identity(java.lang.Object)
  descriptor: (Ljava/lang/Object;)Ljava/lang/Object;

echoNumber(java.lang.Number)
  descriptor: (Ljava/lang/Number;)Ljava/lang/Number;

greater(java.lang.Number, java.lang.Number)
  descriptor: (Ljava/lang/Number;Ljava/lang/Number;)Ljava/lang/Number;

textLength(java.lang.CharSequence)
  descriptor: (Ljava/lang/CharSequence;)I
```

**How to read:** `Ljava/lang/Object;` is a reference to `Object`, `Ljava/lang/Number;` is a reference to `Number`, and `I` is the primitive type `int`. Parentheses `(...)` enclose the parameter part; the part after the parentheses is the return type.

To view nested classes in PowerShell, use single quotes to prevent the shell from interpreting the `$` character:

```powershell
javap -s -p 'ErasureBoundsDemo$Box'
javap -s -p 'ErasureBoundsDemo$NumberBox'
```

In `Box`, the field and getter of type `T` have descriptor `Object`; in `NumberBox`, the members of type `N` have descriptor `Number`.

If you want to see where the compiler inserts `checkcast` for generic results, try:

```sh
javap -c -p ErasureBoundsDemo
```

Observe the call to `identity` and the assignment into `String` in `main`. `javap` is a bytecode inspection tool; use it to verify erasure rules, **without needing to write bytecode manually** or unsafe casts.

## 8. The compiler preserves type safety with casts and bridge methods

### 8.1. Compiler-added casts

Source code:

```java
String result = identity("abc");
```

At the bytecode level, because `identity` returns `Object`, the compiler may have to insert a `checkcast String` at the caller before assigning to the `String` variable. This differs from manually writing:

```java
String result = (String) someUnknownObject;
```

When generics are used properly, the compiler has already proven the type relationship between argument and result. With raw types or unchecked casts, safety can be broken and errors only appear at runtime.

### 8.2. Bridge methods when overriding generic methods

Type erasure affects the signatures of inherited methods. The JVM needs to maintain proper call dispatch even when a subclass specializes a type parameter.

```java
interface Receiver<T> {
    void accept(T value);
}

class StringReceiver implements Receiver<String> {
    @Override
    public void accept(String value) {
        System.out.println("Received: " + value);
    }
}
```

In source code, `StringReceiver.accept(String)` overrides `Receiver<String>.accept(T)`. But the erasure of `Receiver<T>.accept(T)` is `accept(Object)`; if only the `accept(String)` method existed, the bytecode signature would not match a call to the interface after erasure.

Therefore `javac` can generate a **bridge method** of equivalent form:

```java
// Mô phỏng phương thức do compiler tạo, KHÔNG tự thêm vào source:
public void accept(Object value) {
    accept((String) value);
}
```

The bridge has bytecode attributes `ACC_BRIDGE` and `ACC_SYNTHETIC`. Use `javap -v -p StringReceiver` to inspect it. When writing normal code, just declare `accept(String)`; the compiler creates the necessary bridge.

Bridge methods are a mechanism that still applies when implementing generic interfaces or overriding methods with specialized return types, helping preserve proper polymorphic behavior after erasure.

## 9. Consequences in overload design and API signatures

### 9.1. Cannot overload solely by type argument

**Invalid** example:

```java
import java.util.List;

class Printer {
    // Không thể có cả hai:
    // void print(List<String> values) {}
    // void print(List<Integer> values) {}
}
```

Both signatures have the same erasure: `print(List)`. Java rejects this due to a **name clash**.

Replace with a generic method when the logic is similar:

```java
public static <T> void printAll(java.util.List<T> values) {
    for (T value : values) {
        System.out.println(value);
    }
}
```

Or, if no type relationship across multiple positions is needed, use a wildcard:

```java
public static void printAll(java.util.List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

If the behavior for the two data types differs in business logic, consider **giving the methods different names**, instead of trying to force overloading through generics.

### 9.2. The first bound can affect binary compatibility

Look at these source signatures:

```java
static <T extends Number> T process(T value) { return value; }

// Giả sử API sau đó đổi bound đầu tiên thành:
static <T extends CharSequence> T process(T value) { return value; }
```

The descriptor changes from `process(Number): Number` to `process(CharSequence): CharSequence`. Already-compiled client code links against the specific name and descriptor, so this kind of change can cause binary linkage errors if only the library is updated without recompiling clients.

Even with the **same set of interface bounds**, changing their order can change the erasure as seen in section 5.3.

When developing shared libraries, treat erasure as part of the **bytecode contract**. Bound changes should be checked against the JLS compatibility rules and tested against previously compiled client code.

### 9.3. Cannot automatically distinguish `List<String>` and `List<Integer>` at runtime

Invalid code:

```java
// if (value instanceof List<String>) { ... } // Không hợp lệ
```

However, **reifiable types** can be checked:

```java
if (value instanceof java.util.List<?>) {
    System.out.println("This is a List");
}
```

`List<?>` does not assert a specific element type, so the `instanceof` check is valid. If element validation is needed, check each element or design the API to accept additional explicitly passed type information, such as `Class<T>` when applicable.

Similarly, `new T()` and `new T[10]` are invalid when `T` is a normal type variable; the compiler does not know the concrete object/array type to instantiate after erasure. You can use a factory or `Supplier<? extends T>` (API since Java 8) for the caller to supply how to create the object.

## 10. Erasure does not remove all generic information in reflection

Another misconception is "Java completely forgets generics after compilation". In reality, when corresponding metadata exists in the class file, reflection can access the generic **declarations** of a class or method:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;

Method method = ErasureBoundsDemo.class.getDeclaredMethod(
        "echoNumber", Number.class);

System.out.println(method.getReturnType());        // class java.lang.Number
Type genericType = method.getGenericReturnType();
System.out.println(genericType.getTypeName());     // N
```

- `getReturnType()` returns `Class<?>` describing the erased return type: here `Number`.
- `getGenericReturnType()` can return `TypeVariable` `N`, from which the declared bound `Number` can be traced.
- This information states **how the method is declared**, not whether a particular previous call inferred `N = Integer` or `N = Double`.

Do not infer that `new Box<String>("x")` will carry the full type argument `String` as part of the object. For a normal generic instance, `box.getClass()` indicates the runtime class `Box`, while the type argument of the **source expression** does not automatically become a data field inside the object.

Generic metadata in bytecode and **runtime reification** are two different concepts.

## 11. Common misconceptions

| Misleading statement | Accurate explanation |
| --- | --- |
| "Every `T` is erased to `Object`." | Only true for `T` without explicit bounds (or whose first bound has erasure `Object`). `T extends Number` → `Number`. |
| "`T extends Number & Comparable<T>` erases to `Comparable` because `compareTo` is called." | Erasure follows the **first bound**, so it is `Number`; the compiler still handles the `compareTo` call properly. |
| "If the bound is an interface, erasure is always `Object`." | No. `T extends CharSequence` → `CharSequence`. |
| "`List<T>` with `T extends Number` becomes `List<Number>`." | The erasure of the parameterized type is `List`; the erasure of `T` alone is `Number`. |
| "Erasure skips all type checks." | The compiler checks generics and bounds in source code; it can add casts and bridge methods. |
| "`Box<String>` and `Box<Integer>` are two different JVM classes." | They are normally the same runtime class `Box`. |
| "You can overload `m(List<String>)` and `m(List<Integer>)`." | No, because they share the same erasure `m(List)`. |
| "Generic signatures visible via reflection mean each object knows its real `T`." | Reflection can read declarations; an instance's type arguments are normally not stored automatically. |
| "Changing the order of interface bounds definitely does not affect the API." | Erasure of a type variable follows the first bound; reordering can change descriptors and binary compatibility. |

## 12. Exercises with answers

### Exercise 1 — Fill in the post-erasure type

Fill in the erasure of the type variable in the last column:

| Declaration | Result |
| --- | --- |
| `<E>` | ? |
| `<E extends Object>` | ? |
| `<E extends java.io.Serializable>` | ? |
| `<E extends Number & Comparable<E>>` | ? |
| `<E extends Comparable<? super E> & java.io.Serializable>` | ? |
| `<E extends java.util.List<String>>` | ? |

**Answers:** respectively `Object`, `Object`, `Serializable`, `Number`, `Comparable`, `List`.

### Exercise 2 — Which signatures can coexist?

Look at two declaration pairs:

```java
// Cặp A:
static <T> void consume(T value) {}
static void consume(Object value) {}

// Cặp B:
static <T extends Number> void accept(T value) {}
static void accept(Object value) {}
```

**Answers:**

- **Pair A:** invalid in the same class; `consume(T)` is erased to `consume(Object)`, colliding signatures.
- **Pair B:** valid regarding erasure; `accept(T extends Number)` becomes `accept(Number)`, different from `accept(Object)`. Java allows overloading on this parameter type. At call sites, overload resolution rules also determine which method is selected.

### Exercise 3 — Understand descriptors of a generic class

Given:

```java
class Cache<T extends Number> {
    private T value;
    void set(T value) { this.value = value; }
    T get() { return value; }
}
```

Predict the bytecode types of field `value`, parameter of `set`, and result of `get`.

**Answer:** all three have erasure `Number`. However, with `Cache<Integer>`, the compiler still checks the argument of `set(Integer)` and the usage of the `get()` result as `Integer` in source code.

### Exercise 4 — Find two different errors

```java
import java.util.List;

class Mistakes {
    // 1) Hai overload dưới đây không thể cùng có:
    // void use(List<String> a) {}
    // void use(List<Integer> a) {}

    // 2) Phương thức dưới đây không thể tạo đối tượng T:
    // <T> T make() { return new T(); }
}
```

**Answer:** (1) the two signatures suffer a name clash due to the same erasure `use(List)`; (2) `T` is a type variable, not a class that can be directly instantiated with `new T()`. The fix is to pass a factory or a concrete way to create the object.

### Exercise 5 — Distinguish type variable bound and type argument

Given:

```java
static <T extends Number> void sum(java.util.List<T> values, T initial) {
    // ...
}
```

**Question:** what are the erasures of the two input parameters `values` and `initial`, respectively?

**Answer:** `List` and `Number`. The type argument of `List<T>` is erased along with the parameterized type; the type variable `T` itself is erased according to its first bound.

## 13. Self-verification workflow when reading generic APIs

When encountering a generic signature in a real project:

1. **Identify type parameters:** Is `<T>` declared on the class or method? Does it have `extends` or multiple bounds?
2. **Compute erasure for each position:** type variable → erased first bound; parameterized type → raw type; array → erase component type.
3. **Keep source and bytecode distinct:** source types help the compiler check; descriptors identify methods at runtime.
4. **Inspect with `javap -s -p`:** verify descriptors; use `javap -c -p` when needed to see casts or calls.
5. **Check overloading/overriding:** are there duplicate signatures after erasure, bridge methods, or ABI changes when modifying bounds?
6. **Keep APIs type-safe:** avoid raw types and unchecked casts; use type parameters, wildcards, and compiler warnings appropriately.

If building on a newer JDK while the application must run on an older JDK, use `javac --release <target-version>` supported by the current compiler, and run tests on the actual runtime. Type erasure is a stable language rule; compatibility also depends on the **standard APIs used, dependencies, and runtime environment**.

## Official reference sources

- [JLS Java SE 25 — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): standard definition for erasure of type variables, parameterized types, and array types.
- [JLS Java SE 25 — §4.4 Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): type variable bounds and implicit bounds.
- [JLS Java SE 25 — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): types with sufficient runtime information to perform certain type checks.
- [JLS Java SE 25 — §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): declarations of type parameters and bounds at the method level.
- [JLS Java SE 25 — §8.4.8.3 Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): important requirements on overriding and erasure.
- [JLS Java SE 25 — §13 Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se25/html/jls-13.html): binary API changes and impact on compiled clients.
- [Java SE 25 — `javap` tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): inspecting descriptors, signatures, bridge methods, and bytecode.
- [Java SE 25 API — `Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `getReturnType()` and `getGenericReturnType()`.
- [Java SE 25 API — `Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): reflection, generic declarations, and class metadata.

The sources above illustrate with Java SE 25; when working on a project, choose the specification and Javadoc matching the Java version your system actually supports. **Erasure to `Object` or the leftmost bound** remains the core rule of modern Java generics.
