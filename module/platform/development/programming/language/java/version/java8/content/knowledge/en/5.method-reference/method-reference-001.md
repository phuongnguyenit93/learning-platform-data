# Relationship Between Method References and Lambdas in Java

A **method reference** (using the `::` syntax) and a **lambda expression** (using the `->` syntax) are two ways to express behavior when Java expects a **functional interface**. A method reference is often a concise shorthand when the lambda body primarily **forwards arguments to an existing method or constructor**. A lambda is more general: it can check conditions, perform multiple steps, transform parameters, combine multiple calls, or explicitly catch exceptions.

Core relationship:

- **Similarities:** both are typed against a **target functional interface**; both can create an object compatible with the single abstract method (*SAM*); the behavior executes when the SAM is invoked, not merely when a variable is declared.
- **Differences:** a lambda contains **a code body that you write**; a method reference **points to a specific method/constructor** and lets the compiler wire its signature to the SAM signature.
- **Not a 100% textual substitution:** the timing of receiver evaluation, overload selection, generic type constraints, checked exceptions, and even cases where a method reference can be written but cannot be expressed directly as a lambda can all differ.

This lesson focuses on the relationship and the points that **still apply in modern Java**. Java 8 already supported both lambdas and method references; the demonstration program can be compiled with Java 17 and explicitly notes which APIs require a newer version.

## 1. Same Target: A Functional Interface Contract

Java does not have a standalone function type like `(String) -> String` for declaring variables of that type. Instead, the compiler relies on a **functional interface** containing a single abstract method contract, for example:

| Target type | Functional method | Lambda | Method reference |
| --- | --- | --- | --- |
| `Function<String,String>` | `String apply(String)` | `s -> s.trim()` | `String::trim` |
| `Predicate<String>` | `boolean test(String)` | `s -> s.isEmpty()` | `String::isEmpty` |
| `Consumer<String>` | `void accept(String)` | `s -> System.out.println(s)` | `System.out::println` |
| `Supplier<List<String>>` | `List<String> get()` | `() -> new ArrayList<String>()` | `ArrayList<String>::new` |
| `Comparator<String>` | `int compare(String,String)` | `(a,b) -> a.compareToIgnoreCase(b)` | `String::compareToIgnoreCase` |
| `Function<String,Integer>` | `Integer apply(String)` | `s -> Integer.parseInt(s)` | `Integer::parseInt` |

The declarations above are **illustrations inside a method**; when running them yourself, you must import `java.util.*`, `java.util.function.*`, and use the `java.util.Comparator` interface (included in `java.util.*`). With `Function<String,Integer>`, the `Integer.parseInt` method returns a primitive `int`, which is then boxed into `Integer` to match the target.

With `Function<String,String> normalize = String::trim;`, the compiler understands the target requires a method taking `String` and returning `String`. `String::trim` is a reference to an instance method with no explicit arguments; the string from `apply` is used as the **receiver** of the call. The corresponding meaning is typically `s -> s.trim()`.

**Both lambdas and method references are *poly expressions*.** They do not have an independently determined type in every context; the target type from an assignment, a method call parameter, or a cast determines whether they are valid. Therefore:

~~~java
Function<String, String> trim1 = String::trim;
Function<String, String> trim2 = s -> s.trim();
~~~

is valid (inside a method, with `Function` imported), whereas:

~~~java
// INVALID: var does not provide a target functional-interface type.
var unknownReference = String::trim;
var unknownLambda = s -> s.trim();
~~~

does not compile. Use an explicit target type or pass them to an API that has a clear functional interface parameter.

## 2. Four Important Ways to Write Method References

### 2.1. Static Method Reference — `Type::staticMethod`

~~~java
Function<String, Integer> parse1 = Integer::parseInt;
Function<String, Integer> parse2 = text -> Integer.parseInt(text);
~~~

`parse1.apply("42")` and `parse2.apply("42")` both return `42`. The method reference here does not need a receiver instance because `parseInt` is a static method.

Another example:

~~~java
Predicate<Object> isNull = Objects::isNull;
Function<String, String> uppercase = text -> text.toUpperCase(Locale.ROOT);
~~~

With `Objects::isNull`, the typical equivalent logic is `value -> Objects.isNull(value)`. With `uppercase`, we intentionally choose a lambda to pass `Locale.ROOT`, because the method reference `String::toUpperCase` does not automatically add a locale argument as desired. Use a lambda when you need to **insert fixed parameters, transform parameters, check for null, or combine operations**.

### 2.2. Instance Method Reference with an Existing Receiver — `expression::instanceMethod`

~~~java
String prefix = "ID:";
Function<String, String> addPrefixRef = prefix::concat;
Function<String, String> addPrefixLambda = s -> prefix.concat(s);
~~~

Both produce a prefixed string, for example `"ID:A"` when given `"A"`. In the method reference `prefix::concat`, **the receiver is the exact `prefix` object selected at the time the reference is created**; the argument is passed to `concat`.

Method references with an existing receiver are also very common in callbacks:

~~~java
List<String> names = new ArrayList<>();
Consumer<String> add = names::add;
Consumer<String> print = System.out::println;
~~~

`names::add` calls into the **specific `names` list**, while `System.out::println` selects the current `PrintStream` when the reference creation expression is evaluated. `List.add` returns `boolean` yet can be bound to a `Consumer<String>` returning `void`: the boolean result is discarded, and **the list insertion still takes place**.

When a receiver expression has side effects or might return `null`, evaluation timing is critical. Section 5 explains and runs an exact test for this.

### 2.3. Instance Method Reference of a Type — `Type::instanceMethod`

~~~java
Function<String, String> trimRef = String::trim;
Function<String, String> trimLambda = text -> text.trim();
~~~

No `String` object is fixed when creating `String::trim`. Instead, the **first** argument of the SAM acts as the receiver. If the instance method also has parameters, the **subsequent** arguments of the SAM supply those parameters:

~~~java
BiFunction<String, String, Boolean> startsWithRef = String::startsWith;
BiFunction<String, String, Boolean> startsWithLambda =
        (text, prefix) -> text.startsWith(prefix);
~~~

Calling `startsWithRef.apply("lambda", "lam")` returns `true`. Do not mistake `String::startsWith` for a static method; the SAM signature of `BiFunction` has two arguments because the first argument is the **receiver**.

A familiar case:

~~~java
Comparator<String> compare = String::compareToIgnoreCase;
List<String> words = new ArrayList<>(List.of("b", "A", "c"));
words.sort(compare);
~~~

`String::compareToIgnoreCase` here corresponds to `(left,right) -> left.compareToIgnoreCase(right)`. `List.of` has existed since Java 9; the method reference semantics themselves have existed since Java 8.

### 2.4. Constructor or Array Constructor Reference — `Type::new`

~~~java
Supplier<ArrayList<String>> makeList = ArrayList::new;
Function<Integer, String[]> makeArray = String[]::new;
Function<String, StringBuilder> makeBuilder = StringBuilder::new;
~~~

Equivalent in meaning to:

~~~java
Supplier<ArrayList<String>> makeList2 = () -> new ArrayList<>();
Function<Integer, String[]> makeArray2 = n -> new String[n];
Function<String, StringBuilder> makeBuilder2 = text -> new StringBuilder(text);
~~~

A constructor reference **does not construct an object immediately upon declaration**. Each time `makeList.get()` or `makeArray.apply(n)` is invoked, the corresponding constructor or array creation executes. Unlike referencing an **existing receiver object**, `ArrayList::new` does not capture a single `ArrayList`.

With the same `::new` syntax, the compiler must select the appropriate constructor based on **the SAM arguments and result**. When multiple constructors are overloaded, the target functional interface helps select the compatible one.

**Additional note:** The JLS also includes forms like `super::method` or `TypeName.super::method` in valid instance contexts to reference a superclass/superinterface implementation. They are not a new "function type"; they still require a target functional interface. Use them when you genuinely want to invoke a parent implementation, not as a template to replace every lambda.

## 3. Argument Mapping Rules: Grasping the Receiver and SAM Signature

A helpful way to read them:

| Syntax | Has receiver when creating reference? | Where do SAM arguments go? | Typical equivalent lambda |
| --- | --- | --- | --- |
| `Util::parse` (static) | No | Passed as arguments to the static method | `x -> Util.parse(x)` |
| `object::save` (bound) | Yes, evaluated immediately | Passed to the method of the selected object | `x -> object.save(x)` (if receiver is unchanging in context) |
| `String::trim` (unbound) | No | First SAM argument is the receiver | `s -> s.trim()` |
| `String::startsWith` (unbound) | No | Argument 1 is receiver, argument 2 is prefix | `(s,p) -> s.startsWith(p)` |
| `Task::new` (constructor) | No pre-existing target instance | Arguments passed to the constructor | `x -> new Task(x)` |
| `String[]::new` (array) | No | Argument is the array size | `size -> new String[size]` |

**Parameter counts must match the SAM contract.** For example, `String::trim` is not directly compatible with `Supplier<String>`, because `Supplier` takes 0 parameters while the unbound method requires a `String` object as its receiver. Conversely, `"  hi  "::trim` is a **bound reference**, so it can be used with `Supplier<String>`:

~~~java
Supplier<String> bound = " hi "::trim;
String value = bound.get(); // "hi"
~~~

In the declaration `BiFunction<String,String,Boolean> starts = String::startsWith;`, the compiler must examine the overloads `startsWith(String)` and `startsWith(String,int)` to find the member matching the target signature. It is not the case that seeing a method name makes the compiler arbitrarily pick any version by default.

## 4. Both Lambdas and Method References Use Target Typing

Example of expressions passed directly into an API:

~~~java
List<String> names = List.of(" Lan ", " An ");
List<String> normalized = names.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .toList();
~~~

`Stream.map` has a parameter of type `Function<? super T,? extends R>`, so `String::trim` is interpreted as a function from `String` to `String`. `filter` expects `Predicate<? super T>`, so the lambda returns a boolean. `toList()` (Java 16+) returns an **unmodifiable** list; with the data above, `normalized` contains `["Lan", "An"]`. When a modifiable list is needed, use `collect(Collectors.toCollection(ArrayList::new))`.

Replacing it with equivalent lambdas:

~~~java
List<String> normalizedLambda = names.stream()
    .map(s -> s.trim())
    .filter(s -> !s.isEmpty())
    .toList();
~~~

The result is identical in this case. From a reader's perspective, a method reference expresses "apply this exact existing method"; a lambda shows the parameter directly and makes it easy to add logic.

**Do not force every lambda into a method reference.** If business logic requires multiple steps, writing a lambda is clearer:

~~~java
Function<String, String> normalizeName = name -> {
    if (name == null) return "(missing)";
    String cleaned = name.strip(); // Java 11+
    return cleaned.isEmpty() ? "(empty)" : cleaned.toUpperCase(Locale.ROOT);
};
~~~

No direct reference to an existing method can express this entire rule without writing a new helper method. If such a helper already exists and has a good name, then `ClassName::normalizeName` may be appropriate.

## 5. Major Difference: Receiver Evaluation Timing and Side Effects

**A method reference of the form `expression::method` evaluates the receiver expression immediately when the reference is created.** The target method is not invoked yet, but the expression **selecting the receiver** has already run. If the receiver evaluates to `null`, Java throws `NullPointerException` immediately at **the time the bound reference is created**. Conversely, the lambda `() -> expression.method()` evaluates `expression` only when the SAM is invoked.

Distinguishing the two:

~~~java
Supplier<String> reference = select()::toUpperCase;   // select() runs IMMEDIATELY
Supplier<String> lambda = () -> select().toUpperCase(); // select() runs when get() is called
~~~

This snippet is an illustration that depends on a previously defined `select()` method and `Supplier`, not a standalone runnable program. If `select()` can return different objects at different times, the two variables can yield different results.

In the complete program in Section 8:

- Initially `active = "alpha"`. Creating `fixedReceiver = select()::toUpperCase` invokes `select()` immediately and captures the string `"alpha"`.
- Creating `reevaluate = () -> select().toUpperCase()` does not invoke `select()`.
- Changing `active = "beta"`, then calling `fixedReceiver.get()`: the result is `"ALPHA"`.
- Calling `reevaluate.get()`: `select()` runs at this moment, so the result is `"BETA"`.

**Capturing a receiver does not mean freezing the receiver's state.** If it is a mutable object, the method reference holds **a reference to the same object**, and subsequent internal mutations are still observed when the method is called. The string case above is easy to observe because `String` is immutable and the `active` variable is reassigned to point to a different string.

### Null Receiver: Two Different Points in Time

~~~java
String missing = null;

// If the following line is actually executed, NPE occurs IMMEDIATELY here:
Supplier<String> invalid = missing::trim;

// Creating the lambda alone does not throw an error yet:
Supplier<String> delayed = () -> missing.trim();
// NPE only appears when calling delayed.get().
~~~

This is an **illustration of error timing**; do not place both variables on a normal execution path if you do not want the program to throw an exception. With `Type::instanceMethod` which does not capture a specific receiver, such as `Function<String,String> trim = String::trim;`, an error due to a `null` argument occurs when calling `trim.apply(null)`.

Practical takeaway: when converting `() -> obtainService().run()` to `obtainService()::run`, check whether `obtainService()` has side effects, selects a service dynamically, can be null, or can throw an exception; **never assume the two expressions are completely interchangeable**.

## 6. A Method Reference Is Not a Find-and-Replace Conversion of a Lambda

### 6.1. Lambda Behavior Can Involve Multiple Steps

~~~java
Function<String, String> safeTrim = value ->
    value == null ? "" : value.trim();
~~~

`String::trim` cannot directly replace the **null-to-empty-string** behavior. If you create a separate `static String safeTrim(String)` utility, `Utils::safeTrim` can be concise, but then the logic resides in the utility rather than disappearing.

### 6.2. A Lambda Can Reorder or Add Arguments

~~~java
BiFunction<String, String, String> join =
    (left, right) -> right.concat(left);
~~~

This cannot be replaced literally with `String::concat` because the unbound form maps the first argument as the receiver `left` by default, resulting in `left.concat(right)`. If you want to reverse argument order or insert a constant in between, keep the lambda or create a clearly named helper.

### 6.3. Not Every Reference Has a Lambda of the Same Form

JLS §15.13.2 specifies that a method reference can be compatible with certain **generic function types** that lambda syntax cannot express directly, because a lambda cannot declare type parameters at the abstract method level. This is an advanced case, yet an important reason not to equate the concept of a method reference with "just a shorthand lambda."

~~~java
interface ListFactory {
    <T> List<T> make();
}

ListFactory factory = ArrayList::new;
List<String> words = factory.make();
List<Integer> numbers = factory.make();
~~~

This is an **illustrative snippet to be placed in an appropriate class/method**: `ListFactory` is declared at type scope, the variables inside a method, importing `java.util.*`. The compiler accepts the constructor reference `ArrayList::new` for the interface's generic method; you cannot write lambda syntax like `<T>() -> new ArrayList<T>()` because Java does not support declaring SAM type parameters at the start of a lambda. When designing APIs, prefer clear target types; knowing this exception mainly helps in understanding the specification.

### 6.4. Do Not Reason by Assuming the Compiler Picks a "Reasonable-Looking" Overload

When referencing an overloaded method name, the compiler relies on **the number/types of arguments of the functional interface**, how the target type is inferred, applicability, and most-specific method selection rules. A method reference can be *exact* or *inexact* per the JLS; for some overloaded calls containing lambdas or inexact method references, type information only becomes clear once the target type is known.

~~~java
Function<String, Integer> parse = Integer::parseInt;
ToIntFunction<String> parsePrimitive = Integer::parseInt;
~~~

Both are valid; they have different contracts (`Integer` vs. `int`). Calling `parse.apply("10")` produces a boxed result; `parsePrimitive.applyAsInt("10")` returns a primitive. You should not look at `Integer::parseInt` and conclude it has a single Java type independent of context.

If an overload call is confusing or reports `reference to ... is ambiguous`, you should:
1. Identify the signature of each overload and the target functional interface.
2. Declare a variable with an explicit type before passing it, or cast to the functional interface if truly needed.
3. Use a lambda with explicit parameters and body when you need to choose an overload or convert parameters.
4. Consider changing the API design if multiple overloads accepting functional interfaces easily cause confusion.

## 7. `void` Return Type, Method References, and Result Types

A `void`-returning target can accept a reference to a method that **has a return value** if the invocation is parameter-compatible; the result is discarded. The same thing happens with a lambda expression whose body is a **method invocation**.

~~~java
List<String> names = new ArrayList<>();
Consumer<String> add1 = names::add;        // List.add returns boolean
Consumer<String> add2 = s -> names.add(s); // lambda also discards boolean
Function<String, Boolean> testAdd = names::add; // Function keeps boolean
~~~

This is an illustrative snippet inside a method; the two `Consumer` forms are only appropriate when the goal is to **perform the action of adding an element**, regardless of the boolean `add` returns. `Function<String,Boolean>` is another option when the result is needed, though note that calling these variables actually adds the element rather than merely running a dry-run check.

Conversely, a target that requires a result cannot be satisfied by a method returning `void`:

~~~java
// INVALID – println returns void, Function requires String:
Function<String, String> broken = System.out::println;

// VALID – has side effect, returns no data:
Consumer<String> print = System.out::println;
~~~

Compatibility also requires that the **return type be assignable** to the SAM's return type (including boxing/unboxing where applicable). For example, `Predicate<String> p = String::isEmpty;` returns primitive `boolean`, which fits; however, `Function<String,String> f = String::length;` is invalid because `int` does not convert to `String`.

## 8. Standalone Program: Reference Forms, Lambdas, and Receiver Capture

The following example is verified on **JDK 17** and demonstrates static, unbound instance, bound instance, constructor, array constructor, void callbacks, limitations of method references, and when the receiver expression is evaluated.

Save as **MethodRefLambdaDemo.java**:

~~~java
import java.util.*;
import java.util.function.*;

public class MethodRefLambdaDemo {
    private static String active = "alpha";

    private static String select() {
        System.out.println("select=" + active);
        return active;
    }

    private static String normalize(String text) {
        return text.trim().toUpperCase(Locale.ROOT);
    }

    private static final class Code {
        private final String value;

        private Code(String value) { this.value = value; }

        @Override public String toString() {
            return "Code(" + value + ")";
        }
    }

    public static void main(String[] args) {
        List<String> raw = Arrays.asList(" an ", " Binh ");
        Function<String, String> asLambda = s -> normalize(s);
        Function<String, String> asReference = MethodRefLambdaDemo::normalize;
        System.out.println("lambda=" + raw.stream().map(asLambda).toList());
        System.out.println("reference=" + raw.stream().map(asReference).toList());

        Function<String, String> trim = String::trim;
        BiFunction<String, String, Boolean> startsWith = String::startsWith;
        System.out.println("unbound=" + trim.apply(" x ") + "," + startsWith.apply("lambda", "lam"));

        String prefix = "ID:";
        Function<String, String> addPrefix = prefix::concat;
        System.out.println("bound=" + addPrefix.apply("A"));

        Supplier<ArrayList<String>> createList = ArrayList::new;
        ArrayList<String> names = createList.get();
        Consumer<String> add = names::add; // add returns boolean; Consumer discards result
        add.accept("Lan");
        Function<Integer, String[]> createArray = String[]::new;
        Function<String, Code> createCode = Code::new;
        System.out.println("constructors=" + names + ",length=" + createArray.apply(3).length);
        System.out.println("object=" + createCode.apply("A"));

        Supplier<String> fixedReceiver = select()::toUpperCase;
        Supplier<String> reevaluate = () -> select().toUpperCase();
        active = "beta";
        System.out.println("fixed=" + fixedReceiver.get());
        System.out.println("dynamic=" + reevaluate.get());

        Predicate<String> nonBlank = s -> s != null && !s.isBlank();
        System.out.println("lambdaOnly=" + nonBlank.test("A"));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 MethodRefLambdaDemo.java
java MethodRefLambdaDemo
~~~

Stdout **compiled and verified**:

~~~text
lambda=[AN, BINH]
reference=[AN, BINH]
unbound=x,true
bound=ID:A
constructors=[Lan],length=3
object=Code(A)
select=alpha
fixed=ALPHA
select=beta
dynamic=BETA
lambdaOnly=true
~~~

### Explanation

1. The first two `Function<String,String>` instances both call `normalize` on each element. `Stream.toList()` has existed since **Java 16**; it holds the transformed data in an unmodifiable list. `Locale.ROOT` avoids relying on the default locale when uppercasing.
2. `String::trim` takes the argument `" x "` as its receiver and returns `"x"`. `String::startsWith` uses the argument `"lambda"` as its receiver and `"lam"` as its parameter; the result is `true`.
3. `prefix::concat` fixes the receiver `"ID:"` when creating the reference, so `apply("A")` produces `"ID:A"`.
4. `ArrayList::new`, `String[]::new`, and `Code::new` are constructor/array constructor references. `Supplier.get` and `Function.apply` create instances at invocation time; `createArray.apply(3)` creates an array of length 3.
5. `names::add` is a bound method reference to the created list; `Consumer<String>` calls `List.add` but discards the boolean value. The list itself mutates to `[Lan]`.
6. When creating `fixedReceiver`, the receiver expression `select()` runs **immediately** and prints `select=alpha`. `reevaluate` is just a lambda, so nothing is printed yet.
7. After changing `active`, `fixedReceiver.get()` calls the method on the already captured `"alpha"` string receiver, while `reevaluate.get()` runs `select()` again at invocation time and receives `"beta"`.
8. Finally, `nonBlank` is a lambda with a condition and null check. Here a lambda expresses the combined logic more clearly than any single method reference. `String.isBlank()` has existed since **Java 11**, suitable for JDK 17+.

The example above uses APIs and mechanisms that remain supported; the intentionally non-compiling lines are in separate explanatory sections and are not included in the executable file.

## 9. Stream, Comparator, and Optional: When to Use Which Form?

In business code, method references keep pipelines concise when calling **an exact existing method**:

~~~java
List<String> names = List.of(" Lan ", " An ", " ");
List<String> cleaned = names.stream()
    .map(String::strip)         // String.strip: Java 11+
    .filter(Predicate.not(String::isBlank)) // Predicate.not: Java 11+
    .sorted(String::compareToIgnoreCase)
    .toList();                  // Java 16+
~~~

This is an illustrative snippet inside a method, requiring imports `java.util.*`, `java.util.function.*`. The result is `["An", "Lan"]`, because `strip` removes whitespace, `filter` drops blank strings, and `sorted` sorts alphabetically case-insensitively. Do not write `forEach(String::strip)` expecting to "update the strings": `String` is immutable; if the return value is discarded, there is no normalized list.

Sometimes a lambda makes the meaning clearer:

~~~java
List<String> cleaned = names.stream()
    .map(s -> s.strip())
    .filter(s -> !s.isBlank())
    .sorted((a, b) -> a.compareToIgnoreCase(b))
    .toList();
~~~

Both approaches in this context yield the same **data result**, though they do not inherently guarantee the callback objects have the same identity, runtime representation, or implementation details.

Similarly with `Optional`:

~~~java
Optional<String> maybe = Optional.of(" ok ");
String value = maybe.map(String::trim).orElse("missing");
maybe.ifPresent(System.out::println);
~~~

`map` takes a `Function` to transform and keep the `String` result; `ifPresent` takes a `Consumer` to execute a side effect and returns no value. If you need to handle `null` values or multiple logic branches, a lambda is usually more appropriate than a simple method reference.

**A reliable criterion:** choose whichever form makes it easiest for the reader to identify the data source, transformation, side effects, and execution order. "Fewer characters" is not always "better."

## 10. Checked Exceptions and Signature Compatibility

A method reference does not let you bypass checked exception checks. If the referenced method declares that it throws a checked exception, the target SAM signature must allow it (or you must write an adapter to handle the error).

Hypothetical example:

~~~java
static String load(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.readString(path);
}
~~~

With `Function<Path,String>`, `apply` does not declare any checked exceptions. Therefore, inside a class containing `load`:

~~~java
// INVALID – Function.apply does not declare IOException:
Function<java.nio.file.Path, String> broken = MyClass::load;
~~~

If you need to normalize errors at a boundary, a lambda can catch the error and turn it into a meaningful unchecked exception:

~~~java
Function<java.nio.file.Path, String> safe = path -> {
    try {
        return load(path);
    } catch (java.io.IOException ex) {
        throw new java.io.UncheckedIOException(ex);
    }
};
~~~

These are **non-standalone illustrative snippets**: `MyClass` stands for the class actually containing `load`; the `safe` snippet must also be placed in a class that can see `load`. `Files.readString` is from Java 11. Do not blindly convert every checked exception into an unchecked one just to use a method reference or lambda: choose according to the API contract, handle retries/business errors, or define a functional interface with `throws` when needed.

Unlike a method reference pointing directly to a throwing method, a lambda provides room to **catch exceptions, log with context, convert error types, provide fallbacks, and execute multiple steps**. However, a lambda is not exempt from checked exception rules either; it must handle them validly.

## 11. Important Differences Beyond Syntax

### 11.1. Capture and *Effectively Final*

Both can use objects from the enclosing scope, but a lambda is allowed to capture a local variable only if that variable is **final or effectively final**. A bound method reference uses a receiver expression evaluated at creation time; it must still obey Java's rules on local variable access and target types.

~~~java
String prefix = "id:";
Function<String, String> a = value -> prefix.concat(value);
Function<String, String> b = prefix::concat;
~~~

When `prefix` is a captured local variable, you cannot reassign it and still expect both the lambda and method reference above to compile. If you need the receiver to change over time, you can reference a field or receiver-lookup function **and actively verify the evaluation timing**, as in the `select()` example.

### 11.2. No Guarantee of Equivalent Identity

Both lambdas and method references produce objects implementing the functional interface with implementation details decided by the JVM/compiler. Do not use `==`, `System.identityHashCode`, or the callback's runtime class name to determine business correctness. **Equivalence in result does not mean the same object or the same identity**.

### 11.3. Performance Cannot Be Judged From Syntax Alone

A method reference is not automatically faster than a lambda. For equivalent code, the JVM may apply optimizing translation/compilation strategies, and observed cost depends on the actual call path. Prioritize clarity, necessary data, allocation/boxing, and performance measured with proper benchmarks if it becomes a bottleneck.

### 11.4. Overloads, Generics, and Boxing

A method reference is tied to its target type: `ToIntFunction<String> f = Integer::parseInt;` returns `int`, whereas `Function<String,Integer> g = Integer::parseInt;` gives `Integer` after boxing. If overloads or generics make inference difficult for the compiler, **declare an explicit target type** or write a lambda with explicit parameters when necessary. Do not choose an overload yourself based on the method name without checking the SAM signature.

### 11.5. Side Effects of Bound References Can Be Overlooked During Refactoring

If `() -> serviceProvider.get().send()` is replaced with `serviceProvider.get()::send`, the `get()` call shifts from *every invocation* to *immediately upon reference creation*. This can change which service executes the action, when an exception occurs, access counts, cache behavior, or results when runtime configuration changes. Be especially careful with dependency injection, multi-tenancy, and long-lived callbacks.

## 12. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong | Solution |
| --- | --- | --- |
| `var trim = String::trim;` | No target functional-interface type | Declare `Function<String,String>` or pass into an API with a target |
| Treating `String::trim` as a static method | It is an unbound instance method | The first SAM argument becomes the receiver |
| Treating `prefix::concat` as identical to every `() -> obtainPrefix().concat(...)` | The receiver expression in a bound reference is evaluated early | Analyze capture timing; use a lambda if the receiver must be re-selected |
| Converting every lambda into a method reference | Lambdas can have multiple steps / reversed args / null checks | Convert only when behavior is preserved and readability improves |
| `Supplier<String> s = String::trim;` | Unbound instance method needs a receiver from SAM; `Supplier` has no args | Use `Function<String,String>`, or bound `"abc"::trim` with `Supplier` |
| Expecting `Consumer<String> c = list::add;` to return boolean | `Consumer` returns void; the boolean is discarded | Use `Function<String,Boolean>` if the return value is needed |
| `Function<String,String> f = System.out::println;` | `println` returns void, does not supply a `String` | Use `Consumer<String>` or a lambda that actually returns a `String` |
| `Function<String,String> f = String::length;` | `length` returns `int`, does not convert to `String` | Choose `ToIntFunction<String>` or `Function<String,Integer>` |
| Referencing a checked-exception method in `Function` | `Function.apply` does not declare checked throws | Catch the error in a lambda adapter or change the interface |
| Using `String::strip` in a project locked to Java 8 | `strip` was added in Java 11 | Check the target JDK and use a supported API |
| Using `Stream.toList()` in JDK 8 | `toList()` is a Java 16+ API | For Java 8: `collect(Collectors.toList())`; in new code, use `toList()` when an unmodifiable list is desired |
| Expecting `Class::method` to avoid overload errors | Target type still governs method selection | Declare an explicit target and check overloads |
| Comparing callbacks with `==` to infer two forms are "the same" | JLS does not guarantee identity of lambdas/references | Compare **behavior**, do not rely on identity |
| Assuming a reference created from a stateful object snapshots the whole object | Bound reference keeps the receiver, does not freeze fields | Distinguish receiver identity from mutable state |

## 13. Practice Questions and Hands-On Exercises

1. Write a pair of `Function<String,String>`: the lambda version `s -> s.trim()` and the method reference version. Explain the SAM target and the argument acting as receiver in each case.
2. Compare `Integer::parseInt` and `s -> Integer.parseInt(s)` when assigned to `ToIntFunction<String>`. Is the returned result a primitive or a wrapper?
3. For `String::startsWith`, explain why `BiFunction<String,String,Boolean>` is a suitable target. Where do the first and second arguments go?
4. Write constructor method references to create a `StringBuilder` from a `String` and a `String[]` from an `int` size. Compare them with lambdas using `new`.
5. Why is `Supplier<String> s = " abc "::trim;` valid while `Supplier<String> s = String::trim;` does not match?
6. Predict when `getService()` is called in `getService()::run` versus `() -> getService().run()`. What changes if `getService()` returns null?
7. If `List.add` returns boolean, why does `Consumer<String> c = list::add;` still compile? When is this a logic bug?
8. Write a lambda that checks for null, then calls `strip`, and uppercases with `Locale.ROOT`. Explain why `String::strip` alone cannot express the entire requirement.
9. In a Stream, replace `map(s -> s.trim())` with `map(String::trim)`. When will this replacement not alter the result, and when should you keep the lambda to express different logic?
10. Given an overloaded API taking two different functional interfaces, explain the role of target typing and how declaring an intermediate variable avoids ambiguous overload errors.
11. Why can `Function<Path,String> f = MyClass::load;` fail if `load` declares `throws IOException`? Provide a lambda that handles the error with context.
12. Should you compare two functions created from `String::trim` and `s -> s.trim()` using `==` to conclude they are equivalent? Why not?

## Authoritative References Still Applicable

- [Java Language Specification, §15.13 – Method Reference Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.13)
- [Java Language Specification, §15.13.3 – Run-Time Evaluation of Method References](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.13.3)
- [Java Language Specification, §15.27 – Lambda Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.27)
- [Java Language Specification, §9.8 – Functional Interfaces](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.8)
- [Java SE 17 – `java.util.function`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html)
- [Java SE 17 – Stream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html)

**Takeaway:** A method reference is often a **concise expression for a lambda that forwards a call directly**, yet both must fit the **target functional interface**. When refactoring, check whether the receiver is **bound or unbound**, how arguments are mapped, whether return/throws match, and whether receiver evaluation timing changes. Choose a method reference when it clearly states intent; keep a lambda when you need logic or explicit behavioral control.