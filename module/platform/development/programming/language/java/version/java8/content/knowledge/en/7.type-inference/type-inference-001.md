# Target Types of Lambdas and Method References in Java 8

## 1. Overview: Why Can the Same Lambda Have Multiple Types?

In Java, lambda expressions and method references are not standalone "function values" with a fixed type inferred solely from the body of the expression. They are **checked against a target type** (*target type*): the compiler needs to know which **functional interface** the expression is expected to be used as, and from that it knows the abstract method signature that must be satisfied. This mechanism is called **target typing** and is an important part of **type inference** in Java 8.

Example:

```java
java.util.function.Function<String, Integer> length =
        text -> text.length();

java.util.function.ToIntFunction<String> primitiveLength =
        text -> text.length();
```

The two lambdas have the same body but are checked against two different **target types**:

- `Function<String,Integer>` requires the SAM `Integer apply(String)`. The `int` value from `length()` is boxed into `Integer`.
- `ToIntFunction<String>` requires the SAM `int applyAsInt(String)`. The `int` result passes directly without needing to be boxed to satisfy the return type.

This is an **in-method illustration snippet**, with class names written fully qualified so no imports are needed. A lambda can represent the same computation under different functional interface contracts, provided the signatures are compatible.

After this lesson, you will be able to:

1. Identify the target type of a lambda/method reference in assignments, method arguments, returns, and casts.
2. Understand **functional interfaces**, **SAM descriptors**, parameter types, and return compatibility.
3. Distinguish target typing from the typing of ordinary Java expressions.
4. Understand how the compiler infers implicitly typed lambda parameters versus explicitly declared ones.
5. Correctly use method references `Type::staticMethod`, `object::instanceMethod`, `Type::instanceMethod`, `Type::new`, and `Type[]::new`.
6. Handle overload ambiguity, generic method inference, wildcards, and cases where the target type needs disambiguation.
7. Recognize pitfalls such as `var x = s -> s`, choosing the wrong reference overload, or misunderstanding compile-time vs. runtime nature.
8. Apply rules that are **still current in modern Java**, without using removed APIs or legacy knowledge.

## 2. Functional Interfaces and SAM Signatures

The target of a lambda/method reference is usually a **functional interface**. A functional interface has a single abstract method according to Java rules (*single abstract method*, SAM), even though it may also have default methods, static methods, or abstract declarations corresponding to public methods of `Object` under JLS rules.

Example:

```java
@FunctionalInterface
interface Converter<T, R> {
    R convert(T source);

    default R requireResult(T source) {
        R result = convert(source);
        return java.util.Objects.requireNonNull(result);
    }
}
```

This interface is still a functional interface: `convert(T)` is the SAM; `requireResult(T)` has a body so it does not create a second abstract operation.

When declaring:

```java
Converter<String, Integer> parse = Integer::parseInt;
```

the compiler knows the target descriptor is **`Integer convert(String)`**. It checks that `Integer::parseInt` can provide a callable that accepts a `String` and returns a result convertible to `Integer`. The method `Integer.parseInt(String)` returns `int`; boxing makes the result compatible.

**Note:** the code snippet in this section is a **valid declaration fragment**, not a standalone program with `main`. The complete example in section 7 can be compiled/run separately.

`@FunctionalInterface` helps the compiler report an error if an interface accidentally ceases to be a functional interface. The annotation is **not required** for a lambda to use an interface with a valid SAM; when designing APIs, it should be used to express intent.

## 3. Where Do Target Types Appear?

The compiler obtains the target type from the **expression context**. Common locations:

| Context | Example | Target type |
| --- | --- | --- |
| Variable assignment | `Predicate<String> p = s -> s.isEmpty();` | `Predicate<String>` |
| Passing to a method | `names.forEach(s -> print(s));` | Parameter type `Consumer<? super String>` (and related inference) |
| Returning from a method | `return text -> text.trim();` in a method returning `UnaryOperator<String>` | `UnaryOperator<String>` |
| Explicit cast | `(Runnable) () -> doWork()` | `Runnable` |
| Conditional expression in poly context | `flag ? (x -> x.trim()) : (x -> x.toUpperCase())` when assigned to `UnaryOperator<String>` | `UnaryOperator<String>` for each branch |
| Functional interface array element initializer | `new Runnable[] { () -> task() }` | `Runnable` for each element |

The examples `print`, `doWork`, and `task` are **hypothetical application-defined** method names; the purpose is to illustrate target contexts rather than provide a standalone program.

Key point: a target type can be formed through **generic inference of the enclosing method**, rather than always appearing verbatim directly to the left of the lambda.

### Assignment Is the Simplest Case

```java
java.util.function.Supplier<String> greeting = () -> "hello";
java.util.function.Predicate<String> blank = String::isEmpty;
java.util.function.Function<String, Integer> count = String::length;
```

- `Supplier<String>`: SAM has no parameters, returns `String`.
- `Predicate<String>`: SAM accepts `String`, returns `boolean`.
- `Function<String,Integer>`: SAM accepts `String`, returns `Integer`.

If you write `var f = x -> x;` in modern Java, the compiler **cannot infer a target functional interface from a bare lambda**: there is no target type to determine `x`. `var` was introduced after Java 8, but this rule still holds; use an explicit type declaration, for example `UnaryOperator<String> f = x -> x;`.

## 4. Lambdas: Inferring Parameter Types and Return Types

### 4.1. Implicitly Typed Parameters

```java
java.util.function.Function<String, Integer> f = s -> s.length();
```

Because the target SAM accepts `String`, `s` has type `String`. The compiler verifies that `s.length()` is valid and the result can be converted to `Integer`. The author does not need to repeat the parameter type name.

With multiple parameters:

```java
java.util.function.BiFunction<Integer, Integer, Integer> sum =
        (a, b) -> a + b;
```

`a` and `b` are inferred as `Integer`; addition uses unboxing and then boxes the result into `Integer`.

### 4.2. Explicitly Typed Parameters

```java
java.util.function.Function<String, Integer> f =
        (String s) -> s.length();
```

Explicit declarations can clarify intent or assist overload selection in some cases. However, that type must **match the descriptor**. You cannot arbitrarily replace `String` with `Object` when the target is `Function<String,Integer>` just because `String` is a subtype of `Object`.

Do not mix explicitly typed and implicitly typed parameters in the same lambda; for example, `(String a, b) -> ...` is a syntax error. Use `(String a, String b)` or `(a, b)`.

### 4.3. Expression Bodies and Block Bodies

The target SAM determines whether the lambda needs to produce a value:

```java
java.util.function.Function<Integer, Integer> square = n -> n * n;
java.util.function.Consumer<Integer> show = n -> System.out.println(n);
```

- `Function` requires a result, so `n * n` can be used as a value-returning expression body.
- `Consumer` has a SAM returning `void`, so `System.out.println(n)` is a valid statement expression for a void-compatible lambda.

With a block body, a `return` compatible with the target type is required if the SAM returns a value:

```java
java.util.function.Function<Integer, Integer> squared = n -> {
    int value = n * n;
    return value;
};
```

Do not mistakenly assume that every expression with a value can be used for every `void` target. Java's **void-compatible** rule applies to appropriate **statement expressions**, not arbitrary expressions. The lambda `() -> 42` does not match `Runnable.run()` returning `void`, because the literal `42` is not a statement expression.

Similarly, a lambda using a block with a `return value` cannot be assigned to a `Consumer` with a `void` descriptor.

### 4.4. Exceptions and Descriptors

A lambda/method reference can throw a checked exception only when doing so is compatible with the **SAM's throws clause**. For example, `Runnable.run()` declares no checked exceptions, so code inside `Runnable` cannot directly throw `IOException` without handling it.

This is a constraint of the **target descriptor**, not a special syntax rule of lambdas. When you need a callback with checked exceptions, define a functional interface with an explicit `throws` clause or handle the error in an appropriate adapter; do not use a cast to "bypass" exception rules.

## 5. Method References Also Need a Target Type

Method references use the `::` syntax and look as though they directly specify an existing method. However, the compiler still needs a target functional interface to determine **inputs**, **outputs**, overloads, and receiver binding.

### Four Main Forms

| Form | Example | Example target type | What does the SAM mean? |
| --- | --- | --- | --- |
| Static method | `Integer::parseInt` | `Function<String,Integer>` | `apply(s)` calls `Integer.parseInt(s)`. |
| Bound instance method | `"hello"::length` | `Supplier<Integer>` | `get()` calls `length()` on the bound receiver. |
| Unbound instance method | `String::length` | `Function<String,Integer>` | `apply(s)` calls `s.length()`. |
| Constructor | `User::new` | `Function<String,User>` | `apply(s)` creates `new User(s)`. |
| Array constructor | `String[]::new` | `IntFunction<String[]>` | `apply(n)` creates `new String[n]`. |

With the bound reference `"hello"::length`, the receiver is evaluated when the expression is evaluated; the method invocation occurs when the SAM executes. With the unbound reference `String::length`, the receiver itself is a SAM argument. You cannot assign `String::length` to `Supplier<Integer>` because no `String` instance is supplied as the receiver.

### `Type::instanceMethod` Is Not a Static Method

The syntax `String::length` looks like `Type::staticMethod`, but that does not mean `length` is static. The compiler checks allowed lookup forms according to context and target descriptor: `Function<String,Integer>` expresses that **the first argument becomes the receiver** of the instance method.

Example:

```java
java.util.function.Function<String, Integer> unbound = String::length;
java.util.function.Supplier<Integer> bound = "Java"::length;

System.out.println(unbound.apply("abc")); // 3
System.out.println(bound.get());          // 4
```

This is a runnable code snippet **inside a method**. Do not call `unbound.apply(null)` expecting it to return 0 by default: a null receiver causes a `NullPointerException` at execution time.

### Constructor References and Overloading

`User::new` does not denote a fixed constructor by itself. `Supplier<User>`, `Function<String,User>`, or `BiFunction<String,Integer,User>` can select the corresponding constructor when the class has a matching and accessible overload. Similarly, `ArrayList::new` under `Supplier<ArrayList<String>>` selects the no-arg constructor, while under `IntFunction<ArrayList<String>>` it can select the constructor taking `int initialCapacity`. **Capacity is not size.**

### Method References Can Be Unambiguous or Need Disambiguation

If a class has multiple methods with the same name, the target descriptor is used to select the matching overload. When multiple applicable candidates do not yield a single winner under Java's rules, the compiler reports an ambiguity error. In that case you can:

- Assign first to a variable with a specific functional interface type.
- Use explicit parameter types in a lambda: `(String s) -> ...`.
- Switch to a lambda calling the overload explicitly: `s -> Type.method((String) s)` when truly necessary.
- Define methods with distinct domain names instead of overloading too heavily.

You should not fix this with an unchecked cast or raw type because that sacrifices type safety.

## 6. Generic Method Inference and Target Typing Working Together

For a generic method accepting a callback, the compiler must **infer both the method's type parameters and the target descriptor of the lambda/method reference**.

Example:

```java
static <T, R> java.util.List<R> convert(
        java.util.List<T> values,
        java.util.function.Function<? super T, ? extends R> mapper) {
    return values.stream().map(mapper)
            .collect(java.util.stream.Collectors.toList());
}
```

This is an illustrative method **that must be placed inside a class**. When calling:

```java
java.util.List<Integer> lengths =
        convert(java.util.Arrays.asList("a", "bb", "ccc"),
                String::length);
```

The compiler constrains `T` to `String`, selects the method reference `String::length` according to the target function accepting `String`, and determines the result is compatible with `R = Integer`. As a result, `lengths` has type `List<Integer>` without needing a cast.

### Why Do Wildcards in Callbacks Make Type Inference Flexible?

`Function<? super T, ? extends R>` allows the callback to **accept a type broader than T** and **return a type narrower than R**. The data flow is:

- Input going **into** the callback: `? super T`.
- Output coming **out of** the callback: `? extends R`.

That is the PECS rule applied to a function-accepting contract. However, Java generics remain **invariant**: `Function<Number,String>` is not automatically a subtype of `Function<Integer,String>`. Wildcards at the **use site** are what enable controlled compatibility.

With a complex generic call, the compiler sometimes needs extra context: a result-receiving variable with a concrete type, a type witness such as `ClassName.<T,R>method(...)`, or splitting the pipeline into named steps. Prefer clearer code over unsafe casts.

## 7. Standalone Program: Testing Target Typing in Java

Create the file **`TargetTypingDemo.java`**. The example includes a lambda, static/bound/unbound method references, constructor/array references, generic inference, and overload disambiguation.

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.function.IntFunction;
import java.util.function.Supplier;
import java.util.function.ToIntFunction;
import java.util.stream.Collectors;

public class TargetTypingDemo {
    static class User {
        private final String name;
        User(String name) { this.name = name; }
        String name() { return name; }
    }

    static <T, R> List<R> convert(
            List<T> values,
            Function<? super T, ? extends R> mapper) {
        return values.stream().map(mapper).collect(Collectors.toList());
    }

    static String select(Function<String, Integer> function) {
        return "boxed:" + function.apply("abcd");
    }
    static String select(ToIntFunction<String> function) {
        return "primitive:" + function.applyAsInt("abcd");
    }

    public static void main(String[] args) {
        Function<String, Integer> length = text -> text.length();
        System.out.println("lambda=" + length.apply("Java"));

        Function<String, Integer> unbound = String::length;
        Supplier<Integer> bound = "hello"::length;
        Function<String, Integer> parsed = Integer::parseInt;
        System.out.println("refs=" + unbound.apply("abc")
                + "," + bound.get() + "," + parsed.apply("42"));

        Function<String, User> create = User::new;
        System.out.println("user=" + create.apply("Mai").name());

        List<Integer> sizes = convert(Arrays.asList("a", "bb", "ccc"),
                String::length);
        System.out.println("sizes=" + sizes);

        System.out.println("overload="
                + select((ToIntFunction<String>) String::length));

        IntFunction<String[]> arrays = String[]::new;
        System.out.println("arrayLength=" + arrays.apply(3).length);

        Supplier<String> choose = () -> "done";
        System.out.println("supplier=" + choose.get());
    }
}
```

Compile and run with JDK 17+ (the features in the example have been available since Java 8):

```bash
javac TargetTypingDemo.java
java TargetTypingDemo
```

**Exact stdout:**

```text
lambda=4
refs=3,5,42
user=Mai
sizes=[1, 2, 3]
overload=primitive:4
arrayLength=3
supplier=done
```

### Line-by-Line Output Explanation

1. `length` accepts `String` and returns `Integer`; `"Java"` has four characters, so it prints `lambda=4`.
2. `unbound` takes `"abc"` as the receiver to call `length()` (3); `bound` has a fixed receiver `"hello"` (5); `parsed` calls the static method `Integer.parseInt("42")` (42).
3. `User::new` is selected according to `Function<String,User>` and invokes constructor `User(String)` when `apply` executes, returning an object named `Mai`.
4. `convert` receives `List<String>` and `String::length`, and the compiler infers the output type `Integer`; the result is `[1,2,3]`.
5. There are **two `select` overloads** taking `Function<String,Integer>` or `ToIntFunction<String>`. The cast `(ToIntFunction<String>) String::length` uses a **concrete target type** to select the overload returning a string starting with `primitive:`. This is a cast to a known functional interface type, **not an unchecked cast**.
6. `String[]::new` is checked against `IntFunction<String[]>`, takes `int` 3, and creates an array of length 3.
7. `Supplier<String>` has SAM `get()` taking no parameters; the lambda returns `"done"`.

The program uses only standard, actively maintained APIs. It shows that **the target type is part of the expression's meaning**, not merely decorative information on the left side of `=`.

## 8. Overload Resolution: When Multiple Target Types Match

Suppose there are two overloads:

```java
static String select(Function<String, Integer> fn) { /* ... */ }
static String select(ToIntFunction<String> fn) { /* ... */ }
```

This is only a **signature illustration**; the two `/* ... */` bodies lack `return` and are not independently compilable code. The program in section 7 has runnable definitions for them.

With the call `select(String::length)`, both functional interfaces can potentially accept a `String` and produce the corresponding length value (boxed/primitive). When multiple overloads are applicable, this can lead to **ambiguity** if there is no most specific overload under Java's rules. To make the intent explicit:

```java
select((ToIntFunction<String>) String::length);
```

Another option:

```java
ToIntFunction<String> length = String::length;
select(length);
```

This is an illustration snippet inside a class that has the two `select` overloads like the main program.

### Implicit and Explicit Lambdas Can Affect Overload Selection

For a lambda written with untyped parameters `x -> ...`, the compiler needs the target type to infer `x`. When overloads have multiple target types, the compiler inspects the parts it can determine during overload resolution; sometimes additional type information is needed. Writing explicit parameter types such as `(String x) -> ...` can resolve some situations, but **does not guarantee** every overload becomes unambiguous if the descriptors remain similar. In that case, declaring a concrete functional interface variable is the clearest approach.

Do not rely on overload selection as an incidental detail for implementing business logic. If an API has multiple overloads differing only in callback capability, designing dedicated method names is often easier to use and less ambiguous.

### The Lambda Return Type Also Participates in Compatibility Checking

A value-returning lambda can fit a `void`-returning functional interface if its body is a valid **statement expression**, whereas other expressions only fit non-void return types. Java has detailed rules distinguishing **void-compatible**, **value-compatible**, and block bodies that satisfy both. Thus overload resolution involving lambdas is not just counting parameters.

If you run into a confusing error, inspect the **SAM return type**, the body expression's type, and block form; switching to a variable declared with the desired target type often helps both the compiler and human readers.

## 9. Method References: How Do Bound, Unbound, Static, and Constructor Differ?

Comparison table of how the target type **distributes SAM arguments**:

| Syntax | Functional interface | Conceptually equivalent invocation |
| --- | --- | --- |
| `Integer::parseInt` | `Function<String,Integer>` | `s -> Integer.parseInt(s)` |
| `String::length` | `Function<String,Integer>` | `s -> s.length()` |
| `"Java"::length` | `Supplier<Integer>` | `() -> "Java".length()` |
| `User::new` | `Function<String,User>` | `s -> new User(s)` |
| `String[]::new` | `IntFunction<String[]>` | `n -> new String[n]` |

For `Type::instanceMethod`, a target descriptor can supply the receiver as the first argument. For `someObject::method`, the receiver is already determined in the expression; the SAM only needs the method's remaining parameters. This difference affects the parameter count of the functional interface.

**Special note:** a bound method reference has a step that **evaluates the receiver expression as soon as the reference is created**. If the receiver expression is `null`, Java can throw `NullPointerException` at the time the bound reference is created, before the SAM is called. When the receiver is non-null, the method executes when the SAM is called. Therefore, `obj::method` is not always completely identical to `() -> obj.method()` in terms of when the `obj` reference is evaluated, especially if the expression has side effects or can be null.

Illustrative example:

```java
String text = "Hi";
Supplier<Integer> lengthNow = text::length;
Supplier<Integer> lengthLater = () -> text.length();
```

In the case where `text` is not reassigned, both return 2. However, with a complex receiver expression, a bound method reference **evaluates the receiver expression at creation time**, whereas the lambda `() -> receiverExpression.method()` evaluates it when `get()` executes. Do not treat every substitution as semantics-preserving if the receiver expression involves I/O, mutation, or exceptions.

## 10. Target Typing in Conditional Expressions and Return Statements

A lambda can be passed through larger expressions where the target type lies outside:

```java
static java.util.function.UnaryOperator<String> strategy(boolean upper) {
    return upper ? s -> s.toUpperCase() : s -> s.trim();
}
```

This is a **valid method inside a class**. The return type `UnaryOperator<String>` is the target context of the conditional expression, from which the compiler checks both lambda branches.

Similarly, the method:

```java
static java.util.function.Predicate<String> nonEmpty() {
    return s -> !s.isEmpty();
}
```

uses the method's return type as the target type.

When a callback is passed into a generic method, the target can be based on a combination of method parameters, types of other arguments, and the result-receiving type. You should not assume the compiler always infers from left to right in one simple step; the type inference algorithm in the JLS solves constraints depending on context.

## 11. Casting to a Functional Interface and Intersection Target Types

An explicit cast is sometimes useful when you want a lambda to belong to a specific functional interface:

```java
Runnable task = (Runnable) () -> System.out.println("run");
```

The snippet above is illustrative in-method code. The cast `Runnable` supplies the target type; it does not turn the lambda into an unchecked "function object".

Java also allows **intersection types** in specified cast contexts, for example:

```java
Runnable serializableTask =
        (Runnable & java.io.Serializable) () -> System.out.println("ok");
```

The idea: the result must satisfy both `Runnable` and `Serializable`, and that intersection must have a valid functional descriptor. However, **you should not use lambda serialization for long-term persistence of business logic**: the identity/implementation class and serialized representation of a lambda are not a durable contract for storage across application versions. When durable data is needed, store **data**, and reconstruct behavior via stable APIs.

Intersection casts are an advanced case; most code using clearly declared `Function`, `Predicate`, `Consumer`, and `Supplier` is sufficient.

## 12. Common Compile Errors and Misconceptions

### 12.1. Missing Target Type

```java
// Does not compile on Java 10+:
// var identity = x -> x;
```

`var` does not invent a functional interface for a lambda on its own. The right way is:

```java
java.util.function.UnaryOperator<String> identity = x -> x;
```

### 12.2. Wrong Descriptor Arity

```java
// Error if uncommented: Runnable.run() has no parameters.
// Runnable invalid = name -> System.out.println(name);
Runnable ok = () -> System.out.println("hello");
```

These are example snippets inside a method. A one-parameter lambda cannot satisfy a zero-parameter SAM.

### 12.3. Wrong Return Type

```java
// Error if uncommented: Supplier<Integer> must produce an Integer.
// Supplier<Integer> invalid = () -> "abc";
java.util.function.Supplier<Integer> good = () -> 3;
```

Do not expect the compiler to automatically convert `String` to `Integer`; boxing/unboxing and valid conversions are **not** arbitrary conversions between all types.

### 12.4. Confusing the Receiver of an Unbound Reference

```java
java.util.function.Function<String, Integer> f = String::length;
// java.util.function.Supplier<Integer> wrong = String::length;
```

The `wrong` line fails because there is no `String` receiver for the instance method; use `"literal"::length` or `() -> someString.length()` with an appropriate instance.

### 12.5. Losing the Target Through Raw Types or Unsafe Casts

Using `Function` without type arguments loses generic information. For callback APIs, preserve type arguments and use wildcards according to input/output direction instead of unchecked casts. Raw types can cause errors to surface late at runtime and make code harder to maintain.

### 12.6. Thinking `String::length` Is Called at Declaration Time

A method reference only prepares the behavior; the instance method executes when the SAM is invoked. With `String[]::new`, the array is allocated when `IntFunction.apply(n)` runs. With a constructor reference, the object is instantiated when the functional method executes. The important exception regarding when **a bound receiver expression is evaluated** was noted in section 9.

### 12.7. Guessing Overloads by Parameter Count While Ignoring Types

Two functional interfaces with the same arity can still differ in input/output types, boxing, primitive specializations, throws clauses, and generic bounds. Inspect **the entire functional descriptor** and overload resolution rules rather than just looking at a short lambda expression.

### 12.8. Confusing Captured Variables with Type Inference

Local variables/parameters used by a lambda from an enclosing scope must be `final` or **effectively final** under Java's rules. This is a **capture** rule, distinct from **target typing**. Even if the compiler knows the lambda's parameter types, a reassigned local variable cannot be validly captured.

```java
String prefix = "ID:";
java.util.function.Function<Integer, String> label =
        n -> prefix + n; // prefix is effectively final.
```

If `prefix` is reassigned in the same scope afterward, the lambda becomes invalid. Mutable state of an object referenced by an effectively final variable is a separate matter: type inference does not make an object immutable or thread-safe.

## 13. How to Design APIs Easy to Use with Lambdas and Method References

A caller-friendly API should have a **clear target functional interface**:

```java
static <T, R> java.util.List<R> transform(
        java.util.List<T> source,
        java.util.function.Function<? super T, ? extends R> mapper) {
    return source.stream().map(mapper)
            .collect(java.util.stream.Collectors.toList());
}
```

This is a standalone method in terms of declaration, but **must reside inside a class**. The type `Function<? super T, ? extends R>` lets callers use callbacks taking a broader type or returning a narrower type. For example, `transform(names, String::trim)` or `transform(names, String::length)` makes the meaning of the target clear from the source data.

Recommendations:

1. Choose method names and type parameters that clearly express input/output. `Function<T,R>` fits when there is a result; `Consumer<T>` fits `void` actions.
2. Avoid overloading the same name differing only by functional interfaces with similar arity/result kinds if it easily makes lambdas ambiguous.
3. Use primitive specializations (`ToIntFunction<T>`, `IntPredicate`, `IntUnaryOperator`, etc.) if the contract genuinely targets primitives and provides clear benefit; these APIs remain used in modern Java.
4. Allow callbacks to accept supertypes or return subtypes via wildcards at appropriate positions; keep returned data concrete when possible.
5. When inference is hard to read, declare an explicitly typed callback variable or split generic calls into smaller steps. This helps both the compiler and maintainers.
6. Do not rely on the identity or runtime class of a lambda for business logic. This is a callable model via functional interface, not a stable implementation class name.
7. Document exceptions, nulls, side effects, thread safety, and callback lifecycle **beyond** what the generic descriptor guarantees.
8. Run compile tests with representative call patterns, especially when modifying APIs or adding overloads; the same lambda can resolve differently due to changes in the overload set.

## 14. Self-Check Exercises

**Question 1.** Is `Function<String,Integer> f = String::length` valid? **Yes.** The `String` input becomes the receiver, and the `int` result is boxed into `Integer`.

**Question 2.** Is `Supplier<Integer> f = String::length` valid? **No.** `String::length` in unbound form needs a `String` receiver, but `Supplier.get()` takes no parameters.

**Question 3.** What does `Supplier<Integer> f = "Java"::length` return when `get()` is called? **4.** The receiver `"Java"` is already bound in the reference.

**Question 4.** Does `var f = x -> x` automatically infer `Function<Object,Object>`? **No.** A lambda requires a target functional interface; the compiler does not pick an arbitrary interface from that expression alone.

**Question 5.** Can a method returning `Predicate<String>` do `return s -> !s.isEmpty();`? **Yes.** The method return type provides the target type.

**Question 6.** Does `Function<String,User> f = User::new` invoke the constructor at declaration time? **No.** The constructor runs when `f.apply(s)` is called.

**Question 7.** Why does `select((ToIntFunction<String>) String::length)` resolve the overload? **Because the cast specifies the target functional interface**, so the compiler picks the overload taking `ToIntFunction<String>`.

**Question 8.** Does `String[]::new` call a constructor of `String`? **No.** It creates a `String[]` array of the length provided by `IntFunction`.

**Question 9.** If a generic callback takes `Function<? super T, ? extends R>`, can a `Function<Number,String>` be used when `T=Integer`, `R=CharSequence`? **Yes.** It can accept `Integer` as `Number` and return `String` as `CharSequence`.

**Question 10.** Why does `objectExpression::method` sometimes differ from `() -> objectExpression.method()`? **Because the bound receiver expression is evaluated when creating the reference**, whereas the lambda may evaluate that expression when the SAM executes.

## 15. Summary and References

**The target type determines how the compiler interprets lambdas and method references**: the SAM descriptor defines parameter count and types, return type, and exception limits; generic inference, overload resolution, and wildcards may participate to determine the matching descriptor. For method references, the target type also determines the difference between static, bound/unbound instance, and constructor references.

A simple debugging workflow:

1. Identify **which context** the expression appears in (assignment, argument passing, return, cast, conditional).
2. Write out the target functional interface and **SAM signature**.
3. Compare parameter counts/types, return conversions, and checked exceptions.
4. For method references, determine where the receiver comes from and whether there are overloads.
5. If generic inference or overloading is ambiguous, try declaring a concrete functional interface variable or writing an explicit lambda to clarify.
6. Compile a small example to verify instead of using raw types/unsafe casts.

The rules above **still apply in modern Java**, especially in Streams, callback APIs, method references, and generic library code.

Official sources to consult when checking advanced cases:

- [Java Language Specification §15.27 — Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27).
- [JLS §15.13 — Method Reference Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.13).
- [JLS §15.12 — Method Invocation Expressions (overload resolution)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12).
- [JLS §18 — Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html).
- [java.util.function package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html).
