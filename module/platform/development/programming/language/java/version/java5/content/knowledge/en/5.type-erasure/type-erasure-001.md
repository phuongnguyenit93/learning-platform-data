# Type Erasure Mechanism and Post-Compilation Type Representation

> **Chapter:** Type Erasure  
> **Scope:** Type erasure is the core mechanism of Java Generics since Java 5 and is still used in modern Java. This lesson focuses on how the compiler handles type parameters, the shape of types in compiled code, casts and bridge methods, along with limitations that directly affect application design.

## 1. Why do we need to understand type erasure?

Consider a class that stores a typed value:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<String> text = new Box<String>("Java");
Box<Integer> count = new Box<Integer>(5);

String name = text.get();
Integer number = count.get();
```

At **compile** time, Java uses `T`, `Box<String>`, and `Box<Integer>` for type checking. Thanks to that, assigning the result of `text.get()` to a `String` variable is valid; assigning it to an `Integer` variable will be rejected.

At **run** time, the JVM does not need two separate classes `Box<String>` and `Box<Integer>`. Typically, both are objects of the same runtime class `Box`.

The mechanism that combines these two things is called **type erasure**: the compiler maps type parameters and types containing type parameters to a form suitable for running on the JVM, inserts type casts when needed, and may generate a **bridge method** to preserve polymorphism.

Key points:

- **Generics are genuinely checked by the compiler.** Type erasure does not mean generics are just decorative syntax.
- **Type argument information of a normal object is not stored as a separate runtime class.** You cannot just look at `getClass()` to know whether an `ArrayList` was created with `String` or `Integer`.
- **A portion of a declaration's generic metadata can still exist in the class file.** Reflection has APIs to read that metadata; therefore, "type erasure" should not be understood as every trace of generics completely disappearing.

## 2. Three stages to distinguish

```text
Mã nguồn:
Box<String> words = new Box<String>("Java");
String result = words.get();
                       |
                       v
Trình biên dịch:
- Kiểm tra Box<String> và kiểu trả về String
- Xóa T không giới hạn thành Object
- Chèn kiểm tra ép kiểu khi cần
- Ghi metadata chữ ký generic của khai báo (nếu có)
                       |
                       v
Dạng chạy (minh họa tương đương về ý nghĩa):
Box words = new Box("Java");
String result = (String) words.get();
                       |
                       v
JVM:
- Làm việc với lớp Box và phương thức trả Object
- Thực hiện phép cast String tại vị trí sử dụng
```

The diagram is a **conceptual model**, not an exact bytecode decompilation. In bytecode, type casts have dedicated instructions such as `checkcast`; a generic signature can be represented by the `Signature` attribute of the class file.

Compile-time type checking and runtime cast checking have different roles. If code only uses properly typed generic references, the compiler guarantees many assignments are safe without the author needing to write casts. However, in situations involving raw types or unchecked casts, a `ClassCastException` can still appear when a value is retrieved.

## 3. Fundamental type erasure rules

### 3.1. Unbounded type parameter: becomes `Object`

With `T` having no bound:

```java
class Box<T> {
    T value;

    T get() {
        return value;
    }

    void set(T value) {
        this.value = value;
    }
}
```

The form after erasure can be envisioned as:

```java
// Minh họa, không phải mã nguồn do Java tự ghi ra.
class Box {
    Object value;

    Object get() {
        return value;
    }

    void set(Object value) {
        this.value = value;
    }
}
```

In the bytecode of class `Box`, the type of field `value` and the corresponding types in the method descriptors are `Object`. Generic information of the `Box<T>` declaration and methods may be kept in metadata, but the descriptor used to link methods in the JVM is still based on the erased form.

### 3.2. Bounded type parameter: becomes the leftmost bound

If `T` has an upper bound, the erasure of `T` is the erasure of the **first bound**:

```java
class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }

    double doubleValue() {
        return value.doubleValue();
    }
}
```

The equivalent form after type erasure:

```java
// Minh họa:
class NumericBox {
    private final Number value;

    NumericBox(Number value) {
        this.value = value;
    }

    Number get() {
        return value;
    }

    double doubleValue() {
        return value.doubleValue();
    }
}
```

Using `Number` as the representative type for `T` still allows calling `doubleValue()` on that value.

When there are multiple bounds:

```java
interface Identifiable {
    String id();
}

class Indexed<T extends Number & Identifiable> {
    T current;
}
```

`T` erases to `Number` because `Number` stands first in the bound list. Additional bounds still matter for the compiler's type checking, but do not cause `T` to turn into a combined runtime type "`Number & Identifiable`". The compiler can insert casts when accessing members that only exist on another bound.

If the first bound is an interface, the erasure will be that interface. For example, `<T extends Comparable<T>>` has erasure `Comparable`.

### 3.3. Parameterized type: becomes the corresponding raw type

Type arguments are dropped from a parameterized type in the erased form:

| Type in source code | Type form after erasure |
|---|---|
| `List<String>` | `List` |
| `List<Integer>` | `List` |
| `Map<String, Integer>` | `Map` |
| `List<? extends Number>` | `List` |
| `List<?>` | `List` |
| `Box<String>` | `Box` |
| `T` (unbounded) | `Object` |
| `T extends Number` | `Number` |
| `T extends Comparable<T>` | `Comparable` |

In this table, `List`/`Map`/`Box` describe the **erasure of the type**. It is not advice to declare variables using raw types in modern Java code. In application source code, you should still write `List<String>`, `Map<String, Integer>`, and appropriate type arguments so the compiler can check them.

A method example:

```java
static <T> void print(List<T> values) {
    for (T value : values) {
        System.out.println(value);
    }
}
```

Equivalent form after erasure of the signature and uses of `T`:

```java
// Minh họa:
static void print(List values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

The `<T>` marker does not create a new runtime method for each type passed in. The compiler can use the same runtime method form for many calls with different type arguments.

## 4. The compiler inserts casts where the result is used

Consider the call:

```java
Box<String> box = new Box<String>("hello");
String message = box.get();
```

In source code, `box.get()` has type `String`, so you do not need to write a cast yourself. But `get()` of unbounded `Box<T>` has return form `Object` after erasure. Therefore, the compiler emits a necessary cast on the receiving side, which can be understood equivalently as:

```java
// Minh họa ý tưởng tại vị trí sử dụng:
Box box = new Box("hello");
String message = (String) box.get();
```

This explains why an **unchecked operation** is risky:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("Lan");

// Cố ý dùng raw type để mô tả lỗi: không dùng cách này trong ứng dụng.
List unsafe = names;
unsafe.add(Integer.valueOf(9)); // Có thể phát sinh cảnh báo unchecked.

String name = names.get(1); // Có thể ném ClassCastException.
```

The `ArrayList` still contains an `Integer`, while the code reading through `List<String>` assumes the result is `String`. The compiler-inserted cast fails at runtime. This is an example of **heap pollution**: a variable of a parameterized type is referencing data that does not conform to the declared element type.

Note: erasure **does not mean the JVM automatically checks each element of `List<String>`** every time `add` is called. In runtime form, the signature of `List.add(E)` has its type parameter erased; type safety is guaranteed primarily through compiler checks and related casts.

## 5. Bridge methods: preserving polymorphism after type erasure

Type erasure can cause the method signatures of a superclass and subclass to no longer match directly at the bytecode level. The compiler can generate a **bridge method** so polymorphic calls still work correctly.

Consider two classes:

```java
class Processor<T> {
    public T process(T input) {
        return input;
    }
}

class UppercaseProcessor extends Processor<String> {
    @Override
    public String process(String input) {
        return input.toUpperCase();
    }
}
```

In source code, `UppercaseProcessor.process(String)` overrides `Processor<String>.process(String)`.

But after erasure:

- `Processor<T>.process(T)` has a method descriptor taking `Object`, returning `Object`.
- `UppercaseProcessor.process(String)` has a form taking `String`, returning `String`.

If only these two descriptors existed, the normal dispatch mechanism would not find the right override under the erased signature of the superclass. The compiler solves this with a synthetic bridge method, equivalent in meaning to:

```java
// Minh họa phương thức do compiler sinh trong UppercaseProcessor:
public Object process(Object input) {
    return process((String) input);
}
```

The bridge method forwards the call through the erased signature to the implementation accepting `String`. It can also help ensure proper override behavior when bytecode runs through different reference types.

```java
Processor<String> p = new UppercaseProcessor();
String result = p.process("java");

System.out.println(result); // JAVA
```

There is no need to write bridge methods manually. When analyzing code with reflection, you can identify this method via `Method.isBridge()`; compiler-generated bridge methods are usually also marked `synthetic`.

**Do not understand a bridge method as each `T` creating a class or a method overload.** It is generated in cases where override compatibility needs to be preserved after erasure, not for every generic method.

## 6. Self-contained runnable example: erasure, reflection, and bridge method

Create a file `TypeErasureDemo.java` with the following content. The code uses APIs/syntax available since Java 5 and continues to work on modern JDKs.

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

public final class TypeErasureDemo {

    private static final class Box<T> {
        private final T value;

        private Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    private static final class NumericBox<T extends Number> {
        private final T value;

        private NumericBox(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    private static class Processor<T> {
        public T process(T value) {
            return value;
        }
    }

    private static final class UppercaseProcessor extends Processor<String> {
        @Override
        public String process(String value) {
            return value.toUpperCase();
        }
    }

    private static final class Data {
        List<String> names;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Box<String> text = new Box<String>("Java");
        Box<Integer> number = new Box<Integer>(42);
        System.out.println("text = " + text.get());
        System.out.println("number = " + number.get());
        System.out.println(
                "same Box runtime class = "
                        + (text.getClass() == number.getClass()));

        NumericBox<Integer> numeric = new NumericBox<Integer>(7);
        System.out.println("bounded value = " + numeric.get());

        List<String> a = new ArrayList<String>();
        List<Integer> b = new ArrayList<Integer>();
        System.out.println(
                "same ArrayList runtime class = "
                        + (a.getClass() == b.getClass()));

        Field field = Data.class.getDeclaredField("names");
        System.out.println("raw field type = " + field.getType());
        System.out.println("generic field type = " + field.getGenericType());

        Processor<String> processor = new UppercaseProcessor();
        System.out.println("processed = " + processor.process("java"));

        boolean bridgeFound = false;
        for (Method method : UppercaseProcessor.class.getDeclaredMethods()) {
            if (method.isBridge()) {
                bridgeFound = true;
                System.out.println("bridge name = " + method.getName());
            }
        }
        System.out.println("bridge found = " + bridgeFound);
    }
}
```

Expected output:

```text
text = Java
number = 42
same Box runtime class = true
bounded value = 7
same ArrayList runtime class = true
raw field type = interface java.util.List
generic field type = java.util.List<java.lang.String>
processed = JAVA
bridge name = process
bridge found = true
```

Reading the output:

1. `Box<String>` and `Box<Integer>` use the same runtime class `Box`, just like two `ArrayList`s with different type arguments.
2. `NumericBox<Integer>` is a usage of `T extends Number`: in the erased form, the corresponding field and signature use `Number` as the representative bound.
3. `field.getType()` returns the regular type of the field declaration, here `List.class`; `field.getGenericType()` can return `List<String>` information from the **field declaration's** metadata.
4. `Processor<String>` invokes the right logic on `UppercaseProcessor`. The compiler generates a bridge method because the override needs to preserve polymorphism after erasure.
5. `getDeclaredMethods()` only reads methods declared on class `UppercaseProcessor`; `isBridge()` helps identify the bridge method. You should not rely on the order of methods returned by reflection.

If run in a Java environment with bytecode modification/instrumentation mechanisms, the reflection output may differ. In a normal Java compilation, the subclass in the example above has a bridge method.

## 7. Type erasure and method signatures: why are some overloads forbidden?

Java does not allow two methods with the same **signature erasure** to be overloaded merely by changing generic type arguments.

The following snippet **does not compile**:

```java
class Reporter {
    void report(List<String> names) {
        System.out.println("strings");
    }

    // Lỗi name clash: cùng erasure với report(List<String>).
    void report(List<Integer> scores) {
        System.out.println("integers");
    }
}
```

Both parameters `List<String>` and `List<Integer>` erase to `List`, so the two declarations collide at the post-erasure signature level. A different return type is also not a solution to a signature collision.

The appropriate design depends on the intent:

- If handling is identical for all element types, use a single method `report(List<?>)`.
- If the two operations differ in business logic, name them clearly: `reportNames(List<String>)` and `reportScores(List<Integer>)`.
- If you truly want to overload, change parameter types that are distinguished at runtime (not relying solely on generic arguments) and only do so when the API remains clear.

```java
static void printSize(List<?> data) {
    System.out.println(data.size());
}
```

The method above can accept lists of many types without creating colliding overloads.

## 8. What runtime can and cannot know

### 8.1. `getClass()` does not know the type arguments of a regular instance

```java
List<String> names = new ArrayList<String>();
List<Integer> ages = new ArrayList<Integer>();

System.out.println(names.getClass() == ages.getClass()); // true
```

Both objects are `ArrayList`. This does not mean every list shares the same runtime class: `ArrayList<String>` and `LinkedList<Integer>` are two different implementation classes.

There is no `List<String>.class` expression to specifically obtain "the Class object of List<String>". `List.class` represents the runtime type `List`.

### 8.2. Reflection can still read some generic metadata of declarations

For example:

```java
class UserRepository {
    List<String> userNames;
}
```

`getDeclaredField("userNames").getGenericType()` can return a `ParameterizedType` representing `List<String>`, because the class file can store the generic signature of the **field declaration**.

Similarly, reflection has:

- `Field.getGenericType()`: the generic type declared for the field.
- `Method.getGenericReturnType()`: the generic return type of the method.
- `Method.getGenericParameterTypes()`: the generic parameter types.
- `Class.getGenericSuperclass()` and `Class.getGenericInterfaces()`: generic information declared in inheritance/implementation relationships.

These APIs can reconstruct **saved declaration** information, but cannot automatically discover the element type of an arbitrary `ArrayList` based solely on its current contents. A subclass might fix a type in its declaration, such as `class StringList extends ArrayList<String>`, and reflection can read the `String` type on the subclass declaration; that case is still metadata of the **inheritance relationship written in code**, not a way the JVM specializes each generic object.

### 8.3. Types that can be checked with `instanceof`

After erasure, `List<String>` does not have a runtime check precise enough to verify every element is `String`. Therefore:

```java
Object candidate = new ArrayList<String>();

// if (candidate instanceof List<String>) { } // Không biên dịch

if (candidate instanceof List<?>) {
    List<?> list = (List<?>) candidate;
    System.out.println(list.size());
}
```

`List<?>` is allowed in an `instanceof` check because it is a **reifiable** type (a generic form whose arguments are all unbounded wildcards). The check only confirms the object is a `List`, **not** proving that the list contains a specific element type.

### 8.4. Type tokens provide only partial information

A useful design pattern is passing `Class<T>` into an API that needs to know the runtime type:

```java
final class TypedBox<T> {
    private final Class<T> type;

    TypedBox(Class<T> type) {
        this.type = type;
    }

    T parse(Object input) {
        return type.cast(input);
    }
}

TypedBox<String> box = new TypedBox<String>(String.class);
String text = box.parse("hello");
```

`Class<T>.cast` performs a runtime check against the passed `Class` object. This is a valid way to know a **concrete class** like `String.class`. It does not carry full parameterized structure like `List<String>`: `List<String>.class` does not exist.

## 9. Restrictions directly related to type erasure

Certain expressions cannot be used because Java does not have sufficiently specific type information at runtime or must preserve type safety:

| Expression | Valid? | Explanation |
|---|---:|---|
| `new T()` | No | `T` does not specify a concrete constructor to call |
| `T.class` | No | A type variable has no separate class literal |
| `new T[10]` | No | Cannot create an array whose component type is a type variable |
| `new List<String>[10]` | No | Cannot create an array of a non-reifiable parameterized type |
| `value instanceof T` | No | `T` is not a type that can be checked accurately at runtime |
| `value instanceof List<String>` | No | `List<String>` is not reifiable |
| `value instanceof List<?>` | Yes | Only checks the List form at runtime |
| `new ArrayList<String>()` | Yes | Instantiates a generic class with a type argument at compile time |
| `Class<String> c = String.class` | Yes | Token for a concrete runtime class |

One approach to avoid calling `new T()` is receiving a factory or builder object from the caller. In modern Java, `Supplier<T>` is a suitable interface when a zero-argument value creator is needed; `Supplier` has been around since Java 8, while the rule "cannot call `new T()`" has applied since Java 5.

For example:

```java
import java.util.function.Supplier;

static <T> T create(Supplier<? extends T> factory) {
    return factory.get();
}
```

If more complex construction constraints need to be supported, designing a factory that accepts explicit parameters is easier to test and more type-safe than casting from `Object`.

With generic arrays, many APIs can use `List<T>` instead of an array `T[]` when there is no technical requirement to use an array. If an array must be created according to a runtime type, a controlled approach is needed, such as passing `Class<T>` and using the appropriate reflection API, while understanding the limitations of nested generic information.

## 10. Why shouldn't you write raw types or unchecked casts to bypass erasure?

Raw types like `List` still exist for source compatibility, but using them in new application code weakens generic checking:

```java
List<String> safe = new ArrayList<String>();

// Ví dụ dưới đây cố ý không an toàn:
List raw = safe;
raw.add(Integer.valueOf(100)); // Có thể sinh cảnh báo unchecked.
```

When reading, the compiler trusts that `safe.get(0)` has type `String` and may insert a cast. The failure appears later at runtime, at a location far from the line that caused the type pollution.

**Modern solutions:**

- Declare type parameters accurately, such as `List<String>` and `Map<String, Integer>`.
- Use `List<?>` when you only need to read a list of arbitrary element type.
- Use `<? extends T>` or `<? super T>` when an API needs appropriate read/write relationships.
- Use generic methods `<T>` when you need to link types between parameters and results.
- Isolate unavoidable interactions with untyped APIs, validate values at the boundary, and avoid propagating unchecked warnings throughout the entire system.

Type erasure is a stable compilation rule; a good solution usually leverages generics to increase type safety **before** running, rather than trying to "recover" every type argument from runtime objects.

## 11. Three practical scenarios to apply

### 11.1. Designing collection utility methods

A method that only prints or counts elements does not need to know the exact type argument:

```java
static int nonNullCount(List<?> values) {
    int count = 0;
    for (Object value : values) {
        if (value != null) {
            count++;
        }
    }
    return count;
}
```

`List<?>` is still checked for type safety by the compiler. Runtime erasure of type arguments does not turn a wildcard into a raw type.

### 11.2. Preserving API return types

If the return value must carry the exact element type of the list, use a named type parameter:

```java
static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(0);
}

String name = first(java.util.Arrays.asList("Lan", "Minh"));
```

Even though the method will have an erasure based on `Object` and `List`, the compiler still knows that the result of `first(List<String>)` is `String` in source code.

### 11.3. Writing frameworks that read generic metadata

When needing to inspect field types of a configuration class, reflection can use `Field.getGenericType()` to read declaration metadata and parse `ParameterizedType` if appropriate. However, if the application needs to know the data type of individual runtime values, the design should pass a type token or explicit metadata from the API boundary. Do not rely on `getClass()` of a generic instance to guess type arguments.

## 12. Check questions and exercises

### Exercise 1: Predict erasure

Given:

```java
interface Keyed {
    String key();
}

class Cache<K, V extends Number> {
    K key;
    V value;

    V getValue() {
        return value;
    }
}

class Data<T extends Keyed & java.io.Serializable> {
    T entry;
}
```

Predict the runtime types in the corresponding descriptors of `Cache.key`, `Cache.value`, `Cache.getValue()`, and `Data.entry`.

**Hint:** `K` is unbounded; `V` has first bound `Number`; `T` of `Data` has first bound `Keyed`.

### Exercise 2: Explain overload error

Why can't the two methods below reside in the same class?

```java
void save(List<String> values) { }
void save(List<Integer> values) { }
```

Rewrite into a single API if both operations only need to count elements.

### Exercise 3: When does a bridge method appear?

Given:

```java
class Mapper<T> {
    T map(T value) {
        return value;
    }
}

class StringMapper extends Mapper<String> {
    @Override
    String map(String value) {
        return value.trim();
    }
}
```

Determine the equivalent descriptor of `Mapper.map` after erasure, then explain why the compiler needs a bridge method in `StringMapper` to preserve overriding.

### Exercise 4: What metadata can be read?

Write a class with a field `Map<String, Integer> totals`. Use reflection to get `getType()` and `getGenericType()` for this field, then explain why the result does not prove that *any arbitrary `Map` instance* stores those exact key/value pairs.

### Short reference answers

- **Exercise 1:** `Cache.key` has form `Object`; `Cache.value` and `Cache.getValue()` have form `Number`; `Data.entry` has form `Keyed`.
- **Exercise 2:** Both methods have the same parameter erasure `List`, causing a signature collision. If only the element count is needed, use one method taking `List<?>`.
- **Exercise 3:** `Mapper.map(T)` becomes a method accepting and returning `Object`. The bridge method has the form accepting `Object`, converting it to `String`, and then calling `StringMapper.map(String)`.
- **Exercise 4:** `getType()` shows the runtime type `Map`, while `getGenericType()` can show `Map<String, Integer>` declared on the field; that information belongs to the **field declaration**, not the result of checking the generic structure of each runtime object.

## 13. Summary of long-term applicable knowledge

- **The erasure of an unbounded type variable is `Object`; if bounded, it is the erasure of the first bound.** Parameterized types like `List<String>` erase to the raw type `List`.
- **The compiler checks generics in source code**, then generates compatible bytecode form, inserts casts when needed, and creates bridge methods for override cases that need to preserve polymorphism.
- **A generic class usually has one shared runtime class** for different parameterizations. There is no `List<String>.class` and `instanceof List<String>` cannot be used to check individual elements.
- **Declaration metadata can still be retained**, readable through reflection methods such as `getGenericType()`. This is not per-object type argument specialization.
- **Type erasure remains the foundation of generics in modern Java.** Good API design uses proper generic types, wildcards, and generic helpers when needed, and only uses type tokens/factories when runtime truly needs additional information.

### Reference documentation

- [Java Language Specification — Erasure of a Type (Section 4.6)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6).
- [Java Language Specification — Reifiable Types (Section 4.7)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7).
- [Java Language Specification — Method Signature and Erasure (Section 8.4.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.2).
- [Java API — `Field.getGenericType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#getGenericType()) and [`Method.isBridge()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#isBridge()).
