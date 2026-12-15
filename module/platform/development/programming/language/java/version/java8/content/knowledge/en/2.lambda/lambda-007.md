# Lexical Scope, `this`, and `super` in Java Lambdas

## 1. Objectives

Lambdas were added in Java 8 to express behavior concisely as a **functional interface**. A crucial point when reading or refactoring lambdas: variable names, `this`, and `super` inside a lambda body are resolved according to the **enclosing lexical context**, unlike anonymous inner classes.

After this lesson, you will be able to:

- Explain lexical scope and how a lambda resolves local variables, parameters, fields, `this`, and `super`.
- Distinguish `this` in a lambda from `this` in an anonymous class.
- Understand the **final or effectively final** requirement when a lambda accesses outer local variables.
- Access the superclass via `super` inside a lambda when the enclosing context permits it.
- Recognize shadowing errors, static context constraints, shared state issues, and false assumptions about lambda object identity.
- Apply these rules properly in modern Java; these remain the semantics of lambdas, not an obsolete feature.

## 2. What Is Lexical Scope?

**Lexical scope** is how the compiler determines where a name is declared based on the source code structure surrounding where that name appears. It does not depend on which object invokes the lambda later.

Consider a lambda declared inside an instance method:

- A lambda has its **own parameters**, and may have a block body with its own local variables declared inside that block.
- A lambda is allowed to access names visible in the enclosing scope: method parameters, declared and definitely assigned local variables, and accessible fields and methods.
- For the **`this` and `super` keywords**, the lambda body uses the same meaning as at the surrounding declaration site; the lambda **does not create a new `this`**.
- A lambda may be passed around and run after the method that created it has returned; eligible local variables are captured, while fields belong to the object and can change.

Distinguish two points in time: **creating a lambda** returns a value of a functional interface type; **invoking the abstract method of the functional interface** executes the lambda body. Therefore, the name `this` inside does not switch to the object calling the functional interface.

Do not take "lexically scoped" to mean a lambda has no scope: parameters and locals declared *inside a lambda block* still have their own scope. The core difference from an anonymous class lies in how `this`, `super`, and outer names are interpreted.

## 3. Rules for `this` in a Lambda

`this` inside a lambda is interpreted as the **instance of the nearest lexically enclosing suitable class** at the location where the lambda is declared. Inside an instance method of `OrderService`, the expression `() -> this.orderId` accesses the `orderId` of that `OrderService` itself.

This has the following consequences:

- `this.field` accesses a field of the enclosing object; `this.method()` calls a method on that object.
- A lambda **has no `this` of its own** pointing to the object implementing the functional interface. Do not use `this` to inspect a lambda's identity or runtime class.
- When a lambda is declared in a **static context**, instance `this` is invalid; use passed-in data or construct an instance explicitly.
- When inside an inner class, `this` may refer to the inner-class instance. If the outer instance is needed, use a qualified expression such as `Outer.this`.
- A lambda can retain a reference to the enclosing instance longer than expected. For long-lived callbacks/listeners, consider object lifetimes and unregistration responsibilities to avoid retaining objects unnecessarily.

### Comparison with Anonymous Inner Classes

Given:

```java
Supplier<String> a = () -> this.toString();
Supplier<String> b = new Supplier<String>() {
    @Override public String get() {
        return this.toString();
    }
};
```

This is an **illustrative snippet that must be placed in an instance context** and requires `import java.util.function.Supplier;`.

In `a`, `this` is the enclosing instance. In `b`, `this` is the instance of the newly created anonymous class. If code inside the anonymous class wants to access the enclosing instance, in a valid context it can use `Outer.this`. The two `this.toString()` expressions are therefore not equivalent.

Comparison table:

| Aspect | Lambda | Anonymous class |
| --- | --- | --- |
| Has its own `this` instance? | No; uses `this` from the lexical context. | Yes; `this` is the anonymous class object. |
| Which class does `super` refer to? | Superclass of the enclosing class at a valid declaration site. | Superclass of the anonymous class itself. |
| Outer field names | Resolved according to lexical context. | Anonymous class can declare a same-named field and shadow the outer field. |
| Outer local variables | Must be final/effectively final. | Must also be final/effectively final. |
| Common use case | One behavior for a functional interface. | Needing a class body, own fields/methods, or an anonymous subtype. |
| Identity of created object | No promise of a fresh object per evaluation; avoid relying on identity. | `new` creates an anonymous class instance. |

**Note:** if a lambda is written **inside a method of an anonymous class**, the nearest enclosing class at the declaration site is that anonymous class itself. Lexical scoping always inspects the actual source structure rather than jumping to the "outermost class".

## 4. Rules for `super` in a Lambda

In a subclass instance context, `super.method()` uses the accessible superclass implementation according to Java rules. Placing that call inside a lambda **does not change which superclass is referenced**:

```java
class Parent {
    String title() { return "Parent"; }
}
class Child extends Parent {
    String title() { return "Child"; }

    java.util.function.Supplier<String> fromParent() {
        return () -> super.title(); // "Parent"
    }
}
```

This is an illustrative snippet with classes; to run separately, add a class with `main` or call `new Child().fromParent().get()`. `super.title()` uses the superclass member of **Child**, because the lambda is declared inside an instance method of Child.

In an anonymous class, `super` is resolved against the superclass of **that anonymous class**, not automatically the superclass of the outer Child. Therefore, replacing an anonymous class with a lambda without reviewing `this`/`super` can alter behavior.

Constraints to keep in mind:

- `super` is valid only where Java permits it in the corresponding lexical context; do not use `super` as an instance expression inside a static method.
- Java provides qualified `TypeName.super.member` syntax in specified contexts, and `InterfaceName.super.defaultMethod()` with specific default-method rules; do not extrapolate that arbitrary members of any class/interface can be called that way.
- Do not confuse `super` with ordinary dynamic dispatch via `this`: `super.method()` invokes the superclass implementation selection mechanism, whereas `this.method()` can still call an overriding method via object dispatch.

## 5. Complete Example: Same Enclosing Object, Two Ways to Represent Behavior

This example is designed to show `this`, `super`, local capture, mutable fields, and the anonymous class difference all at once. Create the file **`LambdaScopeDemo.java`**:

```java
import java.util.function.Supplier;

public class LambdaScopeDemo {
    static class Parent {
        String name() { return "Parent"; }
    }

    static class Child extends Parent {
        String name = "Child";
        int calls = 0;

        Supplier<String> lambda(String action) {
            String prefix = "lambda";
            return () -> {
                calls++;
                return prefix + " | action=" + action
                        + " | this.name=" + this.name
                        + " | super.name()=" + super.name()
                        + " | calls=" + calls;
            };
        }

        Supplier<String> anonymous() {
            return new Supplier<String>() {
                String name = "Anonymous";

                @Override
                public String get() {
                    return "anonymous | this.name=" + this.name
                            + " | Child.this.name=" + Child.this.name;
                }
            };
        }
    }

    public static void main(String[] args) {
        Child child = new Child();
        Supplier<String> f = child.lambda("read");

        System.out.println(f.get());
        System.out.println(f.get());
        System.out.println(child.anonymous().get());
    }
}
```

Run with JDK 17+ (all syntax above has worked since Java 8):

```bash
javac LambdaScopeDemo.java
java LambdaScopeDemo
```

Standard output:

```text
lambda | action=read | this.name=Child | super.name()=Parent | calls=1
lambda | action=read | this.name=Child | super.name()=Parent | calls=2
anonymous | this.name=Anonymous | Child.this.name=Child
```

**Point-by-point explanation:**

1. `child.lambda("read")` returns a `Supplier<String>`. The lambda body does not run when `f` is created; it executes when `f.get()` is called.
2. `this.name` in the lambda is `Child.name`, so it prints `Child`. The lambda has no separate `this` instance.
3. `super.name()` in the lambda calls `Parent.name()`, so it prints `Parent`, not `Child`'s override or field.
4. `prefix` and `action` are captured local/parameter variables; they are never reassigned after initialization, so they are **effectively final**.
5. `calls` is a **field of Child**, which can be incremented when the lambda executes. The same `child` is used in both `get()` calls, so it prints 1 then 2. This is a sequential example; do not conclude that incrementing a field is thread-safe when multiple threads invoke it concurrently.
6. In the anonymous class, `this.name` is the `Anonymous` field; `Child.this.name` explicitly targets the enclosing Child, producing two different values.

Key lesson: a lambda is created in a lexical context and stays tied to that context rather than carrying an independent `this` scope like an anonymous class.

## 6. Capturing Local Variables: `final` and `effectively final`

A local variable or method parameter used by a lambda from an outer scope must be **final** or **effectively final**. "Effectively final" means that even without writing the `final` keyword, the variable is not reassigned after a valid assignment according to Java rules and is definitely assigned before use.

Valid example (placed inside a suitable method or class):

```java
String prefix = "Hello";
java.util.function.Function<String, String> greet =
        name -> prefix + ", " + name;
// prefix is never reassigned: effectively final.
```

Example **intentionally failing to compile**:

```java
int next = 1;
java.util.function.Supplier<Integer> supplier = () -> next;
next++; // Error: next is no longer effectively final.
```

Not only `next++` outside, but also attempting `next++` **inside** the lambda violates the local capture rule. This rule applies to **local variables**, not identically to fields.

**Commonly confused point:** a reference variable can be effectively final while **the object it points to remains mutable**:

```java
java.util.List<String> items = new java.util.ArrayList<>();
Runnable addItem = () -> items.add("x");  // Valid.
addItem.run();                             // items contains "x".
// items = new java.util.ArrayList<>();   // Reassigning would be invalid.
```

This is illustrative code inside the same method block. Java restricts reassigning the *reference variable* `items`, without making the `ArrayList` immutable. Mutating object contents through the reference can cause side effects; when shared across threads, ensure proper synchronization or immutable design.

By the same token, `this.calls++` in the main example is valid because `calls` is a field. When callbacks run concurrently, the increment is not atomic and can race; consider eliminating shared mutable state, using `AtomicInteger`, or adding synchronization when a real model requires it.

### Capture and Loops

A traditional `for` loop counter is normally updated, so it cannot be captured directly because it is not effectively final:

```java
java.util.List<java.util.function.Supplier<Integer>> tasks =
        new java.util.ArrayList<>();
for (int i = 0; i < 3; i++) {
    int index = i;                // Fresh variable per iteration.
    tasks.add(() -> index);      // Valid: index is effectively final.
}
// When calling each Supplier: returns 0, 1, 2 in turn.
```

Writing `tasks.add(() -> i)` in the `for` loop above would fail to compile because `i` is incremented after each iteration. With an enhanced `for` (for-each) loop, the loop variable is a distinct variable per iteration and can be captured if not reassigned.

## 7. Shadowing: Colliding Variable and Field Names

A lambda is bound to its lexical scope, so you cannot arbitrarily redeclare the name of a local/parameter still in scope in the enclosing context.

Example **intentionally failing to compile**:

```java
String label = "outer";
java.util.function.Supplier<String> invalid = () -> {
    String label = "inner"; // Error: collides with outer scope local name.
    return label;
};
```

The same issue applies to lambda parameters: a `Function<String, String>` declaring a parameter with the same name as a local variable in scope causes a compilation error.

Conversely, a class field can be **shadowed** by a local/parameter. Use `this.field` to explicitly indicate the field:

```java
class NamePrinter {
    String label = "field";

    java.util.function.Function<String, String> format() {
        return label -> this.label + ":" + label;
        // this.label is the field; label is the lambda parameter.
    }
}
```

This snippet is a valid class without `main`; calling `new NamePrinter().format().apply("input")` yields `field:input`.

Prefer clear variable names, and when a field is shadowed, write `this.field` explicitly. Do not convert an anonymous class to a lambda just to make it shorter if doing so alters the meaning of unqualified names.

## 8. Static Contexts and Nested Scopes

In a static method, there is no enclosing class instance:

```java
class StaticExample {
    String title = "instance";

    static java.util.function.Supplier<String> legal() {
        String value = "local";
        return () -> value; // Valid: captures effectively final local.
    }

    // static java.util.function.Supplier<String> invalid() {
    //     return () -> this.title; // Error: this does not exist in static context.
    // }
}
```

In an instance context, a lambda nested inside another lambda still uses the `this` of the enclosing class, unless the lexical context lies inside another class (such as an anonymous/local/inner class). When nested classes are present and valid, `Outer.this` explicitly requests the outer instance.

`super` also depends on lexical context: a lambda inside a subclass instance method can use `super.method()`; moving that code into a static method does not magically make `super` available.

## 9. Lambdas, Method References, and Callback Design

In an instance context, when the goal is to turn an instance method call into a callback, you can use:

```java
Runnable a = () -> this.refresh();
Runnable b = this::refresh;
```

This is an **illustration** inside a class having an instance method `void refresh()`. Both expressions achieve the same invocation of `refresh` on the enclosing instance in this case. Method references are often cleaner when simply delegating to an existing method; lambdas are useful when multiple statements or intermediate logic are required.

When designing callbacks:

- Do not rely on `lambda.getClass().getName()` to identify business logic; the runtime class/identity of a lambda is not a reliable contract.
- Do not use reference equality or synchronize on a lambda object to represent task identity, because the runtime may reuse instances.
- If a callback captures `this`, think about object lifetime: a callback registered on a long-lived service can keep the enclosing object from being garbage-collected until the callback is unregistered.
- If a callback mutates captured fields/objects, check whether concurrent calls can happen. **Effectively final does not mean thread-safe**.
- For readability, prefer explicit `this` when name collisions are possible; do not force every anonymous class into a lambda when a dedicated class body is intentional.

## 10. Common Misconceptions

| Incorrect Claim | Correct Understanding |
| --- | --- |
| "Every lambda creates a new object, so `this` is that object." | `this` inside a lambda body is the lexically enclosing instance; never rely on the runtime identity of the functional-interface object. |
| "A lambda is shorthand for an anonymous class, so all `this`/`super` behave the same." | `this`/`super` semantics differ and must be checked when refactoring. |
| "Effectively final means the object is immutable." | Only reassignment of the captured local/parameter variable is restricted; the object's state may still change. |
| "You can directly capture `i` in `for (int i=...; i++)`." | `i` is incremented, so it is not effectively final; create a separate variable per iteration. |
| "Wherever a lambda is invoked, `this` becomes the caller object." | `this` is fixed by the lexical context at declaration time, not the caller at execution time. |
| "You can use `this` and `super` inside a lambda in a static method." | A static context has no enclosing instance for those instance expressions. |
| "A field incremented in a lambda is thread-safe." | Mutable fields can still suffer from race conditions. |

## 11. Applied Scenarios and Self-Check

**Scenario 1:** In `UserService`, you write `users.forEach(user -> this.audit(user))`. `this` is the `UserService` instance containing the lambda, not `user`. If you want behavior on each `user`, invoke it on the `user` object itself or an appropriate method.

**Scenario 2:** You replace an anonymous `Runnable` that uses `this.toString()` with `() -> this.toString()`. Previously `this` was the anonymous `Runnable`; afterward it is the enclosing class instance. Review any observable effect before making the change.

**Scenario 3:** Inside `Child extends Parent`, a lambda calls `super.validate()`. This is a call in Child's context to the appropriate superclass, not to a superclass of the functional interface.

**Scenario 4:** A method returns a callback capturing local `message`; the method finishes before the callback runs. This is valid as long as `message` is definitely assigned and effectively final. The callback can continue using the captured value; it does not turn the local variable into a reassignable variable.

**Scenario 5:** `this` is retained by a listener registered with a long-lived service. Identify who owns the listener, when it is registered/unregistered, and whether a callback capturing only the needed data can replace capturing the entire object.

## 12. Conclusion and References

In Java 8 lambdas, **`this` and `super` carry the meaning of the enclosing lexical context**, and captured locals must be `final` or `effectively final`. This foundation remains applicable in modern Java when working with Streams, event handlers, async callbacks, dependency injection, or functional interfaces.

Remember three questions before refactoring: **(1)** Which class/instance do `this`/`super` actually point to? **(2)** Are captured variables valid and do they hold mutable state? **(3)** Where and when is the callback called, and is state shared across threads?

Specification references: [Java Language Specification, §15.27 Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27), especially §15.27.2 on lexical context and capture; [JLS §4.12.4: final variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.4). The rules presented are stable Java semantics and do not use deprecated APIs.
