# Inheriting Multiple Interfaces and Functional Method Validity

A **functional interface** in Java can `extends` **multiple different interfaces** and still accept a lambda or method reference. What decides this is not the number of parent interfaces, nor simply counting declaration lines with the `abstract` keyword, but **the resulting abstract method contract after accounting for inheritance and overriding rules**.

For example, two parent interfaces that both declare `void accept(String)` do not force the subinterface to have two separate behaviors: if the methods have equivalent signatures under Java's rules, they jointly represent **one** contract. However, if the two parents declare `void accept(String)` and `void accept(int)`, the subinterface has **two** distinct abstract methods; although the inheritance itself may be valid, the subinterface **is no longer a functional interface**.

This lesson relies on the rules of the **Java Language Specification (JLS) §9.8, §9.4.1, and §9.9**, which continue to apply in modern Java. The full runnable example uses JDK 17+; lambdas, `@FunctionalInterface`, multiple interface inheritance, and default methods have existed since Java 8. Newer features are explicitly noted by version where needed.

## 1. How is a functional interface actually defined?

A functional interface is an interface **not declared `sealed`** that has exactly **one meaningful abstract method contract**, evaluated after the exclusion and merging rules defined by Java. An interface may declare that method itself or inherit it from one or more parent interfaces.

To evaluate according to JLS §9.8:

1. Consider the abstract methods that are members of the interface, **excluding those with the same signature as a `public` instance method of `Object`** such as `equals(Object)`, `hashCode()`, and `toString()`.
2. Among the remaining methods, there must exist one method whose **signature is a subsignature** of all the other remaining methods and whose **return type is return-type-substitutable** for all the remaining return types.
3. If two inherited methods clash in an invalid way—such as having the same erasure without satisfying overriding requirements, or having conflicting return types—Java may reject **the subinterface declaration itself**.
4. If the subinterface is valid yet retains **multiple distinct abstract contracts**, it is an ordinary interface and **cannot take a lambda as an instance of it**.
5. `default`, `static`, and `private` methods do not create additional abstract contracts requiring a lambda implementation. However, inheriting `default` methods can introduce **conflicts that must be resolved**.

### `@FunctionalInterface` checks at compile time

~~~java
@FunctionalInterface
interface StringAction {
    void accept(String text);

    default void acceptTrimmed(String text) {
        accept(text.trim());
    }

    static StringAction noop() {
        return text -> {};
    }
}
~~~

This is a **type declaration** snippet placed at class or Java file scope; it is not a complete standalone program. Java verifies that the interface has exactly one abstract contract, `accept(String)`. The default method `acceptTrimmed` and static factory `noop` do not take away its functional nature.

- Adding `@FunctionalInterface` **does not turn** an interface with multiple abstract methods into a functional interface; if the contract is invalid, the compiler reports an error.
- Without the annotation, an interface can still be a functional interface by language definition. Use the annotation when an API is intentionally designed for lambdas/method references so future changes do not accidentally break the contract.
- Functional interface does not mean "only one method shows up in the IDE"; it may also have default/static/private methods, equivalent `Object` methods, and compatible inherited methods.

## 2. Inheriting two abstract methods with the same contract: still valid

Two parent interfaces:

~~~java
interface AuditA {
    void accept(String message);
}

interface AuditB {
    void accept(String message);
}
~~~

Subinterface:

~~~java
@FunctionalInterface
interface Audit extends AuditA, AuditB {
}
~~~

`Audit` is a functional interface because the two abstract methods have the **same signature**; in the type system they reduce to a single contract `void accept(String)`. There is no need to redeclare `accept` in `Audit`.

~~~java
Audit audit = message -> System.out.println(message);
audit.accept("ok");
~~~

This usage snippet sits inside a method along with the interfaces above. The lambda supplies the behavior for **both inheritance paths**. This capability is essential when integrating small APIs that share a contract.

### Having the same signature matters more than having the same name

~~~java
interface TextSink {
    void accept(String value);
}

interface NumberSink {
    void accept(int value);
}

// VALID as an ordinary interface declaration:
interface TwoSinks extends TextSink, NumberSink {
}
~~~

`TwoSinks` has two methods **overloaded** by parameter type, so it is **not** a functional interface. If you add `@FunctionalInterface`, the compiler reports an error. You also cannot assign `TwoSinks x = value -> ...;` because one lambda cannot be used to implement two independent contracts simultaneously. To use this interface, create a class or anonymous class implementing both methods, or redesign the API into two separate callbacks if lambdas are the primary goal.

**Do not "fix" this by removing the annotation.** Removing `@FunctionalInterface` only silences an intentional check; it does not change the fact that the interface has two abstract methods.

## 3. Covariant return types: two parents can merge into one

Parent interfaces with the same method name and same parameters, but different return types:

~~~java
interface NumericA {
    Number read();
}

interface NumericB {
    Integer read();
}

@FunctionalInterface
interface NumericSource extends NumericA, NumericB {
}
~~~

Because `Integer extends Number`, the return type `Integer` is **substitutable** for `Number`. `NumericSource` remains valid and has a single functional contract. An object returning `Integer` also satisfies the requirement of parent `NumericA`.

~~~java
NumericSource source = () -> 42;
Integer exact = source.read();
Number general = source.read();
~~~

This declaration snippet illustrates usage inside a method with the interfaces above; Java boxes the number `42` into `Integer` according to the target type. In this shared-signature case, the effective return type of the method on `NumericSource` is the more specific type, `Integer`.

### Incompatible returns: error right at the subinterface

~~~java
interface ReadNumber {
    Number read();
}

interface ReadText {
    String read();
}

// DOES NOT COMPILE:
interface BrokenSource extends ReadNumber, ReadText {
}
~~~

Both have the signature `read()`, yet neither `Number` nor `String` is substitutable for the other. Java cannot establish a valid overriding contract, so **`BrokenSource` itself is a compile error**. You cannot "fix" it with a lambda whose expression returns `Object`, because `Object` is even less specific.

Key diagnostic distinctions:

| Case | Is the subinterface valid? | Is it a functional interface? |
| --- | --- | --- |
| Two `void accept(String)` | Yes | Yes |
| `Number read()` + `Integer read()` | Yes | Yes |
| `Number read()` + `String read()` | No | Lambda assignment is not reached because the interface already fails |
| `void accept(String)` + `void accept(int)` | Yes | No; has two distinct abstract methods |
| One abstract method + multiple non-conflicting default/static methods | Yes | Yes |

**Note:** Different return types **do not constitute overloading**. Java distinguishes overloads primarily by parameter list/signature; two methods differing only in return type do not automatically create two valid overloads.

## 4. Generics and inheritance: evaluate after type substitution

A functional interface can carry type parameters. When a subinterface specializes a parent interface, the method's types are viewed with the specified type arguments:

~~~java
interface Mapper<T> {
    T transform(T input);
}

@FunctionalInterface
interface TextMapper extends Mapper<String> {
}
~~~

`TextMapper` has the contract `String transform(String input)`, because `T` has been substituted with `String`. Usage:

~~~java
TextMapper normalize = String::trim;
String text = normalize.transform(" Java "); // "Java"
~~~

Avoid thinking that because the original `Mapper<T>` has a type parameter, the JVM creates an extra distinct abstract method in `TextMapper`. With this design, there is still only one functional method; Java's generics and bridge methods handle compatibility after type erasure at compile time and runtime.

### Same erasure with conflicting generic arguments

An **intentionally invalid example that does not compile**:

~~~java
interface A {
    void save(java.util.List<String> values);
}

interface B {
    void save(java.util.List<Integer> values);
}

interface Broken extends A, B {
}
~~~

The two parameters `List<String>` and `List<Integer>` do not express a single contract where one overrides the other here, yet both erase to `List` under *type erasure*. This is a name clash caused by erasure, not two independent overloads. Do not design multiple-inheritance APIs hoping Java will pick the right method based on erased generic type arguments.

When handling generics in complex hierarchies, **do not merely count method names**; determine the signatures after type parameter substitution, subsignature relationships, return types, and erasure clashes. If two distinct operational meanings are needed, use different method names or split the callbacks into two clear contracts.

## 5. Methods from `Object` do not increase the abstract method count

Every Java object has fundamental methods such as `equals`, `hashCode`, and `toString`. JLS `9.8` excludes methods with the same signature as **`public` instance methods** of `Object` when determining a functional interface contract.

~~~java
interface ObjectSignatures {
    boolean equals(Object other);
    int hashCode();
    String toString();
}

@FunctionalInterface
interface Handler extends ObjectSignatures {
    void handle(String value);
}
~~~

`Handler` is valid: the functional method that actually needs implementing is `void handle(String)`. You can use:

~~~java
Handler h = value -> System.out.println("handle=" + value);
h.handle("ok");
~~~

This is a method-body example based on the interface declarations above. The `equals/hashCode/toString` methods still have the lambda object's corresponding `Object` behavior at runtime; excluding them from the SAM count **does not mean** they do not exist.

**Exact boundary:** The JLS specifies *public instance methods* of `Object`, not every method in `Object`. For instance, `clone()` is `protected` in `Object`; if a public interface declares a `clone()` method with a matching signature, do not arbitrarily exclude it from the count. Likewise, an interface cannot define a **`default` method** equivalent to `equals(Object)` or `toString()` to "replace" standard `Object` behavior.

## 6. `default` methods: do not create a new SAM, yet can cause inheritance conflicts

`default` methods are methods with implementations. When they do not conflict, they allow multiple parent interfaces to supply shared behavior while the subinterface keeps a single abstract method.

Example where two parents both provide `default String label()`:

~~~java
interface Left {
    default String label() { return "L"; }
}

interface Right {
    default String label() { return "R"; }
}

// DOES NOT COMPILE:
interface Broken extends Left, Right {
    void run();
}
~~~

`Broken` hits a conflict of **two inherited default methods with the same signature**. Java does not default to picking the parent on the left or right in `extends`. Consequently, even though `run()` is the only abstract method needing a callback implementation, **the interface declaration fails** before a lambda is even considered.

Clear resolution:

~~~java
@FunctionalInterface
interface Resolved extends Left, Right {
    void run();

    @Override
    default String label() {
        return Left.super.label() + Right.super.label();
    }
}
~~~

In `Resolved`, overriding `label()` resolves the conflict, leaving only `run()` as the abstract contract; the subinterface is a functional interface:

~~~java
Resolved job = () -> System.out.println("resolved-run");
job.run();
System.out.println(job.label()); // "LR"
~~~

**An abstract method and a default method with the same signature from two parents can also conflict.** For example, parent A declares `void run();` and parent B declares `default void run() { ... }`; do not rely on a "default wins over abstract" rule. When inheritance produces a collision, the subinterface must resolve it with an appropriate override declaration. The core issue is the inheritance contract, not merely the count of abstract methods.

### `default`, `static`, `private`, and inheritance relationships

| Method kind | Does the subinterface inherit it? | Counts toward the SAM contract? | Key takeaway |
| --- | --- | --- | --- |
| Abstract method | Yes, if overriding rules are satisfied | Yes, after merging per JLS | May have multiple declarations yet one contract |
| Default instance method | Yes, unless overridden or conflicting | No | Two defaults with the same signature can force an override |
| Static method | Not inherited as an instance method | No | Called through the **declaring interface name** |
| Private method in interface (Java 9+) | Not inherited | No | Used as an internal helper for default/static methods |
| Method matching a `public` instance method of `Object` | Subject to special rule | No | `equals`, `hashCode`, `toString` |

Interface `static`/`default` rules remain useful in modern Java libraries and applications; avoid confusing them with automatic priority-ordered multiple implementation inheritance.

## 7. Complete program: six valid cases in one file

The following example is self-contained and runs on **JDK 17+**. It demonstrates two parents with the same signature, two covariant return types, generic specialization, `Object` methods, a resolved default-method conflict, and a static factory method. In the example, all nested interfaces are declared in the same file, so no extra files are needed.

Save as **`FunctionalInheritanceDemo.java`**:

~~~java
import java.util.*;
import java.util.function.*;

public class FunctionalInheritanceDemo {
    interface AuditA { void accept(String message); }
    interface AuditB { void accept(String message); }

    @FunctionalInterface
    interface Audit extends AuditA, AuditB {
        default String kind() { return "audit"; }
        static Audit silent() { return message -> {}; }
    }

    interface NumericA { Number read(); }
    interface NumericB { Integer read(); }

    @FunctionalInterface
    interface NumericSource extends NumericA, NumericB { }

    interface Mapper<T> { T transform(T value); }

    @FunctionalInterface
    interface TextMapper extends Mapper<String> { }

    interface ObjectSignatures {
        boolean equals(Object other);
        int hashCode();
        String toString();
    }

    @FunctionalInterface
    interface Handler extends ObjectSignatures {
        void handle(String value);
    }

    interface Left {
        default String label() { return "L"; }
    }

    interface Right {
        default String label() { return "R"; }
    }

    @FunctionalInterface
    interface Resolved extends Left, Right {
        void run();

        @Override
        default String label() {
            return Left.super.label() + Right.super.label();
        }
    }

    public static void main(String[] args) {
        Audit audit = text -> System.out.println("audit=" + text);
        audit.accept(audit.kind());

        NumericSource source = () -> 42;
        System.out.println("number=" + source.read());

        TextMapper mapper = String::trim;
        System.out.println("text=" + mapper.transform(" Java "));

        Handler handler = text -> System.out.println("handle=" + text);
        handler.handle("ok");

        Resolved resolved = () -> System.out.println("resolved-run");
        resolved.run();
        System.out.println("label=" + resolved.label());

        Audit.silent().accept("ignored");
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 FunctionalInheritanceDemo.java
java FunctionalInheritanceDemo
~~~

Stdout **verified by compiling and executing**:

~~~text
audit=audit
number=42
text=Java
handle=ok
resolved-run
label=LR
~~~

Explanation of the inheritance relationships in the program:

1. `Audit` inherits two `accept(String)` abstract methods with identical signatures, so the lambda `text -> ...` only needs one behavior. Default method `kind()` and static factory `silent()` do not increase the abstract method count.
2. `NumericSource` receives two contracts `Number read()` and `Integer read()` with covariant returns; the lambda `() -> 42` validly returns `Integer`.
3. `TextMapper` inherits `Mapper<T>` after substituting `T = String`; the method reference `String::trim` satisfies `String transform(String)`.
4. `Handler` excludes signatures matching `public` methods of `Object` from the SAM count; `handle` is the only operation the lambda must implement.
5. `Resolved` overrides `label()` to resolve two default methods with identical signatures. It still has one abstract method `run()` for the lambda to implement.
6. `Audit.silent()` is a static factory returning a lambda with no side effect; since it prints nothing, the last line adds no stdout.

The **intentionally invalid** cases in other sections serve only for compile-error analysis; **do not include them in the same demo file**.

## 8. "Valid interface" and "valid functional interface" are two separate questions

Some people only check whether `@FunctionalInterface` can be placed and conclude the inherited interface is broken. You need to separate two evaluation levels.

### Level 1: Is the interface declaration itself valid?

Check for conflicts between parents first:

- Two methods with the same name and same parameters whose return types lack an overriding-compatible relationship -> error.
- Two methods with the same erasure that cannot override each other -> name clash error.
- Two default methods, or a default and an abstract method, with override-equivalent signatures from two inheritance paths that remain unresolved -> error.
- General constraints on `static`/`default`, visibility, method names, `sealed` hierarchies, and generics still apply.

If **Level 1 fails**, there is no valid target type for creating a lambda.

### Level 2: If the interface is valid, is it a functional interface?

Take the remaining set of abstract methods, subtract signatures matching `public` instance methods of `Object`, and check whether they reduce to a single valid functional descriptor. If two independent methods still remain, the interface can be implemented by a class, but cannot be used directly as the target type of a lambda.

Example:

~~~java
interface CanRead {
    String read();
}

interface CanWrite {
    void write(String text);
}

// Valid, but NOT a functional interface:
interface Store extends CanRead, CanWrite {
}
~~~

`Store` defines both `read()` and `write(String)`; a single lambda cannot represent both. This is not a design flaw if `Store` truly represents an object with two behaviors. However, if the goal is a callback, the clearer choice is passing two separate functional interfaces or designing a contract with just one abstract operation.

## 9. `throws` and the functional method signature when inheriting from multiple sources

When two abstract methods are equivalent in signature and return type, **differences in `throws` do not automatically make the subinterface invalid**. However, the functional method contract used for a lambda also has a set of checked exceptions computed from the inherited methods; the lambda must conform to a contract that can be used safely across every reference path.

Illustrative example:

~~~java
interface MayThrow {
    String load() throws java.io.IOException;
}

interface NoCheckedThrow {
    String load();
}

@FunctionalInterface
interface CombinedLoad extends MayThrow, NoCheckedThrow {
}
~~~

`CombinedLoad` remains a functional interface; the lambda `CombinedLoad load = () -> "ok";` is valid. However, do not assume a lambda for `CombinedLoad` may throw `IOException` just because **one** parent declares it: calls through `NoCheckedThrow` do not permit that checked exception. With this combination, the lambda cannot perform an unhandled `throw new IOException()` in its body.

In real programs, define the error policy at the API layer: catch and handle checked exceptions, convert to a structured domain result, or design a functional interface with `throws` suited to consumers. Do not create multiple inheritance paths just to "dodge" exception checking.

## 10. Marker interfaces, intersection types, and `sealed`

### Inheriting a marker interface

A marker interface that declares no additional abstract methods can be combined with a functional interface:

~~~java
@FunctionalInterface
interface TaggedTask extends Runnable, java.io.Serializable {
}
~~~

`TaggedTask` has a single contract `void run()`; `Serializable` adds no abstract method. The lambda `TaggedTask task = () -> System.out.println("run");` is valid. This example illustrates an inheritance contract; when building applications, **do not choose to serialize lambdas as a durable storage or communication format** because a lambda's implementation form/identity can change when code is updated.

Java also allows *intersection types* in certain contexts, such as `(Runnable & Serializable) () -> System.out.println("x")`. When the intersection of types yields a functional interface type, a lambda can match the intersection. This mechanism is useful for understanding the specification, though in everyday APIs a clearly named interface is usually easier to read and maintain.

### A `sealed interface` is not a functional interface

Since Java 17, `sealed interface` has been the modern tool for restricting which types may directly implement or extend it. Under the modern JLS, **a `sealed interface` is not considered a functional interface**, even if it declares only one abstract method. Do not rely on having one method to assign a lambda to a sealed interface; sealed hierarchies exist to control the set of implementing types, whereas lambdas have their own implementation-type generation mechanism.

In summary, before assigning a lambda to a subinterface, check the interface's modifiers and language constraints as well, not merely the count of signatures.

## 11. How to evaluate a real-world multiple-inheritance design

When encountering an interface extending multiple parents in a modern Java codebase, you can check in order:

1. **List the abstract methods** (including inherited ones). Compare method names, parameter counts/types, type parameters, and return types.
2. **Exclude methods matching `public` instance methods of `Object`** from the functional contract count.
3. **Merge override-equivalent signatures** if they satisfy subsignature and return-type-substitutable rules; do not deduce this by name alone.
4. **Spot conflicts**: return types, same erasure, default methods, and abstract/default clashes. These are errors that can stop the interface itself from compiling.
5. **Check the remaining abstract contract count**. One contract -> candidate functional interface; multiple contracts -> ordinary interface.
6. **Check additional constraints**: non-sealed, `throws` of the function descriptor, generic parameterization, visibility, and the lambda's target type.
7. **Annotate with `@FunctionalInterface`** for APIs intended for lambdas and compile so the IDE/compiler catches contract-breaking changes.
8. **Test with a small example** when the hierarchy is complex. Use a real compiler targeting the exact JDK release; do not rely solely on the intuitive "one method" phrasing.

### Note for public libraries

An interface that is currently a functional interface but inherits a new abstract method in a later version may break consumers' lambdas. This is an important **source contract change**. When extending an API, consider adding a default method with a sensible implementation or creating a new specialized interface rather than adding an abstract method to an existing SAM. Do not arbitrarily add a default method whose signature matches a method already in another parent interface: a change that appears not to force callers to implement a method can still trigger a **default conflict** in their hierarchies.

## 12. Common mistakes

| Wrong assumption / problematic code | Cause | Correct understanding or fix |
| --- | --- | --- |
| "Any `extends` of two interfaces cannot be a SAM" | Counting parents instead of counting contracts | Two equivalent abstract methods can still form one SAM |
| "Two methods with the same name are always one" | Ignoring parameters/generic types | `run(String)` and `run(int)` are two contracts |
| "Two different return types definitely fail" | Ignoring covariance | `Integer` can substitute for `Number`; only incompatible types conflict |
| "A valid interface declaration means it is functional" | Confusing interface validity with SAM validity | An interface with `read()` and `write()` is valid but does not have one SAM |
| "Just delete `@FunctionalInterface` and lambdas will work" | The annotation does not create lambda rules | Must fix the actual contract count or target type design |
| "A default method always beats an abstract method of the same name" | Java requires resolving conflicts across inheritance paths | Explicitly override in the subinterface when conflicting |
| "Parent `static` methods are inherited like instance methods" | Interface static methods are not inherited | Call via the declaring interface name |
| "`equals/hashCode/toString` make an interface non-functional" | `Object` public instance signatures are excluded from the SAM count | Count only the remaining abstract methods |
| "`List<String>` and `List<Integer>` are independent overloads" | Same erasure and cannot override each other | Design different names/contracts; do not rely on type erasure |
| "If either parent has `throws`, the lambda can throw any checked exception" | The function type must be safe across all inherited contracts | Check the descriptor's valid exception set |
| "A `sealed interface` with one method is a SAM" | JLS excludes sealed interfaces from the functional definition | Use a non-sealed functional interface for lambdas, sealed hierarchies for closed type models |

## 13. Self-check

1. Two parent interfaces both have `void notify(String text)`. When a child `extends` both, why can it still accept a lambda?
2. If parent A has `String value()` and parent B has `Object value()`, can the child be a functional interface? What if `Object` is replaced with `Integer`?
3. Can a subinterface inheriting `void save(String)` and `void save(int)` be declared and compiled? Can it be used directly with a lambda?
4. Why is `@FunctionalInterface` useful even though it is optional? What happens when a non-equivalent abstract method is added?
5. Why does inheriting two `default String label()` methods cause an error, and how does overriding in the subinterface solve the issue?
6. If an interface inherits `Runnable` and `Serializable`, why does it still have one abstract contract? Does being usable with a lambda mean you should durably serialize lambdas?
7. Why is `boolean equals(Object)` not counted as an abstract SAM method while `Object clone()` declared in an interface can affect the count?
8. Write `@FunctionalInterface interface StringMapper extends Mapper<String>` and a lambda performing `trim`. Explain the functional descriptor after substituting `T`.
9. Given `interface A { Number read(); }` and `interface B { Integer read(); }`, what is the effective return type of the child? Why?
10. An interface with `String load() throws IOException` and an interface with `String load()` are inherited together. When writing a lambda, what must be checked regarding checked exceptions?

## Reference standards

- [Java Language Specification SE 26, §9.8 Functional Interfaces and §9.9 Function Types](https://docs.oracle.com/javase/specs/jls/se26/jls26.pdf)
- [Java Language Specification SE 26, §9.4.1 Interface Inheritance and Overriding](https://docs.oracle.com/javase/specs/jls/se26/jls26.pdf)
- [Java SE 17, `@FunctionalInterface` annotation](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/FunctionalInterface.html)
- [Java SE 17, standard functional interfaces in `java.util.function`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html)

**What to keep in mind when reading a hierarchy:** Determine the functional method by **overriding signatures, return types, inheritance rules, and JLS exclusions**. An interface with multiple parents can still be an excellent lambda target; what matters is that it ultimately has exactly **one valid behavioral contract** for the lambda to implement.
