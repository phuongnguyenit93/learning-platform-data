# Poly Expressions and Generic Constraints in Java Type Inference

## Learning Objectives

In Java, the compiler cannot always determine the type of an expression just by looking at the expression itself. With a **poly expression**, the expression's type can depend on the **target type** of the context in which it is used. Since Java 8, this characteristic has been especially important for lambdas, method references, generic method invocations, the conditional operator, and the diamond syntax **<>**.

At the same time, Java must infer **generic type parameters** so that constraints from arguments, expected results, and **extends / wildcard** declarations are all satisfied. The two mechanisms are tightly coupled: the target type can contribute additional constraints to generic inference; conversely, solving generic constraints can determine the type of a nested lambda or method reference.

After this lesson, you will:

- Distinguish **standalone expressions** from **poly expressions** in common contexts.
- Know how to find the target type in assignments, method invocations, return statements, and casts.
- Understand the role of type parameter **T**, **upper bound** constraints, subtyping relationships, wildcards, and generic method type inference.
- Explain why lambdas/method references require a functional interface, and why an expression may be valid in one context yet invalid in another.
- Use **Collections.emptyList()**, **new ArrayList<>()**, **Comparator.comparingInt(...)**, and modern generic APIs in a type-correct manner.
- Recognize **invariance** errors, type bound errors, ambiguous overload errors, and fixes that do not require raw types or unsafe casts.

The foundational rules below still apply in modern Java. The complete example programs use Java 8-compatible APIs and compile on JDK 8 and later, including JDK 17+.

## 1. Poly Expressions: Types Come from Context

Consider:

~~~java
java.util.function.Function<String, Integer> length = String::length;
~~~

On the left side of the equals sign is the type **Function<String,Integer>**. Thanks to this type, Java knows the method reference **String::length** needs to implement the abstract method **Integer apply(String)**. The `String` argument becomes the receiver calling **length()**, and the primitive `int` result is boxed into `Integer`.

If you simply write:

~~~java
// Object value = String::length; // Invalid.
~~~

then **Object is not a functional interface**, so it does not provide enough of a functional contract to serve as a target type. A method reference itself **is not a Function object that independently has its own type**.

A **poly expression** is an expression checked in a **context that expects a type**; its type can depend on the target type in that context. Conversely, a **standalone expression** has a type determined by its own rules, without taking its return type from the left-hand side of an assignment in the way a poly expression does.

Example:

~~~java
int number = 42;
~~~

The literal **42** has type `int` according to literal rules. It does not become a poly expression merely because there is an assignment around it.

On the other hand:

~~~java
java.util.List<String> empty =
    java.util.Collections.emptyList();
~~~

is an important example of a **generic method invocation** in a poly context: the method **Collections.<T>emptyList()** returns **List<T>**, and **List<String>** on the left contributes to inferring `T` as `String`.

**Not every method invocation or constructor invocation is a poly expression.** The language has specific conditions on context, invocation form, return type, diamond usage, and available type information. Use the typical categories in this lesson to reason; do not force the assumption that "every expression on the right-hand side of `=` is a poly expression".

## 2. Common Contexts That Supply a Target Type

The most useful locations:

| Context | Example | Useful target type |
| --- | --- | --- |
| Declaration/assignment | **Function<String,Integer> f = String::length;** | Function<String,Integer> |
| Passing arguments | **words.sort(Comparator.comparingInt(String::length));** | API parameter type, solved together with inference |
| Returning from a method | **return () -> "ok";** in a method returning Supplier<String> | Supplier<String> |
| Casting | **(Runnable) () -> work()** | Runnable |
| Reference conditional operator | **List<String> x = flag ? Collections.emptyList() : names;** | List<String> for matching branches |
| Generic instantiation with diamond | **List<String> x = new ArrayList<>();** | List<String> contributes to inferring element `String` |

The two examples in the table calling **work()**, **words**, **flag**, and **names** are **illustrative snippets**, needing appropriate declarations to run.

### Assignment Context

~~~java
java.util.function.Supplier<String> produce = () -> "Ready";
java.util.function.Predicate<String> nonEmpty = s -> !s.isEmpty();
~~~

These are two illustrative lines inside a method. The target type dictates how many parameters the lambda takes, what their types are, and that the result must be compatible with **get()** or **test(String)**.

### Invocation Context

~~~java
java.util.List<String> names = java.util.Arrays.asList("An", "Binh");
names.removeIf(name -> name.length() < 3);
~~~

**Collection.removeIf(Predicate<? super E>)** supplies the target type for the lambda. With a `String` list, Java infers parameter `name` to be compatible with `String` and requires a `boolean` result. The call above removes `"An"` and keeps `"Binh"`.

### Return Context

~~~java
static java.util.function.Supplier<String> messageFactory() {
    return () -> "Hello";
}
~~~

This is an **illustrative method** that must be placed inside a class. The return type of `messageFactory` supplies the target type for the lambda in the `return` statement.

### Cast Context

~~~java
java.util.function.IntUnaryOperator twice =
    (java.util.function.IntUnaryOperator) x -> x * 2;
~~~

This is an illustrative snippet. An explicit cast can be used to clarify intent in complex target typing/overload situations. Usually, declaring a variable with a clear type is easier to read than scattering many casts.

## 3. Lambdas and Method References Are Poly Expressions

With lambdas:

~~~java
java.util.function.Function<String, Integer> a =
    text -> text.length();

java.util.function.ToIntFunction<String> b =
    text -> text.length();
~~~

The same body syntax **text -> text.length()**, yet:

- **a.apply("Java")** returns an **Integer** per the `Function<String,Integer>` contract; the `int` result from `length()` is boxed as appropriate.
- **b.applyAsInt("Java")** returns a primitive **int** per the `ToIntFunction<String>` contract.

With method references:

~~~java
java.util.function.Function<String, Integer> a = String::length;
java.util.function.ToIntFunction<String> b = String::length;
~~~

Similarly, the target type determines the SAM signature to match. A method reference does not carry a standalone "`String -> int` function type" that can be assigned to any `Object` type.

### Lambda Parameters Are Inferred from the SAM

~~~java
java.util.Comparator<String> byLength =
    (left, right) -> Integer.compare(left.length(), right.length());
~~~

The SAM of `Comparator<String>` is **int compare(String,String)**. Hence `left` and `right` are both understood as `String`, and Java checks the `int` result. If this lambda were assigned to **Predicate<String>**, it would fail on parameter count and result type, not because of variable names.

You can write the parameter types explicitly:

~~~java
java.util.Comparator<String> byLength =
    (String left, String right) ->
        Integer.compare(left.length(), right.length());
~~~

The two versions are independent illustrative snippets (do not declare variables with the same name in the same block). Java does not allow explicitly typing one parameter while leaving another parameter implicitly inferred in a traditional typed lambda.

### Why Can't Lambdas Be Inferred from `"var"`?

Since Java 10, **var** infers a local variable's type from its initializer. However, a lambda lacks an independent target type sufficient to write:

~~~java
// var action = x -> x; // Invalid: missing target type.
~~~

Declare a functional interface instead:

~~~java
java.util.function.UnaryOperator<String> action = x -> x;
~~~

**Java 11+** allows using **var** in lambda parameter declarations under parameter-list consistency rules, such as **(var x) -> x** when an appropriate target type is already present. That does **not** remove the functional interface requirement in the lambda's context. If a project must compile with JDK 8, do not use either of these `var` syntaxes.

## 4. Generic Type Parameters and Constraints

Look at a generic method:

~~~java
static <T> T choose(T first, T second) {
    return first;
}
~~~

This is an **illustrative method** that must be placed inside a class. **T** is a **type variable** declared by the method. At each call, the compiler must find a type assignment for `T` so that both the arguments and the contextual result type are valid together.

Example:

~~~java
String selected = choose("A", "B");
~~~

Both arguments are `String`, and the target type is `String`. In this situation, `T` can be inferred as `String`.

However, when the arguments have different types:

~~~java
Object chosen = choose("A", 5);
~~~

the compiler can find a common type satisfying the constraints, such as a supertype or an intersection of matching types; **you should not assert that it always picks `Object`** for every pair. In Java, inference can involve least upper bounds and intersection types. In practice, let the IDE/`javac` verify the exact inferred type in complex cases.

### Constraints from Inputs and Outputs

With:

~~~java
static <T> java.util.List<T> single(T element) {
    return java.util.Collections.singletonList(element);
}
~~~

The call:

~~~java
java.util.List<Number> numbers = single(7);
~~~

**7** is an `int` literal boxed to `Integer` when entering the generic method; the **List<Number>** context contributes a constraint on `T`, so Java can infer a suitable `T` (`Number`) making the assignment valid. This does not mean the `numbers` variable directly stores primitive `Number` values; the element `7` is stored as an `Integer` object compatible with `Number`.

If you remove the target type and place the call in a different context, inference can differ. Therefore, when analyzing a generic method invocation, inspect **both the arguments and where the result is used**.

## 5. A Complete Example of Poly Expressions

Create the file **PolyTargetTypingDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.function.Function;

public class PolyTargetTypingDemo {

    static <T> T same(T value) {
        return value;
    }

    static <T> List<T> single(T value) {
        return Collections.singletonList(value);
    }

    public static void main(String[] args) {
        List<String> empty = Collections.emptyList();

        List<String> items = new ArrayList<>();
        items.add("Java");

        Function<String, Integer> length = String::length;

        List<Number> numbers = single(9);

        String selected = true ? same("A") : same("B");

        List<String> branch = false
            ? Collections.emptyList()
            : Collections.singletonList("X");

        System.out.println("empty: " + empty);
        System.out.println("items: " + items);
        System.out.println("length: " + length.apply("Java"));
        System.out.println("numbers: " + numbers);
        System.out.println("selected: " + selected);
        System.out.println("branch: " + branch);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 PolyTargetTypingDemo.java
java PolyTargetTypingDemo
~~~

Output:

~~~text
empty: []
items: [Java]
length: 4
numbers: [9]
selected: A
branch: [X]
~~~

Analysis:

1. **Collections.emptyList()** is a generic method; the **List<String>** context contributes to inferring `T`.
2. **new ArrayList<>()** uses the diamond. When created in an assignment context, information from the target type helps infer the `String` type argument.
3. **String::length** is applied to `Function<String,Integer>`; the corresponding parameter and result types are determined via the SAM.
4. **single(9)** works with **List<Number>**, even though the argument is boxed from `int` to `Integer`. The compiler solves constraints on `T` so both input and output fit.
5. Conditional operator branches returning references can use the target type; for **branch**, the target is `List<String>`, and both generic branches produce `String` lists.
6. The target type does not make the program switch branches at runtime: **true/false** decides the concrete runtime value; type inference is a compile-time check.

**Distinguish three things:** expression type inference, runtime branch selection, and method dispatch are not the same mechanism.

## 6. Three Common Kinds of Constraints in Generic Inference

You do not need to memorize the entire algorithm in the Java Language Specification to read application code, but you must understand three categories of questions:

**(1) Equality or compatibility:** a type variable is used in positions requiring the same type or a compatible convertible type. For instance, **List<T>** needs to fit **List<String>**, which usually constrains `T` tightly because generic classes are invariant in their type parameter.

**(2) Subtyping:** if a position requires `Number` and the value is `Integer`, the relationship **Integer <: Number** makes the value valid. However, **List<Integer> is not a subtype of List<Number>**; generic invariance and wildcards must be considered separately.

**(3) Type bounds:** a declaration **<T extends Number>** requires `T` to be `Number` or a suitable subtype. Any inference must also satisfy this bound.

The compiler forms constraints from argument types, formal parameter types, nested expressions, and the target type, and then solves them according to language rules. When a lambda/method reference is nested inside a generic invocation, inference can defer analyzing part of the expression until certain type variables are sufficiently determined.

**Do not picture the compiler as just running a simple assignment `T = type of first argument`.** It may have to combine information from multiple arguments, bounds, wildcards, and the output context.

## 7. Upper Bounds: `<T extends ...>` Does Not Mean Only That Exact Type

A method finding the larger value can be declared as:

~~~java
static <T extends Comparable<? super T>> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
~~~

This is an **illustrative method** that must be placed inside a class. The constraint **T extends Comparable<? super T>** requires `T` to be comparable to `T` via an appropriate `Comparable`, including cases where `Comparable` is declared for a supertype.

Example:

~~~java
String value = larger("cat", "dog"); // "dog"
~~~

`String` satisfies the comparison constraint; the compiler can infer an appropriate `T`. A type you create that does not implement the corresponding `Comparable` contract **does not become valid just by having a method with the same name**.

### Multiple Type Bounds

Java allows multiple bounds such as:

~~~java
static <T extends Number & Comparable<T>> int compareAndCount(
        T first, T second) {
    return first.compareTo(second);
}
~~~

This is an **illustrative method**. `T` must be a subtype of `Number` and implement the corresponding `Comparable<T>`. The order in a multiple-bound declaration matters: if there is a **class** bound, it must appear first; interfaces may follow.

Primitive types cannot be used directly as generic type arguments: **List<int>** is invalid; use **List<Integer>** or primitive-specialized APIs. Boxing can participate in inference, but it does not change the rule that generics only accept reference types.

## 8. Generic Invariance: `List<Integer>` Is Not `List<Number>`

A very common mistake:

~~~java
// List<Number> values = new ArrayList<Integer>(); // Compile error.
~~~

Even though `Integer` is a subtype of `Number`, that relationship **does not automatically lift** to `List<Integer> <: List<Number>`. If Java allowed that, you could add a `Double` into a list originally created to hold `Integer`, breaking element typing.

The right approach depends on intent:

- Need a list that holds multiple `Number` subtypes and allows adding them: create **List<Number>** from the start.
- Need to **read numbers** from a list of `Number` or a `Number` subtype: consider **List<? extends Number>**.
- Need a destination that **accepts `Integer` to add**: consider **List<? super Integer>**.

Illustrative example:

~~~java
List<Integer> integers = java.util.Arrays.asList(2, 4);
List<? extends Number> readable = integers;
Number first = readable.get(0); // 2
~~~

**readable** can reference a `List<Integer>`; you cannot arbitrarily call **readable.add(3)** because an `extends` wildcard does not specify the exact element type permitted for addition (aside from `null` under applicable rules). This only solves reading/consuming data, without changing the list's underlying type.

For a consumer:

~~~java
List<Number> numbers = new java.util.ArrayList<>();
List<? super Integer> destination = numbers;
destination.add(5);
~~~

You can add `Integer` because the target is guaranteed to accept `Integer`. However, when retrieving an element from **destination.get(0)**, the type known for certain from the `super` wildcard declaration is only **Object**, not `Integer` by default.

An easy rule to remember: **PECS — Producer Extends, Consumer Super**. If a collection is a source producing values of type `T`, usually use **? extends T**; if it is a destination receiving `T` values, usually use **? super T**. This is an API design heuristic, not a substitute for checking all operations that must be performed.

## 9. Combining Wildcards and Generic Methods

A safe copy API can be written as:

~~~java
static <T> void appendAll(
        java.util.List<? super T> destination,
        java.util.List<? extends T> source) {
    for (T value : source) {
        destination.add(value);
    }
}
~~~

This snippet must be placed in a class. **source** is a producer of `T` values so it uses `extends`, while **destination** is a consumer of `T` so it uses `super`.

Usage:

~~~java
java.util.List<Integer> integers =
    java.util.Arrays.asList(2, 4, 6);

java.util.List<Number> numbers =
    new java.util.ArrayList<>();

appendAll(numbers, integers);
~~~

The compiler can infer an appropriate `T` and check both positions. **There is no need to cast `List<Integer>` to `List<Number>`**, nor should you use a raw `List` just to bypass invariance errors.

### Capture Conversion — Something Worth Knowing

With the **?** wildcard, the compiler can create a temporary type variable called a **capture** to infer and check relationships among elements inside generic operations. This is a compile-time mechanism, not a new object created at runtime.

Sometimes an operation on **List<?>** fails because the element type is not yet named. A **generic helper method** can let the compiler name that capture with a type variable to perform the operation safely. However, with `List<?>` you still cannot arbitrarily add an `Object` value of unknown type.

In real code, before using an unsafe cast to fix a capture error, consider whether a method taking **List<? extends T>**, **List<? super T>**, or an explicit type parameter `T` expresses the contract more accurately.

## 10. Complete Program: Bounds, Wildcards, and Method References

Create the file **GenericConstraintsDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

public class GenericConstraintsDemo {

    static <T extends Comparable<? super T>> T larger(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    static <T> void appendAll(
            List<? super T> target,
            List<? extends T> source) {
        for (T value : source) {
            target.add(value);
        }
    }

    static <T, R> List<R> mapCopy(
            List<? extends T> source,
            Function<? super T, ? extends R> mapper) {

        List<R> result = new ArrayList<>();
        for (T element : source) {
            result.add(mapper.apply(element));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> integers = Arrays.asList(2, 4, 6);
        List<Number> numbers = new ArrayList<>();

        appendAll(numbers, integers);

        List<String> words = Arrays.asList("Java", "API");
        List<Integer> lengths = mapCopy(words, String::length);

        String largerWord = larger("alpha", "zeta");

        System.out.println("numbers: " + numbers);
        System.out.println("lengths: " + lengths);
        System.out.println("larger: " + largerWord);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 GenericConstraintsDemo.java
java GenericConstraintsDemo
~~~

Output:

~~~text
numbers: [2, 4, 6]
lengths: [4, 3]
larger: zeta
~~~

Analysis:

1. **appendAll(numbers, integers)** constrains `T` via **List<? super T>** and **List<? extends T>**. Java chooses a suitable `T` to receive `Integer` values in a `List<Number>`.
2. **mapCopy(words, String::length)** combines generic inference with target typing of the method reference. The source type is `String`, the result type `R` is `Integer`; **String.length()** returns `int` and is boxed appropriately.
3. **larger("alpha","zeta")** infers a type meeting the **Comparable** condition, then compares via `String.compareTo`.
4. **new ArrayList<>()** inside **mapCopy** uses the diamond and information from the **List<R> result** variable to infer the element type.
5. All of these type decisions occur at compile time; at runtime, the lists are populated via ordinary loops and printed in insertion order.

### When Is a Method Accepting Wildcards More Flexible?

Compare:

~~~java
static <T> void strictCopy(List<T> out, List<T> in) { /* ... */ }
~~~

with:

~~~java
static <T> void flexibleCopy(
    List<? super T> out, List<? extends T> in) { /* ... */ }
~~~

These are **illustrative declarations**, not standalone programs; they require importing `List` and placing inside a class. **strictCopy** requires the exact same type argument `T` for both lists, so it does not directly accept a **List<Number>** / **List<Integer>** pair as you might wish. **flexibleCopy** clearly models "read `T` from source, write `T` to destination" and accepts safe subtype/supertype cases.

Do not overuse wildcards indiscriminately: when both positions must have the **exact same type**, a `List<T>` constraint may better express the design intent.

## 11. Generic Method Invocation Receiving Information from Target Type

Look at the standard method:

~~~java
static <T> List<T> emptyList()
~~~

This is an **abbreviated signature** of the standard method **Collections.emptyList()**, not a complete runnable line of Java. `T` is usually inferred from context:

~~~java
List<String> words = Collections.emptyList();
List<Integer> numbers = Collections.emptyList();
~~~

These two lines are illustrative snippets requiring imports for `List` and `Collections`. It is not that `Collections` has two separate overloads for `String`/`Integer`; the same generic method is specialized at compile time according to the **target type**.

You can pass an explicit type argument:

~~~java
List<String> words = Collections.<String>emptyList();
~~~

The syntax **Collections.<String>emptyList()** is an *explicit type witness*. In a method reference, the corresponding syntax is **Collections::<String>emptyList**; do not mix up the positions of the dot and double colon.

### Inference Does Not Always Come from the Left-Hand Side

When a generic method is nested inside another call, the compiler can obtain constraints from the formal parameter type of the outer API:

~~~java
static void acceptStrings(List<String> values) { /* ... */ }

acceptStrings(Collections.emptyList());
~~~

This is an illustrative snippet. The target type of the argument `acceptStrings` expects is `List<String>`, which helps infer `T` for `emptyList`.

Do not split the expression into an **Object** variable if you still want to keep generic type information to pass onward:

~~~java
Object unknown = Collections.emptyList();
// acceptStrings(unknown); // Invalid: Object is not List<String>.
~~~

You can create a variable with **List<String>** from the start to keep the type contract explicit.

## 12. Constraints When Inferring Lambdas in Generic Methods

Consider the method:

~~~java
static <T, R> List<R> transform(
        List<T> input,
        java.util.function.Function<? super T, ? extends R> mapper) {
    List<R> result = new java.util.ArrayList<>();
    for (T item : input) {
        result.add(mapper.apply(item));
    }
    return result;
}
~~~

This is an illustrative method that must be placed in a class, with `List` imported. When calling:

~~~java
List<Integer> lengths = transform(
    java.util.Arrays.asList("One", "Two"),
    word -> word.length()
);
~~~

The compiler needs to infer **T** and **R**. The source is `List<String>`, so `T` fits `String`. The mapper is expected to act as a `Function` from `String` to a compatible result type; **word** is understood as `String`. The lambda body returns `int`, and the result can be boxed to `Integer` for `R` per the **List<Integer>** context.

**Important point:** do not ask Java to first infer the type of **word -> word.length()** as a free-standing lambda. A lambda's type only makes sense inside a **functional interface target**, and that target itself can contain inference variables supplied by the generic method. The compiler solves this constraint system **jointly**, not purely sequentially.

### Lambda Suitability Also Depends on the Return Type

Example:

~~~java
java.util.function.Predicate<String> valid =
    text -> !text.isEmpty();
~~~

The SAM requires `boolean`. If you change the left-hand side to `Function<String,Integer>`, the same lambda does not fit because **boolean** does not automatically convert to `Integer`. Allowing generic inference in Java does not mean type checking becomes loose.

When an expression body is a value-returning call and the SAM returns `void`, Java has **statement expression** rules allowing the value to be discarded in suitable cases; do not generalize that every value-returning expression can serve as a `Runnable` body.

## 13. Wildcards and Method Reference Constraints

A **method reference** also needs a matching target type:

~~~java
Function<String, Integer> size = String::length;
java.util.function.ToIntFunction<String> primitiveSize =
    String::length;
~~~

The same `String.length()` method is mapped to two different SAMs. This mechanism lets Java accept method references inside generic APIs:

~~~java
List<Integer> sizes = transform(
    java.util.Arrays.asList("Java", "API"),
    String::length
);
~~~

Illustrative example requiring the definition of `transform` from earlier. The compiler jointly evaluates the generic types of `transform` and how the method reference matches `Function<? super T,? extends R>`.

In some cases, an **overloaded method reference** lacks sufficient information for inference if the target type is not yet tightly constrained, leading to `ambiguous` or `cannot infer type-variable(s)` errors. Using an explicit lambda or declaring an intermediate target variable often helps introduce clearer constraints.

### Referencing a Generic Method

Suppose there is:

~~~java
static <T> T normalize(T value) {
    return value;
}
~~~

The signature above illustrates a generic method. If passed to **Function<String,String>** or **Function<Integer,Integer>** via a method reference on its owning class, the compiler can specialize `T` according to the target type. Similarly, **Collections::emptyList** can serve as **Supplier<List<String>>** because `Supplier` expects `List<String>` and `emptyList` takes no parameters.

That does not mean every generic method fits every SAM: if the declaration has **<T extends Number>**, needing a `String` input will fail the type bound.

## 14. Type Inference and Overloading: Why Disambiguation Is Sometimes Needed

An overloaded method can accept two different functional interfaces:

~~~java
static String inspect(Function<String, Integer> f) { /* ... */ }
static String inspect(java.util.function.ToIntFunction<String> f) {
    /* ... */
}
~~~

These are **sketch declarations**, not two independently runnable methods: each method needs to return an actual `String`. When a method reference like **String::length** can match multiple functional interfaces, a direct call can become confusing or ambiguous under overload resolution rules.

The safe approach is to specify an explicit target type:

~~~java
Function<String, Integer> boxed = String::length;
java.util.function.ToIntFunction<String> primitive = String::length;

inspect(boxed);
inspect(primitive);
~~~

Overload selection now relies on the **declared type of the variable**, rather than guessing from the body of `String.length()`. Where conciseness is needed, an exact cast can also clarify the overload:

~~~java
inspect((java.util.function.ToIntFunction<String>) String::length);
~~~

**Note:** having multiple overloads accepting functional interfaces does not mean the compiler always reports ambiguity. Java has specific rules on applicability, specificity, and how lambda/method reference results are used. Let `javac`/the IDE check real cases; the goal here is to **provide clear types when needed**.

## 15. Runnable Program: Selecting Overloads Using Target Types

Create the file **TargetOverloadDemo.java**:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.ToIntFunction;

public class TargetOverloadDemo {

    static String inspect(Function<String, Integer> function) {
        return "Function: " + function.apply("Java");
    }

    static String inspect(ToIntFunction<String> function) {
        return "ToIntFunction: " + function.applyAsInt("Java");
    }

    static boolean hasText(String text) {
        return text != null && !text.isEmpty();
    }

    public static void main(String[] args) {
        Function<String, Integer> boxed = String::length;
        ToIntFunction<String> primitive = String::length;

        Predicate<String> nonEmpty = TargetOverloadDemo::hasText;

        System.out.println(inspect(boxed));
        System.out.println(inspect(primitive));
        System.out.println("nonEmpty: " + nonEmpty.test("Java"));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 TargetOverloadDemo.java
java TargetOverloadDemo
~~~

Output:

~~~text
Function: 4
ToIntFunction: 4
nonEmpty: true
~~~

Both overloads use `String::length`, but each intermediate variable already has a definite functional interface type. With **Function<String,Integer>**, the `int` result is boxed; with **ToIntFunction<String>**, the result is `int`. **Predicate<String>** requires `boolean`, matching the boolean-returning method **hasText(String)**.

In large systems, overusing overloads that differ only by functional interface can make call sites harder to read; designing meaningful API names is also a way to prevent inference issues.

## 16. Conditional Expressions and Diamond in Java 8

### Ternary Conditional Operator

In an appropriate context, a **reference conditional expression** can receive a target type, and its branches are checked for compatibility with that type:

~~~java
List<String> selected =
    flag ? Collections.emptyList()
         : Collections.singletonList("ready");
~~~

This is an illustrative snippet assuming a `boolean flag` variable. The target type `List<String>` enables the generic methods in both branches to be interpreted with the expected element type.

Do not apply this rule blindly to every conditional operator: **numeric conditional expressions** and **boolean conditional expressions** have their own typing rules; **reference conditionals** are the group that can be poly expressions in appropriate contexts.

### Diamond Operator

~~~java
List<String> records = new ArrayList<>();
~~~

The compiler uses context to infer the type argument for `ArrayList`. There is no need to repeat **new ArrayList<String>()**, though that does not mean generic types are lost at compile time.

Avoid:

~~~java
// List<String> broken = new ArrayList<Integer>(); // Invalid.
~~~

**new ArrayList<Integer>()** already has an explicit `Integer` type argument; the target type `List<String>` has no authority to turn `Integer` into `String`. Only the diamond **<>** lets the compiler infer type arguments from context under the applicable rules.

### Difference from Java 10+ Local-Variable Type Inference

On newer JDKs, **var list = new ArrayList<String>()** infers the variable's type from its initializer. **var list = new ArrayList<>()** lacks a **List<String>** target on the left to infer element `String`; the element type can become `Object` based on available constraints.

This is a key difference between:
- **Local-variable `var` type inference**: the variable receives the type inferred from the initializer.
- **Target typing of poly expressions**: the expression can use type information required from its context.

Do not use `var` merely to shorten every generic declaration if omitting the target type makes the code less clear.

## 17. Complete Program: Generic Method References and Nested Calls

Create the file **GenericPipelineDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Supplier;

public class GenericPipelineDemo {

    static <T> T first(T left, T right) {
        return left;
    }

    static <T> List<T> pair(T left, T right) {
        return Arrays.asList(left, right);
    }

    static <T extends CharSequence> int measuredLength(T text) {
        return text.length();
    }

    public static void main(String[] args) {
        BiFunction<String, String, List<String>> pairMaker =
            GenericPipelineDemo::pair;

        BiFunction<String, String, String> firstMaker =
            GenericPipelineDemo::first;

        Function<String, Integer> length =
            GenericPipelineDemo::measuredLength;

        Supplier<List<String>> emptyMaker =
            Collections::<String>emptyList;

        System.out.println("pair: " + pairMaker.apply("L", "R"));
        System.out.println("first: " + firstMaker.apply("L", "R"));
        System.out.println("length: " + length.apply("Java"));
        System.out.println("empty: " + emptyMaker.get());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 GenericPipelineDemo.java
java GenericPipelineDemo
~~~

Output:

~~~text
pair: [L, R]
first: L
length: 4
empty: []
~~~

Analysis:

1. **pair(T,T)** is a generic method; the target type `BiFunction<String,String,List<String>>` constrains both inputs to `String` and the output to `List<String>`.
2. **first(T,T)** is used with `BiFunction<String,String,String>`; the compiler infers an appropriate `T`.
3. **measuredLength(T extends CharSequence)** accepts `String` because `String` implements `CharSequence`; the `int` result is boxed for `Function<String,Integer>`.
4. **Collections::<String>emptyList** uses an explicit type witness, showing how to specify the type argument directly inside a method reference. **<String>** can be omitted when the compiler has enough information from `Supplier<List<String>>`.
5. Each method reference is an expression checked at compile time against its target type; the actual methods are only called when **apply** or **get** is invoked.

## 18. Common Compile Errors and How to Find Their Causes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| **incompatible types: Object is not a functional interface** | Lambda/method reference has no functional target type | Declare a concrete `FunctionalInterface` |
| **cannot infer type-variable(s)** | Generic constraints from arguments/result/bounds conflict or lack information | Inspect the whole call, add variable types or a type witness |
| **bad return type in lambda expression** | Lambda body returns a type incompatible with the SAM | Read the target interface's SAM and fix the result |
| **no suitable method found** | No overload satisfies the parameters and constraints | Check signature, argument types, and bounds |
| **reference to method is ambiguous** | Multiple overloads of the referenced method apply and the compiler cannot choose | Use an explicit lambda or specify the target type |
| **reference to overloaded API is ambiguous** | Multiple overloads taking functional interfaces are viable | Extract a variable with an explicit type or cast properly |
| **List<Integer> cannot be converted to List<Number>** | Generic invariance; element type does not automatically widen | Use `List<Number>` or an appropriate wildcard |
| **capture of ?** | Wildcard type is not specific enough for the operation | Consider a generic helper or `extends`/`super` bounds |
| **type argument not within bounds** | Chosen type does not satisfy `extends`/`Comparable`... | Choose a type meeting bounds or adjust the contract |
| **bad operand types** inside lambda | Wrong parameter type inferred or invalid operation used | Check the SAM and actual types |
| **variable might not have been initialized** | Definite assignment rules are independent of generic inference | Initialize validly along control flow |
| **local variables referenced from a lambda expression must be final or effectively final** | Local variable captured by lambda was reassigned | Avoid reassigning captured variables; do not "work around" with hard-to-control mutable state |

### How to Read Compiler Messages Effectively

When `javac` reports an inference error, trace in order:

1. **Which method is being called?** Is it generic? What are its type variables?
2. **What are the types of the actual arguments?** Are there lambdas, method references, conditionals, or nested generic calls?
3. **Do the formal parameters have wildcards/bounds?** Where must types match `T` exactly, and where are super/subtypes accepted?
4. **What is the target type?** Is the result assigned to a variable, returned from a method, or passed to another API?
5. **Which overloads are being considered?** Are there two very similar functional interfaces?
6. **Can you clarify with a precisely typed intermediate variable?** This is usually better than raw types or unchecked casts.

**Caution:** adding a cast can make the program compile while losing type safety and causing **ClassCastException** at runtime. Prefer a proper generic model, and do not use **@SuppressWarnings("unchecked")** to hide errors unless safety is proven.

## 19. Type Inference Does Not Automatically Create Runtime Generics

Java generics are primarily checked at compile time and use **type erasure** at runtime. When writing **List<String>**, the `String` element type is critical for type checking, yet the JVM does not retain all type arguments in a way that allows checking **instanceof List<String>** at runtime.

Example:

~~~java
List<String> names = new ArrayList<>();
// if (names instanceof List<String>) { } // Invalid.
~~~

The `instanceof` line is commented out because Java does not allow checking parameterized type arguments that way. You can check **instanceof List<?>**, which only confirms the structure is a `List`, not that every element is a `String`.

**Poly expressions are also a compile-time typing matter**, meaning the compiler does not generate swarms of special wrapper objects at runtime just to maintain target types. Actual boxing may occur at certain points, but not uniformly everywhere.

### Type Safety and Runtime Casts

The compiler can insert appropriate casts after erasure when needed, but if **raw types** or unchecked casts are used, breaking type safety may only surface as errors at execution time. Therefore, the best inference troubleshooting technique is declaring clear constraints and target types, not turning off type checks.

## 20. General API Design Principles

**Use wildcards in the right places:** if an API only reads `T` from a source, consider **? extends T**; if it only writes `T` to a destination, consider **? super T**. Do not complicate APIs with extra type variables unless they express a useful relationship.

**Use type parameters when positions must be linked together:** a data-transforming method should link input `T` to output `R`; a copy helper should link source and destination through `T`. An overly broad signature using `Object` can lose type safety and force call sites to cast.

**Specify concrete functional interface targets:** when an API accepts a lambda, the parameter type should accurately describe argument count and result type: `Function`, `Predicate`, `Supplier`, `Consumer`, `Comparator`, or a custom interface if the contract is specialized.

**Avoid complex overloads based solely on lambdas:** if overloads accept very similar SAMs, the compiler may hit ambiguity and readers also struggle to guess which is chosen. Consider distinct method names or a clearer builder API.

**Do not overuse type witnesses and casts:** most modern generic calls can infer properly; add explicit annotations only to improve readability or solve cases where inference is insufficient.

**Keep generic contracts true to semantics:** **<T extends Comparable<? super T>>** states that comparison can be done on a compatible type; **<T extends Number>** states `T` belongs to the `Number` family; **List<? extends T>** states the source produces values readable as `T`. These are distinct promises and should not be swapped merely to get code to compile.

## 21. Knowledge-Check Exercises

**Exercise 1 — Poly or standalone?** Between **int x = 10** and **Function<String,Integer> f = String::length**, which one depends on a target functional interface? Answer: **String::length**; the literal `10` has type `int` by its standalone rule.

**Exercise 2 — Generic return context.** Why is **List<String> xs = Collections.emptyList()** valid? Answer: `Collections.emptyList` is a generic method returning `List<T>`, and the target type `List<String>` contributes to inferring `T = String`.

**Exercise 3 — Invariance.** Why is **List<Number> nums = new ArrayList<Integer>()** invalid even though `Integer extends Number`? Answer: `List<Integer>` is not a subtype of `List<Number>`; if that assignment were allowed, a `Double` could be added to a list that only holds `Integer`.

**Exercise 4 — Wildcards.** If you need to copy `Integer` elements from `List<Integer>` into `List<Number>`, how should the source/destination parameters be written? Answer: **List<? extends T> source**, **List<? super T> destination** with type variable `T` linked appropriately.

**Exercise 5 — Bounds.** With **<T extends Comparable<? super T>> T larger(T a,T b)**, what must type `T` satisfy? Answer: `T` must be comparable with `T` through an appropriate `Comparable`; not every `Object` qualifies.

**Exercise 6 — Lambdas in generic methods.** With **List<Integer> lengths = transform(words, s -> s.length())**, what information determines that `s` is `String` and the result is `Integer`? Answer: the `List<String>` element type of `words`, the signature `Function<? super T,? extends R>`, and the target type `List<Integer>` all participate in inference.

**Exercise 7 — Overloading.** Why is declaring **Function<String,Integer> f = String::length** and then calling an overload **inspect(f)** usually clearer than passing the method reference directly? Answer: the variable already has an explicit target type, so overload selection is consistent with the declared functional contract.

**Exercise 8 — Diamond with `var`.** On newer JDKs, does **var xs = new ArrayList<>()** automatically know `xs` is `ArrayList<String>`? Answer: there is no `String` constraint from the left-hand side; do not rely on `var` to recover a target type that was never written.

**Exercise 9 — Generic method references.** What does **Supplier<List<String>> s = Collections::<String>emptyList** do? Answer: the type witness `<String>` specifies the type parameter of the referenced generic method, matching the `List<String>` result required by `Supplier`.

**Exercise 10 — Handling compiler errors.** If `javac` reports **cannot infer type-variable(s)**, where should you start? Answer: examine the generic signature, bounds/wildcards, actual types of all arguments, and the target type; declare a precisely typed intermediate variable to clarify before considering raw types/casts.

## Summary

**Poly expressions** receive type information from a **target context**, which is especially important for lambdas, method references, generic invocations, and the diamond in cases allowed by Java. **Generic type inference** gathers constraints from parameters, expected return values, subtyping relationships, wildcards, and type bounds to find valid types for type variables.

When reading Java code with tricky type inference, ask four questions: **(1) What is the target type? (2) Which type variables need to be inferred? (3) What constraints come from inputs, outputs, and bounds? (4) Which SAM must the lambda or method reference match?**

Answering those four questions will help you understand modern Java APIs, avoid raw types, use wildcards in their proper roles, and resolve compile-time errors systematically.
