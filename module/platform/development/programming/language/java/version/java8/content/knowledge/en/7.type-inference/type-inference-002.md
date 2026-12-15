# Type Inference for Lambdas and Method References: Assignment, Invocation, and Casting Contexts

In Java, lambdas (`x -> ...`) and method references (`String::trim`, `Integer::parseInt`, `String[]::new`) **do not carry a single functional interface type on their own when standing alone**. They are checked based on a *target type* supplied by the usage context. This mechanism is called **target typing**, which has been part of Java's type inference system since Java 8 and still applies in modern JDKs.

The three most important contexts:

1. **Assignment context:** the variable or field type declared on the left supplies the contract for the lambda on the right.
2. **Invocation context:** the parameter type of the method or constructor receiving the lambda supplies the contract; sometimes overload resolution and generic inference are also involved.
3. **Casting context:** an explicit cast supplies the target functional interface when the surrounding context is not clear enough or when overloads need to be distinguished.

The same expression `s -> s.length()` can have different meanings depending on whether the target is `Function<String,Integer>` or another interface. Therefore, when the compiler reports "incompatible types", "cannot infer type", or "reference ... is ambiguous", examine **the context that assigns the type**, not just the lambda body.

This lesson uses Java APIs that remain supported today; standalone examples use JDK **17 or later**.

## 1. Core Mindset: Target Type and SAM

A *functional interface* has exactly **one functional abstract method contract** (*single abstract method*, SAM) under JLS rules. Example:

```java
@FunctionalInterface
interface TextRule {
    boolean test(String text);
}
```

This is an **illustrative definition**, without a `main` method. The SAM signature is `boolean test(String text)`. When assigning:

```java
TextRule nonBlank = text -> !text.isBlank();
```

The compiler knows that `text` is inferred as `String` and the lambda's result must be compatible with `boolean`. `String.isBlank()` has been available since Java 11 and works on JDK 17+.

With standard interfaces:

```java
Function<String, Integer> length = text -> text.length();
Predicate<String> nonEmpty = text -> !text.isEmpty();
Consumer<String> print = text -> System.out.println(text);
```

These are **illustrative snippets**, requiring `import java.util.function.*;` and placement in an appropriate scope.

| Target type | SAM | Inferred type of parameter `text` | Valid result |
| --- | --- | --- | --- |
| `Function<String,Integer>` | `Integer apply(String)` | `String` | `Integer`, or `int` via boxing |
| `Predicate<String>` | `boolean test(String)` | `String` | `boolean` |
| `Consumer<String>` | `void accept(String)` | `String` | A `void`-compatible statement/action |
| `UnaryOperator<String>` | `String apply(String)` | `String` | `String` |
| `IntUnaryOperator` | `int applyAsInt(int)` | `int`, if the parameter name is `n` | `int` |

**It is not just counting parameters.** Parameter types, return type, checked exceptions, and body compatibility must all satisfy the functional interface's signature. Target typing does not mean Java guesses an arbitrary interface from the lambda's contents.

### What Is a "Poly Expression"?

Lambdas and method references belong to the category of *poly expressions*: their type depends on the target type. For example, `String::length` can be used to implement `Function<String,Integer>`, but you cannot assert that it "inherently has type `Function<String,Integer>`" when written in isolation.

```java
Function<String, Integer> length = String::length;
ToIntFunction<String> primitiveLength = String::length;
```

These two illustrative declarations require importing `Function` and `ToIntFunction`. The same method reference, yet different targets. `length.apply("Java")` returns wrapper type `Integer`, whereas `primitiveLength.applyAsInt("Java")` returns primitive `int`.

## 2. Assignment Context: Declared Type Leads the Way

In an assignment, the compiler obtains the target type from the variable, field, array element, or value-receiving component. For a lambda, this type must be a matching functional interface.

```java
Function<String, String> trim = s -> s.trim();
Predicate<Integer> positive = n -> n > 0;
Runnable task = () -> System.out.println("done");
```

These are illustrative snippets, requiring imports for `Function` and `Predicate`. The compiler checks each one in turn:

- `Function<String,String>` → one `String` parameter, returns `String`.
- `Predicate<Integer>` → one `Integer` parameter, returns `boolean`.
- `Runnable` → no parameters, returns `void`; `println` is a valid statement.

Reassigning an already-typed variable is also a target context:

```java
Function<String, String> normalizer;
normalizer = String::trim;
normalizer = s -> s.strip();
```

This is an illustrative example; `String.strip()` has been available since Java 11. Reassignment only replaces the behavior object held by the variable reference; the method reference does not execute until `apply` is called. In modern APIs, prefer `strip()` when you want to remove Unicode whitespace according to `String.strip` semantics, and understand it is not completely synonymous with `trim()`.

### Lambdas Infer Parameter Types from the Left-Hand Side

```java
Function<String, Integer> count = s -> s.length();
```

Here `s` has type `String` because the SAM accepts `String`. There is no need to write `(String s) -> s.length()`. With a single-parameter lambda, the name can be written without parentheses; with two or more parameters, use parentheses.

```java
BiFunction<String, String, Integer> sumLengths =
        (left, right) -> left.length() + right.length();
```

Illustrative snippet requiring `BiFunction`. Both parameters are inferred as `String`, and the `int` result is boxed into `Integer` to satisfy the SAM.

If you want to declare the parameter type explicitly:

```java
Function<String, Integer> count = (String s) -> s.length();
```

The declared type `String` must match the SAM parameter type exactly under the rules for *explicitly typed lambdas*; you cannot arbitrarily substitute `Object` just because `String` extends `Object`:

```java
// WRONG: explicit parameter type does not match the SAM parameter.
// Function<String, Integer> bad = (Object s) -> s.toString().length();
```

**Do not confuse this with generic variance:** `Function<? super String, Integer>` has different flexibility rules at the *type argument* level; it does not mean any lambda declaring `Object` can be assigned to an explicit `Function<String,Integer>`.

### The Return Type Is Also Checked

```java
Function<String, Integer> length = s -> s.length();
Function<String, String> upper = s -> s.toUpperCase();
```

Both are valid. However:

```java
// WRONG: String is not compatible with Integer.
// Function<String, Integer> invalid = s -> s.toUpperCase();
```

The compiler does not "automatically fix" the return type by converting a string to a number. You need a transformation that produces the right type, such as `Integer.parseInt` if the data is genuinely numeric.

### A Lambda Cannot Be Assigned Directly to Object

```java
// WRONG: Object is not a functional interface.
// Object action = () -> System.out.println("hi");

// RIGHT: specify the target functional interface first.
Object action = (Runnable) () -> System.out.println("hi");
```

These are illustrative snippets. The `(Runnable)` cast lets the lambda be *target typed* before assigning the resulting reference to an `Object` variable. That object still implements `Runnable`; it is not that "`Object` automatically gets a `run()` method".

## 3. Why Can't `var` Infer a Type from a Lambda Directly?

`var` (local variable type inference, since Java 10) requires an initializer expression whose type can be determined. Pure lambdas and method references **need a target type**, so:

```java
// WRONG: missing target type for poly expression.
// var callback = s -> s.length();
// var mapper = String::length;
```

These are commented-out error examples. There is no rule allowing the compiler to pick `Function` or `ToIntFunction` as the callback type on its own.

You can write:

```java
Function<String, Integer> callback = String::length;

// VALID but usually less clear than the declaration above.
var mapper = (Function<String, Integer>) String::length;
```

Illustrative snippet requiring import of `Function`. In the second line, **the cast supplies the target type** before `var` infers the variable's type. Usually it is better to declare the functional interface explicitly so readers see the contract immediately.

**Distinction:** Java allowing `var` in **lambda parameter** declarations (since Java 11) does not make `var f = x -> ...` valid. The following example works because **the target type is still declared on the left**:

```java
Function<String, Integer> length = (var s) -> s.length();
```

When using `var` for lambda parameters, use it consistently across all parameters in the list; do not mix `var` with explicit parameter types or inferred parameters without `var` in the same list.

## 4. Invocation Context: The Type Required by the Method

When calling a method whose parameter is a functional interface, the lambda/method reference argument can receive its target type from the **parameter signature** without declaring an intermediate variable.

```java
static void inspect(String value, Predicate<String> rule) {
    System.out.println(rule.test(value));
}

// Inside a calling method:
inspect("Java", text -> text.length() >= 4);
```

This is an **illustrative snippet**, requiring `Predicate` and placing the static method inside a class. `inspect` requires a second parameter of type `Predicate<String>`, so `text` in the lambda is understood as `String`, and the body must return `boolean`. The output of the illustrative call is `true`.

An example accepting a mapper:

```java
static <R> R convert(String input, Function<String, R> mapper) {
    return mapper.apply(input);
}

int count = convert("Lambda", String::length); // 6
String trimmed = convert("  Java  ", String::trim); // "Java"
```

These are illustrative snippets requiring `Function`. The generic method uses type inference for `R`, combining information from the mapper parameter and the result-receiving context. This involves **two layers of inference**: inferring the method's type argument and target typing the method reference.

### Method References Are Checked Against the SAM at the Call Site

Example:

```java
static void printLength(ToIntFunction<String> fn) {
    System.out.println(fn.applyAsInt("Java"));
}

// Call:
printLength(String::length);
```

Illustrative snippet requiring `ToIntFunction`. The SAM signature is `int applyAsInt(String)`, so `String::length` is interpreted as behavior taking a `String` and calling `length()` on it. If the target is an interface with an incompatible parameter count, the method reference will not be valid.

### `Stream.map` and `filter` Are Also Invocation Contexts

```java
List<String> names = List.of("An", "Binh", "Chi");

List<Integer> lengths = names.stream()
        .map(String::length)
        .toList();

List<String> longNames = names.stream()
        .filter(s -> s.length() >= 4)
        .toList();
```

Illustrative snippet requiring `java.util.List`. `Stream.map` expects a `Function<? super T, ? extends R>`, and `Stream.filter` expects a `Predicate<? super T>`. With a `Stream<String>` source, the compiler determines the input type and checks the expression bodies. `Stream.toList()` is available since Java 16 and returns a list that cannot be structurally modified by mutating operations; if a mutable list is needed, construct an `ArrayList` explicitly. Here `lengths` is `[2,4,3]` and `longNames` is `["Binh"]`.

**An important point:** the resulting list is not "automatically converted" into another type just because you used a lambda. `map` produces output elements according to the inferred `R`, while `filter` preserves the original element type and only decides whether to keep each element.

## 5. Casting Context: A Cast Sets the Target Directly

Cast syntax can supply a target type for a lambda when the outer declaration is not specific enough:

```java
Object callback = (Runnable) () -> System.out.println("run");

Runnable typed = (Runnable) callback;
typed.run();
```

This is an illustrative snippet. `(Runnable)` before the lambda tells the compiler that the SAM is `void run()`. The cast on the second line is an **ordinary object reference cast**: if `callback` does not actually implement `Runnable`, it can throw `ClassCastException`.

An example with a method reference:

```java
Object lengthMapper = (Function<String, Integer>) String::length;

@SuppressWarnings("unchecked")
Function<String, Integer> typed =
        (Function<String, Integer>) lengthMapper;
```

This is an illustration. It is valid syntax, but **you should not store a `Function` in `Object` and cast it back** in everyday APIs. `@SuppressWarnings("unchecked")` only silences the unchecked cast warning; it does not make a wrong cast safe. It is better to keep the original declaration:

```java
Function<String, Integer> typed = String::length;
```

### A Cast Does Not Turn a Lambda into an Arbitrary Type

The following syntax is invalid:

```java
// WRONG: String is not a functional interface.
// String text = (String) (() -> "hello");
```

A lambda can be target typed to a compatible **functional interface**, not an arbitrary class. Use `Supplier<String>` if you need a zero-argument action returning a string; use a string directly if deferred behavior is not needed.

## 6. When Overloaded Methods Accept Multiple Functional Interfaces

A tricky situation: the compiler sees multiple overloads that all take functional interface parameters, while the lambda has no standalone type yet. **Overload resolution** happens at compile time; Java does not execute the lambda to guess its intent.

Suppose a class has two overloads:

```java
static String choose(Supplier<String> supplier) {
    return "Supplier:" + supplier.get();
}

static String choose(Callable<String> callable) throws Exception {
    return "Callable:" + callable.call();
}
```

This is an **illustrative definition snippet**; it requires importing `java.util.function.Supplier` and `java.util.concurrent.Callable`. Both SAMs take no parameters and return `String`.

Therefore:

```java
// WRONG: no preferred overload between two unrelated interfaces.
// String result = choose(() -> "ok");

// RIGHT: a cast specifies which overload to call.
String first = choose((Supplier<String>) () -> "ok");
String second = choose((Callable<String>) () -> "ok");
```

This illustration requires the two `choose` methods above; the method containing the `Callable` call must handle or declare `throws Exception`. `first` is `"Supplier:ok"`, and `second` is `"Callable:ok"`.

**A clearer approach when possible:** create a typed intermediate variable:

```java
Supplier<String> getValue = () -> "ok";
String first = choose(getValue);
```

This moves the target type into an **assignment context**, and then the method call only has to choose an overload based on an already-determined type. For public APIs, consider **renaming the two overloads** if the same lambda frequently causes ambiguity, instead of forcing users to cast everywhere.

### Not Every Overload Is Ambiguous

If one overload takes `Predicate<String>` and another takes `Consumer<String>`, a boolean-returning lambda can fit one or both depending on body form and *void-compatible/value-compatible* rules. The compiler applies the exact rules of the JLS rather than merely looking at interface names. Avoid oversimplifying to "having two functional interface overloads is always an error".

Example where the body is a method invocation:

```java
Function<String, String> normalize = s -> s.trim();
Consumer<String> ignoreResult = s -> s.trim();
```

This illustration requires `Function` and `Consumer`. `s.trim()` is a method invocation expression, allowed as a statement so it is **void-compatible**, and it also returns `String` so it is **value-compatible**. Assigning it to `Consumer` is valid but **discards the return value**, which usually does not express the intent of normalizing data.

If you need to transform strings, use `Function<String,String>`; if you need to perform an action without returning a result, use `Consumer<String>` with a body like `System.out.println(s)`.

## 7. How Do Explicitly Typed and Implicitly Typed Lambdas Differ?

Both of the following are valid in the assignment context of `Function<String,Integer>`:

```java
Function<String, Integer> implicit = s -> s.length();
Function<String, Integer> explicit = (String s) -> s.length();
```

With an **implicit** lambda, the parameter type comes from the target. With an **explicit** lambda, you specify the parameter type in the lambda and Java checks it against the SAM. Writing it explicitly can be helpful at complex call sites when overload resolution needs extra information; however, when the target type is already clear, the implicit version is usually more concise and easier to maintain.

**Do not mix parameter forms within a single lambda parameter list:**

```java
// RIGHT: both parameters are inferred from BiFunction.
BiFunction<String, String, String> join1 =
        (left, right) -> left + right;

// RIGHT: both parameters have explicit types.
BiFunction<String, String, String> join2 =
        (String left, String right) -> left + right;

// WRONG: mixing explicit and implicit parameter declarations.
// BiFunction<String, String, String> invalid =
//         (String left, right) -> left + right;
```

These are illustrative snippets; `BiFunction` is required. A lambda parameter list must follow one consistent valid declaration style. Java does not take `String` from the first parameter and "guess" that every undeclared parameter is also `String`.

### The Target Determines Return Type and Checked Exceptions

A lambda is valid only when the body provides a result compatible with the SAM's return type:

```java
Predicate<String> valid = s -> s.length() > 2;

// WRONG: Function<String,Integer> needs Integer, not boolean.
// Function<String,Integer> invalid = s -> s.length() > 2;
```

Illustrative example. For **checked exceptions**, the SAM also determines whether the lambda is allowed to throw them:

```java
// WRONG: Files.readString(Path) can throw IOException,
// but Function.apply does not declare checked IOException.
// Function<Path, String> read = Files::readString;
```

This is a commented-out error example; `Files.readString` has been available since Java 11. If you need to read files, you can create a dedicated method with an appropriate error contract or intentionally handle `IOException` at the I/O layer. Do not swallow exceptions just to turn an expression into a short lambda.

Illustrative example of explicit handling:

```java
static String readRequired(Path path) throws IOException {
    return Files.readString(path);
}
```

This is an **illustrative method**, requiring imports for `java.nio.file.Files`, `Path`, and `java.io.IOException`, and a class containing the method. Passing behavior that throws checked exceptions requires a functional interface whose method declares a matching `throws` clause, or code that catches the exception at an appropriate boundary.

## 8. Method References: Same Notation, Multiple Valid Target Types

A method reference describes a reference to a method or constructor; the compiler selects the corresponding declaration based on the target SAM and method resolution rules.

### Static Method Reference

```java
Function<String, Integer> parse = Integer::parseInt;
ToIntFunction<String> parsePrimitive = Integer::parseInt;
```

This illustration requires `Function` and `ToIntFunction`. `Integer.parseInt` returns primitive `int`. When the target is `Function<String,Integer>`, the result is boxed into `Integer`; when the target is `ToIntFunction<String>`, the result stays `int`. The context does not eliminate error-handling requirements: non-numeric input can still cause `NumberFormatException`.

### Unbound Instance Method Reference

```java
Function<String, String> trim = String::trim;
ToIntFunction<String> length = String::length;
```

Method references of the form `TypeName::instanceMethod` correspond to taking the receiver as the **first argument** of the SAM: `text -> text.trim()` or `text -> text.length()`. In the second example, `String::length` is not a static method; the receiver is passed in via `ToIntFunction`'s `String` parameter.

### Bound Instance Method Reference

```java
String message = "  Java  ";
Supplier<String> trimFixed = message::trim;
String value = trimFixed.get(); // "Java"
```

This illustration requires `Supplier`. The receiver `message` is bound when the method reference is created, while the method call occurs when `get()` is invoked. You cannot assign `message::trim` to `Function<String,String>` just because the method is named `trim`; the target must match the parameter count: this bound reference takes no SAM parameters.

If the receiver of a bound reference is `null` for an instance method, evaluating the reference can throw `NullPointerException` immediately at creation time; with an unbound reference, a null receiver passed at call time causes an error during execution. Do not confuse the two points in time.

### Constructor Reference

```java
Supplier<StringBuilder> emptyBuilder = StringBuilder::new;
Function<String, StringBuilder> fromText = StringBuilder::new;
IntFunction<String[]> arrayFactory = String[]::new;
```

This illustration requires `Supplier`, `Function`, and `IntFunction`. The target SAM decides which constructor or array-creation behavior matches. `StringBuilder::new` can point to the no-arg constructor or the constructor taking `String`; `String[]::new` takes an `int` length and returns a `String[]` array.

**Only the target type fully determines the meaning of a method/constructor reference.** Do not assume a `::` expression always corresponds to a single fixed signature, especially when the method or constructor is overloaded.

## 9. Explicit Casts Can Select Overloads, Yet Have Limits

In the `choose(Supplier<String>)` and `choose(Callable<String>)` example, a cast clarifies things because both overloads can accept `() -> "ok"`. However, a cast is not a tool to "force" an incompatible SAM signature.

```java
// WRONG: Runnable.run returns void; the literal "hello" is not
// a statement expression compatible with Runnable.
// Runnable invalid = (Runnable) () -> "hello";

// RIGHT:
Supplier<String> valid = (Supplier<String>) () -> "hello";
```

Illustrative example. Java does not skip type checking just because a cast is present. A cast also **does not eliminate checked exceptions**, does not create new overloads, and does not convert a lambda object's semantics into an unrelated class type.

### Intersection Casts: An Advanced Case

An intersection type can describe a functional interface combined with one or more compatible marker interfaces:

```java
Runnable identifiable = (Runnable & java.io.Serializable)
        () -> System.out.println("run");
```

This is a valid illustration: `Runnable` provides the SAM, and `Serializable` is a marker interface. However, **you should not serialize lambdas by default** for long-term storage or exchange between application versions; the serialized form of a lambda is sensitive to implementation details and code changes. Intersection casts are useful in certain specialized APIs, not as a default technique for target typing.

An intersection containing two interfaces with two different SAMs that cannot merge into one functional interface **does not automatically become a valid target** for a lambda just by using the `&` operator.

## 10. Other Related Contexts: Return, Array Initializer, and Conditional Expression

This lesson focuses on assignment, invocation, and casting; however, target typing also appears when returning a lambda from a method, placing a lambda in a functional interface array initializer, or using a conditional expression with a clear target.

### Return Context

```java
static Predicate<String> nonBlankRule() {
    return text -> text != null && !text.isBlank();
}
```

This is an illustrative method requiring `Predicate`, placed in a class. The declared return type `Predicate<String>` supplies the target for the lambda.

### Functional Interface Array Initializer

```java
@SuppressWarnings("unchecked")
Function<String, String>[] stages = new Function[] {
        (Function<String, String>) String::trim,
        (Function<String, String>) String::toUpperCase
};
```

This is a **technical illustration snippet**, not the recommended way to store generic functional interfaces: Java does not support directly creating a corresponding reifiable generic array; a raw array produces unchecked warnings and risks heap pollution. In practice, use `List<Function<String,String>>` with a clear target type:

```java
List<Function<String, String>> steps = List.of(
        String::trim,
        String::toUpperCase
);
```

Illustrative snippet requiring `List` and `Function`. The method reference elements are checked in the generic argument context provided by `List.of` and type inference.

### Conditional Expression with a Target Type

```java
boolean removeOuterSpace = true;
Function<String, String> normalizer =
        removeOuterSpace ? String::trim : String::toUpperCase;
```

This is an illustration. When a conditional expression appears in an appropriate target typing context, both branches can be checked against `Function<String,String>`. If you omit the target type and just write a `?:` expression containing method references without adequate type information, the compiler cannot arbitrarily guess a functional interface.

## 11. Complete Java 17+ Example: Three Contexts in One Program

The following example uses only JDK APIs and covers:

- Assignment of `Function`/`Predicate`, inferring lambda parameters.
- Passing lambdas and method references as arguments to regular and generic methods.
- Using a cast to select one overload between `Supplier` and `Callable`.
- Transforming `Stream<String>` with a method reference, without casts.
- Storing a target-typed lambda in `Object`.
- Using `var` safely **when a cast is present**.
- Testing both `Function<String,Integer>` and `ToIntFunction<String>` with the same method reference.

Save the whole snippet as **TargetTypingContextsDemo.java**:

```java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.ToIntFunction;
import java.util.concurrent.Callable;

public class TargetTypingContextsDemo {

    static void inspect(String input, Predicate<String> condition) {
        System.out.println("Accepted: " + condition.test(input));
    }

    static <T, R> List<R> transform(
            List<T> input, Function<? super T, ? extends R> mapper) {
        return input.stream().map(mapper).toList();
    }

    static String choose(Supplier<String> action) {
        return "Supplier:" + action.get();
    }

    static String choose(Callable<String> action) throws Exception {
        return "Callable:" + action.call();
    }

    public static void main(String[] args) throws Exception {
        // 1. Assignment context.
        Function<String, Integer> length = s -> s.length();
        Predicate<String> nonEmpty = s -> !s.isEmpty();

        System.out.println("Length: " + length.apply("Java"));
        System.out.println("NonEmpty: " + nonEmpty.test(""));

        // 2. Invocation context.
        inspect("Lambda", s -> s.length() >= 5);
        List<Integer> lengths =
                transform(List.of("An", "Binh", "Chi"), String::length);
        System.out.println("Mapped: " + lengths);

        // 3. Casting context selects one of two overloads.
        System.out.println(choose(
                (Supplier<String>) () -> "ready"));
        System.out.println(choose(
                (Callable<String>) () -> "ready"));

        // 4. Method references adapt to their target SAM.
        Function<String, Integer> boxedLength = String::length;
        ToIntFunction<String> primitiveLength = String::length;
        System.out.println("Boxed: " + boxedLength.apply("Java"));
        System.out.println("Primitive: " +
                primitiveLength.applyAsInt("Java"));

        // 5. Cast supplies the type before assigning to Object.
        Object task = (Runnable) () ->
                System.out.println("Runnable: executed");
        ((Runnable) task).run();

        // 6. var can infer from a typed cast expression.
        var trim = (Function<String, String>) String::trim;
        System.out.println("Trimmed: " + trim.apply("  hi  "));

        // 7. A typed lambda variable avoids overload ambiguity.
        Supplier<String> fixed = () -> "typed";
        System.out.println(choose(fixed));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac TargetTypingContextsDemo.java
java TargetTypingContextsDemo
```

**Exact stdout:**

```text
Length: 4
NonEmpty: false
Accepted: true
Mapped: [2, 4, 3]
Supplier:ready
Callable:ready
Boxed: 4
Primitive: 4
Runnable: executed
Trimmed: hi
Supplier:typed
```

**Line-by-line explanation:**

1. In `Function<String,Integer> length = s -> s.length()`, the target specifies that `s` is `String`, returning `Integer` via boxing from `int`; `"Java"` has length `4`.
2. `Predicate<String> nonEmpty` checks for non-empty strings, so `test("")` returns `false`.
3. `inspect` takes `Predicate<String>`: `s.length() >= 5` is `true` for `"Lambda"` (six characters).
4. `transform` is a generic method. `String::length` is target typed according to the mapper of `Stream<String>`, producing `[2,4,3]`. `Stream.toList()` only changes how results are collected, not target typing rules.
5. Both `Supplier<String>` and `Callable<String>` accept a zero-parameter lambda returning a string; the explicit cast selects the overload. `Callable.call()` has a checked exception in its signature; `main` declares `throws Exception` for the example.
6. `boxedLength` and `primitiveLength` both point to `String.length()`, but the SAM return types are `Integer` and `int`, respectively.
7. `(Runnable) () -> ...` sets the target before storing into `Object`. Casting back to `Runnable` allows calling `run()`.
8. `var trim` infers its type from the typed cast expression `Function<String,String>`, not from a standalone method reference.
9. `fixed` has static type `Supplier<String>`, so the call `choose(fixed)` is no longer ambiguous.

## 12. Checklist When the Compiler Cannot Infer Types

| Symptom | Common cause | Intentional fix |
| --- | --- | --- |
| `var f = x -> ...` fails | Lambda has no target type | Declare `Function<...> f` or an appropriate SAM interface |
| `Object f = () -> ...` fails | `Object` is not a functional interface | Assign directly to a SAM, or cast the lambda to a SAM first |
| `method(() -> ...)` reports ambiguous | Multiple overloads accept unrelated peer SAMs | Create a typed variable or cast to the SAM to choose |
| Lambda body returns wrong kind | Result does not match SAM | Review `Function`/`Predicate`/`Consumer` and conversions |
| `String::length` is invalid | Target requires incompatible parameter count/types | Check SAM; pick `Function<String,Integer>` or `ToIntFunction<String>` |
| Explicit lambda parameter mismatches | Declared type differs from SAM parameter | Declare the right type or use an implicit lambda |
| Checked exception from method reference | SAM does not declare a matching `throws` clause | Handle at the I/O layer or define a throwing contract |
| `Consumer` result is "lost" | Void-compatible statement expression discards return value | Use `Function` when a transformation is actually needed |
| `var` with method reference fails | No target context | Declare the SAM explicitly |
| Multiple generic constraints hinder inference | Target lacks information or overloads exist | Introduce a typed mapper variable, add a type witness when appropriate, reduce overloads |

### Manual Type-Determination Procedure

1. **Locate the expression:** RHS of an assignment, invocation argument, inside a cast, return, or another context?
2. **Find the target type:** look at the variable declaration or chosen method signature; do not guess from the lambda's parameter name.
3. **Read the SAM:** how many parameters, what is each parameter's type, what is the return type and checked exceptions?
4. **Substitute the lambda with its concrete signature:** does `s -> s.length()` become "accept `String`, return `Integer`/`int`" or another contract?
5. **Check the body:** return type, `return` paths, void compatibility, boxing/unboxing, `null`.
6. **If it is an overloaded call:** identify applicable overloads and the most-specific method; if ambiguous, use a typed variable or cast.
7. **If it is a generic method:** check type argument constraints from arguments, mapper, and result-receiving context; do not assume the compiler infers every business intent.
8. **Compile a small test snippet:** add unit tests for important overload/cast choices rather than relying on intuition.

## 13. Practice Exercises with Guided Answers

**Exercise 1 — Assignment.** Write a `Function<String,Integer>` that takes a string and returns the character count, without writing the parameter type in the lambda. **Answer:** `Function<String,Integer> length = s -> s.length();`. The parameter `s` is inferred as `String`.

**Exercise 2 — Argument.** Given `static boolean check(String s, Predicate<String> p)` returning `p.test(s)`, call the method to check if a string starts with `J`. **Hint:** `check("Java", text -> text.startsWith("J"))`.

**Exercise 3 — Cast.** Create `Object action` holding a no-argument lambda that prints `"go"`. Then invoke it. **Answer:** `Object action = (Runnable) () -> System.out.println("go"); ((Runnable) action).run();`.

**Exercise 4 — Overloading.** Suppose you have `choose(Supplier<String>)` and `choose(Callable<String>)`. Why is `choose(() -> "ok")` not selected automatically? **Answer:** the two functional interfaces have no subtyping priority relationship and both match a zero-parameter lambda returning `String`; a typed variable or cast is required.

**Exercise 5 — `var`.** Why is `var f = String::length;` an error even though the meaning of `length` is obvious? **Answer:** a method reference is a poly expression requiring a target type. Write `ToIntFunction<String> f = String::length;`.

**Exercise 6 — `void` and value.** Explain why `Consumer<String> c = s -> s.trim();` can be valid yet does not give the caller the trimmed string. **Answer:** calling `trim()` is a void-compatible statement expression; the returned `String` value is discarded. Use `Function<String,String>` and call `apply` if the result is needed.

**Exercise 7 — Bound-receiver method reference.** Compare `String::trim` with target `Function<String,String>` against `value::trim` with target `Supplier<String>`. **Answer:** the first passes the receiver via a parameter; in the second the receiver is already bound, so the SAM takes no parameters.

**Exercise 8 — Generic mapper.** Given `List<String> names = List.of("A", "Java")`, write `names.stream().map(String::length).toList()` and state the output type/data. **Answer:** `List<Integer>` containing `[1,4]` if the receiving variable is declared accordingly.

## 14. Conclusion

**Target typing** explains why lambdas and method references are often very concise while remaining type-safe:

- In an **assignment**, the target comes from the variable or field type.
- In an **invocation**, the target comes from the selected parameter; generic inference and overload resolution may interact.
- In a **cast**, the programmer specifies the target functional interface explicitly and can resolve ambiguous overloads.
- Lambdas and method references **do not possess a fixed SAM type when missing a target**, so `var f = ...` or `Object f = ...` is typically invalid when used directly.
- Parameter types, return types, checked exceptions, and void/value compatibility rules are all verified. Casts **do not** bypass those rules.

The goal when writing code is not to "make the compiler accept it" with chained casts, but to **place the functional interface contract in the right spot**: clear variable types, understandable API signatures, unambiguous overloads, and tests proving behavior.

### Official Documentation

- [Java Language Specification (JLS) §15.27.3 — Type of a Lambda Expression](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.3)
- [JLS §15.13.2 — Type of a Method Reference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.13.2)
- [JLS §15.12.2 — Compile-Time Method Resolution](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2)
- [JLS §5.2 — Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.2)
- [JLS §5.3 — Strict Invocation Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.3)
- [JLS §5.5 — Casting Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.5)
- [Java SE 25 — java.util.function](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html)
