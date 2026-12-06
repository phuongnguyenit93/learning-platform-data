# Method Signature Collisions After Type Erasure

## 1. The problem to understand

**Type erasure** is the core mechanism of **generics**, introduced in Java 5 and still applied in modern Java. The compiler uses generic information to check type safety in source code, then compiles type parameters and parameterized types according to erasure rules. Consequently, two methods that appear to take two different generic types can end up with the **same name and the same parameter type list after type erasure**.

An example that looks reasonable but **does not compile**:

```java
import java.util.List;

public class InvalidOverloads {
    static void print(List<String> names) {
        for (String name : names) {
            System.out.println(name);
        }
    }

    // Không được phép khai báo cùng phương thức trên:
    static void print(List<Integer> ids) {
        for (Integer id : ids) {
            System.out.println(id);
        }
    }
}
```

At the source code level, `List<String>` and `List<Integer>` are different. But both method parameters erase to `List`. The two methods have the same name `print`, the same number of parameters, and the same parameter types after erasure. The compiler rejects them with a message like *name clash: ... have the same erasure*.

**This lesson focuses on how to identify and fix method signature collisions caused by type erasure**, covering overloading, `extends` type bounds, inheritance/overriding, bridge methods, and safe API design.

## 2. Method signatures and erased information

When discussing overloading in Java, the central information distinguishing methods is the **name and formal parameter types**. In the Java Language Specification, the concept of *method signature* also considers type parameters on the declaration; however, **return type is not sufficient to create a valid overload**.

Regular example:

```java
void handle(String text) { }
void handle(Integer number) { }
```

These two methods are valid because they have different parameter type lists: `String` and `Integer`.

Conversely:

```java
// Không thể cùng tồn tại trong một lớp:
String find() { return "A"; }
Integer find() { return 1; }
```

Two declarations differing only in **return type** cannot overload either. This is a **general Java rule**, even when generics are not involved.

For generics, an extra step is required: **comparing signatures after type erasure**. The compiler has rules to detect methods with conflicting erasures, including cases where from source code the type arguments appear different.

### 2.1. Three important type erasure rules

| Declaration in source code | Form after type erasure | Explanation |
| --- | --- | --- |
| `List<String>` | `List` | Type arguments of a parameterized type are erased. |
| `List<Integer>` | `List` | Also becomes `List`, causing signature collision risk. |
| `List<? extends Number>` | `List` | The wildcard inside `List` does not change the runtime parameter type to `Number`. |
| `Map<String, Integer>` | `Map` | Neither type argument remains in the parameter type after erasure. |
| Unbounded type variable `T` | `Object` | The erasure of `T` is `Object`. |
| Type variable `T extends Number` | `Number` | The erasure of `T` is the first bound. |
| Type variable `T extends Comparable<T> & java.io.Serializable` | `Comparable` | The leftmost bound is used when erasing `T`. |

Example:

```java
static <T> void send(T value) { }
// Dạng tham số sau erasure: send(Object value).

static <T extends Number> void total(T value) { }
// Dạng tham số sau erasure: total(Number value).

static <T extends Comparable<T> & java.io.Serializable>
void compare(T value) { }
// Dạng tham số sau erasure: compare(Comparable value).
```

In the example above, the comment lines explain the **post-erasure parameter type**, not additional overloads permitted to be placed right below the original declaration.

### 2.2. Type erasure does not mean "everything becomes Object"

A common mistake is thinking every `T` becomes `Object`. The accurate rules are:

- Unbounded `T`: erases to `Object`.
- `T extends Number`: erases to `Number`.
- `T extends FirstBound & SecondBound`: erases to the **first bound** (`FirstBound`).
- Parameterized type `List<T>` or `List<String>`: erases to the corresponding raw type `List`, regardless of what bound `T` has.

The last point explains why type bounds can help distinguish **direct parameter `T`**, yet cannot distinguish two methods both taking `List<...>`.

## 3. Classic case: overloading with `List<String>` and `List<Integer>`

Look at two declarations:

```java
static void process(List<String> values) { }
static void process(List<Integer> values) { }
```

Deducing:

```text
Trước khi xóa kiểu:
    process(List<String>)
    process(List<Integer>)

Sau khi xóa kiểu:
    process(List)
    process(List)
               ^ cùng danh sách tham số
```

**Conclusion:** It is impossible to validly distinguish these two overloads in Java; the error is caught **at compile time**. There is no mechanism to "wait until runtime and check whether the list contains String or Integer" to decide which method to call.

The same happens with:

```java
// Từng cặp dưới đây KHÔNG được khai báo cùng tên trong một lớp.

void read(Map<String, Long> data) { }
void read(Map<Integer, Long> data) { }
// Cả hai có tham số sau erasure là Map.

void show(List<? extends Number> numbers) { }
void show(List<? super Integer> numbers) { }
// Cả hai có tham số sau erasure là List.

void accept(List<String> names) { }
void accept(List<?> unknown) { }
// Cả hai có tham số sau erasure là List.
```

The code snippets in the block above are **intentional error examples**, because each pair has identical parameter types after erasure. Wildcards do not create separate runtime types for `List`.

## 4. Generic methods: collisions when `T` is erased

Not only generic classes face collisions. **Generic methods** with their own type parameters can also suffer overload clashes.

### 4.1. Unbounded: `T` is erased to `Object`

```java
public class InvalidGenericMethod {
    static <T> void print(T value) {
        System.out.println(value);
    }

    // Không hợp lệ: trùng chữ ký sau xóa kiểu với print(T).
    static void print(Object value) {
        System.out.println(value);
    }
}
```

`print(T)` becomes `print(Object)` after erasure. The two declarations cannot coexist despite looking different in source.

### 4.2. Direct bound determines post-erasure type

```java
public class InvalidBoundedMethod {
    static <T extends Number> void log(T value) { }

    // Không hợp lệ: log(T) xóa thành log(Number).
    static void log(Number value) { }
}
```

If the first bound is an interface, the erasure of that type variable is the interface:

```java
static <T extends CharSequence> void inspect(T value) { }
// Erasure: inspect(CharSequence).

// static void inspect(CharSequence value) { }
// Nếu khai báo thêm dòng này, hai phương thức trùng erasure.
```

### 4.3. Both using `List<T>` means bounds cannot save it

```java
static <T extends Number> void record(List<T> items) { }

// Không hợp lệ:
static void record(List<String> items) { }
```

When the formal parameter is **`List<T>`**, the erasure of the entire parameterized type is `List`. Therefore, even with `T extends Number`, it does not create a signature `record(List<Number>)` or another variant to distinguish overloads.

## 5. When are two generic overloads still valid?

Erasure **does not forbid every overload with generics**. Two methods can still differ in their **post-erasure parameter types**.

### 5.1. Different raw collection types

```java
import java.util.List;
import java.util.Set;

public class DistinctErasureDemo {
    static void print(List<String> values) {
        System.out.println("List: " + values);
    }

    static void print(Set<String> values) {
        System.out.println("Set: " + values);
    }

    public static void main(String[] args) {
        print(List.of("An", "Bình"));
        print(Set.of("Java", "Generics"));
    }
}
```

The two post-erasure parameters are `List` and `Set` respectively, so both overloads are valid. `List.of` and `Set.of` are from Java 9; if using JDK 8, replace with collections created from `Arrays.asList` and `HashSet`.

### 5.2. First bound differs from the other parameter type

```java
public class ValidBoundedOverload {
    static <T extends Number> String describe(T value) {
        return "Number: " + value;
    }

    static String describe(CharSequence value) {
        return "Text: " + value;
    }

    public static void main(String[] args) {
        System.out.println(describe(42));     // Number: 42
        System.out.println(describe("Hello")); // Text: Hello
    }
}
```

The erasure of the generic overload is `describe(Number)`, while the second overload is `describe(CharSequence)`, so they do not collide. This does not mean every call is automatically unambiguous: for example, `describe(null)` can cause an **ambiguous method call** error because `null` is compatible with both types that have no direct inheritance relationship.

### 5.3. Different parameter lists after erasure

```java
static void export(List<String> names, java.nio.file.Path path) { }
static void export(List<Integer> ids, java.io.OutputStream stream) { }
```

The post-erasure signatures are respectively:

```text
export(List, Path)
export(List, OutputStream)
```

These two methods differ in the second parameter so they **do not collide**. However, adding dummy parameters just to evade errors usually makes confusing APIs; section 9 offers clearer design alternatives.

## 6. Wildcards are also erased from parameter signatures

Wildcards carry great significance at compile time:

- `? extends Number` allows reading elements as `Number` without adding an arbitrary `Number`.
- `? super Integer` allows adding `Integer` while only safely reading as `Object`.
- `?` expresses an unknown element type.

But when one of these wildcards is inside `List<...>`, **the post-erasure parameter type is still `List`**.

```java
// Không hợp lệ: hai phương thức có cùng erasure "transfer(List)".
static void transfer(List<? extends Number> source) { }
static void transfer(List<? super Number> destination) { }
```

The two roles of **read source** and **write destination** are described differently for type safety, yet still are not enough to create overloads with the same name and a single `List` parameter.

Instead of overloading:

```java
static double sumNumbers(List<? extends Number> source) {
    double sum = 0;
    for (Number value : source) {
        sum += value.doubleValue();
    }
    return sum;
}

static void appendNumbers(
        List<? super Number> destination,
        List<? extends Number> source) {
    destination.addAll(source);
}
```

Two method names reflect two real tasks and no longer collide. The snippet in this section requires `import java.util.List;`.

## 7. Inheritance: matching erasure does not mean a valid override

A post-erasure collision can occur **between an inherited method and a method declared in a subclass**, not just between two methods placed in the same class.

Look at an example:

```java
class Parent {
    void consume(List<String> values) { }
}

class Child extends Parent {
    // Không hợp lệ:
    void consume(List<Integer> values) { }
}
```

In source code, `Child`'s method does not override `Parent.consume(List<String>)` because parameter `List<Integer>` differs from `List<String>`. Yet after erasure, both have the form `consume(List)`. Java detects **name clash: same erasure, yet neither overrides the other**.

Points to distinguish:

| Situation | How Java handles it |
| --- | --- |
| Overloading with two distinct post-erasure signatures | Can be valid; still subject to other overloading rules. |
| Two methods with the same erasure in one class without forming a valid declaration | Compilation error. |
| Subclass method **validly overrides** a generic method in the superclass | Allowed; compiler may generate a **bridge method**. |
| Subclass method has the same erasure as an inherited method without **overriding** | *Name clash* error. |

Do not resolve inheritance collisions with casts, raw types, or removing `@Override`: this is a conflict in the **signature relationship**, not an error in statements inside the method body.

## 8. Valid overrides and bridge methods

Java must still preserve polymorphism when a subclass concretizes a superclass's type parameter. To achieve that after erasure, the compiler may generate a **bridge method**.

The following program is **valid**:

```java
public class BridgeMethodDemo {
    static class Holder<T> {
        void set(T value) {
            System.out.println("Base: " + value);
        }
    }

    static class TextHolder extends Holder<String> {
        @Override
        void set(String value) {
            System.out.println("Text: " + value);
        }
    }

    public static void main(String[] args) {
        Holder<String> holder = new TextHolder();
        holder.set("Java"); // Text: Java
    }
}
```

Step-by-step explanation:

1. In source code, `Holder<T>.set(T)` is specialized into an operation accepting `String` when viewed via `Holder<String>`.
2. `TextHolder.set(String)` is a **valid override**; it can be annotated `@Override` for compiler verification.
3. After erasure, the method declared in `Holder` has an `Object` parameter, while the implemented method in `TextHolder` has a `String` parameter.
4. The compiler generates an additional synthetic bridge method with conceptual form `set(Object)` in `TextHolder` to forward polymorphic calls to `set(String)`, with appropriate type checks when needed.

Illustration of a **simplified form of generated code**, not Java code to write manually:

```java
// MÃ GIẢ nhằm giải thích bridge method:
void set(Object value) {
    set((String) value);
}
```

### 8.1. Bridge methods differ from regular overloads

**Bridge methods are compiler-generated**, part of how Java maintains overriding relationships after erasure. Programmers should not manually add a `set(Object)` to `TextHolder`:

```java
class Holder<T> {
    void set(T value) { }
}

class TextHolder extends Holder<String> {
    @Override
    void set(String value) { }

    // Không hợp lệ: xung đột với erasure của set(T) kế thừa.
    void set(Object value) { }
}
```

Declaring `set(Object)` in the subclass causes a name clash: it shares the same erasure as the inherited `set(T)` without being an appropriate override under the generic contract. The fact that a bridge method is generated by the compiler on a valid override **does not allow** manually declaring a same-erasure overload like that.

### 8.2. Reflection can see bridge methods

If runtime inspection is needed, Java Reflection has `Method.isBridge()` and `Method.isSynthetic()`:

```java
import java.lang.reflect.Method;

for (Method method : TextHolder.class.getDeclaredMethods()) {
    if (method.isBridge()) {
        System.out.println(method.getName()
                + " is bridge: " + method.isBridge());
    }
}
```

This snippet illustrates checking for bridge methods after the class is compiled; in ordinary applications you do not need to rely on bridge methods to invoke methods. When using Reflection or mapping frameworks, keep in mind that the compiler may generate such synthetic methods.

## 9. How to fix signature collisions according to intent

There is no single fix for every API. Choose the one that best reflects the **data relationship**.

### Approach 1 — Name methods according to the task

When two processing paths are genuinely different:

```java
static void printNames(List<String> names) {
    names.forEach(System.out::println);
}

static void printIds(List<Integer> ids) {
    ids.forEach(System.out::println);
}
```

`printNames` and `printIds` do not collide in signature. Separate names also express meaning more clearly when reading code.

### Approach 2 — Unify into a single generic method

If the logic is the same for all element types:

```java
static <T> void printAll(List<T> items) {
    for (T item : items) {
        System.out.println(item);
    }
}

printAll(Arrays.asList("An", "Bình"));
printAll(Arrays.asList(10, 20));
```

The compiler infers `T` from the call. There is only **one** method, so there are no two overloads with colliding erasure. In cases where you only read to print, it can be simpler with `List<?>`:

```java
static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

This is an **alternative** to `printAll(List<T>)` above; do not declare both with the same name in one class because they would also have the erasure `printAll(List)`.

### Approach 3 — Turn differing behavior into an argument

If the same operation runs over a list while per-element handling differs, `Consumer` helps pass behavior cleanly:

```java
import java.util.List;
import java.util.function.Consumer;

static <T> void forEachItem(
        List<T> items,
        Consumer<? super T> operation) {
    for (T item : items) {
        operation.accept(item);
    }
}

forEachItem(List.of("An", "Bình"),
        name -> System.out.println("Tên: " + name));
forEachItem(List.of(10, 20),
        id -> System.out.println("Mã: " + id));
```

The API has just one method `forEachItem`, is type-safe, and extensible to many different element types. `Consumer` was added in Java 8; `List.of` in Java 9. Standalone snippets in section 9 require importing `List`, `Arrays`, and appropriate types.

### Approach 4 — Use overloads with genuinely distinct parameters

If two cases genuinely require different input data, you can use parameter types distinguishable after erasure:

```java
static void parse(List<String> lines, java.nio.charset.Charset charset) { }
static void parse(List<Integer> codes, int radix) { }
```

The erasures are `parse(List, Charset)` and `parse(List, int)` respectively, so they are valid. Only use this approach when the extra parameter carries **business meaning**, not adding "dummy parameters" to evade the compiler.

## 10. `Class<T>` does not automatically solve same-type overload collisions

Sometimes you might want to write:

```java
// Không hợp lệ nếu cùng khai báo trong một lớp:
static void load(Class<String> type) { }
static void load(Class<Integer> type) { }
```

Both parameters have erasure `Class`. Passing `String.class` or `Integer.class` at call sites **does not turn `Class<String>` and `Class<Integer>` into two distinct overload signatures**.

If you need to represent a data type via a runtime argument, design **one** generic method:

```java
import java.util.List;

static <T> void validateElements(List<?> elements, Class<T> type) {
    for (Object element : elements) {
        if (!type.isInstance(element)) {
            throw new IllegalArgumentException(
                    "Phần tử không thuộc kiểu " + type.getName());
        }
    }
}

validateElements(List.of("An", "Bình"), String.class);
validateElements(List.of(10, 20), Integer.class);
```

`Class<T>` here is a **type token** containing concrete type information of the element to check. It helps validate each element via `isInstance`; it does not make Java store the type argument `T` inside the `List<?>` object itself. Even when using tokens, **there is only one method `validateElements(List<?>, Class<T>)`**, so no name clash occurs.

## 11. Why doesn't overload resolution "inspect list contents"?

Imagine one method taking `List<String>` and another taking `List<Integer>`. Behavior cannot be reliably decided from actual elements because:

- A list can be **empty**, having no elements at all to inspect.
- A generic collection is checked by the **static types of variables and call expressions**; type arguments are not kept as a separate runtime property on each `ArrayList`.
- Overload selection in Java is fundamentally determined **at compile time**, not at runtime based on element types inside a collection.

```java
List<String> names = new ArrayList<>();
List<Integer> ids = new ArrayList<>();

System.out.println(names.getClass() == ids.getClass()); // true
```

With ordinary `ArrayList`s, both variables reference objects whose runtime class is `ArrayList`, even though they are checked with two different parameterized types in source code. This shows why Java needs to distinguish **compile-time generics** from runtime method dispatch.

However, **do not infer that all information about generics disappears from the .class file**. Some generic declarations still carry `Signature` metadata for Reflection to read via `getGenericParameterTypes()`. Metadata describing *declarations* does not make a `List<String>` object a different runtime class from `List<Integer>`, nor does it make two same-erasure overloads valid.

## 12. Distinguishing "collision after erasure" and "differing only by return type"

These two error kinds are easily lumped together as "signature collision", yet their causes differ.

**Case A — Generics cause parameters to collide after erasure:**

```java
void save(List<String> data) { }
void save(List<Integer> data) { }
// Sai vì cả hai có erasure save(List).
```

**Case B — Differing only in return type:**

```java
List<String> find() { return List.of(); }
List<Integer> find() { return List.of(); }
// Sai vì cùng tên và cùng danh sách tham số rỗng.
// Đổi riêng kiểu trả về không tạo overload trong Java.
```

Case B already violates basic overloading rules, without needing type erasure to explain it. If you see an error in the IDE, check whether it is due to **identical parameters after erasure** or simply **identical source-level signatures**.

### Note on JVM descriptors

At the bytecode level, a JVM *method descriptor* also includes the return type. Yet that **does not change Java source overloading rules**. The compiler may generate bridge methods with necessary descriptors to preserve polymorphism, while programmers still cannot manually overload merely by changing the return type or declaring two methods that suffer a name clash.

## 13. Checklist for diagnosing name clash errors

When the IDE or compiler reports *same erasure*, go step by step:

1. **Check the method name** for matches with other overloads in the same class or inherited methods.
2. **Rewrite parameter types after erasure**: `List<X>` becomes `List`; `Map<K,V>` becomes `Map`; `T` becomes its first bound or `Object`.
3. **Drop generic type arguments when comparing erasures**, including `String`, `Integer`, `? extends T`, and `? super T` inside `List<...>`.
4. **Compare the entire parameter list** after erasure, including order and parameter count. Two identical signatures indicate a name clash.
5. **If inheritance is involved**, determine whether the subclass method is a **valid override** or merely shares erasure with a superclass method.
6. **Choose a fix by functionality**: give different names, write a single generic method, use `List<?>` if reading type-independently, or add genuinely necessary parameters.
7. **Re-read compiler messages** after fixing; do not use casts/raw types to mask issues in method declarations.

### Quick diagnosis table

| Declaration pair | Erased parameter form | Conclusion |
| --- | --- | --- |
| `run(List<String>)` and `run(List<Integer>)` | `run(List)` / `run(List)` | Collision |
| `run(List<?>)` and `run(List<? extends Number>)` | `run(List)` / `run(List)` | Collision |
| `<T> run(T)` and `run(Object)` | `run(Object)` / `run(Object)` | Collision |
| `<T extends Number> run(T)` and `run(Number)` | `run(Number)` / `run(Number)` | Collision |
| `run(List<String>)` and `run(Set<Integer>)` | `run(List)` / `run(Set)` | Valid with respect to erasure alone |
| `run(List<String>, int)` and `run(List<Integer>, long)` | `run(List, int)` / `run(List, long)` | Valid with respect to erasure alone |
| `<T extends Number> run(T)` and `run(CharSequence)` | `run(Number)` / `run(CharSequence)` | Valid with respect to erasure alone; some calls like `run(null)` may be ambiguous |

## 14. Complete example: an API handling multiple data types

Instead of defining two colliding overloads `report(List<String>)` and `report(List<Integer>)`, the program below uses a single generic method and passes a formatting function.

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

public class ErasureSafeApiDemo {
    static <T> void report(
            List<T> values,
            Function<? super T, String> formatter) {
        for (T value : values) {
            System.out.println(formatter.apply(value));
        }
    }

    static void reportNames(List<String> names) {
        report(names, name -> "Tên: " + name);
    }

    static void reportIds(List<Integer> ids) {
        report(ids, id -> "Mã: " + id);
    }

    public static void main(String[] args) {
        reportNames(Arrays.asList("An", "Bình"));
        reportIds(Arrays.asList(10, 20));

        // Cùng một generic method vẫn nhận được loại dữ liệu khác:
        report(Arrays.asList(1.5, 2.5), value -> "Giá: " + value);
    }
}
```

Output:

```text
Tên: An
Tên: Bình
Mã: 10
Mã: 20
Giá: 1.5
Giá: 2.5
```

Save file `ErasureSafeApiDemo.java`, compile, and run with Java 8 or later:

```bash
javac ErasureSafeApiDemo.java
java ErasureSafeApiDemo
```

**Why does this approach avoid erasure collisions?**

- There is only **one** method `report(List<T>, Function<? super T, String>)`; its parameter erasure is `(List, Function)`.
- Two methods have distinct names `reportNames` and `reportIds` so signatures do not collide.
- `Function` keeps the formatting function type-safe; the compiler infers `T` when calling `report`.
- Using `Arrays.asList` and `Function` are both valid in modern Java; no raw types or unchecked casts are needed.

## 15. Self-check questions

**Question 1.** Why can't the two methods `load(List<String>)` and `load(List<Long>)` coexist?

**Answer:** Both parameters have erasure `List`, so the declarations collide in signature after type erasure.

**Question 2.** Why does `static <T extends Number> void show(T)` collide with `static void show(Number)` but not with `static void show(String)`?

**Answer:** The erasure of `T` is `Number`. Therefore, the first pair shares the same erasure `show(Number)`, while `show(String)` has a different parameter type.

**Question 3.** Does replacing `List<String>` with `List<? extends CharSequence>` make the collision error with `List<Integer>` disappear?

**Answer:** No. Both parameterized types still erase to `List`. Moreover, the fact that `Integer` does not satisfy `CharSequence` does not create two separate overloads.

**Question 4.** Why can `TextHolder.set(String)` override `Holder<String>.set(T)` even though the superclass method's erasure is `set(Object)`?

**Answer:** The override relationship is determined by Java's rules for generics at compile time; the compiler emits the necessary bridge method to preserve polymorphism after erasure.

**Question 5.** If two tasks handling `List<String>` and `List<Integer>` are quite similar, how should the API be fixed?

**Answer:** Prefer a shared generic method `<T>` or pass a processing function via `Function` / `Consumer`. If the two business tasks differ, give the methods different names to accurately describe the work.

## 16. Takeaways

1. **Type erasure** turns `List<String>`, `List<Integer>`, `List<?>`, and `List<? extends Number>` all into `List` in post-erasure parameter types.
2. Unbounded `T` erases to `Object`; `T extends Number` erases to `Number`; multiple bounds use the **first bound**.
3. Two overloads with the same name and same post-erasure parameter type list normally **cannot be declared together**; the compiler catches the *name clash* before the program runs.
4. **Changing the return type is not overloading**; that rule is independent of generics.
5. **Valid overriding** of a generic method may require a compiler-generated bridge method; manually declaring a same-erasure overload with an inherited method can cause errors.
6. To fix collisions, prefer **meaningful method names**, **a shared generic method**, or **functional parameters** like `Function`, `Consumer`. Avoid raw types and unchecked casts to mask declaration conflicts.

### Reference documentation

- [Java Language Specification — Type Erasure, Section 4.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6)
- [Java Language Specification — Method Signature, Section 8.4.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.2)
- [Java Language Specification — Requirements in Overriding and Hiding, Section 8.4.8.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3)
- [Oracle Java Tutorials — Effects of Type Erasure and Bridge Methods](https://docs.oracle.com/javase/tutorial/java/generics/bridgeMethods.html)
- [Oracle Java Tutorials — Restrictions on Generics](https://docs.oracle.com/javase/tutorial/java/generics/restrictions.html)
