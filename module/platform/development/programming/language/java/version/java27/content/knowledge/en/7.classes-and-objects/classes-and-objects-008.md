# Nested Classes, Local Classes, and Anonymous Classes in Java 27

In the **Classes and Objects** chapter, a common question arises: when a type serves only a single class or method, is it really necessary to declare it as a separate package-level class? Java allows defining a class inside another class or directly inside a block of statements. Doing so lets you place a type close to where it is used, restrict its access scope, and organize code around component relationships.

In Java 27, the primary forms are **static nested classes**, **non-static member classes (inner member classes)**, **local classes**, and **anonymous classes**. They differ in name, declaration site, access scope, association with an enclosing object, and instantiation syntax.

This article focuses on rules still applicable in Java 27. Some older guides state that inner classes cannot declare `static` members; that restriction changed in Java 16. When looking things up, cross-check against the **current Java Language Specification (JLS)** rather than relying on articles written specifically for Java 8.

## 1. Overview and terminology

A **nested class** is a class declared inside the body of another class or interface. According to the JLS, a nested class can be a member class, a local class, or an anonymous class. The term **inner class** refers specifically to nested classes that are neither explicitly nor implicitly declared `static`.

```java
class Workspace {
    static class Config { }  // static nested member class

    class Session { }        // inner member class

    void execute() {
        class LocalTask { }  // local class

        Runnable task = new Runnable() { // anonymous class
            @Override
            public void run() {
                System.out.println("Running");
            }
        };

        task.run();
    }
}
```

| Kind | Has its own name? | Declaration site | Implicitly bound to enclosing instance? |
| --- | --- | --- | --- |
| Static nested member class | Yes | Body of a class or interface | No |
| Inner member class | Yes | Body of a class, non-`static` | Yes, when created with an enclosing instance |
| Local normal class | Yes | Statement block, such as a method body | Depends on creation context; no enclosing instance when declared in a static context |
| Anonymous class | No declared name | Expression `new ... { ... }` | Depends on creation context; no enclosing instance when in a static context |

A nested `record`, `enum`, or member class declared inside an interface is **implicitly `static`** under the corresponding rules. Do not equate every class placed inside another class with an inner class.

### Relationship between kinds

```text
Nested class
├── Member class
│   ├── Static nested member class
│   └── Non-static member class (inner)
├── Local class
│   ├── Local normal class (inner)
│   ├── Local record (implicitly static)
│   └── Local enum (implicitly static)
└── Anonymous class (inner)
```

In Java 27 you can also declare a **local interface** inside a statement block; a local interface is implicitly `static` and is not an inner class. The sections below explore the four class forms commonly encountered in application design.

## 2. Static nested classes: grouping helper types with the enclosing class

A member class declared with `static` is a member of the enclosing type. It **does not automatically hold a reference to an enclosing object**. Objects of this class can be instantiated without first creating an object of the enclosing class.

```java
public class ApiClient {
    private final String baseUrl;

    public ApiClient(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    public static class Options {
        private final int timeoutMillis;

        public Options(int timeoutMillis) {
            if (timeoutMillis <= 0) {
                throw new IllegalArgumentException("Timeout must be positive");
            }
            this.timeoutMillis = timeoutMillis;
        }

        public int timeoutMillis() {
            return timeoutMillis;
        }
    }

    public String baseUrl() {
        return baseUrl;
    }
}
```

Usage:

```java
ApiClient.Options options = new ApiClient.Options(5_000);
System.out.println(options.timeoutMillis()); // 5000
```

No `new ApiClient(...)` call needs to execute just to instantiate `Options`. Its full type name in source code is `ApiClient.Options`. Within accessible scope, nested classes follow access modifier rules (`private`, `protected`, package-private, `public`) like other class members.

### 2.1. Accessing enclosing state

A `static` nested class can access `static` members of the enclosing class directly, and instance members when given a reference to a concrete instance. `private` access does not prevent two classes in the same nest from accessing each other's members per language rules.

```java
class Order {
    private final int total;
    private static final int DEFAULT_FEE = 10;

    Order(int total) {
        this.total = total;
    }

    static class Calculator {
        int totalWithFee(Order order) {
            return Math.addExact(order.total, DEFAULT_FEE);
        }
    }
}
```

Here, `Calculator` accesses `order.total` through an `Order` object passed in. Writing `return total + DEFAULT_FEE` inside `Calculator`'s method would be invalid because there is no implicit `Order` object from which to read `total`.

### 2.2. When should you use it?

Static nested classes fit when a helper type is tightly related to the enclosing class yet does not need to live alongside a specific instance, for example:

- `Request.Options` to describe request configuration.
- `Graph.Node` when a node is an implementation detail of a data structure.
- Result or helper classes serving a single abstraction whose external accessibility should be restricted.

If the type does not need the enclosing instance's state, a `static nested class` is usually a clearer default choice than an inner member class.

## 3. Inner member classes: bound to an enclosing instance

An inner member class is a member class **not declared `static`**. When instantiated, an inner member class object has a corresponding enclosing instance. Consequently, code inside the inner class can access instance members of the enclosing object, including `private` ones, as permitted by scope rules.

Example of a playlist with a child object tracking the read position:

```java
import java.util.List;

public class Playlist {
    private final List<String> tracks;

    public Playlist(List<String> tracks) {
        this.tracks = List.copyOf(tracks);
    }

    public class Cursor {
        private int position;

        public boolean hasNext() {
            return position < tracks.size();
        }

        public String next() {
            if (!hasNext()) {
                throw new java.util.NoSuchElementException();
            }
            return tracks.get(position++);
        }
    }

    public Cursor cursor() {
        return new Cursor();
    }
}
```

Usage:

```java
Playlist playlist = new Playlist(List.of("Track A", "Track B"));

Playlist.Cursor first = playlist.new Cursor();
Playlist.Cursor second = playlist.cursor();

System.out.println(first.next());  // Track A
System.out.println(second.next()); // Track A
```

Two `Cursor` objects have separate `position` values yet share the same playlist. Inside `Cursor`, the expression `tracks.size()` resolves to the `tracks` state of the enclosing `Playlist`.

### 3.1. Syntax for instantiating an inner member class

From outside the enclosing class, you need an instance to call `new` using the syntax:

```java
Playlist outer = new Playlist(List.of("A"));
Playlist.Cursor cursor = outer.new Cursor();
```

Inside an instance method of `Playlist`, you can write `new Cursor()` because the enclosing instance `this` is already available. Inside a `static` method, there is no implicit enclosing instance; you must obtain or create a `Playlist` object to instantiate `Cursor`.

You cannot write `new Playlist.Cursor()` as you would for a static nested class. That is a compile error because a `Cursor` must be associated with a concrete `Playlist`.

### 3.2. `this` and `Outer.this`

Inside an inner class, `this` refers to the **current inner object**. To specify the enclosing object, use `OuterClass.this`:

```java
class Counter {
    private int value = 10;

    class View {
        private int value = 1;

        void print() {
            System.out.println(this.value);         // 1, belonging to View
            System.out.println(Counter.this.value); // 10, belonging to Counter
        }
    }
}
```

`Counter.this` is valid only when an enclosing `Counter` instance actually exists at that point. In a static nested class, there is no implicit `Counter.this`.

### 3.3. Lifecycles and retaining references

An inner member class maintains a link to its enclosing object. If an inner object is stored in a long-lived cache, callback, or queue, it can simultaneously keep the enclosing object reachable and prevent garbage collection. Consider this carefully when the inner class encloses large objects or short-lived resources.

Not every case is a memory leak: retaining the enclosing object may be the exact behavior required. However, if the inner class only needs a small piece of data, consider a static nested class and pass just that data via its constructor.

## 4. Nested classes and generics

An inner member class can reference the type parameters of its enclosing class. A static nested class cannot directly use instance-level type parameters of its enclosing class because it does not depend on any specific parameterization of the enclosing class.

```java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    class View {
        T read() {
            return value;
        }
    }

    static class Metadata<U> {
        private final U tag;

        Metadata(U tag) {
            this.tag = tag;
        }

        U tag() {
            return tag;
        }
    }
}
```

Usage:

```java
Box<String> box = new Box<>("Java 27");
Box<String>.View view = box.new View();
System.out.println(view.read()); // Java 27

Box.Metadata<Integer> metadata = new Box.Metadata<>(27);
System.out.println(metadata.tag()); // 27
```

`View` is bound to a specific `Box<String>`, so it can return `T` (`String` in the example). `Metadata<U>` declares its own type parameter `U`; it does not directly use `T` from `Box<T>`.

## 5. Local classes: named classes used only within a block

A **local class** is declared directly inside a block, typically a method body, constructor, or initializer. A local normal class has a name, yet that name's scope is confined to the block according to scoping rules. Local classes are helpful when an operation needs an object with state, multiple methods, or its own constructors, without exposing the implementation type as a member class of the larger class.

```java
public class ReportService {
    interface Formatter {
        String format(int number);
    }

    static Formatter withPrefix(String prefix) {
        String normalized = prefix.strip();

        class PrefixFormatter implements Formatter {
            private int calls;

            @Override
            public String format(int number) {
                calls++;
                return normalized + " #" + calls + ": " + number;
            }
        }

        return new PrefixFormatter();
    }

    public static void main(String[] args) {
        Formatter formatter = withPrefix("  Score  ");
        System.out.println(formatter.format(10)); // Score #1: 10
        System.out.println(formatter.format(20)); // Score #2: 20
    }
}
```

`PrefixFormatter` is named only inside `withPrefix`. After the method returns, the object can continue to live because the result is held in a `Formatter`-typed variable. Having a locally scoped class name **does not limit the object's lifetime** to the method execution.

### 5.1. Scope and declaration restrictions

A local class's name is in scope only as defined by the JLS, starting at its declaration point and extending through the corresponding block. `PrefixFormatter` cannot be referenced directly from `main` in the example above.

Local classes cannot be declared with access modifiers `public`, `protected`, or `private`, nor can `static` be written on the local class declaration itself. In Java 27, local classes/interfaces also cannot be declared `sealed` or `non-sealed`. You can use `final` or `abstract` on local normal classes when appropriate.

Invalid examples:

```java
void method() {
    // private class Helper {} // Invalid: local classes have no access modifiers
    // static class Helper {}  // Invalid: cannot declare a local class static
}
```

A local class **differs** from a static nested member class by declaration site: `static class Helper` is member-class syntax inside an enclosing class, not a local class declaration inside a method.

### 5.2. Accessing local variables: `final` or effectively final

A local class can read local variables and parameters from its enclosing scope when those variables are `final` or **effectively final** (never reassigned after being initialized according to language rules).

```java
static Runnable buildTask(String message) {
    String prefix = "INFO";

    class MessageTask implements Runnable {
        @Override
        public void run() {
            System.out.println(prefix + ": " + message);
        }
    }

    return new MessageTask();
}
```

Here, neither `prefix` nor parameter `message` is reassigned, so the local class is permitted to use them. Adding `prefix = "DEBUG";` in the same method after initialization makes `prefix` no longer effectively final, and the local class referencing it triggers a compile error.

The rule applies to the **reference variable**, without making the referenced object immutable. Example:

```java
static Runnable taskWithBuffer() {
    var messages = new java.util.ArrayList<String>();

    class Task implements Runnable {
        @Override
        public void run() {
            messages.add("Executed"); // Valid: messages is not reassigned
        }
    }

    return new Task();
}
```

`messages` remains effectively final because no new reference is assigned to the variable. The `ArrayList` object it points to can still be mutated. If the task runs concurrently across threads, using a mutable collection also demands appropriate synchronization; the effectively final rule alone does not guarantee thread safety.

### 5.3. Local classes in static contexts

A local normal class can also be declared inside a `static` method as in the `withPrefix` example. In that case, the declared class has no enclosing instance of the outer class at that site. It can still capture effectively final local variables.

```java
class Processor {
    private int instanceValue = 7;

    static Runnable create() {
        int localValue = 3;

        class Task implements Runnable {
            @Override
            public void run() {
                System.out.println(localValue); // Valid
                // System.out.println(instanceValue); // Invalid: missing Processor instance
            }
        }

        return new Task();
    }
}
```

Do not assume every local class automatically retains an enclosing object. Check whether it is declared and instantiated in an instance context or a static context.

### 5.4. Local records, enums, and interfaces in Java 27

Java also supports locally declared records, enums, and normal interfaces. **Local records, local enums, and local interfaces are implicitly `static`**. Therefore, they do not automatically capture local variables the way a local normal class does.

```java
static void printResult(int quantity) {
    record Result(int quantity, boolean valid) { }

    Result result = new Result(quantity, quantity >= 0);
    System.out.println(result);
}
```

Here `quantity` is **explicitly passed into the record constructor**. Methods declared in `Result` cannot directly read the outer `quantity` variable by name the way a local normal class captures variables. When you only need a named data bundle without enclosing state, a local record is concise and expressive.

## 6. Anonymous classes: declaring a type and creating an object inline

An anonymous class has no declared name and is created by an object creation expression combined with a class body. It can **implement an interface** or **extend an inheritable class**. It is a real class that can contain fields, methods, and instance initializers.

### 6.1. Implementing an interface

```java
public class AnonymousTaskDemo {
    public static void main(String[] args) {
        Runnable task = new Runnable() {
            private int executions;

            @Override
            public void run() {
                executions++;
                System.out.println("Run #" + executions);
            }
        };

        task.run(); // Run #1
        task.run(); // Run #2
    }
}
```

`new Runnable() { ... }` does not instantiate the `Runnable` interface directly. This expression declares a **new anonymous class implementing `Runnable`** and creates an instance of it. Each evaluation of the creation expression creates a new instance with its own fields.

### 6.2. Extending a class with a constructor

An anonymous class can also extend a class, pass arguments to the superclass constructor, and override behavior:

```java
abstract class Notification {
    protected final String channel;

    Notification(String channel) {
        this.channel = channel;
    }

    abstract void send(String message);
}

class NotificationDemo {
    public static void main(String[] args) {
        Notification notification = new Notification("console") {
            @Override
            void send(String message) {
                System.out.println(channel + ": " + message);
            }
        };

        notification.send("Java 27");
    }
}
```

An anonymous class **cannot declare a named constructor**. Java generates an anonymous constructor per language rules, calling the superclass constructor with the supplied arguments. To initialize custom fields, use field initializers or instance initializers. For complex initialization logic, a named class is usually easier to maintain.

You cannot directly create an anonymous subclass of a `final` class or `record` (records are final), nor declare an anonymous implementation directly from a `sealed` interface with a permitted implementations list. Inheritance and `permits` rules still apply.

### 6.3. Calling methods of the reference type

When a variable is declared with type `Runnable`, only members accessible through that type can be invoked via the variable, even if the anonymous class adds extra fields or methods:

```java
Runnable job = new Runnable() {
    private int count;

    @Override
    public void run() {
        count++;
    }

    private void reset() {
        count = 0;
    }
};

job.run();
// job.reset(); // Invalid: Runnable does not declare reset()
```

If an expanded API callable from elsewhere is needed, create a clear named interface or class rather than hiding public methods inside an anonymous class.

## 7. Variable capture and the semantics of `this`

Anonymous classes also follow local-variable and parameter capture rules: captured variables must be `final` or effectively final. They can use members of the enclosing instance when declared in an instance context.

```java
class Screen {
    private final String title = "Dashboard";

    Runnable createLogger(String prefix) {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(prefix + ": " + Screen.this.title);
            }
        };
    }
}
```

Above, `prefix` is captured and `Screen.this` refers to the enclosing `Screen` object. Inside `run`, bare `this` refers to the instance of the **anonymous class**, not `Screen`.

This behavior differs from lambdas. A lambda expression **does not introduce a new `this` context**: if a lambda is written inside an instance method of `Screen`, `this` inside the lambda is still `Screen`.

```java
class Screen {
    private final String title = "Dashboard";

    Runnable withLambda() {
        return () -> System.out.println(this.title);
    }

    Runnable withAnonymousClass() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(Screen.this.title);
            }
        };
    }
}
```

In both cases, the callback can access `Screen`'s data. However, `this` resolution differs. Keep this in mind when refactoring an anonymous class into a lambda for conciseness.

## 8. Anonymous classes vs. lambdas: choosing the right tool

Lambdas are usually a more concise way to express the behavior of a **functional interface** (an interface with exactly one abstract method under SAM rules), such as `Runnable`, `Comparator<T>`, `Predicate<T>`, or `Function<T,R>`.

```java
Runnable anonymous = new Runnable() {
    @Override
    public void run() {
        System.out.println("Hello");
    }
};

Runnable lambda = () -> System.out.println("Hello");
```

Both can be used as a `Runnable`, though they are not completely equivalent in the language model. An anonymous class declares a class with its own instance; a lambda is an expression supplying an implementation for a functional interface. Do not rely on the identity or runtime class of a lambda object when designing application protocols.

| Need | Usually suitable choice |
| --- | --- |
| Quickly implementing a single action for a functional interface | Lambda or method reference |
| Overriding multiple methods of an abstract class/interface | Anonymous class or named class |
| Needing fields and dedicated state tied to the implementation | Anonymous class or named class |
| Needing custom constructors, reuse, or multiple instantiation sites | Named local/member/top-level class |
| Needing `this` to represent the callback implementation object itself | Anonymous class |
| Needing `this` of the enclosing instance inside a functional interface | Lambda is usually more direct |

An example with `Comparator`:

```java
import java.util.Comparator;

class ProductSorting {
    record Product(String name, int price) { }

    static final Comparator<Product> BY_PRICE =
        Comparator.comparingInt(Product::price);
}
```

This is generally more readable than an anonymous class used solely to compare one attribute. There is no need to create a local or anonymous class simply because an API accepts a functional interface.

If behavior grows complex enough to involve multiple fields, multiple branches, its own lifecycle, or independent unit tests, consider a named class. Choosing an implementation style depends on clarity and maintainability, not line count alone.

## 9. Access rules, scope, and name shadowing

Code inside a nested class can access `private` members of the enclosing class according to Java access rules. That does not mean every name is visible or every variable can be captured; **scope**, static contexts, shadowing, and definite assignment rules still apply.

Example with three variables sharing the same name:

```java
class Container {
    private String name = "outer";

    class Item {
        private String name = "inner";

        void show(String name) {
            System.out.println(name);                // parameter
            System.out.println(this.name);           // Item's field
            System.out.println(Container.this.name); // Container's field
        }
    }
}
```

To avoid confusion, name variables to reflect their roles; use `Outer.this` only when disambiguating from the inner class's `this`. A static nested class has no `Outer.this`, so if it needs to access an outer instance, it must hold or receive a reference explicitly.

### What not to assume

- That a nested class can access private members does not mean the type itself is usable from every package; nested types still have access modifiers.
- That a local class has a name does not mean that name is available outside its declaring block.
- That an anonymous class lacks a source name does not mean it is not a real class.
- That a captured variable is effectively final does not mean the object it points to is immutable.
- An inner class can declare `static` members in modern Java; distinguish a **non-`static` class** from **`static` members inside a class**.

## 10. Changes regarding `static` members in inner classes

According to JLS 27 §8.1.3, inner classes are allowed to declare and inherit `static` members, including static initializers. The rule forbidding non-constant `static` members inside inner classes was removed starting in Java SE 16.

```java
class Outer {
    class Inner {
        private static int created;

        Inner() {
            created++;
        }

        static int createdCount() {
            return created;
        }
    }
}
```

The snippet above is valid in Java 27. However, `static` members of `Inner` still have no implicit enclosing instance. Nor does this turn `Inner` into a static nested class: **every `Inner` object still requires a corresponding `Outer` when instantiated**.

If learners encounter articles stating that an inner class may declare only `static final` constants, check which Java version the article describes. That restriction no longer applies in Java 27.

## 11. Notes on designing callbacks and object lifecycles

Local classes and anonymous classes are commonly used as callbacks, handlers, or tasks. When an instance is registered with a long-lived service, pay attention to what it references:

```java
class Controller {
    private final String id;

    Controller(String id) {
        this.id = id;
    }

    Runnable createHandler() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(Controller.this.id);
            }
        };
    }
}
```

The callback above needs `Controller.this`, so it can keep `Controller` alive for as long as the callback is retained. If a callback is registered without deregistering when no longer needed, it can prolong the lifetime of related objects. In event-handling systems, define registration timing, teardown/cancellation, and callback ownership clearly.

If the callback needs only an immutable value, a lambda or static nested class can be used while passing the value explicitly:

```java
static Runnable handlerFor(String id) {
    return () -> System.out.println(id);
}
```

The `id` variable is captured; if the object needs to retain less data than an enclosing controller, this design can be simpler. Even so, lambdas can still retain references to captured objects, so actual lifecycles still require review.

## 12. Comprehensive example: three ways to implement the same requirement

Suppose an application needs a label-formatting task printed to the console. We can place the helper as a static nested class, local class, or anonymous class. The three approaches below all implement `Runnable`, yet suit different usage scopes.

```java
public class LabelTasks {
    // Named helper type, usable across multiple methods of LabelTasks.
    private static final class PrintTask implements Runnable {
        private final String label;

        PrintTask(String label) {
            this.label = label;
        }

        @Override
        public void run() {
            System.out.println(label);
        }
    }

    static Runnable usingNestedClass(String label) {
        return new PrintTask(label);
    }

    static Runnable usingLocalClass(String label) {
        class LocalPrintTask implements Runnable {
            @Override
            public void run() {
                System.out.println(label);
            }
        }

        return new LocalPrintTask();
    }

    static Runnable usingAnonymousClass(String label) {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(label);
            }
        };
    }

    public static void main(String[] args) {
        usingNestedClass("Nested").run();
        usingLocalClass("Local").run();
        usingAnonymousClass("Anonymous").run();
    }
}
```

Output:

```text
Nested
Local
Anonymous
```

For simply printing a string, there is an even shorter form:

```java
static Runnable usingLambda(String label) {
    return () -> System.out.println(label);
}
```

This comprehensive example shows that the nested construct should be chosen based on needs for a name, state, reusability, and an enclosing instance. When simply passing a straightforward action into an API expecting a functional interface, a lambda is usually the most readable.

## 13. Common errors and resolutions

| Scenario | Cause | Resolution |
| --- | --- | --- |
| `new Outer.Inner()` fails to compile | `Inner` is an inner member class requiring an outer instance | Use `outer.new Inner()` or a factory on `Outer` |
| Static nested class directly accesses an outer instance field | No implicit enclosing instance | Pass an outer instance into the method/constructor |
| Local/anonymous class references a reassigned local variable | Variable is not `final` or effectively final | Do not reassign captured variables; model state cleanly |
| Using `Outer.this` in a static context | No enclosing instance exists | Pass the reference explicitly |
| Calling an anonymous class's own method via an interface-typed variable | The variable's type does not declare that method | Use an interface/named class containing the needed contract |
| Using an anonymous class for stateful, hard-to-test logic | Implementation is buried inside an expression | Extract into a named class when behavior grows complex |
| Callback retains the enclosing object too long | Instance holds the enclosing instance or captured references | Manage callback registration/deregistration; consider static nested classes or minimal data |
| Assuming no inner class may contain `static` members | Applying pre-Java SE 16 rules | Follow current JLS 27 rules |
| Using a local record to implicitly capture local variables | Local records are implicitly `static` and do not capture local variables like local normal classes | Pass data via the record constructor |
| Giving a helper class broader scope than necessary | Increases coupling and clutters APIs | Pick the smallest scope that remains clear and maintainable |

## 14. Guide to choosing a class kind

When you need a type inside another class, ask these questions in order:

1. **Does the type need access to the state of a specific enclosing instance?** If yes, an inner member class is a natural choice. If not, prefer a static nested member class when the type is used across multiple methods.
2. **Is the type needed only within one block and requires a name, constructors, or multiple methods?** Consider a local class.
3. **Do you only need a small implementation right at the usage site?** An anonymous class fits when state/multiple overrides are needed; for a simple functional interface, prefer a lambda or method reference.
4. **Does the type need to be reused by multiple different components?** Consider a member class or top-level class depending on API scope and responsibility.
5. **Could the object outlive its enclosing context?** Audit retained references, especially for callbacks and event listeners.

Choosing appropriate names and scopes avoids classes that exist merely out of source-organization habit. A nested type is a design detail, not a mandatory replacement for top-level classes or lambdas.

## 15. Self-check questions

**Question 1.** Why is `Outer.Nested nested = new Outer.Nested()` valid for a static nested class, whereas `new Outer.Inner()` is usually invalid for an inner member class?

**Hint:** A static nested class needs no enclosing instance; an inner member class must be associated with an instance of `Outer` upon creation.

**Question 2.** Can a local class returned via an interface continue working after the method that created it finishes?

**Hint:** Yes. The scope limit of the class name differs from the object's lifetime. Captured values can be retained under language mechanisms.

**Question 3.** Why can a local class use `final String prefix`, yet cannot use a `prefix` variable that gets reassigned inside the method?

**Hint:** Captured local variables must be `final` or effectively final.

**Question 4.** In `new Runnable() { public void run() { ... } }`, what object is `this`? How does that differ from `() -> { ... }`?

**Hint:** An anonymous class has its own `this`; a lambda inherits the `this` context from its enclosing declaration site.

**Question 5.** Can an inner class in Java 27 declare a `static` method?

**Hint:** Yes. Follow JLS 27 §8.1.3; restrictions from older Java versions no longer apply.

## References

- [Java Language Specification 27 — §8.1.3 Inner Classes and Enclosing Instances](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.3)
- [Java Language Specification 27 — §8.5 Member Class and Interface Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.5)
- [Java Language Specification 27 — §14.3 Local Class and Interface Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.3)
- [Java Language Specification 27 — §15.9 Class Instance Creation Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.9)
- [Java Language Specification 27 — §15.9.5 Anonymous Class Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.9.5)
- [Java Language Specification 27 — §15.27 Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.27)
- [Java Language Specification 27 — §6.3 Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se27/html/jls-6.html#jls-6.3)
