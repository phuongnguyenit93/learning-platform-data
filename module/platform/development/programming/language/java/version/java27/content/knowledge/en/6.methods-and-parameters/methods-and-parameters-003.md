# Method Overloading and Choosing the Appropriate Invocation

Method overloading (*method overloading*) allows a class to define multiple methods with the same name that accept different parameter lists. When encountering a call, the compiler determines the appropriate method based on the name, number and types of arguments, the target type of certain expressions such as lambdas, and Java's type conversion rules.

In Java 27, overload resolution remains a compile-time process. Understanding how the compiler chooses an overload helps you design usable APIs, avoid ambiguous calls, and accurately predict which method will be invoked.

## 1. What Is Method Overloading?

A class can provide multiple versions of an operation with the same name, provided the methods have different signatures:

```java
class TextFormatter {
    String format(String value) {
        return value.strip();
    }

    String format(String value, boolean uppercase) {
        var result = value.strip();
        return uppercase ? result.toUpperCase() : result;
    }

    String format(int value) {
        return Integer.toString(value);
    }
}
```

The following calls select the appropriate version based on the arguments:

```java
var formatter = new TextFormatter();

formatter.format("  Java 27  ");
formatter.format("  Java 27  ", true);
formatter.format(27);
```

This design is useful when operations share the same meaning but need to accept different data formats or amounts of information. API users can remember one method name instead of several similar names.

Overloading also applies to constructors. A class can have multiple constructors with different parameter lists to support multiple ways of initializing an object:

```java
class User {
    private final String name;
    private final int age;

    User(String name) {
        this(name, 0);
    }

    User(String name, int age) {
        this.name = name;
        this.age = age;
    }
}
```

The call `new User("Lan")` selects the single-parameter constructor; `new User("Lan", 25)` selects the two-parameter constructor. Constructors have no return type and are not inherited like regular methods.

## 2. Method Signatures and Conditions for Overloading

According to the Java Language Specification, a method signature consists of the method name, type parameters (if any), and the types of the formal parameters. When comparing generic signatures, the appropriate rules for adapting type parameters apply. The number of parameters and the order of parameter types also create distinct signatures.

For example, the following methods have different signatures:

```java
void log(String message) {}

void log(String message, int level) {}

void log(int level, String message) {}
```

The following differences are not sufficient to create an overload:

| Difference | Creates an overload? | Explanation |
|---|---|---|
| Parameter names | No | Parameter names are not part of the signature |
| Return type | No | Changing only the return type does not create a new signature |
| Parameter types | Yes | Different parameter types can create different signatures |
| Number of parameters | Yes | Parameter lists of different lengths |
| Order of parameter types | Yes | For example `(String, int)` and `(int, String)` |
| `throws` clause | No | Exception declarations do not distinguish overloads |

You cannot declare two methods that differ only in their return type:

```java
class InvalidCalculator {
    // int calculate(int value) { return value; }

    // Invalid: same signature as the method above
    // double calculate(int value) { return value; }
}
```

If you need two different calculations, change the parameter list or choose a method name that clearly expresses the meaning. Do not expect the compiler to choose based on the type of the variable receiving the result:

```java
// int result = calculate(10);
// double result = calculate(10);
// The two declarations above cannot distinguish an overload by return type alone.
```

An overload can differ in parameter types after considering generics:

```java
void process(java.util.List<String> values) {}

void process(java.util.Set<String> values) {}
```

These two methods have different erased parameter types (`List` and `Set`), so they can coexist. However, you cannot create an overload merely by changing generic type arguments:

```java
// Invalid: both have the erasure process(List)
// void process(java.util.List<String> values) {}
// void process(java.util.List<Integer> values) {}
```

Java uses type erasure for generics. Therefore, signatures with the same erasure can cause a *name clash* even though the generic type declarations look different. When designing generic APIs, check the signatures after erasure, not just the type arguments in source code.

## 3. How Does the Compiler Choose an Overload?

When compiling a method invocation, Java performs these main steps:

1. Determine the declared or compile-time type of the receiver expression, if any.
2. Find the accessible methods with the invoked name in the appropriate scope.
3. Identify the methods that are applicable for the number and types of arguments.
4. Select the *most specific method* among the applicable methods.
5. If no method matches, or if there are multiple best methods that cannot be disambiguated, report a compile-time error.

Overload resolution is based on compile-time types. For an overridden instance method, after the signature is selected, dynamic dispatch determines which implementation runs based on the actual runtime type of the object.

### Preferring Exact Argument Matches

```java
class Printer {
    void print(int value) {
        System.out.println("int");
    }

    void print(long value) {
        System.out.println("long");
    }

    void print(double value) {
        System.out.println("double");
    }
}
```

Given the calls:

```java
var printer = new Printer();

printer.print(10);    // int
printer.print(10L);   // long
printer.print(10.0);  // double
```

When a method accepts the exact argument type, that method is generally preferred over a method requiring a type conversion. If only `print(long)` exists and `int` is passed, Java can widen `int` to `long` for the call.

### Order of Applicability Phases

Java does not try every conversion at once. Method invocation rules evaluate phases in order, stopping at the first phase that yields an applicable method:

| Phase | Main Conversions | Varargs |
|---|---|---|
| 1. Strict invocation | Identity match and primitive/reference widening; unchecked conversion may apply per JLS rules | No variable arity |
| 2. Loose invocation | Allows boxing/unboxing along with conversions permitted in a loose invocation context | No variable arity |
| 3. Variable arity | Applies varargs methods when earlier phases find no applicable method | Yes |

An important consequence: a method requiring primitive widening can be chosen before a method requiring boxing, even if a reader might think the wrapper type is closer to the argument.

```java
class ConversionDemo {
    void accept(long value) {
        System.out.println("long");
    }

    void accept(Integer value) {
        System.out.println("Integer");
    }
}

var demo = new ConversionDemo();
demo.accept(5); // long
```

With the `int` literal argument `5`, the overload `accept(long)` is applicable right in the strict phase via widening primitive conversion. The overload `accept(Integer)` requires boxing and is only considered in the loose phase. Because the first phase already has a candidate, Java chooses `accept(long)`.

If an `Integer` variable is passed, the overload taking `Integer` can match directly:

```java
Integer number = 5;
demo.accept(number); // Integer
```

This example shows that the type of the argument expression matters greatly, even when their runtime values appear similar.

### Boxing, Unboxing, and Widening

Common conversions in overloading include:

- **Widening primitive:** e.g., `int` to `long`, `long` to `float`, or `float` to `double`.
- **Widening reference:** e.g., `String` to `CharSequence` or `Object`.
- **Boxing:** e.g., `int` to `Integer`.
- **Unboxing:** e.g., `Integer` to `int`.
- **Varargs:** packing multiple arguments into an array for a `...` parameter.

Not every sequence of conversions is valid. For instance, Java does not automatically perform primitive widening followed by boxing into a wrapper in a single conversion to make an overload applicable. Unchecked conversion may be applied after permitted invocation conversions if the result is a raw type, according to JLS rules. Prefer clear parameter types and avoid designing overloads whose selection depends on a subtle conversion chain.

## 4. Selecting the Most Specific Method

If multiple methods are applicable, Java compares the specificity of their parameter types. A method with more specific parameter types can be preferred over a method accepting more general types.

```java
class MessageSender {
    void send(Object value) {
        System.out.println("Object");
    }

    void send(CharSequence value) {
        System.out.println("CharSequence");
    }

    void send(String value) {
        System.out.println("String");
    }
}

var sender = new MessageSender();
sender.send("Hello"); // String
```

For a `String` argument, all three overloads are applicable via reference widening. `String` is the most specific among the three parameter types, so `send(String)` is selected.

If only `send(Object)` and `send(CharSequence)` exist, a call with `String` selects `send(CharSequence)`, because `String` implements `CharSequence` and `CharSequence` is more specific than `Object` in this type hierarchy.

### When Is a Call Ambiguous?

Two overloads may both be applicable, yet neither is more specific than the other:

```java
class AmbiguousFormatter {
    void format(String value) {
        System.out.println("String");
    }

    void format(Integer value) {
        System.out.println("Integer");
    }
}

// var formatter = new AmbiguousFormatter();
// formatter.format(null); // Compile-time error: ambiguous call
```

The `null` literal can be converted to any reference type. However, `String` and `Integer` are not subtypes of each other, so neither overload is more specific. The compiler does not choose based on possible runtime values.

If you genuinely want to call a specific overload, supply an explicit type using a cast:

```java
var formatter = new AmbiguousFormatter();

formatter.format((String) null);
formatter.format((Integer) null);
```

In public APIs, consider avoiding overloads that accept unrelated reference types if callers frequently pass `null`. Another approach is to use distinct method names or require non-null arguments through an explicit contract.

Another case is when an argument type implements multiple interfaces that have no inheritance relationship:

```java
interface JsonValue {}
interface XmlValue {}

class DocumentValue implements JsonValue, XmlValue {}

class DocumentWriter {
    void write(JsonValue value) {}
    void write(XmlValue value) {}
}

// var writer = new DocumentWriter();
// writer.write(new DocumentValue()); // Ambiguous
```

`DocumentValue` is convertible to both interfaces, but neither `JsonValue` nor `XmlValue` is more specific than the other. Add an overload accepting `DocumentValue`, cast explicitly at the call site, or adjust the API to express the intent.

## 5. Overloading with Varargs

Varargs allows a method to accept a variable number of arguments:

```java
class TagPrinter {
    void print(String value) {
        System.out.println("single: " + value);
    }

    void print(String... values) {
        System.out.println("many: " + String.join(", ", values));
    }
}

var tags = new TagPrinter();
tags.print("java");                  // single: java
tags.print("java", "jdk", "jshell"); // many: java, jdk, jshell
tags.print();                        // many:
```

The parameter `String... values` is represented as a `String[]` array. When invoked with multiple arguments, Java creates an array to pass to the method. When invoked with a single `String` argument, the regular single-parameter overload is evaluated in the fixed-arity phase before the varargs overload in the variable-arity phase.

A varargs method can also be invoked as a method taking an array:

```java
String[] values = {"java", "jdk"};
tags.print(values);
```

When designing overloads with varargs, remember that varargs is only considered in the third phase of overload resolution. A fixed-arity method can be selected first, even if the varargs overload seems more flexible.

## 6. Overloading with Generic Parameter Types

Methods accepting generic parameter types can be overloaded if their signatures differ and do not conflict after type erasure:

```java
import java.util.Collection;
import java.util.List;
import java.util.Set;

class CollectionInspector {
    void inspect(List<String> values) {
        System.out.println("List: " + values.size());
    }

    void inspect(Set<String> values) {
        System.out.println("Set: " + values.size());
    }

    void inspect(Collection<Integer> values) {
        System.out.println("Integer collection: " + values.size());
    }
}
```

The overloads above have different erased parameter types: `List`, `Set`, and `Collection`. However, when passing an object of a concrete type, you need to consider the declared type of the argument and the inheritance hierarchy of the collection types.

You cannot overload solely on generic type arguments due to type erasure:

```java
class InvalidRepository {
    // void save(List<String> values) {}
    // void save(List<Integer> values) {}
    // Both have the same erasure: save(List)
}
```

A generic method and a non-generic method can also conflict if their signatures collide after applying type erasure rules. When the compiler reports a *name clash*, inspect the erasure error message and redesign the parameter list or method name.

## 7. Overloading with Lambdas and Method References

A lambda does not have a standalone type in the way a literal like `"text"` or `10` does. A lambda's type is determined from the *target type* provided by its context. Therefore, when overloads accept different functional interface types, the compiler must check the lambda's compatibility with each target type.

For example, a lambda whose body simply prints a message matches `Runnable`:

```java
class JobRunner {
    void run(Runnable job) {
        System.out.println("Runnable");
        job.run();
    }

    void run(java.util.concurrent.Callable<String> job) {
        System.out.println("Callable");
        try {
            System.out.println(job.call());
        } catch (Exception exception) {
            throw new RuntimeException(exception);
        }
    }
}

var runner = new JobRunner();
runner.run(() -> System.out.println("working"));
```

The lambda above does not return a value, so it is compatible with `Runnable` and incompatible with `Callable<String>`.

If a lambda returns a value-producing expression, it may match multiple target types depending on the lambda body form and the functional interface signatures. For example, a method call that returns a value is a statement expression, so an expression-bodied lambda can be compatible with both void-compatible and value-compatible target types in corresponding cases:

```java
class Handler {
    void handle(java.util.function.Consumer<String> action) {}
    void handle(java.util.function.Function<String, String> action) {}
}

class Lookup {
    String fetch(String key) {
        return "value for " + key;
    }
}

var lookup = new Lookup();
var handler = new Handler();

// Both functional interfaces take a String parameter and have no subtype relationship.
// The expression-bodied lambda is a value-returning method invocation,
// which is also a statement expression, so it can be compatible with both.
// handler.handle(key -> lookup.fetch(key)); // Compile-time error: ambiguous

handler.handle(key -> { return lookup.fetch(key); }); // Function<String, String>
handler.handle(key -> { lookup.fetch(key); });        // Consumer<String>
```

The two block lambdas state their intent explicitly: the block with `return` returns a value; the block that only executes a statement does not return a value. The expression-body form `key -> lookup.fetch(key)` satisfies compatibility for both and causes ambiguity because the functional interfaces have no subtype relationship and the lambda has an inferred parameter type.

Method references are also evaluated against target types. When multiple overloads accept different functional interfaces, check the parameters, return type, and compatibility of the method reference with each interface. If the choice is unclear, use a typed lambda or declare a functional interface variable before the call:

```java
java.util.function.Function<String, String> task = lookup::fetch;
handler.handle(task);
```

When designing APIs, avoid multiple functional interface overloads with similar shapes if they make common lambdas ambiguous. You can use distinct method names, meaningful wrapper types, or a dedicated functional interface with a clear contract.

## 8. How Do Overloading and Overriding Differ?

Overloading and overriding both involve multiple methods with the same name, but their mechanisms differ:

| Criterion | Overloading | Overriding |
|---|---|---|
| Purpose | Provide multiple parameter lists for an operation | Change the implementation of an inherited method |
| Signature | Different | Must satisfy override rules |
| Primary decision | Compiler selects the overload | Runtime dispatch selects the overridden implementation |
| Inheritance relationship | Not required | Typically involves a subclass and superclass/interface |
| Return type | Not used to distinguish overloads | May use a covariant return type per rules |

Example combining both mechanisms:

```java
class Animal {
    String sound() {
        return "unknown";
    }

    void describe(Animal animal) {
        System.out.println("Animal");
    }

    void describe(Dog dog) {
        System.out.println("Dog");
    }
}

class Dog extends Animal {
    @Override
    String sound() {
        return "woof";
    }
}

Animal pet = new Dog();

System.out.println(pet.sound()); // woof
pet.describe(pet);               // Animal
```

In `pet.sound()`, the `sound()` signature is determined at compile time. Because it is an overridden instance method, the `Dog.sound()` implementation is invoked based on the actual object.

In `pet.describe(pet)`, the compile-time type of the argument `pet` is `Animal`, so the `describe(Animal)` overload is selected. The fact that the actual object is a `Dog` does not automatically cause `describe(Dog)` to be selected. Overload resolution relies on the compile-time type of the argument expression.

## 9. Step-by-Step Process for Analyzing an Overload Call

When unsure which method is chosen, analyze in sequence:

1. **Determine the compile-time type of each argument.** Do not look only at the runtime value; check the declared type of the variable and the return type of the expression.
2. **List the accessible overloads.** Include inherited methods, generic methods, and varargs methods.
3. **Match the number of parameters.** Identify fixed-arity overloads and variable-arity overloads.
4. **Evaluate type conversions by phase.** Strict invocation first, loose invocation second, and variable arity last.
5. **Compare specificity.** If multiple methods are applicable, determine which method is most specific under Java's rules.
6. **Check for ambiguity.** If there is no single most specific method, the call is invalid and the API or argument expression must be adjusted.
7. **Distinguish runtime dispatch.** After the overload is selected, if the instance method is overridden, the appropriate runtime implementation will be executed.

A useful testing technique is to assign the expression to a variable with an explicit type or cast the argument in a small example to observe how changing the compile-time type affects selection. Do not use casts to mask an ambiguous API in production code; fix the design when valid calls remain hard to distinguish.

## 10. Guidelines for Designing Usable Overloads

A good group of overloads should express the same domain meaning and have predictable selection rules.

- Use overloading when the versions perform the same operation with different input data or levels of detail.
- Prefer an overload with defaults via a constructor or factory method when that clarifies intent; Java has no default parameter syntax for methods.
- Avoid overloads that differ only by unrelated reference types if callers often pass `null`.
- Be careful when combining overloads that accept wrappers, primitives, and varargs; conversion phases can lead to unintuitive results.
- Limit overloads taking functional interfaces with similar shapes because lambdas and method references can become ambiguous.
- Do not create generic overloads with the same erasure.
- Use distinct method names if two operations have different meanings or if overload resolution is too hard to predict.
- Write Javadoc describing semantic differences, input conditions, return values, and exceptions for each overload.

If there are multiple parameters of the same type, consider a domain type or builder to avoid mixing up argument order:

```java
// Two int parameters of the same type: call is hard to read
void transfer(String source, String target, int amount) {}

// A named domain type clarifies meaning
record Money(long minorUnits, String currency) {}

void transfer(String source, String target, Money amount) {}
```

A usable API reduces the need for callers to memorize conversion rules and lets them understand a call just from the method name, parameter types, and documentation.

## 11. Self-Check Exercises

Assume the classes and methods in each question are declared as shown.

**Question 1.** Given the overloads:

```java
void show(int value) {}
void show(long value) {}
void show(Integer value) {}
```

Which method does the call `show(7)` select?

**Question 2.** Given the overloads:

```java
void print(Object value) {}
void print(String value) {}
```

Which method does the call `print(null)` select?

**Question 3.** Given the overloads:

```java
void write(String value) {}
void write(Integer value) {}
```

Is the call `write(null)` valid?

**Question 4.** Why cannot the two methods `save(List<String>)` and `save(List<Integer>)` coexist in the same class?

**Question 5.** Given the overloads `run(Runnable)` and `run(Callable<String>)`, which overload does the lambda `() -> System.out.println("run")` match?

**Question 6.** A variable has compile-time type `Animal` but refers to a `Dog` object. When invoking the overloads `describe(Animal)` and `describe(Dog)`, which type is used to select the overload?

**Suggested Answers:**

1. `show(int)`: the argument `7` has type `int`, matching exactly in the strict phase.
2. `print(String)`: `String` is more specific than `Object` among the reference types applicable to null.
3. No. `String` and `Integer` have no subtype relationship with each other, so the call is ambiguous.
4. Because type erasure gives both the same erasure `save(List)`.
5. `run(Runnable)`: the lambda only executes a statement and returns no value.
6. The compile-time type `Animal` of the argument expression is used to select the overload; the runtime type `Dog` does not alter that decision.

## References

- [Java Language Specification, Java SE 27 — §8.4.2 Method Signature](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.2): how method signatures are defined.
- [Java Language Specification, Java SE 27 — §8.4.9 Overloading](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.9): method overloading rules.
- [Java Language Specification, Java SE 27 — §15.12 Method Invocation Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.12): determining the invoked method and overload resolution.
- [Java Language Specification, Java SE 27 — §5.3 Method Invocation Contexts](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html#jls-5.3): strict and loose invocation conversions.
- [Java Language Specification, Java SE 27 — §15.27 Lambda Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27): target types and lambda compatibility.
- [Java Language Specification, Java SE 27 — §15.13 Method Reference Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.13): method references and target typing.
- [Java Language Specification, Java SE 27 — §4.6 Type Erasure](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.6): impact of type erasure on generic signatures.
