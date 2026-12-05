# Bridge Methods in Generic Inheritance and Overriding

> **Chapter:** Type Erasure  
> **Module:** `JAVA_VERSION_JAVA5` — Java 5 fundamentals still used in modern Java.  
> **Focus:** Understand why the compiler creates a **bridge method** when a subclass overrides a generic method, how the bridge preserves polymorphism after type erasure, and the consequences for API design, reflection, and error handling. This lesson only uses knowledge still applicable today; examples using modern Java syntax are noted when necessary.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the relationship between **generics**, **type erasure**, **overriding**, and **dynamic dispatch**.
2. Point out the difference between a generic method's signature in source code and its *method descriptor* at the JVM level after erasure.
3. Analyze why the compiler generates a bridge method, and describe how the bridge forwards to the subclass's actual method.
4. Identify bridge methods via `Method.isBridge()`, `Method.isSynthetic()`, or bytecode info from `javap`.
5. Distinguish overriding from overloading, understand *name clash* errors caused by the same erasure, and avoid accessing generics via raw types.
6. Apply this knowledge to current Java types like `Comparable<T>`, `Comparator<T>`, and application-defined generic interfaces.
7. Know how to read stack traces, inspect with reflection, and design APIs so bridge methods work properly without writing bridges manually.

## 2. Core problem: Java code has generics, the JVM executes by descriptors

Generics were added in Java 5 so the compiler could check type relationships at compile time:

~~~java
class Box<T> {
    private T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }

    void set(T value) {
        this.value = value;
    }
}

Box<String> text = new Box<>("hello");
String value = text.get();
~~~

This is **generic syntax still used today**. The diamond operator `<>` in constructor calls was added in Java 7; the generic mechanism `Box<T>` appeared in Java 5.

Java implements generics primarily via **type erasure**: the compiler checks type parameters and then converts positions containing type variables to their corresponding post-erasure types. For a type variable `T` without an explicit upper bound, the post-erasure type is `Object`.

Approximate interpretation for the members in `Box<T>`:

| Source code before erasure | Post-erasure form in bytecode | Meaning |
|---|---|---|
| `T value` | `Object value` | The field is stored under the erased reference type |
| `Box(T value)` | `Box(Object value)` | Constructor accepts `Object` in the JVM |
| `T get()` | `Object get()` | Return value has type `Object` in the descriptor |
| `void set(T value)` | `void set(Object value)` | Method accepts `Object` in the descriptor |

This is an **explanatory model of erasure**, not new Java code to write manually. The compiler may also insert casts where data is retrieved and store generic info in class file metadata attributes.

For example:

~~~java
Box<String> text = new Box<>("hello");
String value = text.get();
~~~

At the conceptual level, the retrieval call can correspond to receiving `Object` and then checking/casting to `String` to satisfy the expected type. That does not mean the JVM creates a separate `Box<String>` class for each type argument.

**A problem appears with inheritance:** A subclass method like `set(Integer)` can be a valid override of `set(T)` with `T = Integer` under Java rules, yet after erasure the superclass method bears the descriptor `set(Object)`. The JVM needs a mechanism so calls targeting the superclass's descriptor still execute the implementation in the subclass. That is the job of the **bridge method**.

## 3. Basic example: `Node<T>` and `IntegerNode`

Consider a complete Java program:

~~~java
public class BridgeDemo {

    static class Node<T> {
        private T data;

        Node(T data) {
            this.data = data;
        }

        public void setData(T data) {
            this.data = data;
            System.out.println("Node.setData: " + data);
        }

        public T getData() {
            return data;
        }
    }

    static final class IntegerNode extends Node<Integer> {
        IntegerNode(Integer initial) {
            super(initial);
        }

        @Override
        public void setData(Integer data) {
            System.out.println("IntegerNode.setData: " + data);
            super.setData(data);
        }
    }

    public static void main(String[] args) {
        IntegerNode concrete = new IntegerNode(10);

        concrete.setData(20);

        Node<Integer> viaParent = concrete;
        viaParent.setData(30);

        System.out.println(viaParent.getData()); // 30
    }
}
~~~

Observable output:

~~~text
IntegerNode.setData: 20
Node.setData: 20
IntegerNode.setData: 30
Node.setData: 30
30
~~~

Points to note:

- `Node<T>` declares method `setData(T)`.
- `IntegerNode extends Node<Integer>` specializes the superclass's type parameter to `Integer`.
- `setData(Integer)` in `IntegerNode` is a valid **overriding** method; `@Override` helps the compiler check that intent.
- When a `Node<Integer>` reference points to an `IntegerNode` object, the call `viaParent.setData(30)` still runs `IntegerNode`'s overriding method.
- The arguments here are all valid under generics, so there is no reason for a cast error to occur.

The question is: **why does dynamic dispatch still select `IntegerNode.setData(Integer)` when the superclass method is erased to `setData(Object)`?**

## 4. Exact analysis of three signature layers

### 4.1. At the Java source code level

When viewing the superclass through `Node<Integer>`, the compiler understands the method as:

~~~java
void setData(Integer data)
~~~

Therefore, `IntegerNode.setData(Integer)` satisfies the overriding contract. At the source level, `@Override` makes sense and helps catch errors if declared incorrectly.

### 4.2. At the bytecode level after erasure

Approximate descriptor model:

| Location | Method | JVM method descriptor |
|---|---|---|
| `Node<T>` | `void setData(T data)` | `(Ljava/lang/Object;)V` |
| `IntegerNode` written in source | `void setData(Integer data)` | `(Ljava/lang/Integer;)V` |

In JVM notation, `(Ljava/lang/Object;)V` means "accept one `Object` parameter, return `void`"; `(Ljava/lang/Integer;)V` accepts `Integer`, returns `void`.

At the JVM level, these two descriptors are **different**. Without an additional mechanism, a call to the superclass method via descriptor `setData(Object)` would not be routed to the specialized method `setData(Integer)` as required by Java's polymorphism rules.

### 4.3. The compiler generates a bridge method

When compiling `IntegerNode`, a Java compiler like `javac` adds a method close to the following conceptualization:

~~~java
// PSEUDOCODE: phương thức do compiler sinh,
// không phải phương thức có thể tự khai báo chung
// với setData(Integer) trong mã nguồn lớp con.

public void setData(Object value) {
    setData((Integer) value);
}
~~~

This method has a **descriptor matching the superclass method**. It:

1. Receives `Object` at the entry point with the post-erasure signature.
2. Casts the argument to `Integer`.
3. Calls the `setData(Integer)` implementation that the programmer wrote in the subclass.

The corresponding bytecode is marked as **bridge** and usually also **synthetic**, meaning compiler-generated to serve program semantics.

> **Do not manually write a `setData(Object)` method in `IntegerNode`** to mimic a bridge. With superclass `Node<Integer>`, a user-written `setData(Object)` method can cause a *name clash* error due to erasure conflict. Write the overriding method with the proper `Integer` type; the compiler will generate the bridge when needed.

## 5. Execution flow: the bridge preserves polymorphism

Look again at the lines:

~~~java
Node<Integer> viaParent = new IntegerNode(10);
viaParent.setData(30);
~~~

Illustrative diagram:

~~~mermaid
flowchart TD
    A["Mã nguồn: viaParent.setData(30)"]
    B["Compiler kiểm tra kiểu: Node<Integer> nhận Integer"]
    C["Bytecode gọi setData(Object) của Node (sau erasure)"]
    D["Dynamic dispatch đến bridge setData(Object) của IntegerNode"]
    E["Bridge ép Object sang Integer"]
    F["Chạy IntegerNode.setData(Integer)"]
    G["Trong ví dụ: gọi super.setData(Integer), cập nhật data"]

    A --> B --> C --> D --> E --> F --> G
~~~

The three components have distinct roles:

- **Generics:** the compiler knows on the source side that `Node<Integer>` only accepts values compatible with `Integer`.
- **Erasure:** the descriptor the JVM uses for `Node.setData` is the form accepting `Object`.
- **Bridge:** connects the post-erasure descriptor to the subclass's specialized implementation, preserving overriding and dynamic dispatch.

The call `concrete.setData(20)` may be compiled directly to the method accepting `Integer`. Regardless of which call path is taken, the observable source behavior must still be `IntegerNode`'s overriding method.

**Remember:** A bridge method is not "a new kind of overload that the author actively defines". It is a **compiler-generated implementation detail** aimed at fulfilling the language contract.

## 6. Why can `ClassCastException` appear via raw types?

The normal execution path via generics keeps types accurate. Risk comes from code that bypasses or breaks type checking, typically **raw types**:

~~~java
Node<Integer> typed = new IntegerNode(1);

// Ví dụ chỉ để minh họa rủi ro; không dùng raw type trong mã mới.
Node raw = typed;       // Dùng raw type.
raw.setData("wrong");   // Cảnh báo unchecked khi biên dịch.
~~~

Step-by-step analysis:

1. `raw` has raw type `Node`, so the compiler treats `setData` under its erased form accepting `Object` and emits a warning on the call.
2. The string `"wrong"` has type `String`, which is still an `Object`, so the call can compile.
3. At runtime, the actual object is `IntegerNode`; dynamic dispatch finds the subclass's bridge `setData(Object)`.
4. The bridge performs the cast `(Integer) value`.
5. `String` cannot be cast to `Integer`, so `ClassCastException` is thrown **before running the body of `IntegerNode.setData(Integer)`**.

This is an error of **a wrong-typed value passed via a raw type**, not a bug in the bridge method. The bridge merely enforces the necessary type check to protect the overriding implementation.

If a typed reference is kept:

~~~java
Node<Integer> typed = new IntegerNode(1);
typed.setData(2);       // Hợp lệ.
// typed.setData("wrong"); // Lỗi biên dịch, không chạy tới bridge.
~~~

The compiler catches the mistake right at compile time. Therefore, avoid raw types and unchecked casts unless there is a specially controlled compatibility reason.

## 7. Bridge methods in generic interfaces

The mechanism does not only apply to superclasses. It is also very common with **generic interfaces**:

~~~java
interface Transformer<T> {
    T transform(T input);
}

final class StringTransformer implements Transformer<String> {
    @Override
    public String transform(String input) {
        return input.trim();
    }
}

public class TransformerDemo {
    public static void main(String[] args) {
        Transformer<String> transformer = new StringTransformer();
        System.out.println(transformer.transform("  Java  ")); // Java
    }
}
~~~

At the logical level:

| Method | JVM Descriptor |
|---|---|
| `Transformer<T>.transform(T)` after erasure | `(Ljava/lang/Object;)Ljava/lang/Object;` |
| `StringTransformer.transform(String)` written by author | `(Ljava/lang/String;)Ljava/lang/String;` |
| Bridge in `StringTransformer` | `(Ljava/lang/Object;)Ljava/lang/Object;` |

The bridge behaves equivalently to:

~~~java
// Pseudocode cho bridge do compiler sinh.
public Object transform(Object input) {
    return transform((String) input);
}
~~~

Here there are **two differences** compared to the interface descriptor: the parameter type and the return type. The bridge handles the input by casting and returns the `String` result in a position represented by the JVM as `Object` (completely valid because `String` is a subtype of `Object`).

Programmers do not need to know about the bridge to use `Transformer<String>`. It only becomes noticeable when reading bytecode, using reflection, or analyzing runtime errors.

## 8. Bridges can also appear when only the return type changes

A generic interface has a zero-argument method:

~~~java
interface ResultSource<T> {
    T get();
}

final class NameSource implements ResultSource<String> {
    @Override
    public String get() {
        return "Minh";
    }
}
~~~

After erasure:

- `ResultSource<T>.get()` has descriptor `()Ljava/lang/Object;`.
- `NameSource.get()` actually has descriptor `()Ljava/lang/String;`.
- The compiler can generate a bridge `Object get()` to forward calls under the interface contract to `String get()`.

Pseudocode:

~~~java
// Pseudocode: do compiler sinh, không viết trong lớp.
public Object get() {
    return get(); // Gọi phiên bản có descriptor trả String.
}
~~~

This pseudocode only makes sense at the **JVM level**, where descriptors include the return type. Java source does not allow an author to declare two methods differing only in **return type**. Compiler-generated bytecode can distinguish them by descriptor.

### 8.1. Covariant returns also involve bridges, even without generics

Java allows a subclass to override a method with a **narrower** return type (covariant return):

~~~java
class Animal {
    Animal copy() {
        return new Animal();
    }
}

final class Dog extends Animal {
    @Override
    Dog copy() {
        return new Dog();
    }
}
~~~

`Animal.copy()` returns `Animal` while `Dog.copy()` returns `Dog`. Java accepts this because `Dog` is a subtype of `Animal`. The compiler may generate a bridge carrying the descriptor returning `Animal` so calls under the superclass contract continue to work.

Points to distinguish:

- **Generics-related bridges** typically arise when specialization of a type parameter changes the descriptor after erasure.
- **Covariant-return-related bridges** can arise even when generics are not used.
- Both aim to preserve proper overriding/dynamic dispatch semantics against the descriptors the JVM uses.

Do not conclude that **every** generic method or **every** override generates a bridge.

## 9. Does every generic method override need a bridge?

**No.** A bridge is only needed when the source overriding contract and actual post-erasure descriptors require an intermediary method.

Example of a subclass continuing to keep the same type parameter:

~~~java
class Parent<T> {
    public void accept(T value) {
        System.out.println(value);
    }
}

class Child<T> extends Parent<T> {
    @Override
    public void accept(T value) {
        System.out.println("Child: " + value);
    }
}
~~~

Both `accept(T)` methods have the same erased form `accept(Object)` when `T` has no upper bound, so **no bridge is needed merely because the method has generics**.

Another example: a method declaring its own type variable, when overridden while keeping the same post-erasure signature:

~~~java
class GenericParent {
    public <T> T identity(T value) {
        return value;
    }
}

class GenericChild extends GenericParent {
    @Override
    public <T> T identity(T value) {
        return value;
    }
}
~~~

`identity(T)` in both classes has descriptor `(Object)Object` after erasure. No bridge is needed to convert `Object` to a specialized subtype.

### 9.1. Comparison table

| Situation | Valid override? | Is a bridge needed in the illustrated case? |
|---|---|---|
| `Node<T>.setData(T)` → `IntegerNode.setData(Integer)` | Yes | Yes, due to `Object` → `Integer` on the parameter |
| `Transformer<T>.transform(T)` → `transform(String)` | Yes | Yes, due to parameter and return types |
| `ResultSource<T>.get()` → `get(): String` | Yes | Yes, due to return type |
| `Animal.copy(): Animal` → `Dog.copy(): Dog` | Yes | A bridge may be needed to preserve dispatch with covariant return |
| `Parent<T>.accept(T)` → `Child<T>.accept(T)` | Yes | Not needed if descriptors already match |
| `GenericParent.<T>identity(T)` → same generic signature in subclass | Yes | Not needed if descriptors already match |

These are illustrative examples of how `javac` works. Other compilers may organize bytecode details differently as long as they still guarantee the Java contract.

## 10. Upper bounds affect the type used upon erasure

A type variable without an explicit bound erases to `Object`. If bounded, the erasure of a type variable normally takes the **first bound** according to Java rules.

~~~java
interface Validator<T extends Number> {
    boolean isValid(T value);
}

final class IntegerValidator implements Validator<Integer> {
    @Override
    public boolean isValid(Integer value) {
        return value >= 0;
    }
}
~~~

At the JVM level:

~~~text
Validator<T extends Number>.isValid(T)
    -> isValid(Number): boolean

IntegerValidator.isValid(Integer)
    -> isValid(Integer): boolean

Bridge do compiler sinh:
    -> isValid(Number): boolean
       ép Number thành Integer
       rồi gọi isValid(Integer)
~~~

Bridge model example:

~~~java
// Pseudocode do compiler sinh.
public boolean isValid(Number value) {
    return isValid((Integer) value);
}
~~~

Here the compiler does not use `Object` for the post-erasure interface method because `T` has bound `extends Number`.

With intersection bounds:

~~~java
<T extends Number & Comparable<T>>
~~~

the erasure of `T` is based on the first bound `Number`. Other constraints are still checked at compile time but do not cause the JVM to create a new runtime type that is "Number and Comparable at the same time".

**Purpose of learning bounds in this lesson:** recognize why a bridge takes `Number` instead of `Object`. Writing proper bounds is also important for type safety and public APIs, without needing to manually interfere with bridges.

## 11. Observing bridges with reflection

The Java Reflection API lets you tell whether a `Method` is a bridge using `Method.isBridge()`. You can directly use the `IntegerNode` class from the `BridgeDemo` example:

~~~java
import java.lang.reflect.Method;

public class InspectBridge {
    static class Node<T> {
        public void setData(T value) {
            // Cài đặt cơ sở.
        }
    }

    static class IntegerNode extends Node<Integer> {
        @Override
        public void setData(Integer value) {
            // Cài đặt chuyên biệt.
        }
    }

    public static void main(String[] args) {
        for (Method method : IntegerNode.class.getDeclaredMethods()) {
            if (method.getName().equals("setData")) {
                System.out.printf(
                        "%s | bridge=%s | synthetic=%s%n",
                        method.toGenericString(),
                        method.isBridge(),
                        method.isSynthetic()
                );
            }
        }
    }
}
~~~

Typical output (order may vary):

~~~text
public void InspectBridge$IntegerNode.setData(java.lang.Integer) | bridge=false | synthetic=false
public void InspectBridge$IntegerNode.setData(java.lang.Object) | bridge=true | synthetic=true
~~~

The typed method `setData(Integer)` was written by the programmer. The method `setData(Object)` was generated by the compiler to bridge calls after erasure.

### 11.1. How does `isBridge()` differ from `isSynthetic()`?

- `isBridge()`: indicates the method is marked **bridge** in the class file.
- `isSynthetic()`: indicates the method is marked **synthetic**, meaning it does not correspond directly to a normal declaration in source code.
- Bridges generated by `javac` in this situation usually have **both** flags.
- **Not every synthetic method is a bridge.** The compiler can generate synthetic members for other purposes.

If writing a tool scanning for "user-declared business methods", you may need to skip bridges to avoid duplicate processing. However, a reflection-based framework might need to **identify and map** a bridge back to the original method rather than mechanically discarding all bridges, especially when considering annotations, proxies, or override rules.

### 11.2. Notes when reading reflection results

`getDeclaredMethods()` can return compiler-generated methods as well. The order of methods in the returned array is **not guaranteed**; do not write tests depending on element positions.

When inspecting generic metadata:

- Generic methods in a superclass/interface may contain *generic signature metadata* for reflection to read type parameters.
- Bridges usually display signatures using erased types, such as `Object` or `Number`.
- You cannot call `getClass()` on a `Node<Integer>` object to ask the JVM to identify a specialized runtime class `Node<Integer>`; normal generic instantiations share the runtime class.

If you encounter two methods with the same name in reflection, check `isBridge()`, `isSynthetic()`, parameters, and return types before concluding the source code has two author-declared methods.

## 12. Observing bytecode with `javap`

When debugging is needed, a useful standard tool is `javap` bundled with the JDK. For example, after compiling `InspectBridge.java`, you can view the subclass bytecode:

~~~text
javap -c -p -v 'InspectBridge$IntegerNode'
~~~

**Note:** quotes around nested class names prevent the shell from interpreting the `$` character. Quoting paths/class names may differ between PowerShell, bash, and other environments; on Windows you may simply pass the proper class name to `javap`.

The output is longer than this illustration; the points to look for are:

~~~text
public void setData(java.lang.Integer);
  descriptor: (Ljava/lang/Integer;)V

public void setData(java.lang.Object);
  descriptor: (Ljava/lang/Object;)V
  flags: ACC_PUBLIC, ACC_BRIDGE, ACC_SYNTHETIC
  ...
  checkcast java/lang/Integer
  ...
  invokevirtual ...setData:(Ljava/lang/Integer;)V
~~~

Meaning:

- `ACC_BRIDGE`: the method acts as a bridge.
- `ACC_SYNTHETIC`: the method was automatically generated.
- `checkcast`: checks/casts the parameter from `Object` to `Integer`.
- `invokevirtual`: forwards to the specifically typed overriding method.

This is **abbreviated output for learning**, not a verbatim copy of a specific class file. Constant pool indices, offsets, and some instructions may vary by compiler/version; compare **descriptors and method flags** rather than relying on exact formatting.

## 13. Overriding, overloading, and *name clash* errors

### 13.1. Overriding is a polymorphic contract

When a subclass inherits from a generic class or implements a generic interface, the compiler applies Java's method overriding rules after substituting type parameters according to the supertype.

~~~java
interface Handler<T> {
    void handle(T value);
}

final class StringHandler implements Handler<String> {
    @Override
    public void handle(String value) {
        System.out.println(value);
    }
}
~~~

`handle(String)` is the method **fulfilling the `Handler<String>` interface contract**. Bridge `handle(Object)` is created by the compiler if needed. In modern application code, using `@Override` is a good habit: if parameters or method name are written wrong, the compiler will report an error.

### 13.2. Overloading does not replace overriding

Suppose we write:

~~~java
interface Handler<T> {
    void handle(T value);
}

class BrokenHandler implements Handler<String> {
    // Sai: không triển khai handle(String) theo hợp đồng Handler<String>.
    // public void handle(CharSequence value) { }
}
~~~

With only `handle(CharSequence)`, class `BrokenHandler` does not fulfill the `Handler<String>` contract; the compiler requires a proper implementation. A method taking `CharSequence`, even though `String` is a subtype of `CharSequence`, does not automatically become an override of `handle(String)`.

**Note:** the example above intentionally comments out the wrong method; the `BrokenHandler` declaration still will not compile if `implements Handler<String>` is kept. This is a **compile-error example**, not runnable code.

### 13.3. Same erasure without overriding: *name clash* error

Example:

~~~java
class Base<T> {
    public void accept(T value) {
    }
}

class BadChild extends Base<String> {
    // KHÔNG HỢP LỆ:
    // public void accept(Object value) { }
}
~~~

If `BadChild.accept(Object)` is uncommented, the compiler may report an error like:

~~~text
name clash: accept(Object) in BadChild and accept(String) in Base
have the same erasure, yet neither overrides the other
~~~

Why?

- Viewed from `Base<String>`, the inherited method expects `accept(String)`.
- `accept(Object)` written by the programmer is not a valid override of that expected method.
- After erasure, both have the form accepting `Object`; the JVM cannot distinguish two behaviors according to the author's intent under the same descriptor.
- The compiler rejects it rather than arbitrarily treating this incorrect method as a bridge.

Correct way:

~~~java
class GoodChild extends Base<String> {
    @Override
    public void accept(String value) {
        System.out.println(value);
    }
}
~~~

The compiler will automatically generate the bridge method when necessary.

### 13.4. Cannot overload solely by different generic arguments

~~~java
import java.util.List;

class Example {
    // Không thể khai báo đồng thời hai phương thức dưới đây:
    //
    // void print(List<String> values) { }
    // void print(List<Integer> values) { }
}
~~~

Both overloads are erased to `print(List)`, leading to a signature collision at runtime. This is an **erasure-induced name clash** problem, not a case the compiler can solve with a bridge. If behaviors differ, choose different method names or design an API with a shared generic contract.

## 14. Bridges in Java APIs used every day

### 14.1. `Comparable<T>`

`Comparable<T>` is used to express the natural ordering of a type. A class implementing `Comparable<Task>` normally writes `compareTo(Task)`, whereas the generic signature `Comparable<T>.compareTo(T)` accepts `Object` after erasure.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class Task implements Comparable<Task> {
    private final String id;
    private final int priority;

    Task(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }

    @Override
    public int compareTo(Task other) {
        return Integer.compare(priority, other.priority);
    }

    @Override
    public String toString() {
        return id + ":" + priority;
    }

    static void demo() {
        List<Task> tasks = new ArrayList<>();
        tasks.add(new Task("B", 2));
        tasks.add(new Task("A", 1));

        Collections.sort(tasks);
        System.out.println(tasks); // [A:1, B:2]
    }
}
~~~

`Integer.compare` was added in Java 7; generics, `Comparable<T>`, and the bridge mechanism remain Java 5 foundations used in modern code.

In principle, the compiler can generate a bridge `compareTo(Object)` to forward calls on the `Comparable` interface to `compareTo(Task)`. Application code only needs to write **`compareTo(Task)`** and maintain a consistent comparison contract, such as transitivity and returning results with the proper sign.

### 14.2. `Comparator<T>`

A class implementing `Comparator<String>` can also lead to a bridge because `compare(String, String)` is specialized relative to the post-erasure descriptor `compare(Object, Object)`:

~~~java
import java.util.Comparator;

final class StringLengthComparator implements Comparator<String> {
    @Override
    public int compare(String left, String right) {
        return Integer.compare(left.length(), right.length());
    }
}
~~~

In modern Java, that small class can be replaced with a lambda:

~~~java
Comparator<String> byLength =
        (left, right) -> Integer.compare(left.length(), right.length());
~~~

Lambdas were introduced in Java 8. They do not change the meaning of `Comparator<String>` or type erasure rules: generic APIs are still type-checked and run under the corresponding JVM contract.

### 14.3. Custom interfaces for business logic

~~~java
interface Serializer<T> {
    byte[] serialize(T value);
}

final class TextSerializer implements Serializer<String> {
    @Override
    public byte[] serialize(String value) {
        return value.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}
~~~

The interface's `serialize(T)` method after erasure has a descriptor accepting `Object`. The subclass's `serialize(String)` method accepts `String`. The compiler creates the appropriate bridge so calls through `Serializer<String>` still reach `TextSerializer.serialize(String)`.

`StandardCharsets.UTF_8` has been available since Java 7. It is a common character encoding API today; `getBytes(Charset)` and generic constraints do not depend on the programmer manipulating bridges directly.

## 15. Type erasure and binary compatibility

An important motivation for erasure was supporting **compatibility between existing Java code and code parameterized with generics**. Legacy collection APIs like `List` and `Map` could add type parameters while keeping many runtime descriptors compatible with prior call sites.

However, when specializing generics in a subclass, override behavior must be preserved:

~~~text
Nguồn Java:
    class Parent<T> { void put(T value) }
    class Child extends Parent<String> { void put(String value) }

Sau erasure:
    Parent.put(Object)
    Child.put(String)

Compiler tạo bridge:
    Child.put(Object) -> Child.put(String)
~~~

Calls matching the superclass method's descriptor are still dispatched to the subclass. This is precisely the bridge's role in maintaining **source polymorphism** across the boundaries of the JVM and erasure.

Do not overgeneralize that type erasure guarantees **every** API change is binary compatible. If you remove or rename a method, change descriptors incompatibly, alter the hierarchy in a way that breaks contracts, or change behavior, already-compiled programs may still need recompilation or encounter linkage errors. Bridges only solve the subset of situations where the compiler can generate a valid forwarding stub.

## 16. How do bridge methods affect reflection and frameworks?

Frameworks using reflection to find methods, annotations, handlers, endpoints, data converters, or proxy rules may encounter bridge methods.

Suppose a tool lists methods of `TextSerializer`:

~~~java
import java.lang.reflect.Method;

for (Method method : TextSerializer.class.getDeclaredMethods()) {
    if (!method.isBridge()) {
        System.out.println("Source-level method: " + method.getName());
    }
}
~~~

If the goal is to list methods declared by the programmer, bridges can be excluded from the list. However, a framework that genuinely **processes overrides** may need to identify the bridge corresponding to the typed method to pick the right metadata and invocation behavior.

Practical notes:

1. **Do not assume method count equals the number of declarations in source.** Reflection may additionally return bridges.
2. **Do not depend on the order of `getDeclaredMethods()`.** Ordering is not guaranteed.
3. **Distinguish bridges from other synthetic methods.** `isSynthetic()` being true does not necessarily mean `isBridge()` is true.
4. **Match logical methods, not just names.** Compare name, parameters, return type, superclass/interface, and `isBridge()` when needed.
5. **Handle annotations deliberately.** Do not assume every compiler and every framework represents or copies annotations between a typed method and a bridge in the same way. When writing reflection libraries, inspect the exact source method and how the framework maps bridges.
6. **Do not call bridges manually to replace typed APIs.** Normal calls through declared types/interfaces help the compiler protect contracts better.

This remains practical knowledge in modern Java systems using serialization, dependency injection, proxies, ORMs, web frameworks, or annotation-processing libraries.

## 17. What to check when encountering a bridge-related runtime error?

A stack trace may display `ClassCastException` inside a compiler-generated method of the subclass, making the reader think the program called a method that does not exist in source.

Example:

~~~java
interface Converter<T> {
    T convert(T value);
}

final class IntegerConverter implements Converter<Integer> {
    @Override
    public Integer convert(Integer value) {
        return value + 1;
    }
}

class UseConverter {
    @SuppressWarnings({"rawtypes", "unchecked"})
    static void unsafeCall() {
        Converter raw = new IntegerConverter();
        raw.convert("not an integer"); // Lỗi runtime từ bridge cast.
    }
}
~~~

`@SuppressWarnings` in the example only demonstrates that a program **can deliberately ignore warnings**; it **does not** make the operation safe. In real code, avoid this style of invocation.

An appropriate diagnostic sequence:

1. **Check the actual type of the object.** Which object is being called? Which generic interface/superclass does it implement?
2. **Check the reference type at the call site.** Is there a raw type, unchecked cast, overly broad generic declaration, or reflection?
3. **Compare parameter types.** The superclass method after erasure takes `Object`/`Number`, but what type does the subclass implementation actually require?
4. **Inspect method flags if needed.** Use `Method.isBridge()` or `javap` to confirm the failing method is compiler-generated.
5. **Fix the error at the source.** Restore generic contracts and properly typed data; do not delete bridges or add an `Object` overload to mask the error.
6. **Keep tests focused on typed APIs.** If supporting raw/legacy code integration is required, place a clear conversion boundary and validate types before calling business core logic.

In many applications, programmers do not need to notice bridges. This knowledge becomes important when analyzing bytecode, reflection, binary compatibility, or errors caused by data violating generic contracts.

## 18. Common misconceptions

| Misconception | Fact |
|---|---|
| "Generics are erased so generic overriding cannot work." | The compiler creates bridges when descriptors differ to keep dynamic dispatch working properly. |
| "Bridge methods are methods you have to write yourself." | Usually `javac` generates them automatically; the author only writes the properly typed override. |
| "Bridges only appear with `List` or collections." | They appear with any generic class/interface and also some overrides returning covariant types. |
| "Every generic method has a bridge." | Only when there is a need to preserve the corresponding override/descriptor contract. |
| "A bridge is an overload written by the author." | It is a compiler-generated method, usually marked `ACC_BRIDGE`/`ACC_SYNTHETIC`. |
| "If a bridge throws `ClassCastException`, the compiler has a bug." | Usually caused by raw types, data breaking contracts, or unsafe operations; the cast protects the typed implementation. |
| "`getDeclaredMethods()` only returns methods present in source." | It may include compiler-generated bridge/synthetic methods. |
| "`@Override` doesn't matter because the bridge will automatically find the right method." | `@Override` helps the compiler catch mistakes when intending to write an override but declaring it wrong. |
| "`isSynthetic()` and `isBridge()` are synonymous." | Bridges are usually synthetic, but synthetic also covers methods generated by the compiler for other reasons. |
| "You can resolve a name clash with an `Object` overload." | Certain conflicting overloads after erasure are rejected by the compiler; the design/signature must be fixed. |
| "Generics always know exact `T` at runtime." | Type erasure removes much runtime type info; the compiler and metadata carry most of the contract. |

## 19. Comprehensive example: from generic interface to bridge and reflection

The following example combines generic implementation, calling via a typed interface, comparing with raw types, and inspecting bridges:

~~~java
import java.lang.reflect.Method;

public class BridgeWalkthrough {

    interface Formatter<T> {
        String format(T value);
    }

    static final class PriceFormatter implements Formatter<Integer> {
        @Override
        public String format(Integer value) {
            return "Giá: " + value;
        }
    }

    public static void main(String[] args) {
        Formatter<Integer> typed = new PriceFormatter();

        // Lời gọi an toàn. Type checking áp dụng ở nơi gọi.
        String price = typed.format(120);
        System.out.println(price); // Giá: 120

        // Có thể quan sát hai method cùng tên trong class:
        for (Method method : PriceFormatter.class.getDeclaredMethods()) {
            if (method.getName().equals("format")) {
                System.out.printf(
                        "%s, bridge=%s, synthetic=%s%n",
                        method.toGenericString(),
                        method.isBridge(),
                        method.isSynthetic()
                );
            }
        }

        // Thử riêng để thấy hậu quả của raw type:
        try {
            runUnsafeExample(typed);
        } catch (ClassCastException exception) {
            System.out.println("Raw call đã truyền sai kiểu");
        }
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private static void runUnsafeExample(Formatter<Integer> typed) {
        Formatter raw = typed;
        raw.format("wrong"); // Bridge ép String sang Integer -> lỗi.
    }
}
~~~

In `Formatter<T>`, `format(T)` after erasure has a descriptor taking `Object` and returning `String`. In `PriceFormatter`, the author-written method takes `Integer` and returns `String`. The compiler needs a bridge taking `Object`, casting to `Integer`, and calling `format(Integer)`. The return type on both methods is `String`, so the difference here lies in the **parameter type**.

What can be observed when running:

- The typed call prints `Giá: 120`.
- Reflection finds both the author-declared method and the bridge (order is not fixed).
- The raw call intentionally passing an incompatible `String` is blocked by the bridge with `ClassCastException`.
- The system works normally when using properly typed generic APIs; no manual bridge writing is needed.

This is a direct application of Java 5 knowledge in modern Java: **the same generic class** can participate in polymorphic APIs, be checked by the compiler at source, and still have a JVM-compatible runtime entry point.

## 20. Practice exercises

### Exercise 1 — Identify bridges in inheritance

Given the code snippet:

~~~java
class Store<T> {
    public void save(T item) {
        System.out.println(item);
    }
}

final class StringStore extends Store<String> {
    @Override
    public void save(String item) {
        System.out.println("StringStore: " + item);
    }
}
~~~

Do the following:

1. Write the descriptor of `Store.save(T)` after erasure.
2. Write the descriptor of `StringStore.save(String)`.
3. Predict the bridge the compiler needs to generate.
4. Explain the call flow if using `Store<String> store = new StringStore(); store.save("A");`.
5. State what can happen if the reference is cast to raw `Store` and an `Integer` is passed.

### Exercise 2 — Return type and bridge

Given interface:

~~~java
interface Provider<T> {
    T provide();
}

final class MessageProvider implements Provider<String> {
    @Override
    public String provide() {
        return "ok";
    }
}
~~~

Identify the bridge of `provide`, point out the descriptors of both versions in the class file, and explain why Java source does not allow writing `String provide()` and `Object provide()` simultaneously by hand.

### Exercise 3 — Upper bound

Write `Validator<T extends Number>` with method `boolean valid(T input)` and class `PositiveIntegerValidator implements Validator<Integer>`. Predict the bridge's parameter type: `Object`, `Number`, or `Integer`? Explain based on bound erasure.

### Exercise 4 — Diagnose *name clash*

Given:

~~~java
class GenericBase<T> {
    void accept(T value) { }
}

class StringChild extends GenericBase<String> {
    // void accept(Object value) { }
}
~~~

Why does uncommenting the subclass method cause a compilation error? Fix it into a proper override using `@Override`, without unchecked casts.

### Exercise 5 — Reflection

Write a program iterating through `getDeclaredMethods()` of `StringChild` after fixing it. Print `toGenericString()`, `isBridge()`, and `isSynthetic()`. Compare the author-declared method and the compiler-generated method. Do not assume the order of returned methods.

### Exercise 6 — Find a case needing no bridge

Write class `GenericChild<T> extends GenericBase<T>` and override `accept(T)`. Explain why both classes' methods can share the same post-erasure descriptor and the compiler does not need to create a second `accept(Object)` bridge.

### Exercise 7 — Relation to standard APIs

Create `Task implements Comparable<Task>` and method `compareTo(Task)`. Use `Collections.sort` to sort `List<Task>`. Then check via reflection whether `Task` has a compiler-generated `compareTo(Object)` method. Explain its role.

## 21. Self-check

1. What type does type erasure convert an unbounded `T` into?
2. When `T extends Number`, what type does erasure of `T` typically use?
3. Why does `Node<Integer>.setData(Integer)` in source code correspond to a descriptor accepting `Object` in the `Node<T>` definition?
4. Which Java semantics does the compiler create bridges to preserve?
5. How does a bridge method differ from an author-written overload?
6. How does `Method.isBridge()` help in reflection tools?
7. Why can calling a generic API via a raw type cause `ClassCastException` inside a bridge?
8. Does every subclass overriding a generic method need a bridge?
9. How are covariant returns related to bridge methods?
10. Why can't two overloads `print(List<String>)` and `print(List<Integer>)` coexist?
11. Should you manually declare bridges or depend on the order of `getDeclaredMethods()` when building frameworks?
12. When debugging a bridge method, where should you check the type contract first?

## 22. Takeaways

**Bridge methods are the piece that helps Java maintain polymorphism after type erasure.** A subclass can override a generic method with concrete types in source, yet the JVM still needs to see a descriptor compatible with the supertype's method. The compiler creates a **bridge** method to accept calls matching the erased descriptor, perform necessary casts, and forward to the specialized method.

Three points to keep together when reading Java code:

1. **Generics check contracts at compile time.** Type arguments prevent mistyped data from entering the API.
2. **Type erasure shapes descriptors at runtime.** Type variables are normally erased to `Object` or the first bound; the JVM does not create a new class for each `T`.
3. **Bridge methods preserve overriding and dynamic dispatch.** They are compiler-generated, visible via reflection/bytecode, and sometimes catch mistyped values passed from raw types with `ClassCastException`.

For modern application code, write `@Override` accurately, use generics instead of raw types, and let the compiler manage bridges. For framework, reflection, or bytecode work, understanding bridges helps distinguish source methods from synthetic methods, diagnose errors by root cause, and maintain API contracts when inheriting from generic types.
