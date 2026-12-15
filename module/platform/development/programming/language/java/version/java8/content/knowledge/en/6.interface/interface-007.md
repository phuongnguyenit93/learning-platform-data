# Static Methods and Interface-Scoped Ownership in Java

## 1. Objectives and Core Idea

Since Java 8, an interface can declare **`static` methods with an implementation body**, alongside abstract and `default` methods. A static method belongs to **the interface that declares it**, not to individual objects of implementing classes. This provides a way to organize utilities, factory methods, and helper behaviors directly tied to the interface's contract without creating a separate utility class.

Short example:

~~~java
interface TextRule {
    boolean test(String text); // Functional method (SAM)

    static boolean hasText(String text) {
        return text != null && !text.isBlank();
    }
}
~~~

In another method, the right way to invoke it is:

~~~java
boolean valid = TextRule.hasText("Java");
~~~

`TextRule.hasText` belongs to the `TextRule` interface; an object implementing `TextRule` **does not automatically receive** this static method as an instance method. In particular, Java **does not inherit interface static methods** down to subinterfaces or classes that `implements` that interface.

The example above uses `String.isBlank()` from Java 11, fitting Java 17+. The interface static method syntax itself has existed since Java 8 and remains supported today.

Four points to remember:

1. **Declaration:** `static ReturnType methodName(...)` with a body inside an interface.
2. **Call scope:** normally invoked as `InterfaceName.methodName(...)`.
3. **Not inherited:** `extends` and `implements` do not make an interface static method an inherited method of subtypes.
4. **Not overridden:** interface static methods do not participate in dynamic dispatch of instance methods; a same-named method in another type is a separate declaration.

## 2. Syntax and Access Scope

Inside an interface, declare:

~~~java
interface TemperatureRules {
    static boolean isFreezing(int celsius) {
        return celsius <= 0;
    }

    static int toFahrenheit(int celsius) {
        return celsius * 9 / 5 + 32;
    }
}
~~~

The methods above are **public static** even without writing the `public` keyword. Java allows writing it explicitly:

~~~java
interface TemperatureRules {
    public static boolean isFreezing(int celsius) {
        return celsius <= 0;
    }
}
~~~

Both forms have the same access level. The examples in this section are **illustrative code snippets**, not two declarations allowed side by side with the same name `TemperatureRules` in one file; pick one variant when testing.

### Supported Access Modifiers

| Declaration | Valid? | Explanation |
| --- | --- | --- |
| `static int code() { ... }` | Yes | In an interface, defaults to `public static` |
| `public static int code() { ... }` | Yes | Explicitly specifies the public modifier |
| `private static int code() { ... }` | Yes, Java 9+ | Internal helper of the interface |
| `protected static int code() { ... }` | No | Interface methods cannot use `protected` |
| `abstract static int code();` | No | `static` must have a body and cannot simultaneously be `abstract` |
| `static int code();` | No | Missing body for static method |
| `final static int code() { ... }` | No | `final` is not a valid modifier for an interface method |

**Version note:** `private static` methods in interfaces are a Java 9+ feature and work cleanly in Java 17+. If a project requires compiling strictly on Java 8, only public static methods are available in scope; do not use private static helpers directly inside the interface.

### The Interface Owns the Static Method

With a public static method:

~~~java
boolean cold = TemperatureRules.isFreezing(-3); // true
~~~

There is no need to create `new TemperatureRules()` (nor can an interface be instantiated directly), and no class needs to `implements TemperatureRules` to invoke the method. A public static method can be called by other classes through the interface name, provided the code is permitted to access that type/interface.

When writing code inside **the interface that declares the method**, you can call it by its simple name or via the interface name if unambiguous:

~~~java
interface TemperatureRules {
    static boolean isFreezing(int value) {
        return value <= 0;
    }

    static String describe(int value) {
        return isFreezing(value) ? "cold" : "warm";
    }
}
~~~

Here `isFreezing(value)` calls the static method in the same interface. From outside, use `TemperatureRules.describe(...)`.

## 3. Why Is a Static Method Not an Instance Method?

A static method is not attached to a specific object. It has no `this` receiver instance, does not participate in object-based overriding, and cannot directly access instance state the way a default method can.

In classes, static methods also lack `this`. In interfaces, the distinction is even clearer because an interface **cannot declare instance fields**; fields declared in an interface are implicitly `public static final`.

~~~java
interface Thresholds {
    int MIN = 0; // Implicitly public static final

    static boolean valid(int value) {
        return value >= MIN;
    }
}
~~~

Reading `MIN` is valid because it is a static field. However, a static method has no object representing the "current interface instance" on which to call `this.someMethod()`.

Example that **intentionally fails to compile**:

~~~java
interface InvalidRule {
    boolean accepts(String value);

    static boolean invalid(String value) {
        return this.accepts(value); // Error: no 'this' in static context
    }
}
~~~

To use instance behavior, pass an object as a parameter:

~~~java
interface TextRule {
    boolean test(String text);

    static boolean evaluate(TextRule rule, String text) {
        java.util.Objects.requireNonNull(rule, "rule");
        return rule.test(text);
    }
}
~~~

`evaluate` remains a static method: it does not implicitly have `this`, but receives `rule` explicitly. This snippet is illustrative; complete examples in later sections specify exact files and run commands.

## 4. Interface Static Methods Are Not Inherited

This is the single most important difference to understand about "interface-scoped ownership."

Suppose:

~~~java
interface ParentTools {
    static String help() {
        return "parent";
    }
}

interface ChildTools extends ParentTools {
}

class Worker implements ChildTools {
}
~~~

Valid call:

~~~java
System.out.println(ParentTools.help()); // parent
~~~

Calls that **intentionally fail to compile**:

~~~java
ChildTools.help();      // Error: static method is not inherited via extends
Worker.help();          // Error: static method is not inherited via implements
new Worker().help();    // Error: no inherited instance method help
~~~

Although `ChildTools` inherits qualifying instance obligations of `ParentTools`, it **does not** inherit the static method `help`. `Worker` likewise does not automatically acquire `help`.

### "Not Inherited" Differs from "Cannot Redeclare the Same Name"

A subinterface or implementing class can declare its own static method with the same name and compatible signature; doing so does not turn that method into an override of `ParentTools.help`. Each method is still chosen by **the type name used at the call site**.

~~~java
interface ParentTools {
    static String label() {
        return "parent";
    }
}

interface ChildTools extends ParentTools {
    static String label() {
        return "child";
    }
}

class Worker implements ChildTools {
    static String label() {
        return "worker";
    }
}
~~~

The definitions above are illustrative snippets for a coexisting example. Calling `ParentTools.label()`, `ChildTools.label()`, and `Worker.label()` yields `parent`, `child`, and `worker` respectively.

Do not call this **overriding** or **dynamic dispatch**. The method is statically selected by the type appearing before the dot. `@Override` does not apply to interface static methods.

## 5. Complete Java Example 1: Proving Interface-Scoped Ownership

Create the file **InterfaceStaticScopeDemo.java**:

~~~java
public class InterfaceStaticScopeDemo {

    interface ParentTools {
        static String label() {
            return "parent";
        }

        static String parentOnly() {
            return "only-parent";
        }
    }

    interface ChildTools extends ParentTools {
        static String label() {
            return "child";
        }
    }

    static final class Worker implements ChildTools {
        static String label() {
            return "worker";
        }
    }

    public static void main(String[] args) {
        System.out.println(ParentTools.label());
        System.out.println(ChildTools.label());
        System.out.println(Worker.label());
        System.out.println(ParentTools.parentOnly());

        Worker worker = new Worker();
        System.out.println(worker instanceof ChildTools);
    }
}
~~~

Compile and run with JDK 17+ (all constructs in this program are Java 8–compatible):

~~~bash
javac InterfaceStaticScopeDemo.java
java InterfaceStaticScopeDemo
~~~

**Exact stdout:**

~~~text
parent
child
worker
only-parent
true
~~~

Why does it produce this output?

1. `ParentTools.label()` calls the method declared on `ParentTools`; the `Worker` object is not involved.
2. `ChildTools.label()` calls `ChildTools`'s own method, not an override of `ParentTools.label()`.
3. `Worker.label()` calls the separate method declared in class `Worker`.
4. `ParentTools.parentOnly()` works. Replacing it with `ChildTools.parentOnly()` or `Worker.parentOnly()` causes a compile error because that method is not inherited.
5. `worker instanceof ChildTools` is `true` because `Worker` implements the interface. **This instance type relationship does not turn interface static methods into instance methods.**

### Placing Beside Default Methods to See the Difference

Default methods belong to the instance contract and can be inherited and overridden under Java rules:

~~~java
interface HasName {
    default String name() {
        return "default";
    }

    static String category() {
        return "tools";
    }
}

class NamedItem implements HasName {
}
~~~

Illustrative snippet:

~~~java
NamedItem item = new NamedItem();

System.out.println(item.name());    // default
System.out.println(HasName.category()); // tools
~~~

`item.name()` works because `name` is an instance default method. `item.category()` and `NamedItem.category()` are **invalid** unless the class declares its own same-named method. Use `HasName.category()`.

## 6. Static Methods Do Not Affect the SAM Count

A **functional interface** must have a single matching abstract method contract. Adding static methods with bodies **creates no new abstract methods**, so the interface can still accept lambdas or method references.

~~~java
@FunctionalInterface
interface NameRule {
    boolean accepts(String name); // SAM

    static NameRule longerThan(int minimum) {
        return name -> name != null && name.length() > minimum;
    }
}
~~~

`NameRule.longerThan(3)` returns a `NameRule` object (implemented by a lambda); the static factory method is **not** a second functional method.

Illustrative snippet:

~~~java
NameRule rule = NameRule.longerThan(3);

System.out.println(rule.accepts("Java")); // true
System.out.println(rule.accepts("Go"));   // false
~~~

This is a very useful API design direction: the interface **provides the instance contract** and **static factories/helpers related to that very contract**. It is not because static methods create a new overridable object type; they simply serve to construct or assist behavior.

### Static Methods Can Return the Interface Itself

Example:

~~~java
@FunctionalInterface
interface IntegerRule {
    boolean test(int value);

    static IntegerRule atLeast(int threshold) {
        return value -> value >= threshold;
    }
}
~~~

Callers can write `IntegerRule.atLeast(10)` to obtain a custom predicate without creating a separate class for every threshold. If an API fits the standard `IntPredicate` ecosystem, you can use `java.util.function.IntPredicate` directly; create a dedicated interface only when the name, contract, or features genuinely add meaning.

## 7. Complete Java Example 2: Static Factory, SAM, and Default Method

Create the file **InterfaceStaticFactoryDemo.java**:

~~~java
import java.util.Objects;

public class InterfaceStaticFactoryDemo {

    @FunctionalInterface
    interface TextRule {
        boolean accepts(String value); // Sole SAM

        static boolean hasText(String value) {
            return value != null && !value.isBlank();
        }

        static TextRule minLength(int minimum) {
            if (minimum < 0) {
                throw new IllegalArgumentException(
                        "minimum must be non-negative"
                );
            }
            return value -> hasText(value)
                    && value.length() >= minimum;
        }

        default TextRule and(TextRule other) {
            Objects.requireNonNull(other, "other");
            return value -> accepts(value) && other.accepts(value);
        }
    }

    public static void main(String[] args) {
        TextRule minFour = TextRule.minLength(4);
        TextRule startsWithJ =
                value -> value != null && value.startsWith("J");

        TextRule combined = minFour.and(startsWithJ);

        System.out.println(TextRule.hasText("   "));
        System.out.println(TextRule.hasText("Java"));
        System.out.println(combined.accepts("Java"));
        System.out.println(combined.accepts("John"));
        System.out.println(combined.accepts("Jo"));
        System.out.println(combined.accepts(null));
        System.out.println(TextRule.minLength(0).accepts("x"));
    }
}
~~~

Compile and run with JDK 17+; because it uses `String.isBlank` (Java 11+), it will not compile verbatim on Java 8:

~~~bash
javac InterfaceStaticFactoryDemo.java
java InterfaceStaticFactoryDemo
~~~

**Exact stdout:**

~~~text
false
true
true
true
false
false
true
~~~

Detailed explanation:

1. `TextRule.hasText` is an interface static method: `null` and whitespace-only strings have no text according to `String.isBlank()`.
2. `TextRule.minLength(4)` is a static factory returning a `TextRule`. The value `minimum` is captured by the lambda; it does not change after creation and is thus `effectively final`.
3. `startsWithJ` is a lambda compatible with the SAM `boolean accepts(String)`.
4. `minFour.and(startsWithJ)` invokes the **default instance method** `and` on `minFour`, building a rule combining both conditions.
5. `combined.accepts("Java")` and `combined.accepts("John")` are both true because length is at least 4 and they start with `J`.
6. `combined.accepts("Jo")` is false because it is only 2 characters; `combined.accepts(null)` is false because `hasText` returns false first via short-circuiting.
7. `minLength(0).accepts("x")` is true because `"x"` is non-blank and has length at least 0. This policy rejects empty strings when minimum=0; that is a business decision of the factory, not Java's default behavior.

**Related design:** `minimum < 0` is validated eagerly when calling the static factory. This allows the API to reject invalid arguments when configuring the rule instead of waiting until a later `accepts` call.

## 8. Private Static Helpers in Interfaces Since Java 9

Java 9 allows interfaces to contain **private methods**, including `private static`. This lets you share internal logic among static methods without exposing helpers in the public API.

~~~java
interface SlugRules {
    static boolean acceptable(String value) {
        return value != null
                && !value.isEmpty()
                && hasAllowedCharacters(value);
    }

    private static boolean hasAllowedCharacters(String value) {
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            boolean allowed =
                    (c >= 'a' && c <= 'z')
                    || (c >= '0' && c <= '9')
                    || c == '_';
            if (!allowed) {
                return false;
            }
        }
        return true;
    }
}
~~~

Here `acceptable` is a public static method; `hasAllowedCharacters` is a private static helper. External callers only use `SlugRules.acceptable(text)` and **cannot** call `SlugRules.hasAllowedCharacters(text)`.

### Why Not Just Create Another Public Static Method?

When a helper exists solely to support internal implementation, making it `public` expands the API unnecessarily. Once external components rely on a public method, renaming or changing its signature becomes a breaking change. `private static` keeps implementation details properly scoped and supports refactoring.

### Comparing `private` and `private static`

- `private static`: requires no instance; usable by qualifying methods within the same interface, especially shared across multiple static methods.
- `private` **instance method** (Java 9+) has an instance receiver; supports sharing logic among default methods or other instance methods inside the interface.
- Neither is inherited like public/default instance methods for implementing classes to override.

In JDK 17+, this is completely standard code organization. If a project still runs Java 8 and cannot upgrade versions, move private helpers to another implementation approach fitting compatibility targets rather than using `private static` syntax unknown to JDK 8.

## 9. Complete Java Example 3: Public/Private Scope of Interface Static Methods

Create the file **InterfacePrivateStaticDemo.java**:

~~~java
public class InterfacePrivateStaticDemo {

    interface SlugRules {
        static boolean acceptable(String value) {
            return value != null
                    && !value.isEmpty()
                    && hasAllowedCharacters(value);
        }

        private static boolean hasAllowedCharacters(String value) {
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                boolean allowed =
                        (c >= 'a' && c <= 'z')
                        || (c >= '0' && c <= '9')
                        || c == '_';
                if (!allowed) {
                    return false;
                }
            }
            return true;
        }
    }

    public static void main(String[] args) {
        System.out.println(SlugRules.acceptable("java_17"));
        System.out.println(SlugRules.acceptable("Java"));
        System.out.println(SlugRules.acceptable("java-17"));
        System.out.println(SlugRules.acceptable(""));
        System.out.println(SlugRules.acceptable(null));
    }
}
~~~

Compile and run with JDK 17+ (`private static` in interfaces requires Java 9+):

~~~bash
javac InterfacePrivateStaticDemo.java
java InterfacePrivateStaticDemo
~~~

**Exact stdout:**

~~~text
true
false
false
false
false
~~~

- `java_17` contains only lowercase ASCII letters, digits, and underscores, so it is valid.
- `Java` has an uppercase `J`; this example intentionally **disallows** uppercase letters.
- `java-17` has a hyphen `-` and is rejected.
- Empty string and `null` are rejected before entering the helper.
- The helper is called inside the interface and is not part of the public API.

**Distinguishing business requirements:** this is an illustrative slug rule, not a general validator for all URLs, identifiers, or Unicode. In real applications, define the exact character set and normalization rules desired.

## 10. Static Methods Can Have Their Own Generics, Not the Interface's Instance Type Parameter

Because a static method is not bound to an instance of `Box<T>`, it **cannot directly reference `T` declared as a type parameter on the interface**:

~~~java
// Intentionally FAILS to compile:
interface Box<T> {
    static T echo(T value) {
        return value;
    }
}
~~~

`T` belongs to the interface's generic declaration and only has meaning for a specific parameterized use `Box<T>`; a static method has no corresponding instance/type argument `T`.

The solution is to declare **the static method's own type parameter**:

~~~java
interface Box<T> {
    T get();

    static <U> U echo(U value) {
        return value;
    }
}
~~~

When called:

~~~java
String s = Box.echo("Java");
Integer n = Box.echo(42);
~~~

The compiler infers `U` from the argument and target type, while the static method remains bound to **`Box`**, not to a specific `Box<String>` or `Box<Integer>`. Do not write `Box<String>.echo("Java")` as if a static call were determined by a generic type instantiation; use `Box.echo(...)`.

### Generics with Static Factories Returning Functional Interfaces

~~~java
interface Mapper<I, O> {
    O apply(I input);

    static <T> Mapper<T, T> identity() {
        return value -> value;
    }
}
~~~

Illustrative snippet:

~~~java
Mapper<String, String> same = Mapper.identity();
System.out.println(same.apply("Java")); // Java
~~~

`identity` is a generic static factory, while `Mapper.apply` is an instance abstract method. Do not confuse the two. Standard interfaces `Function`, `Predicate`, and `Comparator` also provide static factories/helpers suited to their use cases.

## 11. Static Method References and Method Resolution

An interface static method can be passed as a **method reference**:

~~~java
interface Validators {
    static boolean nonBlank(String value) {
        return value != null && !value.isBlank();
    }
}
~~~

Snippet inside a method:

~~~java
java.util.function.Predicate<String> valid =
        Validators::nonBlank;

System.out.println(valid.test("Java")); // true
System.out.println(valid.test("  "));   // false
~~~

`Validators::nonBlank` requires no receiver instance. `Predicate<String>` provides the target type with descriptor `(String) -> boolean`; Java matches it with the static method `boolean nonBlank(String)`.

Unlike `someObject::instanceMethod`, there is no object expression on the left of `::` to evaluate and null-check at creation time. The `nonBlank` method body runs only when the predicate is invoked.

### Method Overloading

An interface can overload static methods if their signatures are valid:

~~~java
interface Formatters {
    static String format(int value) {
        return "number:" + value;
    }

    static String format(String value) {
        return "text:" + value;
    }
}
~~~

At the call site:

~~~java
java.util.function.IntFunction<String> number =
        Formatters::format;

java.util.function.Function<String, String> text =
        Formatters::format;
~~~

The two target types select the matching overload. Avoid overloads that create ambiguity with lambdas or method references at call sites; compiler diagnostics here usually relate to type inference/selection, not "missing inheritance."

## 12. Comparing Interface Static Methods with Other Method Kinds

| Property | Abstract | Default | Public static | Private static |
| --- | --- | --- | --- | --- |
| Has body in interface | No | Yes | Yes | Yes |
| Bound to an instance | Yes | Yes | No | No |
| Implementing class can override | Yes, to implement | Yes, per Java rules | No | No |
| Inherited via `extends` | Yes, subject to conflicts | Yes, subject to conflicts | No | No |
| Typical call syntax | `object.method()` | `object.method()` | `Interface.method()` | Only from permitted code inside the interface |
| Counted as SAM abstract contract | Possibly | No | No | No |
| Version | Pre–Java 8 | Java 8+ | Java 8+ | Java 9+ |

**Note:** the table summarizes common cases. Instance/default method inheritance rules can involve conflicts across multiple interfaces, superclass methods, and complex override rules. That does not alter the separate rule: **interface static methods are not inherited the way class static methods are**.

### How Do Class Static Methods Differ?

In a **class**, a static method can be inherited and *hidden* by a static method in a subclass under Java's rules. In an **interface**, static methods **are not inherited** by subinterfaces or implementing classes; therefore, do not apply class hiding arguments to explain separate methods `ParentTools.label`, `ChildTools.label`, and `Worker.label`.

Avoid teaching people to invoke static methods via objects just because some **class** static methods allow instance-syntax calls (a poor, unclear habit). For **interface** static methods, always call via the declaring interface name.

## 13. When Should a Static Method Be Placed in an Interface?

Use static methods in an interface when the behavior **belongs naturally to the interface contract**:

1. **Factories creating implementing objects:** `Rule.of(...)`, `Rule.alwaysTrue()`, or a recipe building a rule that returns the interface.
2. **Defining shared algorithms/utilities for the contract:** validating or normalizing shared data that implementations use.
3. **Organizing discoverable APIs:** users type `InterfaceName.methodName` and discover related operations.
4. **Static generic factories:** constructing typed behavior without forcing users to repeat boilerplate lambdas.
5. **Internal helpers (Java 9+):** `private static` supporting public static or other logic inside the interface without bloating the public API.

Examples in the Java standard library:

- `java.util.Comparator.comparing(...)` is a static factory building a `Comparator` from a key extractor.
- `java.util.function.Predicate.isEqual(...)` is a static factory creating an equality-checking `Predicate`.
- `java.util.function.Function.identity()` is a static factory returning the identity function.
- `java.util.function.Predicate.not(...)` is a negating static factory added in Java 11.

They embody a modern model: **the interface describes a capability**, while static methods provide ways to construct or combine behaviors fulfilling that capability.

### When Should You Not?

- Just because a method is "vaguely related" to an interface does not mean all business logic belongs there.
- If a method depends on per-instance state and requires polymorphism, use an abstract or default instance method.
- If logic requires dependency injection, environment configuration, databases, HTTP clients, or complex resource lifecycles, separating it into a dedicated service/class makes it easier to test.
- If private helpers proliferate and the interface becomes a massive implementation, consider extracting a helper class or separate module by responsibility.
- Do not hide mutable global state inside static interface fields to "share" across implementations. Interface fields must be `public static final`; `final` fixes the reference without automatically making mutable object state immutable or thread-safe.

### Avoiding Surprising APIs

Public static methods appear as part of the interface's API. Names like `from`, `of`, `empty`, `alwaysTrue`, and `isValid` can be very clear when contracts and edge cases are documented. Document `null` policies, mutability, exceptions, and whether results are new or reused objects. Being `static` does not automatically make an API thread-safe or side-effect-free.

## 14. Common Mistakes and Fixes

| Error / misconception | Problem | Fix |
| --- | --- | --- |
| `ChildInterface.utility()` calling a parent interface's static method | Interface static methods are not inherited | Use `ParentInterface.utility()` |
| `Implementation.utility()` calling an interface's static method | `implements` does not inherit that method | Use `InterfaceName.utility()` |
| `object.utility()` for a static method defined only in an interface | Not an inherited instance method | Use `InterfaceName.utility()` |
| Treating static methods as overrides/polymorphic behavior | Static methods do not dispatch on instances | Use abstract/default instance methods when polymorphism is needed |
| `@Override` on a static method | No override relationship exists here | Remove the annotation; revisit the design goal |
| Using `this` inside a static method | Static context has no instance receiver | Pass an object explicitly or switch to an instance method |
| Using `static T` with `T` from `interface Foo<T>` | Static context cannot use the interface's type parameter | Declare `static <U> ...` on the method |
| Adding an `abstract static` method | `abstract` and `static` are incompatible | Choose an abstract instance method or a static method with a body |
| Using `private static` and compiling under Java 8 | Java 8 does not support private interface methods | Require Java 9+ or organize helpers differently |
| Public helpers exposing internal details | Harder to evolve the API later | Use Java 9+ `private static` |
| Assuming static methods break functional interface status | Static methods add no abstract contract | Verify a single SAM and use `@FunctionalInterface` |
| Inferring `final` static fields are deeply immutable | `final` does not freeze mutable objects | Prefer immutable data and avoid mutable shared state |

## 15. Practice Exercises

**Exercise 1 — Reading scope accurately.** Given:

~~~java
interface A {
    static String name() { return "A"; }
}
interface B extends A {
}
class C implements B {
}
~~~

In another method, determine which expressions are valid: `A.name()`, `B.name()`, `C.name()`, `new C().name()`. Answer: only `A.name()`; interface static methods are not inherited.

**Exercise 2 — Static or default?** Design `interface DiscountRule` with an abstract method `int apply(int amount)`, a static factory `percentage(int rate)` returning `DiscountRule`, and a default method `andThen(DiscountRule other)`. Distinguish calling `DiscountRule.percentage(10)` from `rule.andThen(other)`. Decide how to handle edge cases such as `rate < 0`, `rate > 100`, and arithmetic overflow.

**Exercise 3 — Refactoring helpers.** In JDK 17, two public static methods `isCode` and `isTag` share alphanumeric checking logic. Extract a `private static` method inside the interface for reuse. Explain why keeping the helper private is better if clients do not need it.

**Exercise 4 — Generic static methods.** Predict why `interface Container<T> { static T identity(T x) { return x; } }` is invalid. Rewrite it using a method type parameter `<U>`, then invoke it with `String` and `Integer`.

**Exercise 5 — Does SAM change?** Given:

~~~java
@FunctionalInterface
interface Check {
    boolean test(String s);

    static Check startsWith(String prefix) {
        return s -> s != null && s.startsWith(prefix);
    }

    default Check negate() {
        return s -> !test(s);
    }
}
~~~

Explain why this remains a functional interface, and determine when `startsWith(prefix)` checks conditions (when creating the rule vs. when calling `test`). If `prefix` is null, `String.startsWith(null)` can throw an NPE when testing a non-null string; add an `Objects.requireNonNull(prefix)` check in the factory if you want eager rejection.

**Exercise 6 — API design.** An interface `FileValidator` needs to validate a `Path` according to each implementation's rule, while offering factories for standard validators. Decide which methods should be abstract, which should be static factories, which helpers should be `private static`, and where `null` checks and I/O errors are handled. Remember that standard `Predicate.test` does not declare checked exceptions.

## 16. Checklist Before Adding a Static Method to an Interface

- Is the method truly **shared behavior belonging to the interface contract**, or is it mixing in service responsibilities?
- Does it need an **instance receiver/polymorphism**? If so, `static` is inappropriate.
- Are call sites written as **`InterfaceName.methodName(...)`**?
- Does anyone expect **subinterfaces or implementing classes** to inherit the method? If so, adjust expectations or redesign.
- If the interface is generic, does the static method declare its **own type parameter** when needed?
- Does the helper genuinely need to be public? Does the current JDK support **`private static`**?
- Are `null` parameters, numeric bounds, empty values, exceptions, and thread safety clearly documented?
- Does the static method increase the abstract contract/SAM count? No; verify abstract methods separately.
- Does the code have tests verifying calls via the declaring interface rather than accidentally relying on class static method behavior?

## 17. Key Takeaways

- **Interface static methods** are declared using `static` with an implementation body; `public static` has existed since Java 8 and `private static` since Java 9.
- **Scope** belongs to **the declaring interface**, so invoke via `InterfaceName.staticMethod(...)`. Do not call via implementing objects and do not assume subinterfaces or `implements` classes inherit the method.
- Interface static methods **do not override and have no dynamic dispatch**; same-named methods in subinterfaces or other classes are independent declarations.
- Static methods have no `this`, cannot directly access instance state, and do not increase a functional interface's abstract method count.
- Static factories, generic methods, and `private static` helpers are modern, useful patterns, provided APIs, edge cases, and responsibilities are cleanly designed.
