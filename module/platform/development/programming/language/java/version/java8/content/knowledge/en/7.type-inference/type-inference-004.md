# Type Inference in Generic Method Invocations (Java)

## Objectives

**Generic method invocation type inference** is the process by which the compiler determines **type arguments** for type parameters such as `<T>`, `<T,R>` when invoking a generic method without explicitly writing `<String>` or `<Integer>` at the call site. This has been a core Java capability since before Java 8, significantly extended in Java 8 to work together with **target typing**, lambdas, method references, and nested generic calls. These rules **are still used in modern Java**.

After this lesson, you will:

- Distinguish a **type parameter** declared on a method from a **type argument** inferred/specified at a call site.
- Identify sources of constraints for inference: **actual argument types, `extends` bounds, target types**, nested expressions, and generic functional interfaces.
- Understand why the same generic method can be inferred differently depending on context.
- Correctly use **explicit type witness** syntax, such as `MyClass.<String>method(...)`, when the compiler needs extra information or you want to state intent clearly.
- Distinguish type inference in **method invocations**, generic classes/diamond, and `var`.
- Diagnose `incompatible types`, `cannot infer type-variable(s)`, `no suitable method found`, and overload ambiguity errors without sacrificing type safety.
- Write Java 17+ examples that compile and run standalone and verify the exact output.

## 1. Review of Generic Methods: Where Do Type Parameters Go?

Look at the method:

~~~java
static <T> T identity(T value) {
    return value;
}
~~~

Here:

- `<T>` **before the return type** declares a **type parameter** of the method.
- `T value` is the parameter accepting data of type `T`.
- `T` in the return type position means the result has the same type `T` determined for the call.
- `T` belongs to the **method**; the enclosing class does not have to be a generic class.

When calling:

~~~java
String name = identity("Java");
Integer count = identity(42);
~~~

the compiler can infer `T` as `String` in the first call and `Integer` in the second call. The primitive argument `42` is **boxed** into `Integer` when passed to a reference-typed generic parameter. You do **not** have to write:

~~~java
String name = MyClass.<String>identity("Java");
Integer count = MyClass.<Integer>identity(42);
~~~

The explicit form is valid (when the class is actually named `MyClass`), but is usually unnecessary.

### Type Parameters, Type Arguments, and Method Arguments

Three easily confused concepts:

| Term | Example | Role |
| --- | --- | --- |
| **Type parameter** | `<T>` in `static <T> T identity(T x)` | A variable representing a type, declared when defining the method |
| **Type argument** | `<String>` in `MyClass.<String>identity("a")` | A concrete type at the call site, explicitly specified |
| **Method argument** | `"a"` | The value passed to parameter `x` |
| **Inferred type argument** | `T = String` in `identity("a")` | The type solved by the compiler from constraints |

Generic inference is a **compile-time mechanism**. It does not turn Java into a dynamically typed language; type errors are still caught before running.

## 2. Where Does the Compiler Get Inference Information?

Conceptually, Java creates **type constraints** from the following sources:

1. **Invocation arguments** and parameter types in the method declaration.
2. **Type parameter bounds**, such as `<T extends Number>` or `<T extends Comparable<? super T>>`.
3. **Target type** of a *poly method invocation*, such as the left-hand side of an assignment or the parameter type of an enclosing call.
4. **Lambdas and method references** passed as arguments: the target functional interface supplies the SAM signature to check the expression.
5. **Nested generic invocations**, wildcards/capture conversion, and Java-permitted conversions, depending on context.

Do not treat this as a naive rule like "the compiler always takes the exact type of the first argument". When multiple constraints interact, the inferred type must satisfy all of them—sometimes becoming a **supertype**, an *intersection type*, or a wildcard-related type. The specifics are defined by JLS Chapter 18, not by counting characters in source code.

### Inferring from Arguments

~~~java
static <T> T echo(T value) {
    return value;
}

String text = echo("hi");  // T is compatible with String
Integer num = echo(10);    // T is compatible with Integer
~~~

### Inferring from the Target Type

~~~java
static <T> java.util.List<T> empty() {
    return java.util.Collections.emptyList();
}

java.util.List<String> names = empty();
java.util.List<Integer> ids = empty();
~~~

The method `empty()` **takes no value arguments**, so `T` cannot be learned from the parameter list. The compiler can still use the target type `List<String>` or `List<Integer>` to determine `T` in the context of an eligible generic method invocation.

**Very important:** target type information is not always used to decide **which overload wins**. Java separates several phases of overload resolution (§15.12.2) and inference (§18.5). When multiple methods share a name, the compiler first determines the applicable/most-specific method according to the relevant rules; afterwards, invocation type inference can incorporate constraints from the target type. Therefore, do not assume changing the result-receiving variable's type will always force the compiler to choose a different overload.

## 3. When Is a Generic Method Invocation a Poly Expression?

A **poly expression** is an expression whose type is partially determined by its usage context. In modern Java, a generic method invocation can be a poly expression when it meets conditions specified in JLS §15.12—for example, the invocation appears in an **assignment context** or **invocation context**, the selected method has a return type depending on a type parameter, and **explicit type arguments are omitted**.

An easy-to-follow example:

~~~java
java.util.List<String> a =
        java.util.Collections.emptyList();

java.util.List<Long> b =
        java.util.Collections.emptyList();
~~~

`Collections.emptyList()` has the signature:

~~~java
// Illustrative API signature:
public static final <T> java.util.List<T> emptyList();
~~~

Both calls take no arguments, yet the target types cause the compiler to infer `T` as `String` and `Long`, respectively.

You can also specify type arguments explicitly:

~~~java
java.util.List<String> a =
        java.util.Collections.<String>emptyList();
~~~

When explicit type arguments `<String>` are present, the compiler does not need to infer `T` for that invocation in the same way as when omitting the type witness; it still verifies compatibility of the result.

### Not Every Context Has a Useful Target Type

If an invocation stands alone in a position without sufficient target type information, the compiler uses available constraints and type bounds:

~~~java
var unknown = java.util.Collections.emptyList();
~~~

With `var` (local variables, Java 10+), there is no `List<String>` on the left to guide the call; in this case, `unknown`'s type is inferred as `List<Object>`. **`var` is not shorthand for a target type that was never supplied to the compiler.**

The same thing happens in:

~~~java
var value = echo(null);
~~~

The call `echo(null)` has no argument carrying a concrete reference type; in the absence of other constraints, the compiler may use `Object` as the inferred type. The runtime value is still `null`, but the variable's static type may be broader than intended.

To express intent clearly:

~~~java
String nullable = echo(null);
java.util.List<String> typedEmpty =
        java.util.Collections.emptyList();
~~~

**Do not rely on how a result is used on a subsequent line of code to expect the compiler to "infer backwards" through already-declared variables.** Type inference analyzes constraints in the current expression/context; it does not re-type a variable because later lines need a different type.

## 4. When a Method Has Multiple Parameters Sharing `T`

Consider:

~~~java
static <T> T first(T left, T right) {
    return left;
}
~~~

With two strings:

~~~java
String result = first("A", "B");  // "A"
~~~

Both arguments fit `String`. When called with different types:

~~~java
Number result = first(10, 2.5);
~~~

`10` is boxed into `Integer`; `2.5` into `Double`. The compiler finds a type `T` satisfying constraints from the arguments and the target type `Number`. The returned value is still the first argument (`Integer 10`), while the variable `result` has **static type `Number`**.

A common misconception:

> "The `first` method sees the first argument is `Integer`, so every remaining argument must also be `Integer`."

With a generic method `<T> T first(T,T)`, there is **no** requirement that "both arguments must have the same runtime class". A common supertype can be chosen when constraints allow. Conversely, if **business logic** requires two inputs to be the exact same concrete type, a single generic parameter does not necessarily enforce that; an appropriate API/contract must be designed.

### The Least Upper Bound Is Not Always a Simple Class

When combining multiple unrelated types, Java may infer a **least upper bound** expressed via supertypes, wildcards, and/or intersection types. Do not assert without checking that `var result = first(1, "x")` has exact type `Object` in every compiler/context—the compile-time type can be more complex.

In application code, a readable and stable approach is to **pick a meaningful target type**, for instance:

~~~java
Object mixed = first(1, "x");
~~~

This does **not** mean every mixed-type combination is good design: overly broad types can reduce error checking in subsequent steps.

## 5. Upper Bounds on Type Parameters

A generic method can constrain `T`:

~~~java
static <T extends Number> double doubleValue(T number) {
    return number.doubleValue();
}
~~~

At the call site:

~~~java
double a = doubleValue(12);   // Integer -> Number
double b = doubleValue(2.5);  // Double -> Number
~~~

the compiler infers a type argument that is both compatible with the argument and satisfies `T extends Number`. You **cannot** pass `String` just because it has `toString()`; `String` is not a subtype of `Number`:

~~~java
// Does not compile:
// doubleValue("12");
~~~

A more complex yet practical bound example:

~~~java
static <T extends Comparable<? super T>> T greater(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
~~~

Calls:

~~~java
Integer max = greater(7, 9); // 9
String later = greater("a", "b"); // "b"
~~~

`Comparable<? super T>` lets the method compare against `T` or an appropriate supertype, which is generally more flexible than `Comparable<T>` in inheritance hierarchies. This idiom is still used in modern Java APIs.

**You cannot specify a type that violates the bound**:

~~~java
// Invalid: String does not extend Number.
// double x = MyClass.<String>doubleValue("12");
~~~

An explicit type witness is not a way to bypass type bounds.

## 6. Explicit Type Witness: When You Want to Specify Type Arguments Yourself

Syntax for calling a **static generic method**:

~~~java
ClassName.<ConcreteType>genericMethod(arguments);
~~~

Example when the method is in class `Example`:

~~~java
Example.<String>identity("Java");
~~~

If the call is inside that same class, you can use the syntactically valid form with type arguments on the generic method name:

~~~java
Example.<String>identity("Java");
~~~

For an **instance generic method**, you can write:

~~~java
object.<String>genericMethod(arguments);
~~~

Contrast with:

~~~java
// This is a generic method invocation:
Example.<String>identity("Java");

// This is generic type/constructor instantiation, a different syntax:
// new java.util.ArrayList<String>();
// new java.util.ArrayList<>();
~~~

**Specify explicitly when:**
- The target type is not inferred as intended, e.g., wanting a `List<String>` from an argumentless generic factory.
- A nested generic call produces an inference error or confusing compiler message.
- You want to pass a **concrete type per API contract** so readers do not have to guess.
- You need to clarify constraints between two generic calls.

**Do not specify explicitly when** the compiler already infers accurately and a type witness only makes the code verbose.

A syntax error:

~~~java
// Invalid: invocation type arguments go after the dot,
// not replacing value argument syntax:
// Example.identity<String>("Java");
~~~

The valid form is `Example.<String>identity("Java")`. If the class itself is a generic class, continue distinguishing the class's type parameters from the method's own type parameters.

## 7. Inference with Methods Returning `List<T>`

Suppose:

~~~java
static <T> java.util.List<T> singleton(T element) {
    return java.util.Collections.singletonList(element);
}
~~~

Calls:

~~~java
java.util.List<String> names = singleton("Lan");
java.util.List<Integer> ids = singleton(7);
~~~

`T` is determined from both the argument and the matching target type. This is still a **single** generic method, not the compiler generating multiple overloads from one method declaration.

### Generic Factories Without Arguments: Target Type Matters Even More

~~~java
static <T> java.util.List<T> empty() {
    return java.util.Collections.emptyList();
}

java.util.List<String> words = empty();
java.util.List<Integer> codes = empty();
~~~

If you write:

~~~java
var emptyValues = empty();
~~~

Java 10+ lacks a concrete element target type and therefore typically infers `T` as `Object` in this simple method case. When you later expect `List<String>`, the static type `List<Object>` cannot be assigned directly because Java generics are **invariant**:

~~~java
// Does not compile if emptyValues is already List<Object>:
// java.util.List<String> names = emptyValues;
~~~

The right approach: declare the type at the call site `List<String> names = empty()`, or call `Example.<String>empty()` if a type witness is needed.

### Returning Empty Does Not Mean Type Safety Is Unnecessary

An empty `List<Object>` still has a **different type** from `List<String>` in Java's type system. Java does not allow arbitrary generic casting just because a collection happens to be empty at runtime. This is a common pitfall when inferring with inputless factories.

## 8. Nested Generic Invocations

Since Java 8, the compiler can coordinate constraints across nested generic expressions using target typing. Common example:

~~~java
static <T> java.util.List<T> empty() {
    return java.util.Collections.emptyList();
}

static <T> java.util.List<T> copy(
        java.util.Collection<? extends T> source) {
    return new java.util.ArrayList<>(source);
}

java.util.List<String> names = copy(empty());
~~~

The target type of `copy(empty())` and information from `copy`'s parameter create coordinated constraints; in this context, the compiler can choose `String` for the relevant type arguments.

You do not need to split every call:

~~~java
java.util.List<String> source = empty();
java.util.List<String> names = copy(source);
~~~

However, **extracting explicit variables remains a good debugging technique** when inference is complex, especially when an error is reported on a long nested expression.

### Inference Proceeds in Phases

Briefly, according to the JLS:
- Java evaluates **applicable method candidates** (*invocation applicability inference*).
- After determining the chosen method, the compiler solves constraints related to the **invocation type** (*invocation type inference*), including compatibility with the target type when the expression is a poly expression.
- In nested calls, the compiler may continue solving constraints across multiple type variables under JLS §18 rules.

Do not imagine a simplistic algorithm like "always go left to right and finish inferring each call one by one" as an absolute rule; poly expressions require coordinated checking.

## 9. Generic Methods with Multiple Type Parameters: `T` and `R`

A very practical example:

~~~java
static <T, R> java.util.List<R> transform(
        java.util.List<T> values,
        java.util.function.Function<? super T, ? extends R> mapper) {

    java.util.List<R> result = new java.util.ArrayList<>();
    for (T value : values) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

In this signature:
- `T` is the input element type.
- `R` is the mapped result type.
- `Function<? super T, ? extends R>` lets the callback accept `T` or an appropriate supertype and return `R` or an appropriate subtype.
- `List<R>` guarantees the transformation result is a list with element type `R`.

Call:

~~~java
java.util.List<Integer> lengths =
        transform(java.util.List.of("go", "java"),
                  String::length);

// lengths == [2, 4]
~~~

The compiler infers `T` corresponding to `String` from `List<String>`, and `R` corresponding to `Integer` from the method reference `String::length` together with the target `List<Integer>` (with boxing). This is an **intersection example** of generic method invocation inference, target typing, method references, and wildcards.

Another call:

~~~java
java.util.List<Integer> numbers =
        transform(java.util.List.of("7", "12"),
                  Integer::parseInt);

// numbers == [7, 12]
~~~

Both type arguments `T` and `R` are inferred at the call site without needing `transform<String,Integer>(...)`. If you want to write them explicitly for explanatory purposes, the syntax is `Example.<String,Integer>transform(...)` where `Example` is the class containing the method.

### Why Use `<? super T, ? extends R>`?

This is a common flexible choice in `java.util.function` APIs:

- The input of a `Function` can be a **supertype** of `T` (a function accepting `Object` can still process `String`).
- The output can be a **subtype** of `R` (a function returning `Integer` can still be used when the expected result is `Number`).

However, wildcards make inference more intricate. Read the Javadoc and focus on **who consumes / who produces data** instead of deleting wildcards or switching to raw types to silence the compiler.

## 10. Inference Through Lambdas and Target Typing

With the `transform` call:

~~~java
java.util.List<String> upper =
        transform(java.util.List.of("a", "b"),
                  text -> text.toUpperCase(java.util.Locale.ROOT));
~~~

The lambda `text -> ...` states no parameter type; the compiler knows it must fit `Function<? super T, ? extends R>` in the call context of `transform`, so it infers `text`'s type to be compatible with `String`.

Writing it explicitly also works:

~~~java
java.util.List<String> upper =
        transform(java.util.List.of("a", "b"),
                  (String text) ->
                          text.toUpperCase(java.util.Locale.ROOT));
~~~

**Not every lambda can carry its own type without a target functional interface.** The following example is invalid:

~~~java
// No target functional interface:
// var mapper = text -> text.length();
~~~

Write instead:

~~~java
java.util.function.Function<String, Integer> mapper =
        text -> text.length();
~~~

Then:

~~~java
java.util.List<Integer> sizes =
        transform(java.util.List.of("go", "java"), mapper);
~~~

This is a helpful diagnostic technique: if inference in a long call is unclear, **declare the callback with a typed functional interface first** and then pass that variable to the generic method.

## 11. Inference Through Method References

Method references also need a matching target functional interface:

~~~java
java.util.List<Integer> lengths =
        transform(java.util.List.of("cat", "dog"),
                  String::length);
~~~

`String::length` is an **unbound instance method reference**: the `String` receiver is supplied as the SAM's argument. It returns primitive `int`, which the compiler boxes if needed to fit `Integer`.

With a static method reference:

~~~java
java.util.List<Integer> parsed =
        transform(java.util.List.of("1", "20"),
                  Integer::parseInt);
~~~

`Integer::parseInt` is overloaded; the compiler uses the target functional interface and argument constraints to locate the compatible overload (`parseInt(String)` in this case).

### When Overloading Remains Ambiguous

If the API you are calling **is also overloaded across different functional interfaces**, the compiler sometimes cannot pick a single callback-accepting method. Adding a type witness to a generic method is not magic that solves every overload ambiguity. In practice:

1. Identify which overload accepting the callback you intend to call.
2. Declare an explicitly typed functional interface variable (such as `Function<String,Integer> parser = Integer::parseInt`).
3. Pass the typed variable into the call.
4. If appropriate, cast the method reference to the corresponding functional interface or write a lambda with explicit parameter types.

Be sure to distinguish **generic method type argument inference** from **method invocation overload resolution**. The two mechanisms are related, not identical.

## 12. Java 17+ and `var`: It Does Not Always Help Inference

`var` was added in Java 10 for local variables. It tells the compiler to infer **the variable's type** from the initializer expression, but **does not provide a concrete target type upfront** for a generic invocation the way `List<String> names = ...` does.

Compare:

~~~java
java.util.List<String> explicit =
        java.util.Collections.emptyList();

var inferred =
        java.util.Collections.emptyList();
~~~

`explicit` has static type `List<String>`; `inferred` is `List<Object>` in this example. Both hold an empty list at runtime, yet they are **not equivalent in static type**.

Another `var` example that does have enough information:

~~~java
var names = java.util.Collections.singletonList("Lan");
~~~

The compiler can infer `names` as `List<String>` because `singletonList` accepts an argument of type `String`.

**Conclusion:** use `var` when the initializer already expresses the type clearly and does not lose information the API needs. For parameterless generic factories or calls with important target-type constraints, explicit type declarations are usually better.

### Note That Diamond Is Not Method Invocation Inference

These two snippets refer to two related but distinct mechanisms:

~~~java
// Generic method invocation inference:
java.util.List<String> a =
        java.util.Collections.emptyList();

// Diamond inference for generic class constructor:
java.util.List<String> b =
        new java.util.ArrayList<>();
~~~

`<>` is used to infer **type arguments of a generic class at constructor invocation**, not as a type witness syntax for generic methods. To specify explicit type arguments when calling a method, use `ClassName.<String>method()` — not `ClassName.<>method()`.

## 13. Boxing, Primitives, and Generic Type Arguments

Type arguments of Java generics are **reference types**, not primitive types:

~~~java
static <T> T echo(T value) {
    return value;
}

Integer boxed = echo(12); // boxing from int to Integer
~~~

You **cannot** write:

~~~java
// Invalid: primitive int cannot be a type argument.
// Integer wrong = MyClass.<int>echo(12);
~~~

Use `<Integer>` instead if an explicit witness is needed. When doing heavy primitive arithmetic, consider specialized functional interfaces like `IntUnaryOperator` or primitive streams (`IntStream`) to minimize boxing, though that does not change type inference rules for generic methods.

### Note the Effect of `null`

~~~java
static <T> T echo(T value) {
    return value;
}

String value = echo(null); // Valid: value is null.
~~~

This does not mean the compiler "knows" the runtime type of `null`. It combines the null literal, type bounds, and the target type to choose matching type arguments. If you call an overloaded method with a `null` argument, **overload ambiguity** can also arise between overloads without a subtype relationship. That is a separate issue that you should not automatically solve with raw casts.

## 14. Wildcard Capture and Generic Calls

Look at:

~~~java
static <T> T head(java.util.List<T> values) {
    return values.get(0);
}
~~~

Suppose:

~~~java
java.util.List<? extends Number> numbers =
        java.util.List.of(1, 2, 3);

Number first = head(numbers);
~~~

Java uses **capture conversion** on the `? extends Number` wildcard, creating a capture type with an appropriate upper bound to invoke the generic method. Thus `head(numbers)` can supply a value assignable to `Number`.

However, if a method **adds** elements to `List<T>`, `List<? extends Number>` does not allow arbitrarily adding an `Integer` or `Double` because the concrete element type could be another subtype of `Number`. **Type inference does not remove wildcard safety constraints.**

Example:

~~~java
// Cannot arbitrarily write an element of unknown exact type into the list:
// numbers.add(1);
~~~

In applications, many `capture of ?` errors happen because an API works with overly complex wildcards. Consider a **generic helper method**, switching the API to read immutable data, or declaring `? super T` / `? extends T` according to consumer/producer roles. Do not use raw `List` or unchecked casts as the default fix.

## 15. Overload Resolution: Its Relationship with Type Inference

Suppose:

~~~java
static String describe(Object value) {
    return "object";
}

static String describe(String value) {
    return "string";
}
~~~

Calling `describe("hi")` normally chooses the `describe(String)` overload because it is more specific under overload rules; having `String s` on the left-hand side does not alter the fundamental nature of this choice.

With **generic overloads**, the compiler must check more constraints:

- How many overloads have the matching name and arity?
- Are the passed arguments compatible with the formal parameters?
- Do the type bounds of the generic methods permit a candidate?
- Which method is *most specific* according to the JLS?
- Is the return type of the chosen method compatible with the target type?

**Do not infer overloads solely by desired return type.** In Java, you cannot declare two methods with identical signatures differing only in return type; and changing the receiving variable's type is not a general overload-selection mechanism.

If a generic method uses type inference combined with complex overloading, **split the call into a clearly typed intermediate variable**, or use a **type witness** when it genuinely relates to the method's type parameters. If it is an overload between functional interfaces, write a typed callback or cast to the matching interface.

## 16. Common Pitfalls

| Pitfall / Misconception | Explanation and fix |
| --- | --- |
| "`T` always equals the type of the first argument." | No; the compiler must solve **all constraints**, and may pick a supertype/compound type. |
| "Without arguments, no type argument can be inferred." | For poly expressions, the **target type** can supply constraints, as in `List<String> x = Collections.emptyList()`. |
| "`var` and declaring `List<String>` are equivalent." | No; `var` does not supply an element target type upfront to an argumentless generic factory. |
| "You can pass a primitive as a type argument." | No; `<int>` is invalid—use `Integer` or primitive-specific APIs. |
| "`List<Integer>` is a subtype of `List<Number>`." | No; Java generics are invariant. Appropriate wildcards can be used. |
| "A type witness bypasses `extends` bounds." | No; explicit type arguments must still satisfy all bounds. |
| "A type witness always fixes method overload ambiguity." | No; distinguish method inference from overloading of the invocation/functional interface itself. |
| "Generic inference handles business contracts too." | No; it only enforces types, not algorithm correctness, null handling, or side effects. |
| "Dropping generics for raw types is a good workaround." | Raw types lose type safety and can cause unchecked warnings and runtime failures. |
| "`<>` after a dot is how you invoke a generic method." | Wrong; generic method invocation uses `ClassName.<T>method()`, while diamond is for constructors. |
| "The compiler reads intent from the next line." | No; it needs the target type and constraints from the current expression. |
| "Upgrading Java keeps every old edge-case inference identical." | When changing baseline/compiler or API overloads, recompile/test; do not rely on unverified edge cases. |

## 17. Complete Java 17+ Program: Multiple Inference Sources in One Example

Create the file **`GenericInvocationInferenceDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.function.Function;

public class GenericInvocationInferenceDemo {

    static <T> T identity(T value) {
        return value;
    }

    static <T> T first(T left, T right) {
        return left;
    }

    static <T> List<T> empty() {
        return Collections.emptyList();
    }

    static <T extends Comparable<? super T>> T greater(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    static <T, R> List<R> transform(
            List<T> source,
            Function<? super T, ? extends R> mapper) {

        List<R> result = new ArrayList<>();
        for (T item : source) {
            result.add(mapper.apply(item));
        }
        return result;
    }

    static <T> List<T> merge(
            List<? extends T> first,
            List<? extends T> second) {

        List<T> result = new ArrayList<>();
        result.addAll(first);
        result.addAll(second);
        return result;
    }

    public static void main(String[] args) {
        String language = identity("Java");
        Integer count = identity(42);
        String nullable = identity(null);

        System.out.println("language=" + language);
        System.out.println("count=" + count);
        System.out.println("nullable=" + (nullable == null));

        List<String> names = empty();
        List<Integer> numbers = empty();
        var noTarget = Collections.emptyList();

        System.out.println("empty-names=" + names.size());
        System.out.println("empty-numbers=" + numbers.size());
        System.out.println("var-empty=" + noTarget.size());

        List<String> words = List.of("go", "java", "lambda");
        List<Integer> lengths = transform(words, String::length);
        List<Integer> parsed = transform(
                List.of("7", "12"), Integer::parseInt);

        List<String> upper = transform(
                List.of("a", "b"),
                value -> value.toUpperCase(Locale.ROOT));

        System.out.println("lengths=" + lengths);
        System.out.println("parsed=" + parsed);
        System.out.println("upper=" + upper);

        Integer larger = greater(7, 9);
        Number mixed = first(10, 2.5);

        System.out.println("greater=" + larger);
        System.out.println("mixed-first=" + mixed);

        List<Number> joined = merge(
                List.of(1, 2),
                List.of(3.5));

        System.out.println("joined=" + joined);

        List<String> explicit = 
                GenericInvocationInferenceDemo.<String>empty();
        System.out.println("explicit-empty=" + explicit.size());

        Function<String, String> echo =
                GenericInvocationInferenceDemo::identity;
        System.out.println("echo=" + echo.apply("typed"));
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac --release 17 GenericInvocationInferenceDemo.java
java GenericInvocationInferenceDemo
~~~

**Expected exact stdout**:

~~~text
language=Java
count=42
nullable=true
empty-names=0
empty-numbers=0
var-empty=0
lengths=[2, 4, 6]
parsed=[7, 12]
upper=[A, B]
greater=9
mixed-first=10
joined=[1, 2, 3.5]
explicit-empty=0
echo=typed
~~~

### Key Explanations

1. `identity("Java")` and `identity(42)` infer `T` from argument and context; `42` is boxed into `Integer`.
2. `identity(null)` is assigned to `String`; although the `null` expression gives no concrete type, the target type helps the compiler determine the appropriate invocation type.
3. `empty()` has no arguments; `List<String>` and `List<Integer>` on the left act as target types.
4. `var noTarget = Collections.emptyList()` has no element target type, so `List<Object>` is the variable's type in this situation.
5. `transform(words, String::length)` infers input `String` and output `Integer` via the method reference, boxing, and target `List<Integer>`.
6. `transform(List.of("7","12"), Integer::parseInt)` combines a generic factory call, inference of `transform`, and a static method reference.
7. `greater(7,9)` satisfies `Comparable<? super T>` and returns `9`.
8. `first(10,2.5)` allows a common `T` satisfying the `Number` constraint, while the returned value is the first argument `10`.
9. `merge(List.of(1,2),List.of(3.5))` uses wildcard `? extends T` and target `List<Number>` to produce a list capable of holding different `Number` subtypes.
10. `GenericInvocationInferenceDemo.<String>empty()` illustrates an **explicit type witness**; the method reference to `identity` also relies on the target `Function<String,String>`.

`List.of(...)` was introduced in Java 9 and `var` in Java 10; the example targets **JDK 17+**. Core generic method inference principles and lambdas/method references have been supported since Java 8. If you need to run with `--release 8`, replace `List.of(...)` with compatible collection creation and omit `var`; do not use newer APIs on an older runtime.

## 18. Exercises with Suggested Solutions

### Exercise 1 — Simple Inference

~~~java
static <T> T twiceSeen(T a, T b) {
    return b;
}

String value = twiceSeen("A", "B");
~~~

**Question:** How is `T` inferred and what is `value`?

**Answer:** both arguments are `String`, and the target is also `String`, so a `T` compatible with `String` is inferred; the returned value is `"B"`.

### Exercise 2 — Factory Without Input

~~~java
static <T> List<T> empty() {
    return java.util.Collections.emptyList();
}
~~~

Write a call to obtain a `List<Long>` without casting.

**Answer:**

~~~java
List<Long> ids = empty();
~~~

Or `MyClass.<Long>empty()` with the appropriate class name.

### Exercise 3 — Bound

~~~java
static <T extends Number> T same(T value) {
    return value;
}
~~~

**Question:** Is the call `same("12")` valid? Why?

**Answer:** no; `String` does not satisfy the `Number` bound. A type witness `<String>` will not help either.

### Exercise 4 — Lambda and Inference

With `transform` from section 17:

~~~java
List<Integer> sizes =
        transform(List.of("a", "abcd"), String::length);
~~~

**Answer:** `[1, 4]`. The compiler combines the source's `String` type and `String.length()`'s `int` (boxed into `Integer`) to infer the type arguments.

### Exercise 5 — `var`

**Question:** What is the static-type difference between:

~~~java
List<String> values = Collections.emptyList();
var automatic = Collections.emptyList();
~~~

**Answer:** `values` has type `List<String>`, while `automatic` has type `List<Object>` in this case. Because generics are invariant, the two types cannot be assigned back and forth arbitrarily.

### Exercise 6 — Mixed Input

~~~java
Number n = first(5, 3.5);
~~~

Explain why the call is valid even though the two arguments have different wrapper types, and why the printed runtime result can be `5`.

### Exercise 7 — Wildcard Error

Why can't you freely add `Integer.valueOf(3)` to a `List<? extends Number>`? How can a read-only list method be designed to still accept that type?

### Exercise 8 — Explicit Witness

Write the call `Collections.<String>emptyList()` and explain how it differs from `new ArrayList<>()`.

### Exercise 9 — Debugging Type Inference

A generic call with a nested lambda reports `cannot infer type-variable(s)`. Extract the lambda into a typed `Function<Input,Output>` variable, inspect the type bounds, and review overloads of the called method. Do not use raw types to force the code to compile.

## 19. Practical Inference Debugging Workflow

When encountering a type inference error, follow this order:

1. **Identify the selected generic method** and list its `<T,R,...>`.
2. **Read the formal parameter and return type signatures**, including wildcards and bounds.
3. **Determine the exact types of arguments** — avoid guessing from printed values. Check boxing/unboxing.
4. **Note the target type if present**: assignment, return statement, or outer method parameter.
5. **If there is a lambda/method reference**, write out the target functional interface or extract into a typed variable.
6. **If `var` is present**, consider replacing it with an explicit generic declaration to provide an element target type.
7. **If it is a nested invocation**, split into two statements with explicit types to pinpoint the missing constraint.
8. **If overloads exist**, verify whether it is an overload selection error or a type argument solving error; the two are not the same.
9. **Use an explicit type witness** only when it clarifies a specific type parameter the compiler needs, e.g., `MyClass.<String>empty()`.
10. **Do not suppress `unchecked` warnings with casts/raw types** just to make tests pass. Redesign the API or data types if constraints are not modeled accurately.

### "Before and After" Example for Easier Debugging

Instead of writing a complex pipeline right away:

~~~java
List<Integer> output =
        transform(List.of("1", "2"), Integer::parseInt);
~~~

split it clearly:

~~~java
List<String> source = List.of("1", "2");

java.util.function.Function<String, Integer> parser =
        Integer::parseInt;

List<Integer> output = transform(source, parser);
~~~

Typed variables make `T=String`, `R=Integer`, and the callback type visible. Once understood and compiling successfully, you can return to the concise form if the code remains readable.

## 20. Summary

- **Type inference in generic method invocations** finds type arguments satisfying constraints from arguments, type bounds, target context, and related expressions.
- **Java 8 enhanced target typing** so generic method calls work better with lambdas, method references, and nested invocations. This mechanism remains present in current Java.
- **Poly expressions** can receive a target type from assignments or enclosing calls. `Collections.emptyList()` is a classic example of an argumentless generic factory.
- **`var` does not supply a target element type on its own**: `var empty = Collections.emptyList()` typically yields `List<Object>` in simple examples.
- **Type witnesses** like `ClassName.<String>method()` allow explicit type arguments, yet must still satisfy bounds and cannot automatically cure every overload ambiguity.
- **Wildcards and capture conversion** preserve type safety; `List<? extends Number>` is not a list to which any `Number` can be added.
- **Type inference is not business validation**: the compiler protects type relationships, not algorithmic results or null/exception handling.
- When code is hard to read or the compiler reports errors, **split the call, add explicitly typed variables, and inspect bounds and signatures** before reaching for casts.

## 21. Official, Still-Applicable Documentation

1. Java Language Specification, **Chapter 18: Type Inference**, especially §18.5.1 (invocation applicability) and §18.5.2 (invocation type inference): https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html
2. Java Language Specification, **§15.12 Method Invocation Expressions**, especially §15.12.2: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12
3. Dev.java, **Type Inference** (modern Java learning documentation): https://dev.java/learn/generics/type-inference/
4. Java SE 17 API, **Collections.emptyList** and `singletonList`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html
5. Java SE 17 API, **Function** and `java.util.function`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Function.html
6. Java SE 17 API, **List.of** (Java 9+): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html
7. Java Language Specification, **§5.1.10 Capture Conversion**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10

These principles are part of current Java, not deprecated knowledge. When applying them to a project, always compile against the **target JDK/`--release`**, check the corresponding JLS/Javadoc, and verify for errors after any overload or generic signature changes.
