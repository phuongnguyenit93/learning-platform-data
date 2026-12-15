# The Checking Role of @FunctionalInterface in Java

## Objectives

`@FunctionalInterface` is a standard annotation in `java.lang`, introduced in Java 8 and still playing a clear role in modern Java: **documenting the design intent that an interface is a functional interface and asking the compiler to verify that intent**. It is a constraint verifiable right at compile time, especially useful when an interface is modified across multiple refactorings.

After this lesson, you will be able to:

- Accurately explain what a functional interface and a **single abstract method (SAM)** are.
- Distinguish between an interface **actually being a functional interface** and **having the `@FunctionalInterface` annotation**.
- Predict which declarations the compiler will reject, including cases with no SAM, two distinct SAMs, or inherited methods.
- Understand why `default`, `static`, `private` methods, and redeclarations of `public` methods from `Object` do not increase the SAM count in the usual way.
- Apply the annotation when designing APIs that accept lambdas/method references and prevent accidental contract changes in the future.
- Compile, run, and verify examples on JDK 17+; distinguish syntax introduced in Java 8 from later additions.

## 1. A functional interface is a **language concept**, not created by an annotation

A **functional interface** is an interface with **a single abstract method contract** that a lambda or method reference can implement. Saying "one abstract method" is shorthand; the exact rule in the Java Language Specification (JLS §9.8) also accounts for merging inherited methods with equivalent signatures and excluding declarations matching `public` instance methods of `Object`.

Example:

~~~java
interface Greeting {
    String makeMessage(String name);
}
~~~

This **is already a functional interface** even without the annotation. It has exactly one SAM `String makeMessage(String)`, so you can use:

~~~java
Greeting greeting = name -> "Xin chào, " + name;
System.out.println(greeting.makeMessage("Lan"));
~~~

Output:

~~~text
Xin chào, Lan
~~~

Now add the annotation:

~~~java
@FunctionalInterface
interface Greeting {
    String makeMessage(String name);
}
~~~

**Lambda behavior does not change**. The added value is that the compiler will reject the declaration if the interface no longer satisfies the functional interface rules.

A helpful comparison:

| Question | Conclusion |
| --- | --- |
| Without `@FunctionalInterface`, if the interface has a valid SAM, can a lambda be used? | **Yes.** The compiler still recognizes the target type as a functional interface. |
| With `@FunctionalInterface`, does it automatically become a functional interface even with two independent abstract methods? | **No.** The compiler reports an error. |
| Does the annotation generate a SAM, instantiate an object, or execute a lambda? | **No.** It only expresses intent and enables declaration checking. |
| Is the annotation mandatory on every interface used with lambdas? | **No.** It is a contract-protection tool when the design intent is a functional interface. |

`@FunctionalInterface` is an **annotation interface** in `java.lang`, so no explicit import is needed.

## 2. What exactly does the compiler check?

If `@FunctionalInterface` is placed on a type, Java requires:

1. The annotated type must be a **regular interface**, not a class, enum, or annotation interface.
2. The interface must satisfy the **functional interface definition** in JLS §9.8 after considering its own abstract methods and inherited methods.

If not satisfied, the compiler reports a **compile-time error at the annotated interface declaration**. Whether you have actually created a lambda for that interface yet **does not affect** the checking requirement.

### Valid case: exactly one SAM

~~~java
@FunctionalInterface
interface Formatter {
    String format(String input);
}
~~~

The `format` method is implicitly `public abstract` even if you omit the keywords. It can be implemented by a class or a lambda:

~~~java
Formatter formatter = value -> "[" + value + "]";
~~~

### Error case: two independent abstract methods

~~~java
// Intentionally invalid: the compiler must report an error.
@FunctionalInterface
interface BadProcessor {
    void start();
    void stop();
}
~~~

`start()` and `stop()` are **two independent contracts**. A single lambda expression cannot serve as the implementation for both. Removing the annotation may make the regular interface declaration valid, but that interface still **cannot** serve as the target type of a lambda.

### Error case: no valid abstract method

~~~java
// Intentionally invalid: only a default method, no SAM.
@FunctionalInterface
interface BadOnlyDefault {
    default void run() {
        System.out.println("running");
    }
}
~~~

A `default` method already has a body and does not create a SAM. This interface does not satisfy the meaning of the annotation.

### Error case: annotating the wrong kind of type

~~~java
// Intentionally invalid: a class cannot be a functional interface.
@FunctionalInterface
abstract class BadType {
    abstract void execute();
}
~~~

Even though an abstract class can declare a single abstract method, it is **not an interface**. The annotation does not turn a class into a functional interface.

The code snippets in this section are **intentional compile-error examples** and should not be copied into a runnable demo file.

## 3. Counting SAMs accurately: methods with bodies

### `default` does not increase the SAM count

`default` methods have been supported since Java 8; they have a body and provide default behavior:

~~~java
@FunctionalInterface
interface StringRule {
    boolean matches(String text);

    default StringRule negate() {
        return text -> !matches(text);
    }
}
~~~

Only `matches(String)` is the SAM. `negate()` is a method that already has an implementation; it creates a new rule using a lambda. The annotation **remains valid** when the interface has multiple `default` methods.

### `static` does not increase the SAM count

A `static` method belongs to the interface rather than an instance, so it can serve as a factory/helper:

~~~java
@FunctionalInterface
interface PositiveRule {
    boolean matches(int value);

    static PositiveRule greaterThan(int threshold) {
        return value -> value > threshold;
    }
}
~~~

`greaterThan` is not a SAM; `matches` remains the single contract. Usage:

~~~java
PositiveRule rule = PositiveRule.greaterThan(10);
System.out.println(rule.matches(11));
~~~

Output:

~~~text
true
~~~

### `private` also does not increase the SAM count (Java 9+)

Since Java 9, interfaces can declare `private` methods to reuse logic inside methods that have bodies:

~~~java
@FunctionalInterface
interface Normalizer {
    String normalize(String input);

    default String normalizeOrEmpty(String input) {
        return normalize(safe(input));
    }

    private String safe(String input) {
        return input == null ? "" : input;
    }
}
~~~

This is a **Java 9+ illustrative snippet**. `normalize` is the SAM; `normalizeOrEmpty` is `default`; `safe` is `private` with a body. When compiling with `--release 8`, private interface method syntax did not exist yet and is therefore invalid. On JDK 17+ or modern JDKs, this code is valid.

### Practical rule

When checking whether an interface can serve as a target type for a lambda, identify **the abstract methods that require an implementation**, rather than counting every line that looks like a method declaration. `default`, `static`, and `private` methods are not SAMs.

## 4. Important exception: `public` methods of `Object`

According to the JLS, when determining a functional interface, an abstract method declaration whose signature corresponds to a **`public` instance method of `java.lang.Object`** is not counted as a new SAM.

This example is **valid**:

~~~java
@FunctionalInterface
interface NamedAction {
    void execute();

    boolean equals(Object other);
    int hashCode();
    String toString();
}
~~~

Despite having four bodyless declarations, the functional interface still has **one functional contract**, `execute()`. The declarations `equals(Object)`, `hashCode()`, and `toString()` match `public` instance methods of `Object`; any implementation object already possesses the corresponding methods.

Therefore:

~~~java
NamedAction action = () -> System.out.println("execute");
action.execute();
~~~

Output:

~~~text
execute
~~~

**Do not generalize this to "every method of Object is ignored."** The rule applies to **public** instance methods of `Object` with matching signatures. For example, `Object.clone()` is `protected`, so if an interface declares a `public clone()` method, you cannot automatically treat it the same way as a `toString()` declaration.

An interface that only redeclares `equals(Object)` with no other SAM also **does not** become a functional interface:

~~~java
// Intentionally invalid: equals(Object) does not create an independent SAM.
@FunctionalInterface
interface BadObjectOnly {
    boolean equals(Object other);
}
~~~

When you see `Comparator<T>` having `compare(T,T)` and `equals(Object)`, remember why `Comparator<T>` can still be a functional interface: `compare` is the SAM, while `equals` follows the `Object` exception.

## 5. Interface inheritance: do not simply count total declarations

A functional interface can **inherit** its SAM rather than declaring it directly in its own body.

~~~java
interface BaseAction {
    void execute();
}

@FunctionalInterface
interface ExtendedAction extends BaseAction {
    default String description() {
        return "extended";
    }
}
~~~

`ExtendedAction` has an inherited SAM `execute()` and a `default` method. Therefore:

~~~java
ExtendedAction action = () -> System.out.println("done");
action.execute();
System.out.println(action.description());
~~~

Output:

~~~text
done
extended
~~~

Inheriting two abstract methods with **override-equivalent signatures** can also still form **a single functional contract**:

~~~java
interface FirstTask {
    void perform();
}

interface SecondTask {
    void perform();
}

@FunctionalInterface
interface CombinedTask extends FirstTask, SecondTask {
}
~~~

`CombinedTask` is valid because the two `perform()` declarations are equivalent. Conversely, inheriting `void perform()` and `void cancel()` yields two distinct methods and `@FunctionalInterface` reports an error.

For more general cases, the JLS evaluates **override-equivalent signatures**, **subsignatures**, and **return-type-substitutability**, not merely declaration line counts. When generics or covariant return types are involved, rely on the compiler and JLS to determine validity instead of counting by eye.

## 6. Complete example on JDK 17+: the annotation protects the contract while lambdas stay concise

Create the file **`FunctionalInterfaceCheckDemo.java`**. All interfaces in the example are member interfaces of the class, keeping the program self-contained in a single standalone file.

~~~java
public class FunctionalInterfaceCheckDemo {

    @FunctionalInterface
    interface TextRule {
        boolean test(String text);

        // This declaration corresponds to Object.equals and does not add a SAM.
        boolean equals(Object other);

        default TextRule negate() {
            return text -> !test(text);
        }

        static TextRule nonBlank() {
            return text -> text != null && !text.isBlank();
        }
    }

    // No annotation, yet still a functional interface.
    interface UnmarkedTask {
        void run();
    }

    interface ParentTask {
        void perform();
    }

    @FunctionalInterface
    interface ChildTask extends ParentTask {
        default String name() {
            return "child";
        }
    }

    public static void main(String[] args) {
        TextRule rule = TextRule.nonBlank();
        System.out.println(rule.test("Java"));
        System.out.println(rule.test("   "));
        System.out.println(rule.negate().test("   "));

        TextRule startsWithJ =
                (String value) ->
                        value != null && value.startsWith("J");
        System.out.println(startsWithJ.test("Java"));

        UnmarkedTask task =
                () -> System.out.println("task");
        task.run();

        ChildTask child =
                () -> System.out.println("child-run");
        child.perform();
        System.out.println(child.name());
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 FunctionalInterfaceCheckDemo.java
java FunctionalInterfaceCheckDemo
~~~

Exact output:

~~~text
true
false
true
true
task
child-run
child
~~~

Explanation:

1. `TextRule` has the SAM `test(String)`; the `equals(Object)` declaration does not increase the abstract contract count under the `Object` rule.
2. `default negate()` and `static nonBlank()` both have bodies and do not add to the SAM count.
3. `String.isBlank()` was added in Java 11, which is why the example uses `--release 17`. The `@FunctionalInterface` annotation and lambdas themselves have existed since Java 8.
4. `startsWithJ` uses a lambda with an **explicit** parameter type; `rule.negate()` returns a lambda with an **inferred** parameter type. Both validly implement `TextRule`.
5. `UnmarkedTask` **has no annotation** yet still accepts a lambda; the compiler recognizes a single SAM.
6. `ChildTask` **has the annotation** and accepts a lambda implementing the inherited `perform()` method.
7. When a refactoring accidentally adds a second abstract method to `TextRule` or `ChildTask`, the compiler detects that the interface no longer matches its intent right at the annotated declaration, instead of waiting for errors to surface only where lambdas are passed.

If a project must use `--release 8`, keep the annotation and lambda rules unchanged, but use string APIs available since Java 8 (for example, checking `text != null && !text.trim().isEmpty()` when appropriate for the whitespace requirement). Do not treat `isBlank()` as a Java 8 API.

## 7. Role in refactoring and API protection

Suppose an existing application has:

~~~java
@FunctionalInterface
interface EventHandler {
    void onEvent(String event);
}
~~~

Many callers are writing:

~~~java
EventHandler handler = event -> System.out.println(event);
~~~

Later, a developer wants to add a `reset` capability. There are three approaches with different consequences:

**A. Add a new abstract method — breaks the SAM contract**

~~~java
// Intentionally invalid:
@FunctionalInterface
interface EventHandler {
    void onEvent(String event);
    void reset();
}
~~~

The compiler immediately reports an error at the interface because there are now two independent abstract methods. Existing lambdas also can no longer satisfy this interface.

**B. Add a default method — preserves the SAM**

~~~java
@FunctionalInterface
interface EventHandler {
    void onEvent(String event);

    default void reset() {
        // Intentional default behavior.
    }
}
~~~

The interface still has one SAM `onEvent`, so existing lambdas continue to work, provided the default logic genuinely fits the business semantics. Do not add an empty default method just to evade a compiler error if every implementation needs its own `reset` behavior: doing so can hide a real contract change.

**C. Extract the new capability into another interface**

~~~java
interface Resettable {
    void reset();
}

@FunctionalInterface
interface EventHandler {
    void onEvent(String event);
}
~~~

This is a design option when `reset` does not belong to `EventHandler`'s minimal responsibility. Creating a new interface does not automatically make handler objects support `Resettable`; API authors must clearly specify who implements and uses it.

**The greatest value of `@FunctionalInterface` is preserving the intent "this interface must continue accepting lambdas" right at the declaration.** It catches a class of regressions when the abstract method structure is altered. However, the annotation **does not verify full compatibility**: changing the SAM's name, visibility, or types, changing default method behavior, or altering exceptions can still break callers or change program semantics. Appropriate API checks and tests must still be run beyond the compiler.

## 8. When does `@FunctionalInterface` take effect?

The nature of the annotation must be distinguished across stages:

- **At compile time:** The compiler checks whether the annotated type is a functional interface per the JLS. If not, it reports a compile-time error, even if the interface is never used.
- **When resolving a lambda target type:** The compiler inspects the **functional interface structure**; the annotation is **not required**. Lambdas are type-checked against the SAM.
- **At runtime:** The JVM does not require the annotation to recognize or invoke a lambda object. The annotation does not create a function, generate abstract methods, or invoke lambdas.
- **Metadata:** `@FunctionalInterface` is defined with `@Retention(RUNTIME)`, `@Target(TYPE)`, and `@Documented`. This means the annotation metadata can be queried via reflection and appears in Javadoc, yet **its SAM-checking meaning remains a compile-time constraint**, not an automatic runtime mechanism.

For example, `@FunctionalInterface` differs from annotations processed by frameworks to register handlers or wire dependencies. It belongs to the Java language contract and requires no Spring, CDI, or external library.

## 9. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "You must add `@FunctionalInterface` before you can use a lambda." | False: an interface meeting the valid SAM rule works as a target type even without the annotation. |
| "The annotation turns an interface with two abstract methods into a functional interface." | False: the compiler reports an error. |
| "An interface stops being functional once a `default` method is added." | False: a default method has a body and does not count toward the SAM. |
| "Every method declared in an interface counts as a SAM." | False: you must consider `default`, `static`, `private`, `Object` public methods, and inheritance. |
| "Having one abstract declaration line guarantees it is functional." | False: that single line might just redeclare `Object.equals`; or there may be inherited abstract members. |
| "Inheriting two interfaces with same-named methods always yields two SAMs." | False: if their signatures are equivalent and valid, they can form a single function contract. |
| "The annotation is needed by the JVM to create lambdas." | False: verification and type-checking happen in the compiler. |
| "Adding the annotation guarantees all future API changes are compatible." | False: it only checks the structural functional-interface condition, not full behavioral or binary compatibility. |
| "`@FunctionalInterface` is outdated because it appeared in Java 8." | False: it remains part of modern Java and suits APIs designed for lambdas/method references. |

A particularly common mistake is **deleting the annotation so an interface with two abstract methods compiles**, and then treating the issue as fixed. If a public API was originally intended to be used via lambdas, that action merely removes the design-protection check without preserving caller compatibility.

## 10. When should you place the annotation?

**Use** `@FunctionalInterface` on interfaces you intentionally design to represent a single behavior, such as `Rule<T>`, `Handler<E>`, `Mapper<T,R>`, or `Factory<T>`, especially when API users commonly pass lambdas/method references.

Do not **force** the annotation onto every interface that happens to have a single abstract method. Some interfaces are designed to grow into multi-method contracts over time; marking them "must stay a SAM forever" can misrepresent the design intent.

Valid generic example applicable in modern Java:

~~~java
@FunctionalInterface
interface Mapper<T, R> {
    R map(T source);
}
~~~

It has one SAM `map(T)`; a target type such as `Mapper<String, Integer>` allows the compiler to infer the `String` parameter and `Integer` result:

~~~java
Mapper<String, Integer> length = text -> text.length();
System.out.println(length.map("lambda"));
~~~

Output:

~~~text
6
~~~

Choose the annotation based on the **API's commitment regarding the number of abstract contracts**; choose a lambda or a class implementation based on the complexity of the behavior. A functional interface can still be implemented by a regular class or anonymous class — the annotation does not force all users to write lambdas.

## 11. How to verify it yourself with `javac`

To see the compiler enforce the contract directly at the declaration, save the following standalone file **`InvalidFunctionalInterface.java`**:

~~~java
@FunctionalInterface
interface InvalidFunctionalInterface {
    void handle(String text);
    void reset();
}
~~~

Run:

~~~bash
javac InvalidFunctionalInterface.java
~~~

**Expected result:** Compilation fails. The compiler reports that the interface is not a functional interface because it has multiple abstract methods. The exact English wording and line numbers may vary across `javac` versions; do not match diagnostic messages character-for-character.

To fix the root cause properly, keep only one abstract method in the annotated interface, or convert the extra method into a `default` method if a genuine default behavior exists. Do not simply delete the annotation when the original contract was intended for lambdas.

An additional experiment: remove the annotation from the `Greeting` example that has a single SAM. Compiling the lambda still succeeds; this demonstrates that the annotation **does not grant the ability to use lambdas**, but rather adds **verification of design intent**.

## 12. Practice exercises

**Exercise 1.** Predict whether each is valid or invalid:

~~~java
@FunctionalInterface
interface A {
    void run();
    default void retry() { run(); }
    static A noop() { return () -> {}; }
}

@FunctionalInterface
interface B {
    void onOpen();
    void onClose();
}

@FunctionalInterface
interface C {
    boolean equals(Object value);
}
~~~

Self-explanation by SAM:

- `A` is **valid**: only `run()` is abstract; `retry` and `noop` have bodies.
- `B` is **invalid**: it has two independent abstract methods.
- `C` is **invalid**: it only redeclares `Object.equals` and therefore has no SAM.

The snippet above is for **analyzing compiler conditions**; do not compile it as a single block because it contains two invalid declarations.

**Exercise 2.** Based on the inheritance section, explain why `CombinedTask extends FirstTask, SecondTask` remains a functional interface when both parent interfaces declare `void perform()`. What changes if one parent interface adds `void cancel()`?

**Exercise 3.** A developer adds `void audit()` to `EventHandler`, which is used by hundreds of lambdas. With `@FunctionalInterface`, where is the error detected? If the annotation is removed, do the lambda callers remain valid? Why?

**Exercise 4.** Given the `Mapper<T,R>` API, create a `Mapper<String,String>` that converts lowercase text to uppercase using a lambda, and write a method reference version when a suitable method exists. How does the annotation affect these two ways of creating the instance?

**Exercise 5.** Why should you not arbitrarily add `default void reset() {}` just to avoid an annotation error when business requirements genuinely demand that every implementation reset its state?

## Key takeaways summary

- A **functional interface** is determined by the interface's abstract contract and JLS rules, not generated by an annotation.
- **`@FunctionalInterface` is a declaration of intent and a compile-time check**: an annotated interface that ceases to be a functional interface causes an immediate compilation error.
- **Lambdas/method references still work when the annotation is absent**, as long as the target type is a valid functional interface.
- **`default`, `static`, and `private` do not increase the SAM count**; `public` methods matching `Object` are handled by exception; inherited methods with equivalent signatures can still represent a single SAM.
- **Use the annotation to protect API design intent**, while continuing to rely on the compiler, tests, and compatibility reviews during refactoring.

## Official documentation

1. Java SE 17 API Specification, `java.lang.FunctionalInterface` (describes the annotation, compiler requirements, `@Retention(RUNTIME)`, and `Since 1.8`): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/FunctionalInterface.html
2. Java Language Specification, `9.8 Functional Interfaces`: https://docs.oracle.com/javase/specs/jls/se24/html/jls-9.html#jls-9.8
3. Java Language Specification, `9.6.4.9 @FunctionalInterface`: https://docs.oracle.com/javase/specs/jls/se24/html/jls-9.html#jls-9.6.4.9
4. Java Language Specification, `15.27 Lambda Expressions`: https://docs.oracle.com/javase/specs/jls/se24/html/jls-15.html#jls-15.27
5. Oracle API, `java.util.function` — standard functional interfaces still used in modern Java: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html

These rules continue to apply to current Java. When using a newer JDK, cross-check the JLS and Javadoc matching the JDK you build or deploy with; the `private` interface method example belongs to Java 9+ and `String.isBlank()` belongs to Java 11+, while `@FunctionalInterface`, `default`, `static`, and lambdas are features available since Java 8.
