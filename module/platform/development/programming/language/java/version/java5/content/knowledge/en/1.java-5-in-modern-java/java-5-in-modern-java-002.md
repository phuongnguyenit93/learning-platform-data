# Java Prerequisites Before Learning Java 5 Features

> **Chapter:** Java 5 in Modern Java  
> **Purpose:** Reinforce foundational knowledge to properly understand the features introduced in Java 5 and still used regularly: generics, enums, annotations, the for-each loop, autoboxing/unboxing, varargs, as well as collections and concurrent programming APIs.

Java 5 is an important milestone for the Java language and library. However, to understand *why* generics are safer than manual casting, *why* for-each works with collections, or *why* `synchronized` and `volatile` matter when using `ExecutorService`, learners need a firm grasp of several pre-existing Java mechanisms that remain valuable today.

This lesson uses modern Java coding style and tools. **There is no need to install or program on JDK 5**; you should learn and practice on a modern JDK supported by your project. The focus is on enduring principles, not revisiting outdated APIs or programming habits.

## 1. What Should You Master After This Lesson?

- Distinguish primitive types, reference types, compile-time static types, and runtime actual types; know why type conversion and type checking are needed.
- Understand classes, objects, constructors, encapsulation, `static`, `final`, inheritance, interfaces, method overloading, and method overriding.
- Work with arrays, loops, `Iterator`, and understand the different roles of `List`, `Set`, and `Map`.
- Explain `==`, `equals()`, `hashCode()`, `null`, and immutability at a basic level.
- Read code containing `try`, `catch`, `throw`, `throws` and understand error handling with multiple threads.
- Identify data race conditions (*data race*), know the effect of `synchronized`, the limits of `volatile`, and the preliminary meaning of the *happens-before* relationship.

### Foundational Knowledge Map

| Required knowledge | Prepares for Java 5 topics |
| --- | --- |
| Data types, `Object`, inheritance, casting | Generics, type bounds, wildcards, and type erasure |
| Primitive types and wrapper classes (*wrapper*) | Autoboxing and unboxing |
| Classes, constructors, `static`, `final` | Enums and designing typed constant sets |
| Class/method/field declarations, overriding | Annotations, notably `@Override` |
| Arrays, `for`, `Iterator` | For-each and the `Iterable` interface |
| Parameters, method overloading, arrays | Varargs (`Type... args`) |
| `equals()`, `hashCode()`, collections | `List<E>`, `Set<E>`, `Map<K,V>` |
| Threads, tasks, exceptions, synchronization, shared memory | `Executor`, `Future`, `Lock`, atomics, and the Java Memory Model |

## 2. Knowing How to Read, Compile, and Run a Java Program

A `.java` file contains source code; `javac` compiles source code into bytecode (typically `.class` files); the `java` command launches the program on the JVM. The **JDK** provides development tools such as `javac` and the required runtime. `package` groups class names; `import` lets you use class names from other packages.

Standalone example, saved as `PrerequisiteDemo.java`:

```java
import java.util.Arrays;

public class PrerequisiteDemo {
    private static double average(int total, int count) {
        if (count == 0) {
            throw new IllegalArgumentException("count must be positive");
        }
        return (double) total / count;
    }

    public static void main(String[] args) {
        int[] scores = {7, 8, 9};
        int total = scores[0] + scores[1] + scores[2];
        System.out.println(Arrays.toString(scores)); // [7, 8, 9]
        System.out.println(average(total, scores.length)); // 8.0
    }
}
```

```bash
javac PrerequisiteDemo.java
java PrerequisiteDemo
```

Here, `main` is a `static` method so it can run without creating a `PrerequisiteDemo` object. The `average` method is also `static`; whereas methods representing the behavior of individual objects are usually instance methods. `private` access scope helps hide implementation details inside the class.

**Why is this needed before Java 5?** Enums, annotations, and generic types are all declared within class/interface structures and checked at compile time. You need to distinguish what the compiler checks from what the JVM checks at runtime.

## 3. Primitive Types, Reference Types, and Type Conversion

Java is a statically typed language: every expression has a type that the compiler can check. The two fundamental type groups are:

| Group | Examples | Important point |
| --- | --- | --- |
| Primitive (*primitive*) | `boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, `double` | Stores primitive values; not objects, cannot accept `null` |
| Reference (*reference*) | `String`, `Integer`, custom classes, interfaces, arrays | Variable holds a reference to an object or `null`; multiple variables can point to the same object |

Note: `String` is a reference class, even though string syntax looks like a simple value. Wrappers like `Integer` and `Double` are classes, not primitive types.

### 3.1. Numeric Conversion and Division

```java
int total = 7;
int count = 2;

int truncated = total / count;              // 3: phép chia số nguyên
double average = (double) total / count;   // 3.5
long widened = total;                      // int -> long: widening
// int narrowed = widened;                 // Lỗi biên dịch nếu không ép kiểu
```

Numeric casting can lose data or overflow ranges; a cast should not be treated as a way to "fix" a badly typed design. This knowledge helps understand conversions during method calls, automatic boxing/unboxing, and overload resolution by the compiler.

### 3.2. Reference Types, `null`, and Parameter Passing

Java **always passes parameters by value**. For references, the value copied is the *reference* to the object: the method can mutate that object's state, but reassigning the parameter variable does not change the caller's variable.

```java
static void appendMark(StringBuilder text) {
    text.append("!");
    text = new StringBuilder("khác"); // Không gán lại biến của bên gọi
}

StringBuilder message = new StringBuilder("Java");
appendMark(message);
System.out.println(message); // Java!
```

This snippet illustrates via statements; the method declaration belongs inside a class when actually run.

`null` applies only to reference types. Calling a method through a `null` reference can cause `NullPointerException`. When learning unboxing, especially remember that **wrappers can be `null`, while primitive types cannot**.

### 3.3. `Object`, Polymorphism, and Reference Casting

`Object` is the superclass of every Java class; primitive values are not directly `Object`. A variable declared with a superclass or interface type can refer to a subclass object:

```java
Object value = "Hello";

if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length()); // 5
}
```

The static type of `value` is `Object`, while the actual object is `String`. Casts are checked for validity at runtime when needed; an invalid cast can cause `ClassCastException`. Modern Java has pattern matching syntax for `instanceof` to write this more concisely, but the essence of distinguishing **compile-time type** and **runtime type** remains unchanged.

**Bridge to generics:** if a structure only returns `Object`, the caller often has to cast and risks runtime errors. Generics move many type checks to compile time.

## 4. Classes, Interfaces, Inheritance, and Methods

Master four core concepts:

1. **Encapsulation:** fields are usually `private`; constructors and public methods define valid operations.
2. **Inheritance and interfaces:** `extends` expresses class inheritance; `implements` is a commitment to fulfill an interface's contract. Programming to interfaces helps swap implementations.
3. **Overriding (*override*):** a subclass implements a method with a matching signature conforming to the superclass/interface contract; instance method calls are resolved according to the actual object.
4. **Overloading (*overload*):** multiple methods share the same name but have different parameter lists; the compiler picks the call based on types and conversion rules.

Independently compilable example in `PolymorphismDemo.java`:

```java
interface Priced {
    long priceInCents();
}

final class Ticket implements Priced {
    private final long price;

    Ticket(long price) {
        if (price < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        this.price = price;
    }

    @Override
    public long priceInCents() {
        return price;
    }
}

public class PolymorphismDemo {
    static void printPrice(Priced item) {
        System.out.println(item.priceInCents());
    }

    public static void main(String[] args) {
        Priced item = new Ticket(5000);
        printPrice(item); // 5000
    }
}
```

`Priced` describes what an object **can do**, while `Ticket` provides the implementation. The field `price` is `final`: it is assigned only once during initialization. `final` on a *reference variable* only prevents reassigning the reference, and does not automatically make the referenced object immutable.

`@Override` is an annotation introduced in Java 5 and continues to be a useful practice today: it asks the compiler to verify overriding. We use it here to see its practical meaning; annotation mechanisms will be studied later.

**Bridge:** type parameters and bounded generic types rely on subtype/interface relationships; enums are a special kind of class with predefined instances; varargs relates to method signatures and overloading.

## 5. Arrays, Loops, Iterator, and the Collections Framework

### 5.1. Arrays and Standard Loops

Arrays hold elements of the same type, have a fixed length after creation, and are accessed by indices from `0` to `length - 1`:

```java
int[] points = {4, 6, 8};
int sum = 0;

for (int i = 0; i < points.length; i++) {
    sum += points[i];
}
System.out.println(sum); // 18
```

The for-each loop was added by Java 5 to express the intent of "iterating through every element" more clearly:

```java
for (int point : points) {
    System.out.println(point);
}
```

Arrays have the property of being **covariant**: `String[]` can be assigned to an `Object[]` variable. Storing an element of the wrong type is still blocked by the JVM at runtime:

```java
Object[] values = new String[1];
// values[0] = Integer.valueOf(10); // Ném ArrayStoreException khi chạy
```

This point is important when later comparing with generics subtyping rules: for instance, `List<String>` is **not** a subtype of `List<Object>`.

### 5.2. Collections: Choosing a Structure by Data Requirements

The Collections Framework existed before Java 5, and Java 5 increased its type safety with generics. First, you just need to understand the roles of the interfaces:

| Interface | Common purpose | Characteristics to remember |
| --- | --- | --- |
| `List` | Ordered sequence of elements with positions | Allows duplicates, accessed by index |
| `Set` | Set of non-duplicate elements | Duplicate detection depends on the elements' equality contract |
| `Map` | Key → value mapping | Keys are unique according to the map's equality rules |
| `Queue` | Queue for processing | Element retrieval depends on the contract and implementation |
| `Iterator` | Sequential traversal | `hasNext()` checks, `next()` gets the next element |

For example: `ArrayList` is a common implementation of `List`, `HashSet` of `Set`, `HashMap` of `Map`. Do not assume every `Set` or `Map` preserves insertion order; you must rely on the specific implementation's contract.

To visualize traversing a collection with `Iterator`, read the following example. The `<String>` and `<>` syntax relate respectively to **generics (Java 5)** and the **diamond operator (Java 7)**, which will be explained more deeply in their respective lessons:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class IteratorDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("An");
        names.add("Bình");

        Iterator<String> it = names.iterator();
        while (it.hasNext()) {
            System.out.println(it.next());
        }
    }
}
```

For-each works with **arrays** or objects implementing `Iterable`. `Iterable` provides `iterator()`; meanwhile `Map` is not directly an `Iterable`, so you usually iterate over `entrySet()`, `keySet()`, or `values()`.

**Bridge:** to learn for-each, understand arrays and the concept of iteration; to learn generic collections, understand interface roles, element types, and compile-time type checking.

## 6. Equality, Hash Code, Null, and Immutability

This is very important foundational knowledge for collections and modern Java data modeling.

- For **primitive types**, `==` compares values (noting special rules for floating-point numbers).
- For **reference types**, `==` checks whether two references point to the same object.
- `equals(Object)` describes logical equality defined by the class. If not overridden, `Object.equals()` means comparing the same object identity.
- If you override `equals()`, you normally must also override `hashCode()`. **Two objects equal by `equals()` must have the same hash code**; the converse does not have to hold.

```java
String first = new String("java");
String second = new String("java");

System.out.println(first == second);      // false: hai đối tượng khác nhau
System.out.println(first.equals(second)); // true: cùng nội dung
```

Strings are created via `new String(...)` in the example only to demonstrate the difference between *identity* and *equality*; normally use string literals or existing string values.

`HashMap` and `HashSet` depend on the `equals()` / `hashCode()` contract to look up elements properly. If you use a mutable object as a key and mutate fields involved in equality/hashing while the key is inside the map, lookup operations can give unexpected results. Therefore, prefer immutable keys.

**Immutability (*immutability*)** means an object's observable state does not change after creation. `String` is a familiar example. Using `final` on a reference is not enough to guarantee the entire object is immutable; you must control all fields, nested objects, and returning mutable structures.

When `null` can be received, handle it explicitly rather than relying on the program "rarely" receiving `null`. For example, `"ready".equals(input)` is safe even when `input` is `null`; modern Java libraries also have `Objects.equals(a, b)` to compare two potentially null references.

## 7. Methods, Parameters, and Exceptions

A method has a name, return type, parameter list, and can declare exceptions with `throws`. Distinguish:

| Syntax | Role |
| --- | --- |
| `throw new ...` | Explicitly throws an exception |
| `throws IOException` | Declares the possibility of throwing an exception for the caller to handle or propagate |
| `try` / `catch` | Catches and handles exceptions appropriately |
| `finally` | Runs cleanup work when exiting the `try` block in most situations |

**Checked exceptions** (such as `IOException`, `InterruptedException`) normally must be caught or declared. **Unchecked exceptions** are subclasses of `RuntimeException` (such as `IllegalArgumentException`, `NullPointerException`) or `Error`; the compiler does not force the caller to catch/declare them.

```java
static int parsePositive(String text) {
    int value = Integer.parseInt(text); // Có thể ném NumberFormatException
    if (value <= 0) {
        throw new IllegalArgumentException("Expected a positive integer");
    }
    return value;
}
```

In modern Java, when managing resources such as files or I/O streams, prefer **try-with-resources** (introduced in Java 7) for `AutoCloseable` objects. You do not need to learn this syntax beforehand to understand Java 5, but it is a practice you should use when writing applications today.

Grasp exception-handling principles before learning `Future.get()`: an asynchronous task can fail, and the side retrieving the result must handle that. With `InterruptedException`, you should not silently ignore the interrupt signal. If you catch an interrupt and cannot rethrow it, you typically need to restore the interrupt flag with `Thread.currentThread().interrupt()` and stop the work appropriately.

## 8. Threads, Shared Data, and Basic Synchronization

Java 5's concurrency APIs in `java.util.concurrent` are easier to learn once you understand the problems they solve. A **thread** is an execution flow; multiple threads can access the same object. A **task** is work to be executed, which can be described by `Runnable` (returns no result) or `Callable<V>` (has a result and can throw checked exceptions).

### 8.1. Why Is `count++` Unsafe When Multiple Threads Write Concurrently?

The expression `count++` is an operation that reads the value, computes the new value, and writes it back. Two threads can read the same value and lose an increment. Multiple threads accessing the same variable without proper synchronization can lead to a *data race*.

`synchronized` uses a monitor so only one thread executes the protected region at a time and establishes memory visibility guarantees between matching lock releases and acquisitions:

```java
final class Counter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}

public class SynchronizedDemo {
    public static void main(String[] args) throws InterruptedException {
        Counter counter = new Counter();
        Runnable work = () -> {
            for (int i = 0; i < 10000; i++) {
                counter.increment();
            }
        };

        Thread first = new Thread(work);
        Thread second = new Thread(work);
        first.start();
        second.start();
        first.join();
        second.join();

        System.out.println(counter.get()); // 20000
    }
}
```

Put the snippet above in `SynchronizedDemo.java`. The lambda syntax `() -> ...` appeared in Java 8 and is used only for brevity; what needs to be understood here is that `Runnable` describes the work and two `Thread`s run that work. `join()` lets the `main` thread wait for both threads to finish.

### 8.2. How Does `volatile` Differ From `synchronized`?

- `volatile` provides guarantees about **memory visibility and ordering** for reads/writes of that field; it does **not** make `count++` atomic.
- `synchronized` both protects the critical section with mutual exclusion and creates a memory synchronization relationship between threads using the same monitor.
- `Thread.start()` and `Thread.join()` also carry memory observation ordering guarantees. They do not replace protecting shared data while threads are actively running concurrently.

The concept to remember is **happens-before**: if one operation happens before another according to this relationship, the latter operation has guarantees to observe the results of the former. For example: actions before `Thread.start()` happen-before actions in the started thread; actions in a thread happen-before another thread successfully returning from `join()` on that thread.

Java 5 introduced tools that solve problems at a higher level of abstraction: `Executor` / `ExecutorService` orchestrate tasks, `Future` represents asynchronous results, `Lock` manages explicit locking, and atomic types handle specific atomic operations. These mechanisms remain very useful in modern Java. When learning them, make sure to understand the problems of *race, atomicity, visibility, and ordering* before choosing a tool.

**Do not use `Thread.sleep()` as a way to guarantee another thread has finished**, and do not assume every collection is safe when shared across multiple threads.

## 9. Bridge to Each Java 5 Feature

| Feature to learn | Must understand beforehand | What you should be able to answer while learning |
| --- | --- | --- |
| **Generics** | Reference types, `Object`, interfaces, subtypes, casts | Why does `List<String>` prevent adding elements of the wrong type? Why are generic types different from arrays? |
| **Enum** | Classes, constructors, `static`, `final`, instances | Why are enums suited to representing fixed, type-safe value sets? |
| **Annotation** | Class/method/field declarations, compiler, reflection conceptually | What does `@Override` help check? Do annotations automatically generate runtime behavior? |
| **For-each** | Arrays, `for`, `Iterator` | What contract must an object satisfy to be used in for-each? |
| **Autoboxing / unboxing** | Primitives, wrappers, conversions, `null` | When does automatic conversion occur, and why can unboxing `null` fail? |
| **Varargs** | Methods, parameters, arrays, overloading | Why does `void log(String... values)` accept multiple arguments, and inside the method body `values` is an array? |
| **Generic collections** | `List`, `Set`, `Map`, equality/hashing | Which collection type fits which requirement, and how is type safety maintained? |
| **Executors / Future** | `Runnable`, threads, checked exceptions, task results | How does submitting tasks differ from creating threads directly, and how must results/errors/interrupts be handled? |
| **Locks / atomics / JMM** | Shared data, `synchronized`, `volatile`, happens-before | When is mutual exclusion needed, when are atomic operations needed, and when are visibility guarantees needed? |

## 10. Misconceptions to Clear Up Before Moving On

1. **"Everything in Java is an object."** False: Java has eight primitive types. Wrappers are corresponding classes and behave differently from primitives, especially with `null`.
2. **"Casting changes an object's type."** False: reference casting does not turn an object into another class. It is primarily a way to request a check and view a reference under a compatible type.
3. **"`==` is always the same as `equals()`."** False for reference types. Collections usually require equality by value or key rules.
4. **"`final` means the object is immutable."** Not necessarily. `final` on a reference variable prevents reassigning the reference, and does not automatically lock the object's internal state.
5. **"Arrays and generic collections share the same subtyping rules."** Incorrect; arrays allow covariance and have runtime checks, whereas generic types like `List<String>` are normally invariant with respect to `List<Object>`.
6. **"`volatile` turns `++` into an atomic operation."** False: `volatile` does not provide mutual exclusion or combine multiple operations into a single atomic operation.
7. **"Catching and ignoring `InterruptedException` is fine."** False in most cancellable tasks: you must propagate it or restore the interrupt state and handle stopping appropriately.

## 11. Readiness Self-Check

You have a solid enough foundation to begin the Java 5 features section when you can explain and perform the following yourself:

- [ ] Write a class with a `private` field, a constructor that validates data, an interface, and an overridden method.
- [ ] Explain why an `Object` variable can point to a `String`, yet `length()` cannot be called directly without an appropriate type narrowing.
- [ ] Distinguish `int` and `Integer`; recognize the `null` risk when converting a wrapper to a primitive.
- [ ] Traverse an array with `for`; describe how `Iterator` traverses a collection.
- [ ] Choose `List`, `Set`, or `Map` for basic requirements; explain the relationship between `equals()` and `hashCode()`.
- [ ] Distinguish checked/unchecked exceptions and know when `InterruptedException` must be propagated.
- [ ] Explain why two threads executing `count++` together can produce wrong results, and how `synchronized` fixes it in the example above.

**Recommended next learning order:** generics and generic collections → enums → annotations → for-each → boxing/unboxing → varargs → concurrency utilities (`ExecutorService`, `Future`, locks, atomics) and the Java Memory Model. When reading examples in subsequent lessons, always ask: *at what time are types checked, how is data shared, and what is the API guaranteeing?*

## References

- [Dev.java — Getting to Know the Language](https://dev.java/learn/language/): language fundamentals, OOP, generics, and exceptions.
- [Dev.java — The Collections Framework](https://dev.java/learn/api/collections-and-streams/collections-framework/): interfaces, iteration, and common collections.
- [Java SE API — `Object`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html): official contract of `equals()` and `hashCode()`.
- [Java SE API — `java.util.concurrent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): concurrency utilities and memory consistency guarantees.
- [Java Language Specification, Chapter 17](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): threads, locks, and the Java Memory Model.

> **Scope note:** This lesson only introduces foundational knowledge that remains accurate in modern Java. Details on syntax and limits of each Java 5 feature, as well as choosing specific concurrency APIs, belong to the in-depth lessons that follow.
