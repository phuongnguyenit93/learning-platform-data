# Single Abstract Method (SAM) and Functional Descriptor in Java

## 1. Two concepts that determine whether a lambda is valid

A **functional interface** is an interface that carries exactly **one independent abstract method contract** that a lambda or method reference can implement. That contract is commonly called the **Single Abstract Method (SAM)**. In the Java Language Specification, the **function type** of a functional interface describes the signature that a lambda must satisfy; in learning materials and everyday usage, that set of information is commonly called the **functional descriptor**.

You can picture the two concepts as follows:

- **SAM** answers: *Which abstract method serves as the primary behavior of the interface?*
- **Functional descriptor** answers: *What parameters must a lambda value accept, what type must it return, and what checked exceptions is it allowed to declare to match the contract?*

Example:

~~~java
@FunctionalInterface
interface NameChecker {
    boolean check(String name);
}
~~~

`NameChecker` has one SAM, `check`; the corresponding descriptor is:

~~~text
(String) -> boolean
~~~

A matching lambda:

~~~java
NameChecker nonBlank = name -> name != null && !name.isBlank();
~~~

In this example, `name` receives a `String` and the lambda body produces a `boolean`. The `String.isBlank()` method was introduced in Java 11; it is a modern API, not available in JDK 8. If a project must compile strictly with JDK 8, you can use `name -> name != null && !name.trim().isEmpty()` (while understanding that the two ways of defining whitespace are not completely identical). The rest of this article uses Java 8-compatible examples where possible, though the SAM principles still apply on current JDKs.

> Terminology note: **a descriptor is a type contract description**, not a standalone Java declaration syntax and not the name of a class generated at runtime. `(String) -> boolean` above is a human-readable notation, not a line of Java code that can compile on its own.

## 2. Rules for determining the SAM: not just counting declaration lines

An interface is considered a functional interface when its set of valid abstract methods reduces to **one functional method** according to Java's signature, inheritance, and return type rules.

### 2.1. An interface with one abstract method

~~~java
@FunctionalInterface
interface Formatter {
    String format(String input);
}
~~~

This is the simplest example. `Formatter` has the SAM `format(String)` and descriptor `(String) -> String`.

The `@FunctionalInterface` annotation is **not required** to use a lambda. Its purpose is to ask the compiler to verify that the interface has exactly one functional contract. When the interface is modified so that it is no longer functional, the error is detected right at the interface declaration.

### 2.2. `default` and `static` do not create additional SAMs

~~~java
@FunctionalInterface
interface TextAction {
    void perform(String value); // The single SAM

    default void performTwice(String value) {
        perform(value);
        perform(value);
    }

    static String normalize(String input) {
        return input == null ? "" : input.trim();
    }
}
~~~

`perform` is the abstract method to be implemented. `performTwice` already has a `default` body; `normalize` is a `static` method belonging to the interface. They **do not** change the number of abstract methods. In modern Java, an interface can also have `private` methods to share internal logic (since Java 9); these methods with bodies also do not add a SAM.

**Do not confuse** the fact that a `default` method can *call* the SAM with it being a new SAM: only the abstract contract needs an implementation supplied by the lambda.

### 2.3. Methods corresponding to `public` methods of `Object` are excluded from the count

~~~java
@FunctionalInterface
interface EventListener {
    void onEvent(String event); // SAM

    boolean equals(Object other); // Corresponds to Object.equals
}
~~~

`equals(Object)` is already a public instance method of `java.lang.Object`, so an abstract declaration with a matching signature **is not counted as a second functional behavior**. Similarly, you can consider signatures corresponding to `hashCode()` and `toString()`.

This **does not** mean every method with the same name as an `Object` method is ignored. For example, a custom method `boolean equals(String other)` has a different parameter from `Object.equals(Object)` and will be a separate contract.

An interface that only declares `equals(Object)` without an additional independent SAM will **not** be a functional interface. There is no new behavior for a lambda to implement.

### 2.4. Inherited abstract methods can share the same contract

Two parent interfaces can declare the same signature:

~~~java
interface Starts {
    void execute();
}

interface Runs {
    void execute();
}

@FunctionalInterface
interface CombinedAction extends Starts, Runs {
}
~~~

`CombinedAction` is still a functional interface: the two `execute()` declarations are **override-equivalent** methods, reducing to the same contract `void execute()`.

Therefore, the rule "exactly one abstract method" is a shorthand mnemonic; when inheritance is involved, you must look at **independent abstract signatures** after applying overriding rules, rather than merely counting `abstract` lines across all parent interfaces. Cases with multiple declarations sharing a name but having incompatible signatures or incompatible return types can make the interface invalid or no longer functional.

### 2.5. Multiple independent contracts cannot form a functional interface

~~~java
interface InvalidAction {
    void start();
    void stop();
}
~~~

`InvalidAction` has two independent behaviors. You cannot write a single lambda to supply both `start` and `stop` at once. If you add `@FunctionalInterface` to the interface above, the compiler reports an error at the annotation declaration. To use a lambda, redesign it into a single SAM that accurately reflects the behavior, or keep the multi-method interface and implement it with a regular class.

## 3. What does a functional descriptor include?

For a functional interface, the function type/descriptor describes the following components:

1. **The number and types of parameters** that the lambda accepts.
2. **The result type**: `void`, primitive, or reference type; the lambda body must be compatible.
3. **The list of permitted checked exceptions** from the functional method (according to `throws` and inheritance rules). A lambda cannot arbitrarily throw checked exceptions broader than the contract.
4. **Generic/type parameter information** when the target type or SAM signature has type parameters. Substituting `T`, `R` with concrete types can make the descriptor at the call site more specific.

Comparison table of widely used interfaces:

| Target type | SAM | Human-readable descriptor | Meaning |
| --- | --- | --- | --- |
| `Runnable` | `void run()` | `() -> void` | Action taking no parameters |
| `Supplier<String>` | `String get()` | `() -> String` | Creates/provides a string |
| `Consumer<String>` | `void accept(String)` | `(String) -> void` | Consumes a string |
| `Predicate<String>` | `boolean test(String)` | `(String) -> boolean` | Condition |
| `Function<String,Integer>` | `Integer apply(String)` | `(String) -> Integer` | Mapping |
| `BiFunction<Integer,Integer,Integer>` | `Integer apply(Integer,Integer)` | `(Integer,Integer) -> Integer` | Combines two values |
| `Comparator<String>` | `int compare(String,String)` | `(String,String) -> int` | Ordering rule |
| `IntUnaryOperator` | `int applyAsInt(int)` | `(int) -> int` | Transforms `int` without boxing |
| `Callable<String>` | `String call() throws Exception` | `() -> String`, allows `Exception` | Task returning a result |

**Note**: `Comparator<T>` has additional default/static methods and publicly declares `equals(Object)`, yet its SAM is still `compare(T,T)`. `Callable<V>` has the signature `throws Exception`; do not infer that every `Supplier<V>` or `Runnable` also permits throwing checked exceptions.

### Generics change the descriptor type at the use site

~~~java
java.util.function.Function<String, Integer> length = String::length;
java.util.function.Function<Integer, String> stringify = Object::toString;
~~~

For `Function<T,R>`, the SAM is declared generically as `R apply(T value)`. When choosing `Function<String,Integer>`, the input is `String` and the result is `Integer`. The method reference `String::length` returns primitive `int`, which is **boxed** into `Integer` according to context. Similarly, `Object::toString` here can be applied to an `Integer` argument and return a `String`.

Generics are a compile-time type-checking mechanism; lambdas do not require you to write a separate version for each type when the API is properly parameterized.

## 4. Runnable Java example: identifying SAM, `default`, `static`, and `Object`

Create the file **SamDescriptorDemo.java**:

~~~java
public class SamDescriptorDemo {

    @FunctionalInterface
    interface StringRule {
        boolean check(String text); // SAM

        boolean equals(Object other); // Does not count as an extra SAM

        default String label() {
            return "rule";
        }

        static String kind() {
            return "SAM";
        }
    }

    public static void main(String[] args) {
        String suffix = ".java";

        StringRule hasJavaSuffix =
                text -> text != null && text.endsWith(suffix);
        StringRule longEnough =
                text -> text != null && text.length() >= 8;

        System.out.println(hasJavaSuffix.check("Main.java"));
        System.out.println(hasJavaSuffix.check("notes.txt"));
        System.out.println(longEnough.check("Example"));
        System.out.println(hasJavaSuffix.label());
        System.out.println(StringRule.kind());
    }
}
~~~

Compile/run with JDK 17+ (all constructs in this example are Java 8-compatible):

~~~bash
javac SamDescriptorDemo.java
java SamDescriptorDemo
~~~

**Exact stdout:**

~~~text
true
false
false
rule
SAM
~~~

Explanation:

- `StringRule` has the SAM `boolean check(String)`; `equals(Object)` corresponds to `Object.equals` and does not create an extra functional contract.
- `label()` is implemented with `default`, and `kind()` is `static`, so neither prevents using a lambda.
- Both lambdas have the same descriptor `(String) -> boolean` but implement **two different rules**: suffix check and length check.
- `suffix` is a captured local variable. It is effectively final because it is never reassigned. Capturing does not change the descriptor: `StringRule.check` still accepts only one `String` parameter.
- `"Example"` has 7 characters, which is less than 8, so the third line is `false`.

## 5. How does a descriptor determine whether a lambda is valid?

Java checks a lambda based on a **target type** that is a functional interface, not based on the textual shape of the lambda in isolation.

~~~java
java.util.function.Predicate<String> nonEmpty =
        text -> text != null && !text.isEmpty();

java.util.function.Consumer<String> printer =
        text -> System.out.println(text);

java.util.function.IntUnaryOperator doubleIt =
        value -> value * 2;
~~~

In these three assignments:

- `Predicate<String>` requires a `String` and returns `boolean`.
- `Consumer<String>` requires a `String` and returns `void`; the body is a method invocation, which fits an expression-bodied lambda in *statement expression* form.
- `IntUnaryOperator` requires an `int` and returns `int`.

### 5.1. Parameter type inference

Because the target type is already known, you can write `s -> s.length()` instead of `(String s) -> s.length()` in the target context of `ToIntFunction<String>`.

~~~java
java.util.function.ToIntFunction<String> size = s -> s.length();
~~~

Even without writing `String` in the lambda, Java knows `s` is a `String` from the descriptor. When needed, you can declare parameter types explicitly:

~~~java
java.util.function.ToIntFunction<String> size =
        (String s) -> s.length();
~~~

Within a lambda parameter list, do not arbitrarily mix parameters with explicitly declared types and type-inferred parameters; use one style consistently and let the compiler check it.

### 5.2. Result types and `void`

The following snippets **intentionally fail to compile** (placed standalone inside a method to illustrate errors):

~~~java
java.util.function.Predicate<String> p = s -> s.length();
// Error: int cannot be converted to boolean

java.util.function.Supplier<Integer> number = () -> "one";
// Error: String cannot be an Integer

Runnable task = () -> 42;
// Error: literal 42 is not a void-compatible lambda body
~~~

For a SAM returning `void`, a lambda may have a block body that does not `return` a value or an expression that is a statement expression (such as a method invocation). For a SAM returning a value, every normal completion path through a block body must supply a result of the right type according to Java rules; for an expression body, the expression's value must be compatible with the return type.

### 5.3. When there is no target type

~~~java
var operation = x -> x + 1; // Intentionally fails to compile
~~~

A lambda has no standalone type for Java to infer solely from `x -> x + 1`. You must specify a functional interface:

~~~java
java.util.function.IntUnaryOperator operation = x -> x + 1;
~~~

Similarly, you cannot assign a "bare" lambda directly to `Object`. You can pass a lambda into a method call with a functional-interface parameter, assign it to a variable with a functional-interface type, or cast the lambda to a functional interface to supply the target type. This is one of the most important practical roles of the descriptor.

## 6. Runnable Java example: same syntax, different descriptors

Create the file **DescriptorTargetDemo.java**:

~~~java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Supplier;

public class DescriptorTargetDemo {

    @FunctionalInterface
    interface Converter<T, R> {
        R convert(T input);
    }

    static <T, R> R convert(T value, Converter<T, R> converter) {
        return converter.convert(value);
    }

    public static void main(String[] args) {
        Converter<String, Integer> length = String::length;
        Converter<String, String> trimmed = String::trim;

        System.out.println(convert("lambda", length));
        System.out.println(convert("  Java  ", trimmed));

        Function<String, Integer> parse = Integer::parseInt;
        System.out.println(parse.apply("21") + 1);

        IntUnaryOperator doubled = value -> value * 2;
        System.out.println(doubled.applyAsInt(5));

        Supplier<String> greeting = () -> "hello";
        Consumer<String> show = System.out::println;
        show.accept(greeting.get());
    }
}
~~~

Compile/run:

~~~bash
javac DescriptorTargetDemo.java
java DescriptorTargetDemo
~~~

Stdout:

~~~text
6
Java
22
10
hello
~~~

Analysis:

1. The custom `Converter<T,R>` has the SAM `R convert(T)`. For `Converter<String,Integer>`, the descriptor applied here is `(String) -> Integer`. The method reference `String::length` is compatible thanks to boxing `int` into `Integer`.
2. For `Converter<String,String>`, the method reference `String::trim` matches the descriptor `(String) -> String`.
3. `Function<String,Integer>` accepts `Integer::parseInt`. The `parseInt` method returns `int`, which is boxed; in `parse.apply("21") + 1`, `Integer` is unboxed again to perform addition.
4. `IntUnaryOperator` uses `int` for both input and output, avoiding boxing for this arithmetic operation.
5. `Supplier<String>` has the descriptor `() -> String`; `Consumer<String>` has the descriptor `(String) -> void`. The two behaviors are combined at the call site via `show.accept(greeting.get())`.

**Note:** the syntax `String::length`, `String::trim`, and `Integer::parseInt` does not determine the target type independently; the compiler matches the method reference against the descriptor at the use site. A method reference may not fit a different SAM even if the method name is the same.

## 7. Checked exceptions are part of the contract

Suppose you want to pass a data-reading behavior that can throw `IOException`.

~~~java
@FunctionalInterface
interface TextLoader {
    String load() throws java.io.IOException;
}
~~~

The descriptor of `TextLoader` does not merely say `() -> String`; it also **permits `IOException`** when the behavior is invoked.

~~~java
TextLoader loader = () -> {
    throw new java.io.IOException("offline");
};
~~~

The two snippets above are **illustrative snippets**, which must be placed inside an appropriate class/method to run. They are valid because the SAM declares `throws IOException`. On the caller side, `loader.load()` must still be handled with `try/catch` or declared with `throws`.

Conversely, standard SAMs such as `Supplier.get()`, `Function.apply()`, `Predicate.test()`, and `Runnable.run()` **do not declare checked exceptions**. You cannot directly pass a lambda that throws an unhandled `IOException` into them. You must handle the error inside the callback or define an interface with an appropriate `throws` contract. `Callable<V>.call()` allows `throws Exception`, but it is a contract for a value-returning task; you should not use `Callable` merely to bypass error design in an unrelated API.

**Distinction:** unchecked exceptions (`RuntimeException` and its subclasses) are not subject to the same `throws` declaration restrictions as checked exceptions. Even so, the API should still clarify how callback errors are handled or reported.

## 8. Inheritance, override-equivalence, and cases requiring caution

In complex inheritance cases, Java evaluates the set of abstract methods after excluding signatures that correspond to public instance methods of `Object`. One method can represent the entire contract if its signature is a **subsignature** of the remaining methods and its return type is **return-type-substitutable** according to the language rules.

You do not need to memorize these rules for daily use of `Predicate` or `Function`, but you should know them to understand why **two declarations** do not necessarily mean two SAMs, and why certain interface combinations are invalid.

Additional example of *covariant return* types:

~~~java
interface HasValue {
    Number value();
}

interface HasIntegerValue {
    Integer value();
}

@FunctionalInterface
interface IntegerValueSource extends HasValue, HasIntegerValue {
}
~~~

`Integer` is a subtype of `Number`; the two contracts share the same name/parameter list and have compatible return types, so they can be satisfied by a single implementation returning `Integer`. For a public API, keep contracts clear: if an inheritance hierarchy is overly complex, redeclaring the SAM with a clear return type or simplifying the interface often makes the code more readable.

If a brand-new abstract method is added to an interface, such as `void reset()`, the `@FunctionalInterface` annotation will report an error. Do not remove the annotation to "fix" the error; the real problem is that the interface no longer represents a single behavior suitable for a lambda.

## 9. Descriptors tied to target typing and overloading

Methods that accept lambdas typically declare their parameters using functional interfaces:

~~~java
static void process(java.util.function.Predicate<String> rule) {
    System.out.println(rule.test("java"));
}
~~~

Invocation (illustrative, placed inside an appropriate class/method):

~~~java
process(text -> text.length() == 4); // true
~~~

The parameter type of `process` guides Java to infer that `text` is `String` and the result must be `boolean`.

However, overloading can introduce ambiguity. Suppose there are two overloads:

~~~java
static void fetch(java.util.function.Supplier<String> source) {}
static void fetch(java.util.concurrent.Callable<String> source) {}
~~~

The following call (illustrating an error) does not provide enough information to pick one overload:

~~~java
fetch(() -> "data"); // Ambiguous between Supplier and Callable
~~~

The solution is to use distinct, meaningful API names or supply the target type beforehand:

~~~java
java.util.function.Supplier<String> source = () -> "data";
fetch(source);
~~~

In the snippets above, only the overload headers in the respective example need to be defined to compile; they are not complete programs. The design lesson is **not to overload the same method name multiple times differing only by functional interfaces with similar descriptors** if callers will frequently pass bare lambdas.

## 10. Method references must also match the descriptor

A method reference is shorthand for forwarding a call to an existing method or constructor. It also requires a functional interface target type:

| Form | Example | Common target type |
| --- | --- | --- |
| Static method | `Integer::parseInt` | `Function<String,Integer>` |
| Instance method of a specific object | `System.out::println` | `Consumer<String>` |
| Instance method of an object received at call time | `String::length` | `ToIntFunction<String>` |
| Constructor | `java.util.ArrayList<String>::new` | `Supplier<java.util.List<String>>` |

Note the two different instance cases:

- `object::method` uses a receiver object that already exists when the method reference is created.
- `Type::instanceMethod` uses a parameter of the descriptor as the receiver. For example, `String::length` fits `ToIntFunction<String>` because it can be understood as `s -> s.length()`.

Not every method reference is simpler than a lambda. When additional data transformation is needed before calling, or when the reference form makes it hard for readers to deduce the receiver, a lambda with explicit parameter names may be clearer.

## 11. Common confusions and mistakes

1. **"SAM equals a single abstract declaration line written in the interface."** You must account for inheritance, override-equivalent signatures, and excluding matching `Object` public methods. `default`/`static` methods do not add abstract contracts.
2. **"Without `@FunctionalInterface`, you cannot use a lambda."** The annotation only adds compile-time checking; any genuinely valid interface still works without the annotation.
3. **"A descriptor is a method name or an interface name."** A descriptor describes parameters, return type, checked exceptions, and generics in the function type; the method name supports declaring the SAM, while the lambda's type must be inferred from the target interface.
4. **"As long as the parameter count matches, the lambda is valid."** Parameter types, return type, and exception checks must all match.
5. **"Once created, a lambda runs immediately."** The SAM specifies the call shape, not when the callback runs, how many times it runs, or whether it runs asynchronously.
6. **"A lambda's type can be inferred purely from its syntax."** You cannot write `var f = x -> x + 1` without a target type.
7. **"A `Function` returning `Integer` cannot use a method returning `int`."** Boxing/unboxing can make them compatible, though it carries a cost to consider when processing large-scale numeric data.
8. **"Having `throws` in a lambda body lets it throw checked exceptions outward."** You must check whether the descriptor permits that checked exception and the caller must handle it according to the SAM contract.
9. **"More overloads accepting lambdas is always better."** Similar descriptors can cause ambiguous calls; APIs are usually clearer with distinct names or distinct behavioral purposes.

## 12. Practice exercises

**Exercise 1 — Identify the SAM.** For the following interface, state the SAM and descriptor, and explain why `reset` does not add an abstract method:

~~~java
@FunctionalInterface
interface Formatter {
    String format(String value);

    default String reset() {
        return "";
    }

    static String identity(String input) {
        return input;
    }

    boolean equals(Object other);
}
~~~

Reference answer: The SAM is `format(String)`, descriptor `(String) -> String`. `reset` has a `default` body, `identity` is `static`, and `equals(Object)` corresponds to a public instance method of `Object`.

**Exercise 2 — Choose standard interfaces.** For each behavior, pick a built-in functional interface and write a matching lambda: (a) check whether an `Integer` is positive; (b) convert a `String` to its `int` length; (c) print a `String`; (d) create a `String` taking no parameters. Compare `ToIntFunction<String>` with `Function<String,Integer>` regarding boxing.

**Exercise 3 — Spot compile errors.** Explain why these three assignments are invalid:

~~~java
java.util.function.Predicate<String> a = s -> s.length();
java.util.function.Supplier<Integer> b = () -> "abc";
java.util.function.Consumer<String> c = s -> { return s; };
~~~

Reference answer: `a` returns `int` instead of `boolean`; `b` returns `String` instead of `Integer`; `c` attempts to return a `String` inside a `void` SAM.

**Exercise 4 — Design an interface with checked exceptions.** Create `@FunctionalInterface interface FileLoader { String load() throws IOException; }`, implement a lambda that reads file contents using `Files.readString(Path)` on JDK 17+, and catch `IOException` at the call site. Explain why changing the target type to `Supplier<String>` forces you to handle the exception inside the lambda or redesign the API. `Files.readString` is a Java 11 API, while descriptor rules are foundational from Java 8 onward.

## 13. Key takeaways

- **SAM** is the single abstract contract of a functional interface after properly applying inheritance, signature, and `Object` method rules. The `@FunctionalInterface` annotation helps verify this contract at compile time.
- **Functional descriptor/function type** expresses the parameter count/types, result, checked exceptions, and generics of the SAM at the target type. It determines whether lambdas and method references are compatible.
- `default` and `static` do not introduce additional SAMs; two inherited declarations can represent the same contract when they are override-equivalent and compatible.
- Java uses **target typing**: a lambda is not an independent function that infers all types on its own; the target interface supplies the information for the compiler to check and infer.
- The descriptor type governs the **shape of the call**, whereas when it is called, how many times, and on which thread belong to the API accepting the callback. These principles remain essential in modern Java and in Stream, collection, callback, and executor APIs.
