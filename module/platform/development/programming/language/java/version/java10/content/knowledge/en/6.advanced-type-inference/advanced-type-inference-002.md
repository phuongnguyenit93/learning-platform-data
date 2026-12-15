# Java 10 — Accessing Additional Members of an Anonymous Class via a Local Variable

## 1. Objectives and Context

In Java, an **anonymous class** is a class defined right at an object creation expression, without a type name that can be written directly in source code. That class can declare additional fields and methods alongside the members inherited or implemented from its supertype.

Since **Java 10**, **local-variable type inference** (`var`, JEP 286) preserves the specific type of an anonymous class object within the scope of a local variable. Therefore, code can call **the additional members** of the anonymous class itself through the `var` variable, even when `Object` or the parent interface does not declare those members.

This is a rule that remains in effect in modern Java versions. However, this capability is best suited to a very small scope; when sharing behavior across classes or building a public API, you should declare a named type and an explicit contract.

After this lesson, you can:

1. Distinguish the **static type** inferred from `new Object() { ... }` from the supertype `Object`.
2. Access custom fields/methods declared by an anonymous class via a `var` local variable.
3. Explain why the same object held by an `Object`/`Runnable` reference cannot have additional methods called on it.
4. Distinguish **direct initialization with an anonymous class** from receiving an object via a method that returns a supertype.
5. Recognize the limitations: an anonymous type has no name for use in APIs, does not replace interface polymorphism, and cannot be assigned another anonymous class merely because their methods match.
6. Choose a named class or interface when code grows beyond a local scope.

## 2. Why Can an Anonymous Class Declare Additional Members?

An expression such as the following creates an anonymous subclass of `Object` and an instance of that class:

```java
new Object() {
    int amount = 0;

    void add(int value) {
        amount += value;
    }

    int total() {
        return amount;
    }
}
```

This is an **illustrative expression** that must appear in a value-using context, such as an initializer. The field `amount` and methods `add` and `total` are members **declared on the anonymous class**; they are **not** added to the API of `java.lang.Object`.

Anonymous classes have existed in Java long before Java 10. What Java 10 brings here is the local variable declaration syntax with `var` and type inference rules that allow **preserving the anonymous class type at compile time**, even though the programmer cannot write that type's name in source code.

### 2.1. Before and after using `var`

These two declarations create objects with similar structures, yet the **variables have different static types**:

```java
// The type of conventional is Object.
Object conventional = new Object() {
    void greet() {
        System.out.println("Hello");
    }
};

// The type of inferred is the generated anonymous class type itself.
var inferred = new Object() {
    void greet() {
        System.out.println("Hello");
    }
};

inferred.greet();       // Valid since Java 10
// conventional.greet(); // COMPILE ERROR: Object does not have greet()
```

This is an **illustrative snippet placed inside a method**, not a standalone Java file. The erroneous call line is commented out so the remainder can compile.

With `Object conventional`, the compiler only permits calling members present on `Object` and accessible through that type. With `var inferred`, the compiler infers the **actual type of the initializer expression** as the anonymous class, so `greet()` is visible.

**Key point:** `var` is not dynamic typing, does not defer type checking to runtime, and does not alter the object. Both cases are statically type-checked by Java; the difference lies in the **declared type of the variable**.

## 3. Type Inference Rules Behind `var`

According to local variable declaration rules in the Java Language Specification, when writing:

```java
var name = initializer;
```

the compiler determines the type of `initializer` in the appropriate context and then uses the inferred type for the local variable. In the case of:

```java
var helper = new Object() {
    String message() {
        return "Hello";
    }
};
```

the type of `new Object() { ... }` is a **distinct anonymous class type**, not simply `Object`. `helper.message()` is therefore accepted.

The type of an anonymous class is an example of a **type that cannot be written directly in source code (non-denotable type)**. Being able to infer this type **does not turn Java into a structural typing language**: two anonymous classes both declaring `message()` are still two different types.

### 3.1. Three points in time to distinguish

- **Variable declaration:** The type is inferred **once** from the initializer; subsequent assignments do not change the inferred type.
- **Access checking:** A call `helper.message()` is checked based on the **static type of the variable `helper`**.
- **At runtime:** The JVM holds the actual object belonging to the anonymous class; declaring the reference variable as `Object` does not delete the method from the class, it only makes that method absent from the **API visible through the `Object` reference**.

This is why the same instance can be held in two variables while only one variable sees the additional member:

```java
var local = new Object() {
    int answer() {
        return 42;
    }
};
Object asObject = local;

System.out.println(local.answer());     // Valid
// System.out.println(asObject.answer()); // ERROR: Object does not have answer()
```

This snippet can be placed in `main`; when run it prints `42`.

### 3.2. Does `var` on an alias preserve the anonymous class type?

**Yes**, if the expression assigned to the alias still has the static type of the anonymous class:

```java
var first = new Object() {
    int score = 10;
    int getScore() {
        return score;
    }
};

var second = first;
System.out.println(second.getScore()); // 10
```

`second` receives the type inferred from the expression `first`, so `getScore()` can still be called. Conversely:

```java
Object third = first;
// third.getScore(); // Invalid because third has type Object
```

The difference is based on the **static type of the initializer expression**, not on the variable name or object identity.

## 4. Runnable Program: Accessing Additional Fields and Methods

Save the source code to the file **`AnonymousMembersDemo.java`**.

```java
public class AnonymousMembersDemo {

    public static void main(String[] args) {
        // The inferred static type is the anonymous class itself.
        var progress = new Object() {
            String topic = "Java 10";
            int completed;

            void add(int amount) {
                completed += amount;
            }

            String summary() {
                return topic + ": " + completed;
            }
        };

        // Object does not have add(), summary(), or completed.
        // But the progress variable has the anonymous class type, so they can be called.
        progress.add(2);
        progress.add(3);

        System.out.println(progress.summary());
        System.out.println("completed=" + progress.completed);

        // var also preserves this type when initialized from a variable of that type.
        var sameType = progress;
        sameType.add(1);
        System.out.println("fromAlias=" + sameType.summary());

        // Similar example with an anonymous class implementing Runnable.
        var task = new Runnable() {
            int runs;

            @Override
            public void run() {
                runs++;
            }

            int timesRun() {
                return runs;
            }
        };

        task.run();
        task.run();
        System.out.println("anonymousTask=" + task.timesRun());

        // Upcast to interface: still the same object,
        // but the API on the narrowed variable has only what Runnable allows.
        Runnable narrowed = task;
        narrowed.run();
        System.out.println("afterInterface=" + task.timesRun());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 AnonymousMembersDemo.java
java AnonymousMembersDemo
```

**Exact stdout:**

```text
Java 10: 5
completed=5
fromAlias=Java 10: 6
anonymousTask=2
afterInterface=3
```

Explanation:

1. `progress` is declared with `var` and initializer `new Object() { ... }`. Because the inferred type is the anonymous class, the members `add`, `summary`, and `completed` are all accessible.
2. After `add(2)` and `add(3)`, the total is 5. `sameType` refers to the **same object**, so `sameType.add(1)` increases the total to 6.
3. `task` is inferred as an anonymous class **implementing `Runnable`**, not just `Runnable`. Thus both `run()` (from the contract) and `timesRun()` (the additional method) can be called.
4. `narrowed` holds the same instance as `task` but is declared as `Runnable`. `narrowed.run()` still executes and increments the counter inside the object; afterward `task.timesRun()` reports 3.
5. If you uncomment and write `narrowed.timesRun()`, the compiler reports an error because **the `Runnable` interface does not declare that method**.

This program only uses language features/APIs that already existed in Java 10, even though `--release 17` is chosen as a modern Java level for practice. If you have a JDK supporting `--release 10`, this same source code can also be compiled with:

```bash
javac --release 10 AnonymousMembersDemo.java
java AnonymousMembersDemo
```

In the example above, no reflection, external libraries, or preview flags are needed.

## 5. Cases Where Additional Members "Disappear" from the Visible API

### 5.1. Declaring with the supertype from the start

```java
Object info = new Object() {
    String label() {
        return "local";
    }
};

// info.label(); // COMPILE ERROR
System.out.println(info.getClass() != Object.class); // true
```

The fact that the runtime object has its own class **does not** turn the static declaration `Object info` into the anonymous class. `Object` does not have `label()`. `getClass()` shows that the runtime type differs from `Object`, but using `getClass()` does not unlock calling new members through the `Object` type.

### 5.2. Casting to a supertype before inference

```java
var info = (Object) new Object() {
    String label() {
        return "local";
    }
};

// info.label(); // COMPILE ERROR
```

Here the initializer is a **cast expression of type `Object`**, so `var` infers `Object`. The `var` keyword does not "see through" the cast to recover the anonymous class type.

### 5.3. Receiving an instance via a method returning a supertype

```java
static Object create() {
    return new Object() {
        String label() {
            return "local";
        }
    };
}

// Inside the calling method:
var info = create();
// info.label(); // ERROR: the static type of create() is Object
```

These are **code fragments placed in an appropriate class**, not a standalone program. `create()` returns `Object`, so `var info` infers `Object` regardless of what runtime class is created inside the method.

Similarly, if a method declares a return type of `Runnable` or a custom interface, the call site only sees the API of that return type. When `label()` needs to be called from outside, put the method in a **named** interface/class instead of relying on details of the anonymous class.

### 5.4. Two anonymous classes with the same shape are still different types

Example **intentionally not compiling**:

```java
var first = new Object() {
    void reset() {}
};

first = new Object() {
    void reset() {}
}; // ERROR: the second anonymous class is a different type
```

Each anonymous class creation expression declares a distinct class. Having the same `reset` name does not mean the classes are assignment-compatible. Type inference with `var` **is still nominal type checking**, not structural comparison of method lists.

This is also why anonymous classes should not be used as a way to create "arbitrary object types" across different layers of a program. If multiple places need the same contract, defining a named interface/class is more stable and maintainable.

## 6. Why Should This Feature Only Be Used Locally?

### 6.1. Limitations of `var`

Java 10's `var` is used in appropriate local variable declaration contexts (variables in blocks, loops, `try-with-resources` resources). It cannot be written as the type of:

- Fields: `var progress = ...;` directly as a class field is invalid.
- Regular method parameters: `void run(var input)` is invalid.
- Method return types: `var create() { ... }` is invalid.

For a method to return an object and let the caller access its methods, the return type must be a **valid named type or a type expressible in a declaration**, usually a class/interface. You cannot write the exact name of an anonymous class in a return declaration because that class has no Java source name.

### 6.2. Reasons to keep examples small

- **Readability:** Readers must read the entire initializer to know what methods `var progress` has.
- **Refactorability:** When moving code into a factory that returns a supertype, calls to additional methods will no longer compile.
- **Not an API:** You cannot describe a public contract based on an unnamed anonymous type.
- **Hard to reuse:** Two creations of anonymous classes with the same shape are still two separate types.
- **Does not replace encapsulation:** New data fields or methods must still obey Java access rules; `var` does not bypass `private`, package visibility, or type constraints.
- **Not immutable:** `var` only infers the type; fields in the example can be mutated. If you want the reference not to be reassignable, use `final var`, though even that does not make the object immutable.

### 6.3. When is it reasonable to use?

A reasonable use case is a **one-off helper with a small number of behaviors, existing only within a short method**, such as a counter for experimentation or local processing. When helper methods proliferate, need to be shared across methods, or require independent testing, consider creating a named type.

Distinguish between two goals:

- **Wanting to operate locally with a few fields/methods:** `var` + anonymous class can be concise and appropriate.
- **Wanting a model with a contract, called from multiple places:** a named class/interface is the maintainable choice.

## 7. Alternative Designs When Behavior Needs Longer-Term Use

### 7.1. Named local class

If a piece of local processing already has substantial state and methods, a local class lets you specify a named type while keeping usage scoped to the method.

Standalone file **`LocalClassAlternative.java`**:

```java
public class LocalClassAlternative {
    public static void main(String[] args) {
        class Counter {
            private int value;

            void add(int delta) {
                value += delta;
            }

            int total() {
                return value;
            }
        }

        var counter = new Counter();
        counter.add(4);
        counter.add(2);

        System.out.println("total=" + counter.total());
    }
}
```

```bash
javac --release 17 LocalClassAlternative.java
java LocalClassAlternative
```

```text
total=6
```

Here `var` infers **`Counter`**, a named local class, instead of an anonymous class. It remains a statically typed local variable declaration and does not require exposing this class as public API.

### 7.2. Named interface when an explicit contract is needed

**Design fragment** example, placing the following declarations in valid Java scopes:

```java
interface CounterService {
    void add(int amount);
    int total();
}

CounterService counter = new CounterService() {
    private int current;

    @Override
    public void add(int amount) {
        current += amount;
    }

    @Override
    public int total() {
        return current;
    }
};

counter.add(5);
System.out.println(counter.total()); // 5
```

The `CounterService` declaration must reside inside a class or at package level; the creation of `counter` is placed in an appropriate method/initializer. Callers do not need to rely on inferring the anonymous class: they only need to know the `CounterService` interface. When you want to swap implementations in the future, code depending on the interface continues to work.

### 7.3. When only a single behavior is needed, consider a lambda

If the problem involves only **one behavior** without needing to declare extra state/methods outside the contract, a functional interface + lambda is usually more concise than an anonymous class:

```java
java.util.function.IntUnaryOperator twice = n -> n * 2;
System.out.println(twice.applyAsInt(4)); // 8
```

A lambda has a **functional interface target type**. Do not confuse this rule with `var`'s capability: writing `var twice = n -> n * 2;` is still **invalid** because a standalone lambda has no target type. An anonymous class with additional members and a lambda used via an interface are two different tools and should not be swapped merely to chase shorter syntax.

## 8. Common Errors and Misconceptions

| Misconception | What is actually true |
|---|---|
| "`var` is a dynamic type so any runtime method can be called." | `var` infers a **static type** at compile time; only members accessible under the inferred type can be called. |
| "`Object x = new Object() { ... };` can also call additional methods." | `x` has type `Object`; additional methods are not part of the `Object` API. |
| "Java 10 itself newly added anonymous classes." | Anonymous classes have existed for a long time; Java 10 added **local-variable type inference** allowing the anonymous type to be preserved. |
| "`var x = (Object) new Object() { ... };` still preserves the anonymous type." | The cast gives the initializer type `Object`, so `var` infers `Object`. |
| "If the runtime object has the method, a variable returned from a factory can definitely call it." | You must check the **declared return type of the factory**. |
| "Two anonymous classes both having `reset()` can be assigned to each other." | No. Each anonymous class expression creates a separate type; Java still performs nominal type checking. |
| "`final var` makes the entire object unmodifiable." | `final` only prevents reassigning the reference; it does not automatically make fields/objects immutable. |
| "Using anonymous class + `var` is always better than a named class." | Only sensible when the scope is small with little logic; code needing a durable contract should have an explicit named type. |
| "With `var`, `var f = x -> x + 1;` is also valid." | A lambda is a poly expression requiring a functional interface target and cannot be inferred from a standalone initializer like an anonymous class object. |

### 8.1. Avoid confusing "inaccessible" with "nonexistent"

An object created with `new Object() { void special() {} }` truly has `special()` on its runtime class. When a reference has type `Object`, the compiler **does not allow writing the `special()` call through that reference**. You should not use reflection to bypass type boundaries just to call a method you are actively designing; declare an interface/class with an explicit contract.

### 8.2. Avoid leaking implementation details

For example, `var progress = new Object() { ... }` makes downstream code depend on custom fields/methods of the anonymous class. If you refactor the initializer to `makeProgress()` returning `Object`, the calls to additional members will fail to compile. That may itself be a sign that the program should have a named `Progress` or `ProgressView` type.

### 8.3. Do not add arbitrary casts

Casting to `Object` or a parent interface **does not** grant access to more methods; it typically discards static type information that `var` just preserved. To improve clarity, choose a declared type that describes the contract rather than casting to mask errors.

## 9. Verifying the Rules with the Compiler

On JDK 17+, you can save the runnable programs from sections 4 and 7 and run them:

```bash
javac --release 17 AnonymousMembersDemo.java
java AnonymousMembersDemo

javac --release 17 LocalClassAlternative.java
java LocalClassAlternative
```

To observe the compile error yourself, create **`NoExtraMemberOnObject.java`** which is **intentionally uncompilable**:

```java
public class NoExtraMemberOnObject {
    public static void main(String[] args) {
        Object item = new Object() {
            void extra() {
                System.out.println("extra");
            }
        };

        item.extra(); // Does not exist on Object
    }
}
```

```bash
javac --release 17 NoExtraMemberOnObject.java
```

The compiler reports an error along the lines of `cannot find symbol: method extra()` on variable `item`. The exact message text, line, and caret position depend on the JDK, but **the reason is that the static type `Object` does not declare `extra()`**. When changing `Object item` to `var item` in the same code, the call is accepted.

To determine the **minimum Java level**, the `var` feature itself in this lesson requires Java 10. When a project uses a newer JDK to build code targeting Java 10, use `javac --release 10` (if that JDK supports target release 10); do not depend on syntax/APIs introduced in later versions. When modifying code for a project's version, also consider library dependencies and the runtime environment; `--release` primarily checks the Java platform's language/API level.

## 10. Self-Check Questions

**Question 1.** Which snippet can call `value()`?

```java
var a = new Object() { int value() { return 1; } };
Object b = new Object() { int value() { return 2; } };
```

**Answer:** `a.value()` is valid; `b.value()` is invalid. `a` has the anonymous class type, whereas `b` has type `Object`.

**Question 2.** After `Object b = a;`, will `b.value()` work?

**Answer:** It does not compile because the static type of `b` is `Object`. The referenced object itself does not change.

**Question 3.** With `var c = a;`, can `c.value()` still be called?

**Answer:** Yes. The type of the initializer `a` is the anonymous class type, so `c` receives that same static type.

**Question 4.** Do two distinct `new Object() { int value() { return 1; } }` expressions have the same type?

**Answer:** No. Even with the same members, each anonymous class declaration creates a separate type.

**Question 5.** If `create()` is declared to return `Object` but returns an anonymous class instance, will `var x = create(); x.value();` work?

**Answer:** No. The type of the call `create()` is `Object`, so `var` infers `Object`.

**Question 6.** When should an anonymous class be replaced with a named type?

**Answer:** When the additional methods are part of a contract for other code, when reuse or independent testing is needed, or when the logic grows large enough that having to read the initializer to understand `var` becomes hard to maintain.

## 11. Official Documentation

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): Java 10 feature, local-variable type inference and non-denotable types.
- [Java Language Specification, Java 21 — Local Variable Declarations (`14.4)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.4): how types are determined from initializers.
- [Java Language Specification, Java 21 — Class Instance Creation Expressions (`15.9)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.9): rules for instance creation expressions and anonymous classes.
- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): applying `var` in modern Java versions.
- [OpenJDK — Local Variable Type Inference FAQ](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md): static inference rules and guidelines for maintainable `var` usage.

**Takeaway:** `var a = new Object() { void extra() {} };` preserves the concrete type of the anonymous class, so `a.extra()` can be called within the local variable's scope. `Object a = ...` or `var a = (Object) ...` only allows access to the `Object` API. The difference is **static type** — not special runtime access privileges or dynamic typing.