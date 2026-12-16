# Meaning of `this`, Variable Scope, and Differences from Anonymous Classes

In Java, a **lambda expression** and an **anonymous class** can both be used to create a `Runnable`, `Comparator`, or `Predicate`. At first glance, a lambda seems like shorthand syntax for an anonymous class with a single method. However, that view misses a critical distinction: **a lambda preserves the naming context of where it is written**, whereas an anonymous class **creates a separate class and a separate object**, with its own `this` and declaration scope.

The difference becomes clear when a callback reads object fields, calls `super`, uses local variables, reuses parameter names, or runs after the method creating the callback has returned. Replacing an anonymous class with a lambda can still compile while changing which object `this` points to, altering logging behavior, method dispatch, or synchronization locks.

This lesson belongs to the **Lambdas in Java** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will explain the semantics of `this`/`super`, name **scope**, the rule for *final or effectively final* local variables, differences from anonymous classes, and how these details affect writing higher-order functions, purity, state, and side effects.

Examples target modern Java (such as Java 17 and later) and use functional interfaces in `java.util.function`. Snippets marked **"does not compile"** are solely meant to illustrate language boundaries; do not uncomment them expecting them to run.

## 1. A Lambda in Java Is First and Foremost a Targeted Expression

A lambda has the general form:

~~~java
(parameters) -> expression

(parameters) -> {
    statements
}
~~~

It is used in a **target-type context**, which is a *functional interface*: an interface with a single abstract method to implement, after considering special rules for `Object` methods and default methods.

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

class LambdaBasics {
    void demo() {
        Function<String, Integer> length = text -> text.length();
        Predicate<Integer> positive = number -> number > 0;

        System.out.println(length.apply("Java"));  // 4
        System.out.println(positive.test(5));      // true
    }
}
~~~

`Function<String, Integer>` has the functional method `apply(String)` returning `Integer`; `Predicate<Integer>` has `test(Integer)` returning `boolean`. The lambda is checked against the corresponding method signature.

Equivalently in terms of **call intent**, you could write an anonymous class:

~~~java
Function<String, Integer> length = new Function<String, Integer>() {
    @Override
    public Integer apply(String text) {
        return text.length();
    }
};
~~~

Both allow calling `length.apply("Java")` and receiving `4`. Yet **the semantics of `this` and `super`, name scope, object identity, and declaration structure** are not identical.

Nor is a lambda a "free function" in the sense of being assignable to any arbitrary type. It must be compatible with a functional-interface target type, such as `Runnable`, `Supplier<T>`, or an application-declared interface.

## 2. Direct Comparison: `this` in a Lambda vs. `this` in an Anonymous Class

Consider a class with a `label` field:

~~~java
public class ThisExample {
    private final String label = "outer";

    public void demonstrate() {
        Runnable asLambda = () -> {
            System.out.println(this.label);
        };

        Runnable asAnonymous = new Runnable() {
            private final String label = "anonymous";

            @Override
            public void run() {
                System.out.println(this.label);
                System.out.println(ThisExample.this.label);
            }
        };

        asLambda.run();
        asAnonymous.run();
    }

    public static void main(String[] args) {
        new ThisExample().demonstrate();
    }
}
~~~

Output:

~~~text
outer
anonymous
outer
~~~

Why?

- Inside the **lambda**, `this` carries the exact same meaning as `this` at the site where the lambda appears in `demonstrate`: the `ThisExample` object running the method.
- Inside the **method of the anonymous class**, `this` is **the anonymous class instance**. It has its own `label` field, which *shadows* the identically named field of the enclosing object.
- Inside the anonymous class, `ThisExample.this` explicitly refers to the **enclosing object**. This qualified notation works when `ThisExample` is a valid enclosing class in the lexical structure.

Both forms share the `Runnable` interface and `run()` method, yet **`this` does not point to the same object**.

### Diagram of `this` Scope

~~~text
ThisExample object
│
├── demonstrate() method
│   │
│   └── lambda () -> { this.label }
│       └── this = ThisExample object
│
└── anonymous class object implementing Runnable
    │
    ├── this.label = "anonymous"
    │   └── this = anonymous class object
    │
    └── ThisExample.this.label = "outer"
        └── ThisExample.this = enclosing object
~~~

**Rule to remember:** a lambda **does not introduce a new `this`**. An anonymous class has a `this` for its own instance. This holds even when the lambda implements a functional interface like `Runnable`: `this` in the lambda **does not automatically become the created `Runnable` object**.

## 3. `this` in a Lambda Is Lexically Scoped, Not "Always the Outermost Class"

The term **lexical scoping** means a name is resolved based on **the source-code location where the expression is written**, rather than based on whichever object invokes the callback at runtime.

Consider two lambdas created in two different locations:

~~~java
public class LexicalLocation {
    private final String name = "outer";

    Runnable createdInOuterMethod() {
        return () -> System.out.println(this.name);
    }

    Runnable createdInsideAnonymousClass() {
        return new Runnable() {
            private final String name = "anonymous";

            @Override
            public void run() {
                Runnable nested = () -> System.out.println(this.name);
                nested.run();
            }
        };
    }

    public static void main(String[] args) {
        LexicalLocation example = new LexicalLocation();
        example.createdInOuterMethod().run();          // outer
        example.createdInsideAnonymousClass().run();   // anonymous
    }
}
~~~

The first lambda is defined inside an **instance method of `LexicalLocation`**, so `this` is `LexicalLocation`. The `nested` lambda is defined **inside the `run()` method of the anonymous class**, so `this` is the **anonymous class** instance.

Thus, the accurate statement is not "a lambda's `this` is always the outer class," but rather:

> **`this` in a lambda carries the meaning of `this` in the enclosing context where the lambda is declared.**

If the enclosing location is inside an instance of a nested class, `this` corresponds to that nested class's instance. If the location is inside a `static` method, there is no `this` to reference.

### Who Invokes the Callback Does Not Change `this`

~~~java
class CallbackOwner {
    private final String owner = "A";

    Runnable makeCallback() {
        return () -> System.out.println(this.owner);
    }
}

class CallbackRunner {
    void run(Runnable callback) {
        callback.run();
    }
}

class Example {
    void demo() {
        Runnable callback = new CallbackOwner().makeCallback();
        new CallbackRunner().run(callback); // A
    }
}
~~~

`CallbackRunner` only **invokes** the callback; it does not "pass" its own `this` into the lambda. This differs from some callback models in other languages and is a good reason to follow Java semantics rather than guessing from the name "lambda."

## 4. In a Static Context, a Lambda Has No Enclosing `this`

A `static` method is not invoked on a class instance. Therefore, using `this` directly in a `static` method is an error; lambdas create no exception to this rule:

~~~java
public class StaticContext {
    private final String name = "instance";

    static Runnable validLambda() {
        return () -> System.out.println("no this needed");
    }

    static Runnable invalidLambda() {
        // return () -> System.out.println(this.name);
        // Does not compile: cannot use this from a static context.
        return () -> System.out.println("static");
    }

    static Runnable anonymousFromStatic() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(this.getClass().getSimpleName());
                // Here this is the anonymous class instance.
            }
        };
    }
}
~~~

An anonymous class creates its own instance, so **inside its instance methods** it can use `this`, even if `new Runnable() { ... }` appears inside a `static` method. However, there is no enclosing `StaticContext` instance at that spot, so you cannot rely on `StaticContext.this`.

If a lambda needs to access an object, pass the object **explicitly**:

~~~java
static Runnable describe(StaticContext target) {
    return () -> System.out.println(target.name);
}
~~~

Here `target` is a parameter *captured* by the lambda, not the lambda's `this`.

## 5. `super` in a Lambda Preserves the Enclosing Context's Meaning

Like `this`, the identifier `super` inside a lambda is interpreted in the **enclosing context**. If an instance method belongs to a subclass, `super.method()` inside a lambda invokes the method on the **superclass corresponding to that subclass**.

~~~java
class BaseMessage {
    String message() {
        return "base";
    }
}

class ChildMessage extends BaseMessage {
    @Override
    String message() {
        return "child";
    }

    Runnable lambda() {
        return () -> System.out.println(super.message());
    }

    Runnable anonymous() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(ChildMessage.super.message());

                // super.message() is invalid here:
                // the anonymous class implementing Runnable has Object as super,
                // which has no message() method from BaseMessage.
            }
        };
    }

    public static void main(String[] args) {
        ChildMessage child = new ChildMessage();
        child.lambda().run();     // base
        child.anonymous().run();  // base
    }
}
~~~

An anonymous class has its own inheritance hierarchy (in this example, it implements `Runnable` and has `Object` as its superclass). Hence `super` **does not carry the same lexical meaning** as in a lambda. To access the enclosing object's superclass method from an anonymous class, Java supports qualified `ChildMessage.super.message()` in a suitable enclosing class context.

Not every expression using `super` can be mechanically converted from an anonymous class to a lambda or vice versa. When refactoring, verify **which class's method** is being called.

## 6. Name Scope: Lambdas Do Not Open an Independent Scope Like Anonymous Class Methods

Local variable or parameter names of the enclosing method remain active inside a lambda's context. Consequently, Java **forbids redeclaring a lambda parameter or local variable with the same name as a local variable already in the enclosing scope**.

~~~java
import java.util.function.Function;

class ScopeRules {
    void demo() {
        int limit = 10;

        Function<Integer, Boolean> allowed =
            value -> value < limit;

        // Does not compile: lambda parameter limit collides
        // with local variable limit in the enclosing method.
        // Function<Integer, Boolean> invalid =
        //     limit -> limit > 0;

        // Does not compile: redeclaring local variable limit
        // inside the lambda body.
        // Runnable invalidBody = () -> {
        //     int limit = 20;
        // };
    }
}
~~~

In this example, the name `limit` resolves in the declaration scope of `demo`. The lambda can **read** it if capture rules are met, yet cannot redeclare that name as a new local variable at the lambda level.

### Anonymous Classes Have Their Own Declaration Scope

~~~java
class AnonymousScope {
    void demo() {
        final int limit = 10;

        Runnable action = new Runnable() {
            private final int limit = 20;

            @Override
            public void run() {
                System.out.println(this.limit); // 20
            }
        };

        System.out.println(limit); // 10
        action.run();              // 20
    }
}
~~~

The `limit` field in the anonymous class is **a new field**, which can share the name of the local variable `limit` in the enclosing method. Inside `run()`, `this.limit` points to the anonymous class's field. This demonstrates that an anonymous class creates a **separate naming structure**, rather than splicing the callback body directly into the outer method's scope.

### Fields and Local Variables Do Not Follow the Same Shadowing Rules

A lambda parameter can share a name with a **class field**, because fields and local variables/parameters follow different name-lookup rules:

~~~java
import java.util.function.Function;

class FieldShadowing {
    private final String prefix = "outer:";

    String build() {
        Function<String, String> format =
            prefix -> this.prefix + prefix;

        return format.apply("value"); // outer:value
    }
}
~~~

Inside the lambda, the `prefix` parameter shadows the field name when written unqualified as `prefix`. However, `this.prefix` still accesses **the enclosing instance's field**. Do not mechanically apply "no duplicate names allowed" to every identifier: what is forbidden in the `limit` example is **parameter/local-variable name collision across overlapping local scopes**.

## 7. Capturing Local Variables: `final` or `effectively final`

Java allows a lambda to reference an outer local variable if that variable is **`final` or *effectively final***. *Effectively final* means the variable is never reassigned after initialization per language analysis rules, even without writing the `final` keyword.

~~~java
import java.util.function.IntUnaryOperator;

class CaptureLocal {
    void demo() {
        int bonus = 5; // Effectively final.

        IntUnaryOperator addBonus = value -> value + bonus;

        System.out.println(addBonus.applyAsInt(7)); // 12
    }
}
~~~

You do not have to declare `final int bonus = 5`; the code remains valid because `bonus` is never reassigned.

Conversely:

~~~java
class InvalidCapture {
    void demo() {
        int bonus = 5;

        // If bonus is used in the lambda below:
        // Runnable action = () -> System.out.println(bonus);
        //
        // then the assignment below makes bonus no longer effectively final:
        bonus = 6;
    }
}
~~~

If you uncomment the lambda and keep `bonus = 6`, the code **fails to compile** because the captured local variable is not effectively final.

**Anonymous classes also enforce the `final`/effectively final rule for captured local variables.** This is not a distinguishing difference between the two mechanisms:

~~~java
class AnonymousCapture {
    void demo() {
        String message = "Hello";

        Runnable action = new Runnable() {
            @Override
            public void run() {
                System.out.println(message);
            }
        };

        action.run(); // Hello
    }
}
~~~

### Why Does Java Enforce This Rule?

A method's local variables have their own **lifetime**. A lambda or anonymous class can outlive the moment the method returns. Capturing only non-reassigned local values models a **fixed value** rather than a mutable local variable slot changing at arbitrary times.

This rule does not mean **all data accessible from a lambda is immutable**. Distinguish **reassigning a reference** from **mutating the state of the referenced object**.

## 8. An Effectively Final Reference Can Still Point to a Mutable Object

~~~java
import java.util.ArrayList;
import java.util.List;

class MutableCapture {
    void demo() {
        List<String> events = new ArrayList<>();

        Runnable record = () -> events.add("called");

        record.run();
        record.run();

        System.out.println(events); // [called, called]

        // Cannot reassign the captured local variable:
        // events = new ArrayList<>();
    }
}
~~~

The `events` variable stays effectively final because we never assign a **new reference** to it. Yet the `ArrayList` object has mutable state and `record.run()` produces a **side effect** when adding elements.

The same applies to instance fields:

~~~java
class CounterCapture {
    private int count = 0;

    Runnable increment() {
        return () -> count++;
    }

    void demo() {
        Runnable action = increment();
        action.run();
        action.run();
        System.out.println(count); // 2
    }
}
~~~

`count` is an **instance field**, not a captured local variable. The lambda can read and mutate that field according to normal access rules. The *effectively final* rule governs **captured local variables and parameters**, not updates to an object's fields.

Thus:

| Case under consideration | Allowed by Java? | Necessarily a pure function? |
| --- | --- | --- |
| Reading an effectively final local variable | Yes | Not automatically guaranteed; check rest of callback |
| Reassigning a captured local variable | No | — |
| Calling `list.add(...)` on a captured reference | Yes | No, because it mutates the list |
| Incrementing `this.count` field | Yes | No, because it changes instance state |
| Creating a new object and returning it | Yes | Can be pure if there are no other effects |

This connects directly to **pure functions** and **immutable data**: lambda syntax lets you pass behavior as a value, yet **does not make a callback pure**.

## 9. Capture in Loops: Changing Index vs. Per-Iteration Variable

A common case is creating multiple callbacks inside a loop:

~~~java
import java.util.ArrayList;
import java.util.List;

class LoopCapture {
    void demo() {
        List<Runnable> actions = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            final int index = i;
            actions.add(() -> System.out.println(index));
        }

        actions.forEach(Runnable::run);
        // 0
        // 1
        // 2
    }
}
~~~

The `for` loop variable `i` is incremented after each iteration; hence it is **not an effectively final variable**. You cannot capture `i` directly that way. Instead, `index` is a **fresh local variable for each iteration**, holding that iteration's value.

In an **enhanced for** loop, the element variable of each iteration satisfies capture rules if it is not reassigned:

~~~java
import java.util.List;

class EnhancedForCapture {
    void demo() {
        List<Runnable> actions = new java.util.ArrayList<>();

        for (String label : List.of("A", "B", "C")) {
            actions.add(() -> System.out.println(label));
        }

        actions.forEach(Runnable::run); // A, B, C
    }
}
~~~

Do not assume callbacks **always execute immediately where they are created**. In this example, they only execute when `forEach(Runnable::run)` is called after the creation loop finishes. This gap between **capture time** and **execution time** is why mutable objects and concurrency require attention.

## 10. Lambdas vs. Anonymous Classes: Semantic Comparison Table

| Feature | Lambda | Anonymous Class |
| --- | --- | --- |
| Typical purpose | Implement behavior of a functional interface | Create a class/interface instance with its own class body |
| `this` | `this` from enclosing context where lambda appears | Instance of the anonymous class |
| `super` | `super` from enclosing context | `super` of the anonymous class; may need enclosing qualifier |
| Name scope | Does not open an independent local scope level like an anonymous class | Has a new class scope; can declare its own fields |
| Captured local variables | `final` or effectively final | `final` or effectively final |
| Declaring extra fields/methods | No class body to declare new fields or methods | Can declare fields, methods, and initializers |
| Explicitly declared constructors? | No | Anonymous classes also cannot declare named constructors |
| Target type | Compatible functional interface | Interface or instantiable class per anonymous class rules |
| `return` in callback | Returns from the **lambda body**, not the enclosing method | Returns from the anonymous class method |
| Runtime identity | Should not rely on a specific class or identity | Has a concrete instance of the anonymous class |
| Purity | Not automatically guaranteed | Not automatically guaranteed |

**Important:** two constructs may express **the same API-level intent** yet are not necessarily **equivalent in all observable behaviors**. When substituting one for the other, check where names resolve, what state is read/written, and whether instance identity is used.

### When an Anonymous Class Makes More Sense

An anonymous class can maintain its own state and helper methods:

~~~java
import java.util.function.IntSupplier;

class IndependentState {
    IntSupplier counter() {
        return new IntSupplier() {
            private int current = 0;

            @Override
            public int getAsInt() {
                return ++current;
            }
        };
    }
}
~~~

Each call to `counter()` creates an anonymous class instance with its own `current` field. You can still build stateful behavior with a lambda and a captured object, yet **state organization and ownership will differ**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

class CapturedState {
    IntSupplier counter() {
        AtomicInteger current = new AtomicInteger(0);
        return () -> current.incrementAndGet();
    }
}
~~~

Both examples are **stateful functions**, not pure. `AtomicInteger` is a clear choice for atomic increment in the example, not a default solution for every stateful problem. Depending on requirements, a single-threaded counter may not need concurrency structures.

## 11. Identity of `this` Is Not a Harmless Detail

A subtle difference during refactoring is using `this` to:

- Log class names via `getClass()`.
- Serve as a lock in `synchronized (this)`.
- Pass the current instance to another callback.
- Compare `this == other`.
- Register or unregister listeners based on object identity.

In a lambda created inside an instance method, `this` is typically **the enclosing owner object**. Inside an anonymous class method, `this` is **the callback object**. Example:

~~~java
class IdentityDemo {
    Runnable lambda() {
        return () -> System.out.println(
            this.getClass().equals(IdentityDemo.class)
        );
    }

    Runnable anonymous() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(
                    this.getClass().equals(IdentityDemo.class)
                );
            }
        };
    }

    void demo() {
        lambda().run();     // true
        anonymous().run();  // false
    }
}
~~~

In this example, `IdentityDemo` is not subclassed at runtime, so `getClass().equals(IdentityDemo.class)` yields the noted values. If `this` were an instance of a **subclass**, exact class equality would differ; when asking "is this object an instance of this type," `instanceof` is usually more appropriate.

**Do not treat the runtime class name of a lambda as a contract.** Java may implement lambdas using different mechanisms; class names, allocation strategies, instance caching, and lambda object identity are not details to build business logic around.

### Synchronization Locks Must Be an Intentional Decision

~~~java
class LockOwner {
    private int count = 0;

    Runnable lambdaIncrement() {
        return () -> {
            synchronized (this) {
                count++;
            }
        };
    }

    Runnable anonymousIncrement() {
        return new Runnable() {
            @Override
            public void run() {
                synchronized (this) {
                    count++;
                }
            }
        };
    }
}
~~~

The two snippets lock on **two different monitors**:

- `synchronized(this)` inside the lambda locks **`LockOwner`**.
- `synchronized(this)` inside the anonymous class locks **the anonymous `Runnable` object**.

Therefore, replacing an anonymous class with a lambda here **changes thread coordination**. Even an anonymous class with its own monitor does not necessarily protect `count` if other callbacks modify `count` under different monitors.

A clearer design places the lock on the state owner:

~~~java
class ExplicitLock {
    private final Object lock = new Object();
    private int count = 0;

    Runnable increment() {
        return () -> {
            synchronized (lock) {
                count++;
            }
        };
    }

    int count() {
        synchronized (lock) {
            return count;
        }
    }
}
~~~

Here **all read/write paths to `count` in the example** use the same `lock`. If the system has other access paths, they must follow the synchronization contract too. Lambdas do not automatically make multi-threaded code safe; correctness comes from protecting and coordinating shared state.

## 12. Converting from Anonymous Class to Lambda: Not Purely Mechanical

### Relatively Safe Case

~~~java
import java.util.List;

class SimpleReplacement {
    void demo() {
        List<String> names = List.of("An", "Binh");

        names.forEach(new java.util.function.Consumer<String>() {
            @Override
            public void accept(String name) {
                System.out.println(name);
            }
        });

        names.forEach(name -> System.out.println(name));
    }
}
~~~

Both callbacks simply accept `name` and print it. Neither uses `this` or `super`, neither has its own fields, and neither relies on callback identity. **In this specific example**, shortening expresses the same intent. However, `System.out.println` is a side effect so running both `forEach` calls creates **two rounds of output**; when refactoring an application, replace one form with the other instead of keeping both calls.

### Case Requiring `this` Inspection

~~~java
class RefactorTrap {
    private int total = 0;

    Runnable oldCallback() {
        return new Runnable() {
            private int localCalls = 0;

            @Override
            public void run() {
                localCalls++;
                RefactorTrap.this.total += localCalls;
            }
        };
    }
}
~~~

The anonymous class has its **own counter** `localCalls`. You cannot simply replace `new Runnable() { ... }` with `() -> { localCalls++; total += localCalls; }`, because a lambda has no `localCalls` field of its own. If you declare a local `int localCalls` and try incrementing it, Java rejects capturing it since it is not effectively final.

To convert properly, decide **who owns the counter state**. For example, use a dedicated state object per callback, or better yet, design an action that accepts and returns **the new state value** if the business logic allows.

### Case Where Refactoring Changes `this`

~~~java
class RefactorReceiver {
    private final String id = "receiver";

    Runnable oldCallback() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(this.getClass().getSimpleName());
            }
        };
    }

    Runnable newCallback() {
        return () -> System.out.println(
            this.getClass().getSimpleName()
        );
    }
}
~~~

`oldCallback` observes the **anonymous class**; `newCallback` observes **`RefactorReceiver`**. They are not equivalent if the program actually needs callback info or identity. Furthermore, an **anonymous class name** is not a stable identifier for business design; when metadata is needed, pass metadata as an explicit value.

## 13. `this` and Method References: Same Target Object, Different Evaluation Mechanics

Java offers **method references** to point to an existing method:

~~~java
class NotificationPanel {
    private int refreshCount = 0;

    private void refresh() {
        refreshCount++;
    }

    Runnable lambda() {
        return () -> this.refresh();
    }

    Runnable methodReference() {
        return this::refresh;
    }

    int refreshCount() {
        return refreshCount;
    }
}
~~~

In both expressions created inside an **instance method of `NotificationPanel`**, `this` refers to the current `NotificationPanel` object; `this::refresh` denotes a **method reference bound to that receiver**.

However, a method reference **is not unconditionally equivalent to every lambda**. For instance, the **receiver expression** in `expression::method` is evaluated **when creating the method reference**; in the lambda `() -> expression.method()`, the receiver expression can be evaluated **when the callback is invoked**:

~~~java
import java.util.function.Supplier;

class ReceiverTiming {
    private static final class Target {
        String name() { return "OK"; }
    }

    private static Target createTarget() {
        System.out.println("create");
        return new Target();
    }

    void demo() {
        Supplier<String> reference = createTarget()::name;
        // Prints "create" immediately when creating the reference.

        Supplier<String> lambda = () -> createTarget().name();
        // Has not called createTarget the second time yet.

        reference.get(); // Does not create another Target.
        lambda.get();    // Now prints "create" again.
    }
}
~~~

This directly touches **side effects and lazy evaluation**. If `createTarget()` is purely a computation, both typically yield the same sequence of results; if it logs, reads a clock, or opens a connection, **timing and invocation count** differ.

When replacing `() -> this.refresh()` with `this::refresh`, the receiver is already the stable `this` at the current location, so that timing difference matters less; still verify callback semantics, exceptions, and the referenced method.

## 14. Target Typing, Overloading, and Lambda Applicability

Lambdas are checked against a **target type**, not merely the shape `() -> ...`. Two interfaces can share parameter counts yet differ in return types:

~~~java
import java.util.function.Supplier;

class TargetTypes {
    void demo() {
        Runnable action = () -> System.out.println("run");
        Supplier<Integer> value = () -> 42;

        action.run();
        System.out.println(value.get()); // 42

        // Does not compile: Runnable.run() returns void,
        // and does not accept an expression lambda returning a number.
        // Runnable wrong = () -> 42;
    }
}
~~~

Some overloaded calls taking functional interfaces with similar shapes can leave **type inference unable to select an overload**. When encountering ambiguity, supply a clearer target type via an intermediate variable or valid cast:

~~~java
import java.util.concurrent.Callable;

class OverloadChoice {
    static void choose(Runnable action) {
        action.run();
    }

    static void choose(Callable<String> action) throws Exception {
        System.out.println(action.call());
    }

    static void demo() throws Exception {
        Callable<String> typed = () -> "hello";
        choose(typed); // Selects Callable<String> overload.

        choose((Runnable) () -> System.out.println("run"));
    }
}
~~~

Not all overloads are ambiguous; the Java compiler has rules to select methods based on types, return values, compatibility, and overload specificity. **Key takeaway**: a lambda expression has no "standalone class type" like `new SomeClass()`; the target type affects how parameters and body are checked.

### Lambdas Do Not Require Explicit Parameter Types

~~~java
import java.util.function.BiFunction;

class ParameterInference {
    BiFunction<Integer, Integer, Integer> add1 =
        (left, right) -> left + right;

    BiFunction<Integer, Integer, Integer> add2 =
        (Integer left, Integer right) -> left + right;
}
~~~

Both express the same addition under `BiFunction<Integer, Integer, Integer>`. Java also supports `var` syntax for lambda parameters per appropriate language-version rules, though using `var` does not change the rule that `this` resolves in the enclosing scope.

## 15. `return`, Exceptions, and Common Compiler Errors

Inside a block-body lambda, `return` returns the result **of the lambda**, rather than exiting the enclosing method:

~~~java
import java.util.function.Function;

class ReturnScope {
    String format(String input) {
        Function<String, String> normalize = value -> {
            if (value.isBlank()) {
                return "(empty)"; // Returns from normalize.apply(...).
            }
            return value.trim();
        };

        String result = normalize.apply(input);
        return "Value: " + result; // Returns from format(...).
    }
}
~~~

An anonymous class implementing `Function` also has `return` inside `apply`, which is that anonymous class's own method. **Do not confuse `return` inside a lambda with `return` from the method creating the callback**.

For **checked exceptions**, the compiler checks the lambda body against the target type's abstract method:

~~~java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class CheckedExceptions {
    static String readValue() throws IOException {
        return "data";
    }

    void demo() throws Exception {
        Callable<String> allowed = () -> readValue();
        System.out.println(allowed.call());

        // Does not compile unless IOException is handled:
        // Supplier<String> invalid = () -> readValue();
        // Supplier.get() does not declare throws IOException.

        Supplier<String> handled = () -> {
            try {
                return readValue();
            } catch (IOException ex) {
                return "fallback";
            }
        };
    }
}
~~~

Using a lambda does not automatically turn checked errors into unchecked ones; it still adheres to the **target-type contract**.

### Error Diagnostic Table When Working with Lambdas

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `non-static variable this cannot be referenced from a static context` | Lambda uses `this` in a static context | Pass instance explicitly or create lambda in an instance method |
| Local variables must be final/effectively final | Reassigning a captured variable | Place fixed value in a `final` local or model state explicitly |
| Lambda parameter name already declared | Collides with local/parameter in enclosing scope | Rename the lambda parameter |
| `this.method()` invokes wrong object after refactoring | `this` switched from anonymous instance to enclosing instance | Qualify receiver explicitly or keep appropriate structure |
| Cannot use a lambda | Target type is not a valid functional interface | Choose right interface or use a class/anonymous class |
| Ambiguous overload | Multiple functional interfaces match equally | Declare typed target variable or use a valid cast |
| Checked exception rejected | SAM does not declare that exception | Handle exception or choose matching interface/contract |
| Unexpectedly mutating data | Lambda mutates fields or captured mutable objects | Separate pure functions, manage ownership and synchronization |

Exact compiler messages may vary across JDK versions and IDEs. Still, the general rule is to **check target type, where names are declared, and the invocation receiver** before editing code.

## 16. Connection to Functional Programming: Lambdas Are a Tool, Not a Purity Guarantee

Java allows passing **behavior** as data via functional interfaces. Thanks to lambdas, `map`, `filter`, `reduce`, `collect`, and callback APIs can be written concisely and structurally.

~~~java
import java.util.List;

class PurePipeline {
    List<Integer> evenSquares(List<Integer> values) {
        return values.stream()
            .filter(value -> value % 2 == 0)
            .map(value -> value * value)
            .toList();
    }
}
~~~

In this example, callbacks are data-transforming functions without mutating external state. Given a stable input list, the output can be deduced from the stated operations. The method creates **a new result list** without mutating the source.

Conversely:

~~~java
import java.util.ArrayList;
import java.util.List;

class SideEffectPipeline {
    List<Integer> transform(List<Integer> values) {
        List<Integer> observed = new ArrayList<>();
        List<Integer> result = values.stream()
            .peek(observed::add)
            .map(value -> value * 2)
            .toList();

        // Do not rely on observed as a mandatory business mechanism:
        // stream may optimize/short-circuit or alter consumption.
        return result;
    }
}
~~~

`peek` is primarily meant for observation/diagnostics in suitable situations. Never rely on a side effect inside a stream pipeline as **proof that a business action will definitely occur the exact expected number of times and in order**, especially when streams have short-circuiting operations, parallel pipelines, or valid optimizations. Systems that persist results, log events, or send notifications should have **clearly orchestrated effect boundaries**.

### Why Is Mutable Capture Dangerous in Parallel Streams?

~~~java
import java.util.ArrayList;
import java.util.List;

class ParallelHazard {
    List<Integer> unsafe(List<Integer> values) {
        List<Integer> result = new ArrayList<>();

        values.parallelStream().forEach(result::add);
        // Unsafe: multiple workers mutate an unsynchronized ArrayList.
        return result;
    }
}
~~~

`ArrayList` is not designed for concurrent `add` calls like that. It can produce missing data, corrupt state, or unexpected behavior. When building a result list, use an **appropriately designed collection step**:

~~~java
import java.util.List;

class ParallelSafeShape {
    List<Integer> doubled(List<Integer> values) {
        return values.parallelStream()
            .map(value -> value * 2)
            .toList();
    }
}
~~~

In the second example, accumulating results is handled by the stream implementation per the terminal operation's contract; the `map` callback mutates no external shared list. However, **parallel is not guaranteed faster than sequential**: it depends on data size, per-element work, and coordination overhead.

### Using Records and Pure Functions to Avoid Hidden State

~~~java
record Account(String id, long balanceCents) {}

class AccountOperations {
    static Account deposit(Account old, long amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        return new Account(
            old.id(),
            Math.addExact(old.balanceCents(), amountCents)
        );
    }
}
~~~

`deposit` returns a new `Account` instead of mutating the old object. It uses `Math.addExact` to avoid silently overflowing `long`; for out-of-domain inputs, the example chooses an exception as an **observable** failure signal. In a functional core aiming to model all errors as data, expected exceptions can be replaced by a `Result` type.

The choice between exceptions and error data is a **domain contract** question; records or lambdas alone do not settle all of it.

## 17. Testing Differences in `this` and Scope with Small Examples

When replacing an anonymous class with a lambda, write tests confirming **which object is affected**. An example testable by value:

~~~java
class CallbackStateTest {
    private int events = 0;

    Runnable lambda() {
        return () -> events++;
    }

    Runnable anonymous() {
        return new Runnable() {
            @Override
            public void run() {
                CallbackStateTest.this.events++;
            }
        };
    }

    int events() {
        return events;
    }

    public static void main(String[] args) {
        CallbackStateTest owner = new CallbackStateTest();
        owner.lambda().run();
        owner.anonymous().run();

        if (owner.events() != 2) {
            throw new AssertionError("Expected two events");
        }
    }
}
~~~

In this example, both forms increment **`CallbackStateTest`'s field** because the anonymous class explicitly uses `CallbackStateTest.this`. That makes refactoring feasible, yet evaluating the whole snippet still requires checking:

- Are `this` or `super` used elsewhere?
- Does the anonymous class have its own fields or helper methods?
- Does anything rely on `getClass()`, callback identity, or monitor locking?
- Is any reassigned local variable captured?
- **When**, how often, and on which thread does the callback run?
- Does it cause side effects like logging, mutating lists, or doing I/O?
- Is the target type a functional interface compatible with checked exceptions?

### Moving from Implicit `this` to Explicit Dependencies

To improve testability and avoid logic tied to `this` state, pass data into a pure function:

~~~java
import java.util.function.IntUnaryOperator;

class TaxCalculation {
    private int extraFee = 5;

    IntUnaryOperator implicit() {
        return value -> value + this.extraFee;
    }

    static int addFee(int value, int fee) {
        return value + fee;
    }

    IntUnaryOperator snapshot() {
        int fee = this.extraFee;
        return value -> addFee(value, fee);
    }
}
~~~

`implicit` reads `extraFee` **every time the callback runs**; if the field changes between invocations, results change. `snapshot` captures `fee` into an effectively final local variable **at callback creation time**, so every callback run uses the same number. The difference stems not from whether `IntUnaryOperator` is pure, but from **which data source is read and when**.

If domain semantics require fees to update in real time, a snapshot may be wrong. If consistent calculation under **a fixed policy version** is required, a snapshot makes the design clearer.

## 18. Practice Exercises

### Exercise 1 — Predict `this`

Predict without running the code first:

~~~java
class Exam {
    private String value = "outer";

    void run() {
        Runnable a = () -> System.out.println(this.value);
        Runnable b = new Runnable() {
            private String value = "inner";
            @Override
            public void run() {
                System.out.println(this.value);
                System.out.println(Exam.this.value);
            }
        };
        a.run();
        b.run();
    }
}
~~~

Question: what are the three printed lines? Explain which instance each `this` refers to and why `Exam.this` differs from `this` inside the anonymous class.

### Exercise 2 — Compile or Not?

Classify each snippet below as valid or error when placed inside an instance method:

~~~java
int threshold = 10;

java.util.function.IntPredicate p =
    x -> x > threshold;

// java.util.function.IntPredicate q =
//     threshold -> threshold > 0;

// Runnable r = () -> {
//     int threshold = 20;
// };
~~~

Next try reassigning `threshold = 15` while `p` still captures the variable. Predict the compiler message and explain what effectively final means.

### Exercise 3 — Predict State Read Timing

Create a class with a `rate` field. Write two callbacks:

- `() -> value * this.rate`: reads the field when the callback runs.
- Capture `final int snapshot = this.rate` and return `() -> value * snapshot`.

Change `rate` between two invocations. Compare the outputs, and state business scenarios suited to each approach.

### Exercise 4 — Safe Refactoring from Anonymous Class

Convert an anonymous-class `Comparator<String>` to a lambda without changing comparison order. Start from:

~~~java
java.util.Comparator<String> byLength =
    new java.util.Comparator<String>() {
        @Override
        public int compare(String a, String b) {
            return Integer.compare(a.length(), b.length());
        }
    };
~~~

Write the lambda version and test with strings of various lengths. Explain why this case is easier to convert than an anonymous class using `this` or its own fields.

### Exercise 5 — Anonymous Class with Its Own State

From the `IndependentState.counter()` example, create two counter instances and invoke them alternately. Explain why each instance holds separate state. Next build a lambda version using an `AtomicInteger` created inside the factory; verify that callbacks do not share the same counter when each factory call creates a new object.

### Exercise 6 — Synchronization Bug from Changing `this`

Given `LockOwner` in Section 11, identify what `synchronized(this)` locks in the lambda and in the anonymous class. Write a version using `private final Object lock` and require all reads/writes of `count` to use the same monitor. Explain why even a lambda with "zero compile errors" can break thread safety.

### Exercise 7 — Nested Lambda Inside an Anonymous Class

From `LexicalLocation.createdInsideAnonymousClass()`, add a `name` field in the enclosing class and a field of the same name in the anonymous class. Write a lambda inside `run()` printing `this.name` and `LexicalLocation.this.name`. Predict the output, then run to verify.

### Exercise 8 — Pure Callbacks vs. Side Effects

Write two ways to produce a list of squares of even numbers from `List<Integer>`:

1. Use `stream().filter(...).map(...).toList()` with pure callbacks.
2. Use an external list and append elements using a callback calling `add`.

Compare testability, shared state, and risks when switching the pipeline to `parallelStream()`. Suggest where to write logs or persist results if the business logic genuinely needs effects.

### Exercise 9 — Checking Correctness When Substituting Method References

Compare:

~~~java
java.util.function.Supplier<String> a =
    createTarget()::name;

java.util.function.Supplier<String> b =
    () -> createTarget().name();
~~~

Assume `createTarget()` logs a line and returns an object with a `name()` method. Determine when the log appears, how many times `createTarget()` is invoked after two calls to `get()`, and why substituting one for the other is unsafe if receiver creation has effects.

## 19. Checklist for Using Lambdas in Software Design

Before introducing a lambda into an API or replacing an anonymous class with a lambda:

1. **Identify the functional interface**: what types does the abstract method accept/return and what checked exceptions does it `throws`?
2. **Check where the lambda is declared**: what object/class do `this`/`super` refer to here?
3. **Check name scope**: does a lambda parameter or new local collide with an enclosing local variable?
4. **Check capture**: are local variables final/effectively final? Do captured references point to mutable data?
5. **Check instance state**: does the lambda read or mutate fields via `this`? Does that match purity expectations?
6. **Check execution timing**: does the callback run immediately, later, repeatedly, on another thread, or get consumed partially?
7. **Check identity/synchronization**: is `this` used as a lock or metadata? Can it be replaced with an explicit lock object or value?
8. **Check refactoring semantics**: does the anonymous class have its own fields/methods, `super`, or dedicated state?
9. **Check effects**: are clock reads, randomness, I/O, or data mutations confined to managed boundaries?
10. **Test behavior**: verify both return values and observable behavior such as invocation order, state changes, errors, and concurrency safety.

When you only need a pure value transformation, a **short lambda with meaningful parameter names** is usually most readable. When a callback carries dedicated state, needs self-managed lifecycle, or holds multiple responsibilities, a **clearly named class** is sometimes better than either a lambda or an anonymous class.

## Key Takeaways

**`this` in a Java lambda resolves in the lexical scope where the lambda appears; `this` inside an anonymous class method is the anonymous class instance.** `super` differs correspondingly. Lambdas do not open a separate naming layer like anonymous classes, so you cannot redeclare parameters/locals with the same name as an enclosing local variable. Both lambdas and anonymous classes capture only **final or effectively final** local variables, yet that **does not make captured mutable objects immutable**.

For **Functional Programming**, lambdas are merely a tool for passing a computation as a value; **purity comes from behavior**, not from `->` syntax. When writing or refactoring callbacks, clearly identify the **receiver of `this`**, **source of read state**, **execution timing**, **side effects**, and **concurrency contract**. Making those dependencies explicit makes Java code easier to reason about and test, while preventing subtle bugs that the compiler will not necessarily catch.
