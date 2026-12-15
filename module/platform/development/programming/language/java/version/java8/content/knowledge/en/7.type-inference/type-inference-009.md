# Keeping Generic APIs Caller-Friendly Without Cryptic Error Messages in Java

## Learning Objectives

A good generic API lets callers work with different data types while remaining safely checked by the compiler. However, if a signature has too many type variables, misplaced wildcards, or hard-to-distinguish overloads, callers can hit errors like **cannot infer type-variable(s)**, **incompatible bounds**, or **reference to method is ambiguous** and struggle to tell what to fix.

In modern Java, the goal is not to force the compiler to "infer everything at any cost", but to **design generic contracts clear enough that typical calls are concise, type-safe, readable, and easy to diagnose when wrong**.

This lesson belongs to the *Type Inference* topic in Java 8 and focuses on:

- Designing **type parameters** that genuinely express relationships between inputs and outputs.
- Choosing **wildcards** according to producer/consumer roles to avoid forcing callers into unsafe casts.
- Leveraging **target typing**, **diamond**, and inference with lambdas/method references.
- Reducing overloads that differ only in functional interfaces, as they are a source of ambiguity errors.
- Reading `javac` messages constraint by constraint: type parameters, type bounds, result type, and error location.
- Separating **compile-time type errors** from **runtime value errors**, so the API can deliver helpful business error messages.
- Building a testing workflow for API call patterns, including both valid and intentionally invalid cases.

These rules remain current in JDK 17+, 21+, and other modern Java versions. The complete programs in this lesson use only APIs available since Java 8, so they can run on JDK 8 and later.

## 1. What Does "Caller-Friendly" Mean for a Generic API?

A generic API is considered caller-friendly when callers can quickly tell **what it accepts, what it returns, and which types can work together**. At the same time, valid calls should read naturally without raw types or convoluted cast chains.

Compare an API using overly broad types:

~~~java
static Object convert(Object value, java.util.function.Function mapper) {
    return mapper.apply(value);
}
~~~

This is an **illustrative method**, not a standalone program. It uses raw **Function** and **Object** everywhere. Callers may have to cast the result, and some errors surface only at runtime. Input type, output type, and their relationship are not fully described.

A better signature:

~~~java
static <T, R> R convert(
        T value,
        java.util.function.Function<? super T, ? extends R> mapper) {
    return mapper.apply(value);
}
~~~

The second signature states clearly: accept a value of type `T`, invoke a function capable of consuming `T`, and return a value compatible with `R`. Typical usage:

~~~java
String result = convert(42, number -> "ID-" + number);
~~~

This is an illustrative snippet placed inside a method/class where `convert` is defined. Java can infer `T` fitting `Integer` by boxing `42`, and `R` fitting `String` from the lambda body and assignment context.

**Note:** the number of type parameters is not a quality metric. There are two type variables `T` and `R` here because **input and output can differ in type**. Without a type relationship to express, adding more type variables only makes signatures and compile errors more complicated.

## 2. Start Design from the Data Contract

Before writing **<T, R, K>**, answer:

1. Which parameter is a **data producer**?
2. Which parameter is a **data consumer**?
3. Which positions **must share the exact same type**, and which only need compatible super/subtypes?
4. Which type is **returned** to the caller?
5. Are there real constraints like **Number**, **Comparable**, or a domain interface?
6. What lambdas, method references, or collection types will callers typically pass?

A type parameter is most valuable when it links **at least two positions that share a type relationship**. Example:

~~~java
static <T> T first(java.util.List<T> values) {
    return values.get(0);
}
~~~

`T` links the element type of `List` to the return type. Callers receive a `String` from `List<String>` without casting:

~~~java
String name = first(java.util.Arrays.asList("An", "Binh"));
~~~

An opposite example:

~~~java
static <T> void log(T value) {
    System.out.println(value);
}
~~~

This is valid generic code too, yet if the method only prints **toString()** and does not need to link types to any other position, an **Object** parameter can be just as simple and clear:

~~~java
static void log(Object value) {
    System.out.println(value);
}
~~~

This does not mean "a type parameter appearing once is always wrong": there are contracts and APIs that need a type bound right on a single parameter. This is a **design question**, not a mechanical rule.

## 3. Type Inference Looks at Both Arguments and Target Type

Look at a generic method:

~~~java
static <T> java.util.List<T> singleton(T value) {
    return java.util.Collections.singletonList(value);
}
~~~

Call:

~~~java
java.util.List<Number> numbers = singleton(7);
~~~

Java does not simply set `T` to `Integer` and stop. The compiler solves constraints from **argument 7** (boxable to `Integer`) and from the **List<Number> context** to find a `T` compatible with the entire call. In this context, the assignment is valid.

Conversely, if the target type is incompatible:

~~~java
// java.util.List<String> invalid = singleton(7);
~~~

this is a type error: Java does not turn the number `7` into `String` just because the left-hand side wants `List<String>`. Adding an unchecked cast only pushes the failure to runtime rather than improving the design.

### Poly Expressions Reduce Repeated Type Arguments

Familiar examples:

~~~java
java.util.List<String> names = new java.util.ArrayList<>();
java.util.List<String> empty = java.util.Collections.emptyList();
~~~

**new ArrayList<>()** uses the diamond, while **Collections.emptyList()** is a generic method invocation. Both can receive type information from target `List<String>` in Java-permitted contexts. Callers do not need to repeat **new ArrayList<String>()** or **Collections.<String>emptyList()** unless they want to make the type explicit.

With a lambda:

~~~java
java.util.function.Function<String, Integer> length =
    text -> text.length();
~~~

The functional interface provides parameter type `String` and result `Integer`. A lambda does not carry an independent "function type" to assign to `Object`. That is why generic signatures of callback-accepting APIs should be clear enough, rather than relying on `Object` or raw `Function`.

**Target typing limitation:** not every expression is a poly expression; not every generic method can infer every type combination. When the compiler reports an error, check **all constraints**, rather than assuming all information must come from the left-hand side.

## 4. Declare Type Variables by Relationship, Without Pointlessly Forcing Inputs to Match

Suppose you design an API to transform a list:

~~~java
static <T, R> java.util.List<R> mapCopy(
        java.util.List<T> source,
        java.util.function.Function<T, R> mapper) {
    java.util.List<R> result = new java.util.ArrayList<>();
    for (T value : source) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

This signature is already better than raw types: `T` is the input element and `R` is the result. However, if the source is a collection of a subtype or the mapper is defined to accept a supertype, the strict signature can become an unnecessary obstacle.

A more flexible version:

~~~java
static <T, R> java.util.List<R> mapCopy(
        Iterable<? extends T> source,
        java.util.function.Function<? super T, ? extends R> mapper) {
    java.util.List<R> result = new java.util.ArrayList<>();
    for (T value : source) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

This is an illustrative method that must be placed in an appropriate class. Breakdown:

- **Iterable<? extends T>** accepts a source whose elements are `T` or a subtype of `T`, because the API only **reads** data from the source.
- **Function<? super T, ? extends R>** can accept `T` and return `R` or a subtype of `R`.
- **List<R>** gives the caller the exact result element type; no need to return `List<Object>` and cast.
- Do not put wildcards on the return type `List<R>` without a special reason, because returning **List<? extends R>** usually makes the result harder for callers to use.

This is the right balance: flexible declarations on **inputs**, clear type on **output**.

## 5. PECS and Wildcards That Are Actually Needed

A useful rule when designing generic APIs is **PECS: Producer Extends, Consumer Super**.

| Role | Usually suitable parameter type | Primary operation |
| --- | --- | --- |
| Source supplying `T` | **? extends T** | Read elements as `T` |
| Destination receiving `T` | **? super T** | Add `T` elements |
| Both reading and mutating with the exact same type | Concrete **T** | Depends on contract |

Example copying integers from one collection into a broader collection:

~~~java
static <T> void copyTo(
        java.util.Collection<? super T> destination,
        java.lang.Iterable<? extends T> source) {
    for (T value : source) {
        destination.add(value);
    }
}
~~~

Can be called as:

~~~java
java.util.List<Number> numbers = new java.util.ArrayList<>();
copyTo(numbers, java.util.Arrays.asList(1, 2, 3));
~~~

The compiler finds an appropriate `T` so the `Integer` source feeds the `Number` destination. No cast from **List<Integer>** to **List<Number>** is needed.

### Invariance: Where APIs Easily Confuse Users

An invalid example:

~~~java
// List<Number> list = new ArrayList<Integer>();
~~~

Java generics are **invariant**: `List<Integer>` is not a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`. If this assignment were valid, you could add a `Double` to a list really meant only for `Integer`.

If an API only reads `Number` values, **List<? extends Number>** may be appropriate. If the API needs to add `Integer` into a destination, **Collection<? super Integer>** is usually right. However, do not add wildcards merely to "patch" every error: if the contract genuinely needs homogeneous `T` lists on both input and output, a consistent type parameter `T` can be clearer.

### Do Not Return Wildcards Arbitrarily

Compare:

~~~java
static <T> java.util.List<T> distinctCopy(
        java.util.Collection<? extends T> input) {
    return new java.util.ArrayList<>(
        new java.util.LinkedHashSet<T>(input));
}
~~~

with an API unnecessarily returning **List<? extends T>**. Returning `List<T>` lets the caller work with the result using their chosen `T`. This is an illustrative signature snippet, not a complete program. Choosing to return `List<T>` is only valid if the implementation actually guarantees the list contains elements readable as `T`.

## 6. Complete Program: A `mapCopy` API Easy to Infer and Easy to Use

Create the file **FriendlyGenericApiDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public class FriendlyGenericApiDemo {

    static <T, R> List<R> mapCopy(
            Iterable<? extends T> items,
            Function<? super T, ? extends R> mapper) {

        Objects.requireNonNull(items, "items");
        Objects.requireNonNull(mapper, "mapper");

        List<R> result = new ArrayList<>();
        for (T item : items) {
            result.add(mapper.apply(item));
        }
        return Collections.unmodifiableList(result);
    }

    public static void main(String[] args) {
        List<String> names = Arrays.asList("An", "Binh", "Chi");

        List<Integer> lengths = mapCopy(names, String::length);
        List<String> uppercase = mapCopy(names, String::toUpperCase);
        List<CharSequence> labels = mapCopy(
            names, name -> "[" + name + "]");

        System.out.println("Lengths: " + lengths);
        System.out.println("Uppercase: " + uppercase);
        System.out.println("Labels: " + labels);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 FriendlyGenericApiDemo.java
java FriendlyGenericApiDemo
~~~

Output:

~~~text
Lengths: [2, 4, 3]
Uppercase: [AN, BINH, CHI]
Labels: [[An], [Binh], [Chi]]
~~~

Key takeaways:

1. Callers do not need to write **FriendlyGenericApiDemo.<String,Integer>mapCopy(...)**; the compiler infers based on the `String` source, callback, and expected result type.
2. **String::length** returns `int`, yet with a `Function` returning generic type `R`, the result can be boxed into `Integer`.
3. The same API converts a `String` list into `List<Integer>`, `List<String>`, or `List<CharSequence>`.
4. The `mapper` signature allows a function consuming a **supertype of `T`** and returning a **subtype of `R`** when compatible.
5. The function **returns a new structurally unmodifiable list** via `Collections.unmodifiableList`. This is a structural copy of the list; if `R` elements are mutable, the elements do not become immutable automatically.

**Design message:** the most convenient signature is one that faithfully describes data relationships. Type inference works better when the API's promise is clear and consistent, without masking errors behind `Object`.

## 7. Type Bounds Should Express Necessary Capabilities

If an algorithm needs to compare two objects with each other, an unbounded **<T>** is not enough to call `compareTo`. A common bound:

~~~java
static <T extends Comparable<? super T>> T greatest(
        java.util.List<? extends T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }

    T best = values.get(0);
    for (T value : values) {
        if (value.compareTo(best) > 0) {
            best = value;
        }
    }
    return best;
}
~~~

This is an illustrative method that must be placed inside a class. **Comparable<? super T>** is more flexible than **Comparable<T>** when `T` is comparable via a supertype. This bound matches the algorithm's requirement, rather than being a bound "added just in case".

### Do Not Add Upper Bounds Without Reason

Example:

~~~java
static <T extends Number> java.util.List<T> copyNumbers(
        java.util.Collection<? extends T> input) {
    return new java.util.ArrayList<>(input);
}
~~~

If the implementation only copies elements, it invokes no `Number` behavior. When the API has no requirement to accept **only numbers**, the **extends Number** bound unnecessarily restricts users. A more general signature is **<T> List<T> copy(Collection<? extends T>)**.

Conversely, if the algorithm genuinely needs **doubleValue()** or a guarantee provided by `Number`, the `Number` bound communicates the right contract.

### Inference Cannot Bypass Type Bounds

If a method requires **T extends Number**, a call with `String` will not become valid just because the result receiver is declared `Object`. Java must satisfy constraints from input, output, and generic declaration **simultaneously**. When `javac` reports **incompatible bounds**, check whether the API imposes a bound tighter than what it actually does.

## 8. Complete Program: Bounds and Flexible Collections

Create the file **GenericBoundsAndCopyDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Objects;

public class GenericBoundsAndCopyDemo {

    static <T> void copyTo(
            Collection<? super T> destination,
            Iterable<? extends T> source) {

        Objects.requireNonNull(destination, "destination");
        Objects.requireNonNull(source, "source");

        for (T item : source) {
            destination.add(item);
        }
    }

    static <T extends Comparable<? super T>> T greatest(
            List<? extends T> values) {

        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new IllegalArgumentException("values must not be empty");
        }

        T best = values.get(0);
        for (T item : values) {
            if (item.compareTo(best) > 0) {
                best = item;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        List<Number> target = new ArrayList<>();
        copyTo(target, Arrays.asList(2, 4, 6));

        String lastAlphabetically =
            greatest(Arrays.asList("apple", "pear", "fig"));

        System.out.println("Numbers: " + target);
        System.out.println("Greatest alphabetically: " +
            lastAlphabetically);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 GenericBoundsAndCopyDemo.java
java GenericBoundsAndCopyDemo
~~~

Output:

~~~text
Numbers: [2, 4, 6]
Greatest alphabetically: pear
~~~

**Explanation:** `copyTo` safely links an `Integer` source to a `Number` destination, while `greatest` accepts only elements meeting the necessary `Comparable` relationship. An API with appropriate type bounds catches non-comparable data **at compile time**. There is no need to drop generics just to let users past errors.

`greatest` also checks for an empty list at **runtime** because that is a **value** condition, not an error generic inference could know from the `List<T>` type.

## 9. Do Not Create Ambiguous Overloads Just to Accept Multiple Lambda Shapes

Lambdas and method references depend on a **target functional interface**. If an API has multiple overloads taking interfaces with nearly identical signatures, callers can struggle to tell which overload is selected.

Sketch example:

~~~java
static String evaluate(
        String input,
        java.util.function.Function<String, Integer> function) {
    return "boxed=" + function.apply(input);
}

static String evaluate(
        String input,
        java.util.function.ToIntFunction<String> function) {
    return "primitive=" + function.applyAsInt(input);
}
~~~

These are **two illustrative methods** that must be placed in the same class; they are valid because the two functional interface parameter types differ after erasure. With a short lambda/method reference, the compiler must evaluate overload selection. Some cases can become ambiguous, and code readers may not easily guess the intent.

### A Usually Clearer Design

When two operations have distinct business semantics, use **distinct names**:

~~~java
static String evaluateBoxed(
        String value,
        java.util.function.Function<String, Integer> fn) {
    return "boxed=" + fn.apply(value);
}

static String evaluatePrimitive(
        String value,
        java.util.function.ToIntFunction<String> fn) {
    return "primitive=" + fn.applyAsInt(value);
}
~~~

If the two overloads are an intentional part of a library that cannot be changed, callers can specify the type explicitly:

~~~java
java.util.function.Function<String, Integer> boxed =
    String::length;

java.util.function.ToIntFunction<String> primitive =
    String::length;
~~~

Then pass **boxed** or **primitive** to the respective method. These are illustrative snippets; see the complete program next.

**Do not assert that every overload taking lambdas is ambiguous.** Java has overload selection rules based on applicability and specificity. Nonetheless, avoiding multiple overloads that accept the same lambda is a useful **API ergonomics principle** because it gives both humans and the compiler fewer hard-to-distinguish choices.

### Be Especially Careful with Too Many Type-Variable Parameters

Overloads differing only in **List<String>** and **List<Integer>** cannot be declared as two separate methods with the same name and parameter count due to **type erasure**: they share the same post-erasure signature. Do not design APIs around the idea of "letting overloads distinguish generic type arguments at runtime". Choose different names or parameter shapes, or unify the functionality into a single type-safe generic method.

## 10. Complete Program: Disambiguating Overloads with Explicit Types

Create the file **GenericOverloadClarityDemo.java**:

~~~java
import java.util.function.Function;
import java.util.function.ToIntFunction;

public class GenericOverloadClarityDemo {

    static String evaluate(
            String input,
            Function<String, Integer> mapper) {
        return "Function: " + mapper.apply(input);
    }

    static String evaluate(
            String input,
            ToIntFunction<String> mapper) {
        return "ToIntFunction: " + mapper.applyAsInt(input);
    }

    static String evaluateInt(
            String input,
            ToIntFunction<String> mapper) {
        return "Named API: " + mapper.applyAsInt(input);
    }

    public static void main(String[] args) {
        Function<String, Integer> boxed = String::length;
        ToIntFunction<String> primitive = String::length;

        System.out.println(evaluate("Java", boxed));
        System.out.println(evaluate("Java", primitive));
        System.out.println(evaluateInt("Java", String::length));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 GenericOverloadClarityDemo.java
java GenericOverloadClarityDemo
~~~

Output:

~~~text
Function: 4
ToIntFunction: 4
Named API: 4
~~~

The two variables **boxed** and **primitive** are a simple way to expose the target type. The **evaluateInt** version shows how a distinct API name makes calling with **String::length** directly much easier to read. In public libraries, choosing clear names and signatures usually yields far greater benefit than saving a few characters in declarations.

## 11. Which Type Parameters Belong on the Class, and Which on the Method?

If an object always operates on one consistent data type throughout its lifecycle, a generic on the **class** is usually appropriate:

~~~java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
~~~

However, a general transformation method whose output type varies per invocation should likely declare its type variable **on the method**:

~~~java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    <R> R map(java.util.function.Function<? super T, ? extends R> f) {
        return f.apply(value);
    }
}
~~~

The two snippets above are **two alternative illustrative versions**; do not declare two `Box` classes simultaneously in the same file. In the second version, **T** belongs to `Box`, while **R** belongs to `map`: each `map` invocation can return a different type.

If you put both `T` and `R` on the class even though `R` only appears in one method, you force users to carry an extra type argument everywhere for no benefit. Conversely, if `T` represents state/policy across the whole object, declaring `T` on the class avoids repetition and clarifies the contract.

## 12. Why Does the Compiler Often Report Hard-to-Read Generic Errors?

When checking an invocation, `javac` does not check just a single `T` assignment. It must combine multiple **constraints** from:

- Types of all arguments.
- Type variables and related upper/lower bounds.
- Subtyping relationships and generic invariance.
- Wildcards, capture conversion, and bounds.
- Functional interface targets for lambdas/method references.
- The result type expected by the context.
- The set of applicable overloads.

When constraints conflict, compiler messages typically describe **which type variables it failed to infer**, rather than explaining in direct business terms. Exact message wording can also vary across `javac` versions, code snippets, and build configurations.

Error example:

~~~java
// List<Number> wrong = new ArrayList<Integer>();
~~~

The issue is not a missing cast, but **invariance**. The compiler does not allow assigning `List<Integer>` directly to `List<Number>`. The proper fix may be **new ArrayList<Number>()**, or changing the receiving signature to a wildcard if only reading `Number` data is needed.

Another example:

~~~java
// ToIntFunction<String> wrong = value -> value.toUpperCase();
~~~

The lambda body returns `String`, while the SAM **applyAsInt(String)** requires `int`. If you want length, use **String::length**; if you want an uppercase string, use **Function<String,String>**. Fix the contract or expression rather than forcing `String` into `int`.

**Practical mindset:** generic type errors are clues pointing to conflicting constraints; do not rush to turn off type checking.

## 13. Procedure for Resolving "cannot infer type-variable(s)"

When hitting a type inference error in a long invocation, proceed in order:

**Step 1: Write out the method signature.** Locate every **T**, **R**, **K**, wildcard, and bound. Distinguish class type variables from method type variables.

**Step 2: Record the actual type of each argument.** For instance, a list is **List<Integer>** rather than just "a list of numbers", and can a callback taking **Number** consume `Integer`?

**Step 3: Record the result's target type.** Is the result assigned to **List<Number>**, **List<String>**, or passed straight into another method? This information can affect poly-expression inference.

**Step 4: Check subtyping and invariance.** **Integer <: Number** holds, whereas **List<Integer> <: List<Number>** does not.

**Step 5: Check the SAM of lambdas/method references.** Do parameter count, parameter types, return type, checked exceptions, and overloads of the referenced method fit?

**Step 6: Split the call into explicitly typed intermediate variables.** This is a diagnostic tool, not always the final edit. If the error moves to a small line, you have isolated the constraint.

**Step 7: Review the API design.** If every user has to add casts or explicit type arguments, the signature may be too strict, too loose, or overloaded confusingly.

**Step 8: Use an explicit type witness only when truly helpful.** Syntax like **SomeClass.<String>method(...)** or **SomeClass::<String>method** can clarify a generic method's type argument. However, a type witness will not make a contract-violating call valid.

### Layer-by-Layer Error-Checking Pattern

Suppose there is a call:

~~~java
List<Integer> result = mapCopy(
    names,
    String::length
);
~~~

If the compiler cannot infer it, try:

~~~java
java.util.function.Function<String, Integer> length =
    String::length;

List<Integer> result = mapCopy(names, length);
~~~

The two snippets are **alternative illustrations**, assuming `names` and `mapCopy` are declared. If the version with an intermediate variable works, that shows specifying the SAM explicitly helps both the compiler and readers. If it still fails, inspect `mapCopy`'s own signature or `names`'s type instead of repeatedly casting at the call site.

## 14. Checked Exceptions, `null`, and Validation: Two Different Error Layers

**Generic type errors** are compiler errors detected from type signatures. A library cannot rewrite every `javac` type error into a custom business message by throwing an exception in the method body, because the compiler cannot run the method body before compilation succeeds.

**Validation errors** are errors detected after the program runs, such as `null`, empty lists, duplicate keys, or invalid data. For these, the API **can** provide accurate messages.

Therefore, a high-quality API should have both:

- **Clear generic signatures** so type errors are blocked at compile time.
- **Concrete data validation** so runtime errors carry messages naming the offending parameter, value, or violated condition.

Example null checks:

~~~java
java.util.Objects.requireNonNull(source, "source must not be null");
java.util.Objects.requireNonNull(mapper, "mapper must not be null");
~~~

These are two illustrative lines inside a method body having the corresponding variables. Another error is an empty list, which can use:

~~~java
if (values.isEmpty()) {
    throw new IllegalArgumentException("values must not be empty");
}
~~~

**Do not throw arbitrary exceptions** just because users "do not understand the compiler": compile-time errors and runtime errors live in two different layers and must be fixed at the right layer.

### Contract Documentation Is Also Part of Usability

When writing public APIs, document clearly:

- Which parameters must not be null?
- Is an empty list valid?
- May the callback return null?
- Is the returned result modifiable?
- Are duplicate keys allowed?
- Is input order preserved?
- Which checked exceptions may be declared?
- When does the API invoke the callback, and can it invoke it multiple times?

These are things the compiler cannot fully infer from a generic signature.

## 15. Complete Program: Clear Generic Signature and Helpful Runtime Errors

Example building a lookup map by key. Callers provide a list of values together with a key-extracting function. If two values produce the same key, the program rejects it rather than silently overwriting.

Create the file **GenericIndexApiDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public class GenericIndexApiDemo {

    static <K, V> Map<K, V> indexBy(
            Iterable<? extends V> items,
            Function<? super V, ? extends K> keyExtractor) {

        Objects.requireNonNull(items, "items must not be null");
        Objects.requireNonNull(
            keyExtractor, "keyExtractor must not be null");

        Map<K, V> result = new LinkedHashMap<>();
        for (V value : items) {
            K key = Objects.requireNonNull(
                keyExtractor.apply(value),
                "keyExtractor must not return null");

            if (result.containsKey(key)) {
                throw new IllegalArgumentException(
                    "Duplicate key: " + key);
            }
            result.put(key, value);
        }
        return Collections.unmodifiableMap(result);
    }

    public static void main(String[] args) {
        Map<String, String> good = indexBy(
            Arrays.asList("a-1", "b-2"),
            value -> value.substring(0, 1));

        System.out.println("Valid: " + good);

        try {
            indexBy(
                Arrays.asList("x-1", "x-2"),
                value -> value.substring(0, 1));
        } catch (IllegalArgumentException ex) {
            System.out.println("Error: " + ex.getMessage());
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 GenericIndexApiDemo.java
java GenericIndexApiDemo
~~~

Output:

~~~text
Valid: {a=a-1, b=b-2}
Error: Duplicate key: x
~~~

Analysis:

1. **V** is the data element type and **K** is the key type. Returning **Map<K,V>** lets callers see the contract clearly.
2. **Iterable<? extends V>** is the data source and **Function<? super V,? extends K>** is the key extractor; the compiler infers `K` and `V` from the list, lambda, and result type.
3. **LinkedHashMap** preserves insertion order so the example output is predictable.
4. For two `"x"` keys, the API throws **IllegalArgumentException("Duplicate key: x")**, clearer than silently returning a map with lost data.
5. **Collections.unmodifiableMap** prevents structural modification of the map through the returned reference. It does not automatically make key/value objects immutable if those objects are inherently mutable.
6. **Objects.requireNonNull** handles invalid input and null `keyExtractor` results. These are runtime checks; they do not replace type checking.

When designing error messages, messages like **"Duplicate key: x"** can be more helpful than generic **"invalid argument"**, while avoiding accidentally printing sensitive data in production exceptions/logs.

## 16. Design Choices That Easily Make an API Hard to Use

| Design pattern | Why it causes confusion | How to improve |
| --- | --- | --- |
| Returning **Object** when output relates to input | Callers must cast | Use **<T> T** or **<T,R> R** appropriately |
| Accepting **raw List** or **raw Function** | Loses type argument checking | Declare full generic types |
| Using **List<T>** for a read-only parameter | Rejects many subtype collections | Consider **List<? extends T>** |
| Using **Collection<T>** for an add-only destination | Can block supertype destinations | Consider **Collection<? super T>** |
| Returning **List<? extends T>** when **List<T>** works | Callers struggle to manipulate results | Return the most concrete type the API guarantees |
| Adding **extends Number** without needing `Number` ops | Restricts for the wrong reason | Drop the bound if the contract is truly general |
| Overloading heavily with similar SAM shapes | Can be ambiguous with lambdas | Use distinct names or explicit target variables |
| Creating many type variables with no real link | Long signatures and cryptic errors | Keep only necessary type variables |
| Using unchecked casts to "fix" inference | Defers errors to runtime | Fix type constraints or the API |
| Skipping null checks on critical inputs | Failures occur deep inside implementation | Validate early with clear messages |
| Leaving duplicate-data behavior unspecified | Can silently lose data | Define clear policy and exceptions |
| Returning unmodifiable collections undocumented | Callers surprised on mutation | Document and name appropriately |
| Confusing **var** with generic target typing | Missing expected element context | Use explicit types when it clarifies inference |

### Do Not Overuse Builders or Factories When a Simple Method Suffices

A builder can make an API with many options easier to call than a long constructor or confusing overloads. However, an operation like **mapCopy(source, mapper)** with just two clear parts usually does not need an extra builder layer. Usability does not mean multiplying intermediate classes.

### Do Not Rely on Type Variable Names for the Compiler to Understand

Renaming `T` to `ElementType` can help human readers, yet does not change Java's generic inference rules. The compiler relies on **positions, subtyping relationships, wildcards, bounds, and target types**, not the semantic meaning of type variable names.

## 17. Writing API Documentation So Users Don't Have to Guess

Good JavaDoc for a generic method should describe **type relationships** along with behavior:

~~~java
/**
 * Creates a result list by applying the mapper to each element.
 *
 * @param <T> readable source element type
 * @param <R> result element type
 * @param source data source, must not be null
 * @param mapper transformation function, must not be null
 * @return a new structurally unmodifiable result list
 * @throws NullPointerException if source or mapper is null
 */
static <T, R> java.util.List<R> mapCopy(
        Iterable<? extends T> source,
        java.util.function.Function<? super T, ? extends R> mapper) {
    java.util.List<R> result = new java.util.ArrayList<>();
    for (T item : java.util.Objects.requireNonNull(source)) {
        result.add(java.util.Objects.requireNonNull(mapper).apply(item));
    }
    return java.util.Collections.unmodifiableList(result);
}
~~~

This is a **documentation and signature illustration**, not a recommended replacement for the `mapCopy` implementation above. In a library, validate `mapper` for null once at the start of the method rather than repeatedly inside the loop; also define behavior when `mapper` returns null.

The phrasing **structurally unmodifiable** is more accurate than saying "all elements are immutable", because an unmodifiable list only blocks mutating the list through its wrapper; it does not deep-copy mutable elements.

Never write JavaDoc that contradicts the implementation. For example, if the API resolves duplicate keys by keeping the last entry, do not document that it always throws `IllegalArgumentException`.

## 18. Testing the Usability of a Generic API

Do not test only that the body runs correctly. Test **how users actually call the API**.

**Positive tests:** verify that intended calls compile and run.

- Pass `List<String>` with **String::length** to receive `List<Integer>`.
- Pass **Function<CharSequence,String>** into an API taking **Function<? super String,? extends String>** when type relationships allow.
- Copy from `List<Integer>` to `List<Number>` via **Collection<? super T>** and **Iterable<? extends T>**.
- Pass generic methods whose type bounds are satisfied, and use the diamond in positions with target types.

**Negative tests:** create examples that intentionally **must not compile**, and verify `javac` reports errors at identifiable call sites. Negative snippets should live in documentation tests or dedicated compile-fail tests, never mixed into runnable production code.

Invalid examples:

~~~java
// List<Number> bad = new ArrayList<Integer>();
// ToIntFunction<String> badFn = text -> text.toUpperCase();
~~~

What matters is **reporting errors at the right layer and close enough to where the user made the mistake**. Exact `javac` message wording can vary across versions; do not write documentation asserting verbatim error strings.

### Tip: Create a Small "Consumer Sample"

Create a test project consuming the public API like a real library, without using internal helpers. Write short calls with **inferred types**, **method references**, **lambdas**, **wildcards**, and **generic return assignments**. If most examples require casts or long explicit type witnesses, revisit the signatures.

Some issues surface only when users add overloads or invoke the API inside a nested context. Testing **mapCopy(source, mapper)** nested inside another method call helps catch APIs that are too hard to infer.

## 19. Java 8 Foundations That Still Matter on Modern JDKs

Knowledge that is not obsolete:

- **Generic invariance** and PECS wildcards.
- **Type parameter bounds** and generic method inference.
- **Lambda/method reference target typing**.
- **Diamond operator** in matching contexts.
- **Type erasure** and overloading limits.
- **Compile-time check rules** versus runtime validation.
- **JavaDoc and API call-site testing** as part of library quality.

Java 10 added **var** for local variable type inference, yet `var` does not remove the target functional interface requirement for lambdas. On newer JDKs, writing **var result = new ArrayList<>()** does not supply a `List<String>` target to infer `String` elements; the initializer's type is inferred from available info and can be `ArrayList<Object>`. When element types matter for readers and inference, declaring **List<String> result = new ArrayList<>()** remains a very strong choice.

Java 9+ and later releases added useful collection APIs such as **List.of(...)** and **List.copyOf(...)** (`copyOf` since Java 10). They do not alter the generic design principles in this lesson; if a project must compile with JDK 8, do not use those APIs in code running on JDK 8. The complete examples here intentionally avoid depending on newer syntax or APIs.

## 20. Practice Questions with Answers

### Exercise 1 — Designing a Mapper

You need a method accepting a list of `T` and a function returning `R`, producing `List<R>`. Callers must be able to use lambdas and method references naturally. State an appropriate signature.

**Answer:** e.g., **static <T,R> List<R> mapCopy(Iterable<? extends T> source, Function<? super T,? extends R> mapper)**. Inside, create a new list, invoke `mapper`, and return `List<R>`. Specify null handling, modifiability, and exception policy clearly.

### Exercise 2 — Why Can't `List<Integer>` Be Assigned to `List<Number>`?

**Answer:** Java generic invariance. If the assignment were allowed, code holding `List<Number>` could add a `Double` into the real `List<Integer>` object. Use `List<Number>` from the start, or wildcards if only reading/writing by role.

### Exercise 3 — Copying Between Super/Subtypes

You have **List<Number> destination** and **List<Integer> source**. Which signature expresses reading `Integer` from source and writing to destination?

**Answer:** **<T> void copyTo(Collection<? super T> destination, Iterable<? extends T> source)**; `T` links both sides and PECS permits valid subtypes/supertypes.

### Exercise 4 — Bound Enabling Comparison

You need a method `greatest(T,T)`. Why not just declare **<T>** and call `a.compareTo(b)`?

**Answer:** an unbounded `T` does not guarantee a `compareTo` method exists. Use a bound like **<T extends Comparable<? super T>>** when the algorithm genuinely needs natural ordering.

### Exercise 5 — Where Is the Lambda Error?

Given **ToIntFunction<String> f = s -> s.toUpperCase()**, should you change the return type or the expression?

**Answer:** decide based on actual requirements. If a `String` result is needed, use **Function<String,String>**. If an `int` is needed, use an `int` computation like **s.length()**. Do not try to force `String` into `int`.

### Exercise 6 — Why Are Overloaded APIs Hard to Use?

Two overloads take **Function<String,Integer>** and **ToIntFunction<String>** and can both match a number-extracting method reference. What is an understandable design?

**Answer:** consider giving the APIs distinct names if semantics differ, or guide callers to declare a variable with an explicit target functional interface. Do not claim every call is ambiguous, since the compiler has its own overload selection rules.

### Exercise 7 — How Do Compile Errors and Runtime Errors Differ?

**Answer:** generic inference errors must be fixed with valid signatures/types at compile time; **IllegalArgumentException** in an implementation occurs only after compiling and running, useful for empty inputs/duplicate keys/nulls rather than fixing compiler messages.

### Exercise 8 — When Is a Type Witness Useful?

**Answer:** when disambiguating a generic method invocation like **Collections.<String>emptyList()** or the corresponding generic method reference, especially when the compiler lacks information. However, without a valid subtyping relationship, a type witness cannot create a conversion that does not exist.

### Exercise 9 — Choosing Generics on Class vs. Method?

**Answer:** types fixed over an object's lifecycle usually belong on the class; types varying per invocation, like `R` in **<R> R map(Function<? super T,? extends R>)**, usually belong on the method.

### Exercise 10 — Is Passing Unit Tests Enough to Test an API?

**Answer:** not enough. For generic APIs, test **compile-time ergonomics**: normal calls compile without casts; invalid calls are properly rejected; examples include lambdas, method references, target typing, wildcards, and overloads reflecting real library usage.

## Summary

Keeping generic APIs caller-friendly does not mean deleting all type parameters, ignoring wildcards, or turning everything into `Object`. On the contrary, a good API **uses types to model data relationships accurately**, giving the compiler enough constraints to infer and catch errors early.

Remember this short workflow:

1. **Identify the true type relationships** among sources, destinations, callbacks, and results.
2. **Declare just enough type parameters and bounds**; apply PECS where producer/consumer roles are clear.
3. **Let target typing do reasonable work**, without obscuring intent behind overloads with nearly identical SAMs.
4. **Return easy-to-use result types**, avoiding raw types, unchecked casts, and unnecessary output wildcards.
5. **Separate compile-time errors from runtime validation**, writing specific business messages for bad data.
6. **Test the caller's experience** with short examples—both valid and intentionally invalid.

If API users frequently have to write casts, run into **cannot infer type-variable(s)**, or cannot tell which overload is chosen, treat that as a signal to revisit the **API signatures and organization**, not merely as a reason to add another trick to get code past the compiler.
