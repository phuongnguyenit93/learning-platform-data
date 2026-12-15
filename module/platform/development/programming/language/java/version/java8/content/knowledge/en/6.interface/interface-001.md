# Default Methods and Library Contract Evolution in Java 8

## 1. Why Does Java Have Default Methods?

When a library publishes an `interface`, other applications can write classes that `implements` that interface. Across versions, library authors want to add new behavior without forcing every existing implementation class to immediately add new source code.

Since Java 8, a **default method** allows an interface to declare an instance method with a body. An implementing class can **inherit the default behavior** or **override** it. This is an important tool for **contract evolution (API/library evolution)**, though it does not mean every addition of a default method is unconditionally safe.

For example, an initial interface has:

```java
interface Formatter {
    String format(String input);
}
```

A new version can add an operation built on top of the existing capability:

```java
interface Formatter {
    String format(String input);

    default String formatOrMissing(String input) {
        return format(input == null ? "missing" : input);
    }
}
```

A class that only implements `format` can still use `formatOrMissing`, provided there are no conflicts or special conditions. The default body invokes the `format` implementation supplied by the instance itself. These are **two illustrative versions of the same interface**; you must not place both declarations with the same name in a single source file.

Lesson objectives:

- Understand `default`, `abstract`, and `static` methods in an interface and their dispatch mechanism.
- Know how to override a default method, invoke `InterfaceName.super.method()`, and resolve multiple interfaces with matching signatures.
- Explain **class wins** priority, defaults from a **more specific subinterface**, and cases where overriding is mandatory.
- Distinguish **source compatibility**, **binary compatibility**, and **behavioral compatibility** when upgrading a library.
- Recognize the limitations: `Object` methods, functional interfaces, state, concurrency, exceptions, performance, and runtime conflicts.
- Design contract-compliant default implementations, test them, and release libraries responsibly.

**Scope:** Java 8 knowledge still applies in modern Java; no removed APIs or legacy guidance are used. The main program uses Java 8–compatible syntax/APIs and runs on JDK 17+.

## 2. Syntax and Nature of Default Methods

A default method is an interface instance method declared with the `default` keyword and a method body:

```java
interface Notifier {
    void send(String message);

    default void sendImportant(String message) {
        send("[IMPORTANT] " + message);
    }
}
```

This is a **valid interface**, though it does not yet have a `main` method. Any concrete class that `implements Notifier` and implements `send` can inherit `sendImportant`. When `sendImportant` runs, the call to `send(...)` is dispatched according to the implementing object, rather than a fixed implementation in the interface.

Key points to remember:

1. A default method is an **instance method**, invoked on an instance or through an instance reference; it does not automatically become static.
2. An implementing class is **not forced to re-implement** a default method that already has a body if there is no conflict.
3. A class can **override** a default method; method selection follows the class/interface hierarchy and overriding rules.
4. A default method can call other abstract methods of the interface; this is a useful design pattern for adding new behavior on top of existing primitive operations.
5. An interface has no instance fields of its own. Fields declared in an interface are `public static final` constants under Java rules; a default method uses the implementation's state through methods or other objects, and there is no "hidden" instance state created by the interface.
6. A default method does not run automatically when an object is created; it runs when called.
7. A default implementation does **not automatically** satisfy the semantics of every existing implementation; this must be evaluated against the business contract.

### Distinguishing `abstract`, `default`, and `static`

| Method type | Has body? | Who implements? | Example |
| --- | --- | --- | --- |
| Abstract interface method | No | A concrete class or an appropriate inheriting interface must provide the implementation | `formatter.format(x)` |
| Default method | Yes | Interface provides a default; class can override | `formatter.formatOrMissing(x)` |
| Static interface method | Yes | Defined by the interface itself | `Formatter.identity()` |
| Class instance method | Yes or abstract | Class/superclass | `object.method()` |

Static methods of an interface are **not inherited as instance methods of an implementing class**. Write `Formatter.identity()`; do not call it via `new SomeFormatter().identity()`.

Java 9+ has **private interface methods** to support sharing internal logic among default/static methods, but that is not Java 8 syntax. This article focuses on default methods that remain relevant today; the runnable examples do not require post–Java 8 syntax.

## 3. Complete Example: Interface Extension, Overriding, and Conflicts

Create the file **`DefaultMethodEvolutionDemo.java`**:

```java
public class DefaultMethodEvolutionDemo {
    @FunctionalInterface
    interface Formatter {
        String format(String raw);

        default String formatOrMissing(String raw) {
            return format(raw == null ? "missing" : raw);
        }

        static Formatter identity() {
            return value -> value;
        }
    }

    static class OldFormatter implements Formatter {
        @Override
        public String format(String raw) {
            return "[" + raw + "]";
        }
    }

    static class CustomFormatter implements Formatter {
        @Override
        public String format(String raw) {
            return raw.toUpperCase();
        }

        @Override
        public String formatOrMissing(String raw) {
            return "custom:" + format(raw == null ? "none" : raw);
        }
    }

    interface Left {
        default String name() { return "left"; }
    }

    interface Right {
        default String name() { return "right"; }
    }

    static class Combined implements Left, Right {
        @Override
        public String name() {
            return Left.super.name() + "+" + Right.super.name();
        }
    }

    static class Base {
        public String name() { return "base"; }
    }

    interface Tagged {
        default String name() { return "tagged"; }
    }

    static class Inherited extends Base implements Tagged { }

    interface Advanced extends Left {
        @Override
        default String name() { return "advanced"; }
    }

    static class MoreSpecific implements Left, Advanced { }

    public static void main(String[] args) {
        Formatter old = new OldFormatter();
        System.out.println("old=" + old.formatOrMissing("abc"));
        System.out.println("override="
                + new CustomFormatter().formatOrMissing("abc"));

        Formatter lambda = s -> s.trim();
        System.out.println("lambda=" + lambda.formatOrMissing(" x "));
        System.out.println("factory=" + Formatter.identity().formatOrMissing(null));

        System.out.println("diamond=" + new Combined().name());
        System.out.println("classWins=" + new Inherited().name());
        System.out.println("specific=" + new MoreSpecific().name());
    }
}
```

Compile with a modern JDK while targeting Java 8 syntax/APIs:

```bash
javac --release 8 DefaultMethodEvolutionDemo.java
java DefaultMethodEvolutionDemo
```

If your environment has JDK 17+ but your `javac` tool does not accept the target version due to custom configuration, you can simply compile with `javac DefaultMethodEvolutionDemo.java`. The program code does not depend on post–Java 8 APIs.

**Exact stdout:**

```text
old=[abc]
override=custom:ABC
lambda=x
factory=missing
diamond=left+right
classWins=base
specific=advanced
```

### How to Read Each Result

**`old=[abc]`**: `OldFormatter` only writes `format`, yet receives `formatOrMissing` from the interface. The default method calls `format` on the `OldFormatter` object itself, so square brackets appear.

**`override=custom:ABC`**: `CustomFormatter` overrides `formatOrMissing`. When invoked, the class method beats the default implementation; `format("abc")` is implemented in the class and therefore returns `ABC`.

**`lambda=x`**: `Formatter` remains a **functional interface** despite having default and static methods. It has only one abstract method, `format`, so the lambda `s -> s.trim()` is valid. The default method continues to work on the functional interface instance created by the lambda.

**`factory=missing`**: `Formatter.identity()` is a static interface method returning a lambda that preserves the input. The default method converts null to `"missing"` before calling the SAM.

**`diamond=left+right`**: `Combined` implements two independent interfaces that both have a default `name()`. The class resolves the conflict by overriding and explicitly calling `Left.super.name()` and `Right.super.name()`.

**`classWins=base`**: `Inherited` has a `name()` method inherited from class `Base`; the class method takes priority over the default `name()` in `Tagged`.

**`specific=advanced`**: `Advanced extends Left` and overrides the default `name()`. The implementation from the more specific subinterface is selected.

**Note on compilation:** on very recent JDKs, `javac --release 8` may print some *compiler warnings* regarding support for older targets; those warnings are not program stdout. The lines in the `text` block are the output when running `java DefaultMethodEvolutionDemo`.

## 4. Method Selection Rules and the Diamond Problem

Default methods introduce implementations into interfaces, while Java classes can implement multiple interfaces. Java must explicitly resolve cases where method names/signatures collide.

### 4.1. Class Wins

When a superclass already has a matching **concrete instance method**, the class method typically takes precedence over a default method:

```java
class Parent {
    public String label() { return "from class"; }
}
interface Labeled {
    default String label() { return "from interface"; }
}
class Child extends Parent implements Labeled { }
```

In an appropriate context, `new Child().label()` returns `"from class"`. This is an illustrative example and does not yet have a class containing `main`. Do not mechanically extend the "class wins" rule to every situation involving an **abstract class method**: an abstract declaration in the hierarchy may still require a concrete subclass to implement it. Consider all method modifiers, accessibility, and overriding rules.

### 4.2. More Specific Interface Wins

If `ChildInterface extends ParentInterface` and overrides the default method, a class implementing both can use the implementation from **`ChildInterface`** under the rule that selects the more specific method. The `Advanced extends Left` example in the main program illustrates this.

### 4.3. Two Independent Defaults with the Same Signature Cause a Conflict

Consider two interfaces:

```java
interface Left {
    default String label() { return "left"; }
}
interface Right {
    default String label() { return "right"; }
}
```

The following line **intentionally fails to compile** when uncommented:

```java
// class Broken implements Left, Right { }
```

Java **does not pick `Left` because it is written first** in `implements Left, Right`. A class must resolve the conflict by overriding:

```java
class Resolved implements Left, Right {
    @Override
    public String label() {
        return Left.super.label() + " & " + Right.super.label();
    }
}
```

These code snippets illustrate declarations in the same scope and are not a complete standalone program. The overriding method can choose one implementation, combine both, or provide a new implementation, as long as it satisfies the contracts of the interfaces the class claims to implement.

### 4.4. Qualified `super` Is a Constrained Call

`Left.super.label()` is a call to the default method of a **valid superinterface**. It is not a shortcut to arbitrarily invoke any indirect interface in the inheritance hierarchy; the superinterface name and access permissions must satisfy language rules.

If a subinterface overrides the parent interface's default, invocations should respect the hierarchy design. When specialized behavior is needed, an override in the class is the clear place to express policy instead of trying to "bypass" the subinterface's override.

## 5. Default Methods and Functional Interfaces

A **functional interface** is determined by its number of abstract methods according to JLS rules, not the total number of method declaration lines. Default methods and static methods do not count as SAMs that must be implemented.

```java
@FunctionalInterface
interface Sanitizer {
    String sanitize(String raw);

    default String sanitizeOrEmpty(String raw) {
        return sanitize(raw == null ? "" : raw);
    }

    static Sanitizer trim() {
        return String::trim;
    }
}
```

This is a complete interface, though without `main`. Both `Sanitizer s = text -> text.trim();` and `Sanitizer.trim()` are valid. Adding `sanitizeOrEmpty` **does not break functional interface status** because `sanitize` remains the sole abstract method.

Conversely, adding a second abstract method that is not JLS-equivalent may cause the interface to stop being a functional interface, breaking lambda/method reference clients. Do not use default methods as a way to dodge all contract changes: implementing classes can still encounter name and behavior conflicts.

**Recommendation:** when an interface is designed as a functional interface, keep `@FunctionalInterface` so the compiler warns if a later edit invalidates the SAM contract.

## 6. Restrictions on `Object` Methods

An interface **cannot declare a default method that is override-equivalent to a non-private method of `java.lang.Object`**, such as `toString()`, `equals(Object)`, and `hashCode()`.

Example that **intentionally fails to compile** if uncommented:

```java
interface BadDefault {
    // default String toString() { return "bad"; }
}
```

Reason: Java classes already inherit these foundational methods from `Object` under dedicated class rules; default methods in interfaces may not be used to silently replace their semantics. An interface may contain an **abstract declaration** matching certain public `Object` methods under JLS rules, but it cannot supply a default body overriding those methods.

If you want a value to have appropriate equality semantics, design `equals`/`hashCode` in the appropriate class/value type; do not try to implement a `default boolean equals(Object)` in an interface. If you want shared formatting, you can provide a default method with a different name (`displayText()`) and let the class decide whether to use it in `toString()`.

## 7. Library Contract Evolution: Three Layers of Compatibility

You should not claim that adding a default method is "**100% backward-compatible**" without specifying the compatibility criteria.

| Type | Question to answer | Risk |
| --- | --- | --- |
| **Source compatibility** | Does existing implementer/client source code **recompile** against the new API? | Signature clashes, access modifiers, return types, or ambiguity when inheriting multiple interfaces. |
| **Binary compatibility** | Can **pre-compiled** classes/JARs continue linking with the new library version under JLS rules? | Adding a default method is usually binary-compatible, though calls can throw `IncompatibleClassChangeError` upon specific conflicts. |
| **Behavioral compatibility** | Do results, exceptions, side effects, performance, and concurrency continue to meet the expected contract? | A new default implementation or an override in an older class may produce different behavior. |

### 7.1. Why Binary-Compatible Does Not Guarantee Safe Execution

**JLS §13.5.7** states that **adding a default method** (or changing an abstract method to default) does not in principle break binary compatibility with existing binaries, yet an older binary can still encounter `IncompatibleClassChangeError` **when invoking the method**, for instance when the type used by the invocation inherits two default methods with the same signature/result from two independent interfaces.

Therefore, the fact that the library and old client **link successfully** does not prove every invocation will run safely. Do not explain this error as if default methods were unsupported by the JVM; it is the consequence of extending a contract without a single selectable implementation.

### 7.2. Source Compatibility Can Be Broken

An existing client class might already have a method with the same name and parameters as the new default method, but incompatible in return type or visibility; recompiling may fail with an error. A class implementing multiple interfaces may also experience a new conflict when one of the interfaces gains a default method.

The compiler helps detect source conflicts, but **only when you actually recompile** the relevant modules/clients. An application using multiple independently compiled libraries can miss errors if only one module is tested.

### 7.3. Behavioral Compatibility Always Requires Separate Evaluation

Suppose a default method `exists(id)` is implemented as `find(id) != null`, while one implementation follows a rule where `find` **throws an exception** when not found. Adding the default method may be syntactically valid while failing general semantics.

Conversely, if an old class already had a method with the same signature as the new default method, the class's method can win and the actual behavior **may differ** from the default body the library author expected. That is a contract issue, not a syntax error.

Therefore, source, binary, and behavior should be evaluated **as three separate verification layers**.

## 8. Which Default Implementation Preserves the Contract?

A safe default method typically:

- Uses only **abstract operations already present in the interface** or data already published by the contract.
- Has sensible behavior for **all valid implementations**, without relying on details of one specific class.
- Clearly specifies **inputs, outputs, nulls, exceptions, side effects, and complexity**, without surprising clients.
- Allows implementers to override it for optimization while staying **true to the contract**.
- Does not assume the interface has its own mutable instance state.
- Does not secretly perform I/O, retries, transactions, or locking not permitted by the contract.

Illustrative example:

```java
interface Repository<T> {
    T find(String id);

    default boolean contains(String id) {
        return find(id) != null;
    }
}
```

**Crucial condition:** this example is only valid if the contract of `find` clearly states that **not found → returns `null`**. If `find` returns `Optional<T>` or throws an exception, `contains` must be designed differently. A default method should never be written on an assumption that contradicts the contract.

Another pattern: a default method combines existing primitive operations into a convenience method, but cost must be considered. If the underlying method performs a network request, a default method calling it multiple times can increase latency or cause side effects. **Simplicity in code does not imply low operational cost.**

### When Should You Not Use a Default Method?

Avoid it if the new behavior requires state not defined by the contract, requires implementations to inherently differ, or is a capability supported by only a small subset of implementations. Consider a **new subinterface**, a **static factory/utility**, or a clear **new API version**.

Be cautious with default methods that merely `throw new UnsupportedOperationException()`: occasionally a thoroughly documented optional operation may fit, but if it is a required capability, you are only shifting errors from **compile time** to **runtime** rather than achieving true business compatibility.

## 9. Changing a Default Body Can Also Change Client Behavior

A library may keep signatures unchanged while editing a default method's body between releases. When that happens:

- Classes that **do not override** receive the new behavior.
- Classes that **already override** continue using their overrides.
- The default method may call another override on old instances; changing call order or count can cause side effects.
- Performance may change, for example from one collection traversal to two traversals.
- New exceptions or new `null` handling can cause old clients to produce different results.

Example:

```java
default String normalizeThenFormat(String raw) {
    return format(raw == null ? "" : raw.trim());
}
```

This snippet is **illustrative** inside an interface that already has an abstract method `format(String)`. Automatically converting `null` to `""` and calling `trim()` is a **behavioral choice**, not mandatory semantics of a default method. If `format(null)` was previously allowed with a distinct meaning, a new default should not arbitrarily alter the contract.

Thus, when maintaining a library, do not compare method signatures alone. Evaluate **semantic versioning**, release notes, contract tests, and upgrade workflows for key clients.

## 10. Examples from Java Collections Still Applicable Today

Standard interfaces have used default methods to provide long-lasting utilities:

- `Iterable.forEach` expresses processing each element with a `Consumer`.
- `Collection.removeIf` describes removing elements matching a condition.
- `List.replaceAll` and `List.sort` bring operations with default behavior onto the list interface.
- `Map.getOrDefault` and `Map.computeIfAbsent` are default methods supporting convenient map usage.

These APIs **remain valid** in modern Java. However, you must read each method's contract: `removeIf` on a collection that does not support removal can throw `UnsupportedOperationException` when removal is needed; a `Map` default method does not automatically guarantee **atomicity** like a specialized concurrent implementation.

Do not infer that "having a default method means every implementation supports the full operation" or "default methods are always thread-safe." The implementation's behavior and mutation support still determine the outcome.

## 11. Resolving Conflicts in Multi-Library Systems

In modular systems, a class may implement interfaces from multiple libraries. One library adding a new default method that accidentally collides in name/signature with another library is a real risk.

Reduce risk by:

1. Using **meaningful** method names, avoiding overly generic names when they carry specific business policy.
2. Keeping interfaces **small and focused on a capability**; do not cram every utility into one large public interface.
3. Auditing groups of classes that commonly implement multiple interfaces simultaneously.
4. When a conflict occurs, writing an **explicit override** on the combining class, choosing or coordinating behavior per the contract.
5. Not relying on `implements A, B` ordering to select a default method.
6. Testing both source recompilation and runtime linkage across library versions; do not run unit tests only per individual package.
7. Considering adding a new interface or adjusting the release version if a default method affects many existing clients.

An implementation class with its own `m()` method can shadow a new library's default `m()` while still compiling. This is an **accidental override** that can create silent behavioral conflicts and should not be judged solely by the absence of compiler errors.

## 12. Testing Interface Evolution: More Than Unit Tests

Verify at least the following layers:

| Test layer | Target under test | Expected outcome |
| --- | --- | --- |
| Source compile | Existing clients/implementations recompiled against new library | No conflicts/ambiguities, or changes are handled explicitly. |
| Binary integration | Clients built with old library version running against new version | No linkage/invocation errors such as `IncompatibleClassChangeError`. |
| Default contract | An implementation that **does not override** | Default behavior matches inputs, outputs, nulls, and exceptions. |
| Override contract | An implementation that **overrides** | Selects the right method and preserves promised semantics. |
| Multiple interfaces | Class combining two or more capabilities | Conflicts are resolved explicitly. |
| Functional interface | Existing lambda/method reference clients | SAM and target typing remain valid. |
| Nonfunctional | Performance, concurrency, mutation, exceptions | Does not alter critical expectations. |

Example behavioral tests from the main program:

- `new OldFormatter().formatOrMissing("abc")` must return `"[abc]"`.
- `new CustomFormatter().formatOrMissing("abc")` must return `"custom:ABC"`.
- `Formatter f = text -> text.trim(); f.formatOrMissing(" x ")` must return `"x"`.
- `new Combined().name()` must return `"left+right"`.
- `new Inherited().name()` must return `"base"`.
- `new MoreSpecific().name()` must return `"advanced"`.

A **true binary compatibility test** must use a **two-stage build**: compile the client against the old JAR/API, keep the resulting classes/JAR, then swap the **runtime dependency** to the new library version without recompiling the client, and run integration tests. Compiling once against the new interface **does not prove** binary compatibility.

ABI diff tools can assist change analysis, but they **do not replace** behavioral tests, especially for side effects and concurrency.

## 13. Library Release Process for Default Methods

A recommended process when publishing APIs:

1. **Write down the problem to solve:** why do clients need the new method, and can it be built using existing operations?
2. **Specify the contract before coding:** return values, exceptions, nulls, mutation, call order, complexity, thread safety.
3. **Check interface constraints:** avoid default overrides of `Object` methods, avoid collisions with other interfaces, preserve functional-interface contracts if applicable.
4. **Choose the default implementation carefully:** use reliable primitive operations; do not assume all existing implementations share the same storage/caching/locking.
5. **Allow overriding explicitly** when implementations have a better solution, while requiring observable behavior to be preserved.
6. **Run source-compatibility tests** across representative classes/clients.
7. **Run binary-compatibility tests** across old/new versions and test actual invocation, not just class loading.
8. **Test behavior, performance, and concurrency** across multiple different implementations.
9. **Write release notes and a versioning plan** matching the risk level; if breaking potential is high, consider a new API instead of forcing a default method.
10. **Monitor post-deployment errors**, especially third-party implementation classes outside your control.

This remains a sound methodology for maintaining Java library contracts today. Do not rely solely on the ability to write a short default method as proof of compatibility.

## 14. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "A default method is a static method." | A default method is an instance method; static interface methods are called via the interface name. |
| "Implementing classes always use the default body." | Classes can override it or inherit a prioritized matching class method. |
| "Adding a default method is definitely non-breaking." | Source, binary/invocation, and behavioral compatibility must be evaluated separately. |
| "Two interfaces with the same default method pick the one written first." | No; conflicts between independent defaults require an explicit override. |
| "Adding a default method breaks a functional interface." | No, if the JLS abstract-method set still has a single SAM. |
| "An interface can default-override `toString()`." | Forbidden if override-equivalent to a non-private `Object` method. |
| "A default implementation has its own interface state." | Interfaces do not provide instance fields; behavior depends on the instance/methods invoked. |
| "Every default method is thread-safe." | No; shared state and concurrency semantics must be designed explicitly. |
| "Binary-compatible means every runtime invocation is safe." | The JLS notes that default method conflicts can cause `IncompatibleClassChangeError` upon invocation. |
| "Unit testing the new interface proves old clients are unaffected." | Source recompilation, old-binary tests, and behavioral checks are needed. |

## 15. Self-Check Questions

**1.** An interface already has `size()`. What is the advantage of adding `default boolean isEmpty() { return size() == 0; }`? **Answer:** provides a convenience built on an existing operation, usually without forcing every implementer to write `isEmpty`. You must still check how `size()` behaves, performance/concurrency, and conflicts.

**2.** A class implements `A` and `B`, two independent interfaces that both have `default void run()`. Does Java pick A because of `implements A,B`? **No**; the class needs an override to resolve the conflict if no matching class method exists.

**3.** `Base` has concrete public `run()`, `interface A` has default `run()`, what does `Child extends Base implements A` invoke? **The method from the class hierarchy** under priority rules when it is a valid override.

**4.** An interface is a SAM and is used with lambdas. Does adding a default method cause old lambdas to lose their target type? **Not merely from adding a default**, provided the old SAM remains a single valid abstract method and no other signature conflict is introduced.

**5.** Can `default boolean equals(Object other)` be added to an interface? **No**, because it is equivalent to a public instance method of `Object`.

**6.** All client sources recompiled cleanly. Do you still need binary compatibility tests? **Yes**, if supporting pre-compiled, independently distributed old clients; recompilation does not test invocations by old binaries.

**7.** A default method calls `find(id)`, but implementation A returns null when not found while B throws an exception. Is writing `contains = find != null` guaranteed right for both? **No**; shared behavior must be defined first.

**8.** Can changing a default method body from calling `find` once to calling it twice be breaking? **Yes** in behavior/side effects/performance, even when the signature does not change.

## 16. Summary and References

**Default methods** allow libraries to extend interfaces with built-in behavior and are an effective way to evolve contracts when implementations can build on guaranteed operations. However, class/interface hierarchy still governs which method runs; two independent default methods with the same signature can conflict; and default methods cannot override core `Object` methods.

Most importantly, distinguish **source compatibility**, **binary compatibility**, and **behavioral compatibility**. A change Java considers binary-compatible can still hinder client recompilation or cause invocation failures in conflict scenarios. Specify contracts, test across multiple implementations, and use source/binary/integration tests when releasing. These principles continue to apply in modern Java.

**Official specifications:**

- [JLS §9.4 — Interface Method Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4).
- [JLS §13.5.7 — Interface Method Declarations and Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se25/html/jls-13.html#jls-13.5.7).
- [JLS §15.12 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12).
- [Oracle Java tutorial — Default Methods](https://docs.oracle.com/javase/tutorial/java/IandI/defaultmethods.html). This resource explains the Java 8 feature; rules currently still applicable are cross-checked against the latest JLS.
