# `var` Preserves the Type of an Anonymous Class (Java 10+)

## 1. Lesson Objectives

Since Java 10, Java supports **local-variable type inference** through `var`. A special case that remains useful in modern Java versions is: **when directly assigning an anonymous class creation expression to a `var` variable, the compiler preserves the actual type of that anonymous class**, including new members declared inside the class body.

Because of this, code can invoke a method or read a field that exists only on the anonymous class right where the local variable is used. If the same object is declared with a supertype such as `Object` or an interface, those custom members are usually not accessible through the supertype reference.

After this lesson, you should understand:

- What an anonymous class is, and why its type name cannot be written in normal Java source code.
- How `var` helps preserve the **static type of an anonymous class**.
- Why the same object can have its custom methods called through `var` but not through `Object`/an interface.
- Limitations when returning the object from a method, assigning to a supertype, combining multiple anonymous classes, or using lambdas.
- When to use this technique in real code, and when to choose a named class, record, or interface.

This feature has existed since **Java 10 (JEP 286)** and is still supported by the modern Java language; there is no need to rely on deprecated APIs or legacy mechanisms to demonstrate it.

## 2. What Is an Anonymous Class?

An anonymous class is a class **declared and instantiated right inside an expression** of the form `new SuperClass() { ... }` or `new SomeInterface() { ... }`. It does not have a class name given by the programmer to use as a type in other declarations.

Example:

```java
Object info = new Object() {
    String name = "Java";
    int version = 10;

    String label() {
        return name + " " + version;
    }
};
```

This is an actual instance of an anonymous class **extending `Object`**. The anonymous class declares additional fields `name`, `version`, and a method `label()`. However, the variable `info` in the snippet above is declared with **static type `Object`**.

Therefore, the following line does not compile:

```java
// System.out.println(info.label()); // INVALID: Object does not declare label()
```

Even though the runtime object actually has `label()`, Java decides which members are allowed to be called **from the static type of the receiver expression**. The `Object` type does not have a `label()` method. The compiler does not automatically look through the `Object` type to expose members that exist only in an anonymous subclass.

On the other hand, inherent methods of `Object` such as `toString()`, `hashCode()`, and `getClass()` can still be called through `info` because they belong to the `Object` type.

## 3. `var` Preserves the Type of the Anonymous Class

Rewritten using `var`:

```java
var info = new Object() {
    String name = "Java";
    int version = 10;

    String label() {
        return name + " " + version;
    }
};

System.out.println(info.label());   // Java 10
System.out.println(info.version);   // 10
```

These are **statements to be placed inside a method body or initializer block**, not a complete Java file. They show the difference:

- With `Object info = ...`, the static type of the variable has been **restricted to `Object`**; `label()` and `version` are not in the API visible from the variable.
- With `var info = ...`, the compiler infers the **concrete anonymous class type** from the initializer expression. This type has no name that can be written in source code, yet the compiler still knows all members declared in it.
- After inference, `info` is a variable **with a fixed static type**. It does not change types based on subsequent usage.

The technical concept for this case is a **non-denotable type**: a type that the compiler can describe, check, and use, but for which the programmer cannot write a directly corresponding type name at the declaration site. `var` helps preserve that unnameable type in a local variable.

Note: `var` **does not create the anonymous class**. The class is created by the `new Object() { ... }` syntax. `var` only changes how the type of the **reference variable** to that instance is declared; the object, scope, member accessibility, and normal Java rules remain unchanged.

## 4. Comparing Three Ways to Declare the Reference

Consider an anonymous class that implements `Runnable` and declares an additional method `description()`:

```java
var task = new Runnable() {
    @Override
    public void run() {
        System.out.println("running");
    }

    String description() {
        return "daily-report";
    }
};

task.run();                         // Valid: from Runnable
System.out.println(task.description()); // Valid: custom member
```

However:

```java
Runnable taskAsInterface = task;
taskAsInterface.run();              // Valid
// taskAsInterface.description();    // INVALID at compile time
```

A comparison:

| Declaration | Static type used by compiler | Call `run()` | Call `description()` |
| --- | --- | --- | --- |
| `var task = new Runnable() { ... }` | Concrete anonymous class type | Yes | Yes, because the inferred type contains this method |
| `Runnable task = new Runnable() { ... }` | `Runnable` | Yes | No, `Runnable` does not declare that method |
| `Object task = new Runnable() { ... }` | `Object` | Cannot call `run()` directly | No |

All three forms can refer to an **instance of the anonymous class**, but the **static type contract at the call site** differs. `var` does not disable modifiers such as `private`, `protected`, or package access; members must still be legally accessible under language rules.

This is a good example of two concepts that must be kept separate:

- **Runtime type**: the actual class of the created object.
- **Static type**: the type used by the compiler to check expressions and method calls.

When assigning a reference from a `var` variable to `Object` or `Runnable`, **the object does not change and is not copied**; only the static type of the receiving variable changes.

## 5. Complete Runnable Example from Java 10

Create the file **`AnonymousTypeDemo.java`**:

```java
public class AnonymousTypeDemo {
    private static Object passThrough(Object value) {
        return value;
    }

    public static void main(String[] args) {
        var ticket = new Object() {
            String product = "Notebook";
            int quantity = 2;
            int unitPrice = 75;

            int total() {
                return quantity * unitPrice;
            }

            String summary() {
                return product + " x" + quantity + " = " + total();
            }
        };

        System.out.println(ticket.summary());
        System.out.println("quantity=" + ticket.quantity);

        var alias = ticket;
        System.out.println("alias.total=" + alias.total());

        Object wide = ticket;
        System.out.println("runtime anonymous=" + wide.getClass().isAnonymousClass());

        var fromMethod = passThrough(ticket);
        System.out.println("returned as Object=" + fromMethod.getClass().isAnonymousClass());

        var job = new Runnable() {
            @Override
            public void run() {
                System.out.println("running job");
            }

            String details() {
                return "nightly";
            }
        };

        System.out.println(job.details());
        Runnable interfaceView = job;
        interfaceView.run();
    }
}
```

Compile with Java 10 syntax/semantics and run:

```bash
javac --release 10 AnonymousTypeDemo.java
java AnonymousTypeDemo
```

**Exact** stdout output:

```text
Notebook x2 = 150
quantity=2
alias.total=150
runtime anonymous=true
returned as Object=true
nightly
running job
```

Explanation:

1. `ticket` is inferred as the anonymous class type extending `Object`, which also declares `summary()`, `total()`, and the field `quantity`. Therefore both `ticket.summary()` and `ticket.quantity` are valid.
2. `var alias = ticket;` infers the same static anonymous class type as `ticket`. Thus `alias.total()` remains valid; `alias` and `ticket` refer to the same object, with no automatic copy.
3. `Object wide = ticket;` keeps the runtime object unchanged. `wide.getClass().isAnonymousClass()` returns `true`, but calling `wide.summary()` directly **will not compile**, because the static type of `wide` is `Object`.
4. `passThrough` has a declared return type of `Object`; therefore `var fromMethod = passThrough(ticket);` infers `Object`. The method returns the exact original anonymous object, but static type information about `summary()` is no longer present on the returned value.
5. `job` is inferred as an anonymous class **implementing `Runnable`** and additionally containing `details()`. `job.details()` is valid, whereas through `Runnable interfaceView` only the methods of that interface such as `run()` remain visible.

The program runs without needing reflection to invoke custom members of the anonymous class: the compiler already has the appropriate type information from the `var` declaration. The `getClass().isAnonymousClass()` call in the example is only used to verify the runtime nature of the object; it is not the mechanism that allows `summary()` or `details()` to compile.

## 6. Preserving and Losing Type Information: Expression by Expression

### 6.1. Assigning to another `var` variable can preserve the type

```java
var original = new Object() {
    int answer() {
        return 42;
    }
};
var secondName = original;

System.out.println(secondName.answer()); // 42
```

When `secondName` is declared from `original`, the type of the initializer is the static anonymous class type already inferred for `original`. Therefore the `answer()` member remains visible.

### 6.2. Declaring a supertype or casting narrows the visible API

```java
Object asObject = original;
var inferredObject = (Object) original;

// asObject.answer();       // INVALID: Object does not declare answer()
// inferredObject.answer(); // INVALID: the initializer side is cast to Object
```

What decides is the **static type of the initializer expression**. The `var` keyword cannot trace back the concrete class type from the runtime object after the expression has been cast to `Object`.

### 6.3. Methods with a supertype return contract

```java
static Object expose(Object value) {
    return value;
}

// In another method:
// var result = expose(original); // result has type Object.
// result.answer();               // INVALID: Object does not have answer().
```

This snippet illustrates a method signature and a few call lines, not a standalone program. Once an API publishes its return type as `Object`, the caller can only use the `Object` API without other appropriate checking/casting operations. An anonymous class type cannot be written directly as the return type in a method signature, because that class has no source name to declare.

If custom methods need to be used across **multiple methods, multiple files, or multiple modules**, define an explicit interface or named type.

## 7. Two Anonymous Classes with the Same Members Are Still Two Different Types

Consider:

```java
var first = new Object() {
    String label() {
        return "A";
    }
};
var second = new Object() {
    String label() {
        return "B";
    }
};

System.out.println(first.label());  // A
System.out.println(second.label()); // B
// first = second; // INVALID: the two new expressions create two distinct anonymous class types
```

Both anonymous classes extend `Object` and both have a `label()` method. However, each `new Object() { ... }` expression declares a **separate anonymous class**. Java has a **nominal typing** system and does not treat two classes as automatically compatible just because the shapes of their methods match.

Therefore `first = second;` is not a valid assignment between two different anonymous types. If you want to handle both through a common contract, declare an interface:

```java
interface Labelled {
    String label();
}

Labelled first = new Labelled() {
    @Override
    public String label() {
        return "A";
    }
};

Labelled second = new Labelled() {
    @Override
    public String label() {
        return "B";
    }
};

first = second; // Valid: both have static type Labelled
```

This snippet only illustrates declaring an interface and statements that must be placed in a valid Java context; when placed in the same file, `Labelled` and the variables must be arranged in valid classes/methods. The main takeaway: **use a named interface to express shared operations**, while `var` is convenient when you only need to keep an anonymous type locally.

## 8. Conditional Expressions with Two Different Anonymous Classes

The following case looks like each branch declares `read()`, yet still does not allow calling `read()` on the resulting variable:

```java
boolean flag = true;

var combined = flag
        ? new Object() {
            int read() {
                return 1;
            }
        }
        : new Object() {
            int read() {
                return 2;
            }
        };

// combined.read(); // INVALID: the common static type does not expose read()
```

In this specific example, the conditional operator `?:` must determine **a single common type** for the two branches, which are two independent anonymous classes both extending `Object`. The inferred type for `combined` is `Object`; therefore there is no `read()` method in the visible API, even though the runtime object in the chosen branch has that method.

**A better approach when the same behavior is needed**:

```java
interface Reader {
    int read();
}

Reader combined = flag
        ? new Reader() {
            @Override
            public int read() {
                return 1;
            }
        }
        : new Reader() {
            @Override
            public int read() {
                return 2;
            }
        };

System.out.println(combined.read()); // 1 if flag == true
```

Or more concisely for a single functional method, you can use `IntSupplier` built into the standard library:

```java
java.util.function.IntSupplier supplier =
        flag ? () -> 1 : () -> 2;

System.out.println(supplier.getAsInt()); // 1 if flag == true
```

The two snippets above are **illustrative code placed in a Java context with an appropriate `flag` variable**. The choice depends on your goal: if you need an API with a stable name, use an interface; if you need a simple function and functional representation, use a functional interface/lambda.

## 9. `var` with an Anonymous Class Differs from `var` Directly Assigned a Lambda

An anonymous class creates an object with a concrete class type:

```java
var runnable = new Runnable() {
    @Override
    public void run() {
        System.out.println("Hello");
    }
};
runnable.run(); // Valid
```

But this snippet is **invalid**:

```java
// var runnable = () -> System.out.println("Hello");
// COMPILE ERROR: a lambda needs a functional interface target.
```

A standalone lambda expression does not provide a sufficient target type for `var` to infer. When you need a lambda, specify the functional interface explicitly:

```java
Runnable runnable = () -> System.out.println("Hello");
runnable.run();
```

Or provide a target type with an appropriate cast:

```java
var runnable = (Runnable) () -> System.out.println("Hello");
runnable.run();
```

In the final example, `runnable` is inferred as type `Runnable`, **not** an anonymous class type with extra custom members. The compiler processes the lambda according to the functional interface contract.

Since Java 11, the `var` syntax can also be used in **lambda parameter declarations** with specific conditions; that is a different capability and does not automatically make `var function = () -> ...` valid. The core concepts of this lesson begin in Java 10 and still apply in modern Java.

## 10. Access Scope, Immutability, and Lifecycle

The convenience of `var` does not change fundamental design rules.

**Local scope.** `var` is used for local variables with an initializer inside methods, constructors, or initializer blocks. It is not valid as the declared type of an instance field, static field, method parameter, or return type. Therefore you can keep an anonymous type within a method, but you cannot use `var` to declare a public field to publish that type.

**Member access.** Members declared in an anonymous class can be called when the static type is appropriate **and** Java access rules allow it. `var` does not automatically make a `private` member of another class public.

**Variables remain mutable without `final`.** Example:

```java
var counter = new Object() {
    int value = 0;

    void increment() {
        value++;
    }
};

counter.increment();
System.out.println(counter.value); // 1
```

`var` does not make the `value` field immutable, does not add thread-safety, and does not create a snapshot. If you need to prevent reassigning the reference, you can write `final var counter = new Object() { ... };`; even then, mutable state inside the object can still change.

**Capturing outer variables.** An anonymous class can access local variables in an enclosing scope when those variables are `final` or *effectively final*:

```java
String prefix = "ID-";

var formatter = new Object() {
    String format(int id) {
        return prefix + id;
    }
};

System.out.println(formatter.format(7)); // ID-7
// prefix = "NEW-"; // If this assignment is added, prefix is no longer effectively final.
```

That is Java's existing capture rule, not an exception introduced by `var`.

**Runtime class names.** The compiler/JVM may generate internal names for anonymous classes, but you should not rely on `getClass().getName()` or names like `Outer$1` as a stable contract. Reordering declarations or changing build tools can cause generated names to change. When you need to identify an object type in an API, use a named type or explicit business metadata.

## 11. When Should This Technique Be Used?

This technique is valuable when an object serves only **a short algorithm, within the same scope**, and its structure is immediately visible at the declaration:

```java
var stats = new Object() {
    int success = 0;
    int failure = 0;

    int total() {
        return success + failure;
    }
};

stats.success++;
stats.failure++;
System.out.println(stats.total()); // 2
```

This snippet illustrates how to bundle some local state with accompanying behavior while still accessing members of the anonymous class thanks to `var`. This does not mean it is the best choice for **every** temporary group of data: if only one or two variables are needed, using regular local variables may be clearer.

Consider choosing a **named class, record, interface, or DTO type** when:

- The object must appear in an API signature or be returned and used in multiple places.
- Multiple implementations need to be interchangeable through a common contract.
- The structure starts accumulating many fields/methods, complex logic, or needs independent testing.
- Serialization, mapping, reflection, or framework interaction with explicit metadata is needed.
- Stability and clarity matter more than taking advantage of an unnameable type in source code.

In Java 17+, `record` is a suitable choice for many reference-level immutable *data carriers*; however, `record` does not automatically provide deep immutability for every field holding a mutable object. It is a different API design tool from anonymous classes and is not syntax available in Java 10.

## 12. Common Mistakes

1. **Thinking `var` always infers the supertype.** With a direct initializer of `new Object() { ... }`, the anonymous class type is preserved, not automatically downgraded to `Object`.
2. **Thinking `var` changes types at runtime.** Java still performs static type checking at compile time. A variable declared from an expression of type `Object` remains `Object` even when it points to an instance of an anonymous class.
3. **Thinking two anonymous classes with the same methods are the same type.** Each anonymous class declaration expression creates a new distinct type; they cannot be assigned back and forth merely based on matching member structures.
4. **Equating anonymous classes with lambdas.** An anonymous class has a class body and can contain additional members; a lambda is an expression that requires a functional interface target and cannot be directly assigned to `var` without a target type.
5. **Returning an object through a method of type `Object` and expecting `var` to recover custom members.** `var result = methodReturningObject();` infers `Object` from the **declared return type**, not from the runtime class.
6. **Using an anonymous type for a long-lived API.** An unnameable type fits a local scope; an API that needs to publish capabilities should use a named interface/class.
7. **Forgetting visibility and effectively final rules.** `var` does not alter the access permissions or variable capture rules of anonymous classes.
8. **Relying on compiler-generated class names.** Names such as `$1` are neither business identifiers nor a safe API contract.

## 13. Self-Check

**Question 1.** Why is this snippet valid?

```java
var item = new Object() {
    String code() {
        return "A1";
    }
};
System.out.println(item.code());
```

**Answer:** `var` preserves the static type of the anonymous class directly created by the initializer; the compiler knows the `code()` method.

**Question 2.** Why does the following snippet fail to compile even though the object has the same contents?

```java
Object item = new Object() {
    String code() {
        return "A1";
    }
};
// item.code(); // error
```

**Answer:** The variable has static type `Object`, and `Object` does not expose `code()`.

**Question 3.** With `var next = item;`, if `item` has the static type of an anonymous class, can `next` use custom members of that class?

**Answer:** Yes, if the member is legally accessible, because the type of the initializer `item` is already that anonymous class type.

**Question 4.** Do two `new Object() { int id() { return 1; } }` expressions placed in two locations have the same type?

**Answer:** No. They create two separate anonymous class types despite having the same method name and signature.

**Question 5.** Is `var consumer = (Runnable) () -> System.out.println("go");` valid, and what is the inferred type?

**Answer:** Valid because the cast provides a functional interface target for the lambda. The type of the variable is `Runnable`.

**Question 6.** If you want to return an object supporting `total()` through an API so the caller can invoke `total()` directly, what type should be published?

**Answer:** Define a named interface/class/record with an appropriate contract, instead of returning an anonymous class object under type `Object`.

## Official References Still in Effect

- [OpenJDK — JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286): specification of the `var` feature since Java 10, including non-denotable types such as anonymous classes.
- [OpenJDK — Local Variable Type Inference FAQ](https://openjdk.org/projects/amber/guides/lvti-faq): `var` infers only from the initializer; Java remains statically typed.
- [OpenJDK — Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): how to use `var` clearly and avoid creating confusing types.
- [Java Language Specification — ```14.4 Local Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): local variable declarations and type inference rules.
- [Java Language Specification — ```15.9.5 Anonymous Class Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.9.5): anonymous class declarations and their members.
