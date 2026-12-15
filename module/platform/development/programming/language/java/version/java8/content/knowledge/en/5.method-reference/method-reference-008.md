# Overloads and Cases Requiring Explicit Target Types in Java Method References

## 1. Objectives and Core Idea

**Method references** (`::`) have been supported since Java 8 and remain widely used in modern Java. When a class has **multiple methods with the same name** (overloads), the compiler must select the exact method represented by an expression like `Integer::parseInt`, `Math::max`, or `MyClass::convert`. That choice typically depends on the **target type** — namely, the functional interface where the method reference is used.

This lesson helps you:

- Distinguish **overloads of the referenced method** from **overloads of the method receiving the lambda/method reference**.
- Explain how **the functional interface and SAM signature** supply parameter counts/types, return types, and exception constraints to resolve a method reference.
- Disambiguate the target type using **explicitly typed variables**, **casts to functional interfaces**, **lambdas with explicit parameter types**, or **type witnesses** when generic methods need explicit type arguments.
- Diagnose `ambiguous`, `incompatible types`, and `invalid method reference` errors without "trial-and-error guessing."
- Keep code compatible with the required Java baseline while using syntax and APIs still valid in current JDKs.

**Most important principle:** `SomeType::method` **does not inherently carry a fixed functional interface**. A method reference is a context-checked expression (*poly expression*). The target type must be known before determining the matching method.

## 2. What Do the Target Type and SAM Signature Determine?

A method reference is assigned, passed as an argument, or cast to a **functional interface**. A functional interface has a single abstract method contract — **SAM** (*single abstract method*). The SAM signature tells the compiler what the "needed function" accepts and returns.

Example:

~~~java
import java.util.function.Function;
import java.util.function.BiFunction;

Function<String, Integer> decimal = Integer::parseInt;
BiFunction<String, Integer, Integer> radix = Integer::parseInt;
~~~

`Integer` has the overloads:

~~~java
// Illustrative API signatures, not your own code:
static int parseInt(String value);
static int parseInt(String value, int radix);
~~~

With `Function<String,Integer>`, SAM `Integer apply(String)` matches the **one-parameter** overload. With `BiFunction<String,Integer,Integer>`, SAM `Integer apply(String,Integer)` matches the **two-parameter** overload, where the second `Integer` is unboxed to `int` and the `int` result is boxed to `Integer`.

~~~java
int a = decimal.apply("42");     // 42
int b = radix.apply("ff", 16);    // 255
~~~

This is not the compiler "guessing whether the second parameter fits" at runtime. Overload selection is checked **at compile time**, based on the target type and Java's overload resolution rules.

### Not Every Context Provides a Target Type

The following two lines **do not compile**:

~~~java
// Invalid: Object is not a functional interface.
// Object f = Integer::parseInt;

// Invalid: the type of a variable declared with var must be inferred
// from the expression, yet a method reference needs a target type first.
// var f = Integer::parseInt;
~~~

Correct form:

~~~java
Function<String, Integer> f = Integer::parseInt;
~~~

If you need to use `var` for a local variable in Java 10+, you can specify the type via a cast right at the expression:

~~~java
var f = (Function<String, Integer>) Integer::parseInt;
~~~

However, declaring `Function<String,Integer> f` directly is usually **easier to read**. `var` for local variables started in Java 10; method references themselves have existed since Java 8. There is no need to use `var` just to shorten code.

## 3. Overloads of the Referenced Method: A Simple Example

A class may define:

~~~java
static String label(String value) {
    return "text:" + value;
}

static String label(Integer value) {
    return "number:" + value;
}
~~~

Same name `label`, two different signatures. Assuming the class is named `LabelService`, these expressions with clear target types are valid:

~~~java
Function<String, String> textLabel = LabelService::label;
Function<Integer, String> numberLabel = LabelService::label;
~~~

The compiler resolves `LabelService::label` first to `label(String)` and second to `label(Integer)`. Both return `String`, yet **the different SAM parameter types** select the right overload.

Adding a new overload to a class can alter or make resolution of existing calls ambiguous in some contexts. That is why compiling and testing when modifying overloaded APIs is necessary, especially when callers use method references.

### Resolution Does Not Rely Solely on Name or Return Type

When analyzing:

~~~java
Function<String, String> textLabel = LabelService::label;
~~~

Ask in order:

1. What is the target functional interface? `Function<String,String>`.
2. What is the SAM after substituting generics? `String apply(String)`.
3. Which `label` methods in `LabelService` are accessible?
4. Which overload is compatible with the parameter count and types?
5. Are the return type, checked exceptions, generics/boxing, and other rules satisfied?

You **cannot** distinguish two overloads in the same class **solely by return type** if their parameter lists are identical; Java does not allow declaring two methods differing only in return type. Yet when checking whether **a selected method** is compatible with the SAM, return type remains an important check.

## 4. Overloads of the Method *Receiving* the Functional Interface: Two Levels of Selection

This is the most confusing situation. Consider an API with two overloads **accepting different functional interfaces**:

~~~java
@FunctionalInterface
interface TextRenderer {
    String render(String value);
}

@FunctionalInterface
interface NumberRenderer {
    String render(Integer value);
}

static void report(TextRenderer renderer) {
    System.out.println(renderer.render("Java"));
}

static void report(NumberRenderer renderer) {
    System.out.println(renderer.render(7));
}
~~~

Suppose the class also has:

~~~java
static String label(String value) {
    return "text:" + value;
}

static String label(Integer value) {
    return "number:" + value;
}
~~~

The call:

~~~java
// Invalid: the report(...) call can fit both
// report(TextRenderer) and report(NumberRenderer).
// report(MyClass::label);
~~~

The issue is not just choosing `label(String)` versus `label(Integer)`. First, the compiler must choose **`report(TextRenderer)` or `report(NumberRenderer)`**. Both are candidates, and neither is inherently more specific than the other. Because `MyClass::label` is overloaded, it **does not yet have a single determinate target**; the compiler cannot use it to pick an arbitrary `report` overload.

This is the difference between the two cases:

| Case | What needs resolution | Which approach works? |
| --- | --- | --- |
| `Function<String,String> f = MyClass::label` | Overload of `label` | Target type `Function<String,String>` is already clear |
| `report(MyClass::label)` with two distinct `report` methods | Overloads of `report` **and** `label` | Specify the target functional interface for the argument |
| `someList.stream().map(MyClass::label)` | Overload of `label` in `map` context | Uses element type and target type; if still ambiguous, specify type explicitly |
| `var f = MyClass::label` | No target functional interface yet | Declare/cast to a concrete functional interface |

Note: not **every** overloaded call with a lambda or method reference is ambiguous. Java has rules for picking a more specific method; only in cases like the one above do candidates remain indistinguishable. Full rules are specified in JLS §15.12.2 and §15.13.

## 5. Solution 1: Declare an Explicitly Typed Variable

This is usually the **clearest and most maintainable** approach:

~~~java
TextRenderer textRenderer = MyClass::label;
NumberRenderer numberRenderer = MyClass::label;

report(textRenderer);
report(numberRenderer);
~~~

In the first assignment, `TextRenderer` constrains the SAM parameter to `String`; in the second, `NumberRenderer` constrains it to `Integer`. Then `report(textRenderer)` and `report(numberRenderer)` have **exact argument types** for overload resolution to work.

Advantages of an intermediate variable:

- The target type is visible at the declaration and can be given a meaningful business name.
- Easy to debug, set breakpoints at the SAM call site, and split long expressions.
- Avoids cluttering multiple call sites with hard-to-read casts.
- Preserves static type safety; there is no "unchecked cast" or runtime dynamic dispatch trick.

This form works well when a method reference is reused or when an API has multiple overloads accepting callbacks.

## 6. Solution 2: Cast Directly to the Functional Interface

In an invocation context, a cast can provide a **concrete target type for the method reference**:

~~~java
report((TextRenderer) MyClass::label);
report((NumberRenderer) MyClass::label);
~~~

This is also valid in calls taking standard functional interfaces:

~~~java
static void run(java.util.function.Function<String, Integer> parser) {
    System.out.println(parser.apply("123"));
}

run((java.util.function.Function<String, Integer>)
        Integer::parseInt);
~~~

Once a clear target type exists, the compiler knows which SAM the method reference must match.

**A cast here is not an unsafe runtime value conversion trick.** It is a **casting context** helping the compiler establish the target functional interface for the method reference. Casting to a functional interface with an incompatible signature still produces a **compile error**.

Example:

~~~java
// Invalid because Integer.parseInt(String) returns int/Integer, not
// a String matching Function<String,String>.
// Function<String, String> wrong =
//         (Function<String, String>) Integer::parseInt;
~~~

**Cast only when needed.** If `report` is not overloaded or the target type is already clear, an extra cast clutters the expression without increasing safety.

## 7. Solution 3: Lambda with Explicit Parameter Types

Another option is writing an explicit lambda instead of a method reference:

~~~java
report((String value) -> label(value));
report((Integer value) -> label(value));
~~~

Declaring `(String value)` lets the compiler see a function descriptor compatible with `TextRenderer` and incompatible with `NumberRenderer`, and vice versa for `(Integer value)`. Inside the lambda, `label(value)` also has a concrete parameter type to select the overload.

This approach is especially helpful when you:

- Need to **normalize**, **validate**, or **transform parameters** before calling the method.
- Want to **catch exceptions** or add explicit conditional handling.
- Want to highlight how the overload is selected without creating an intermediate variable.

Example:

~~~java
java.util.function.Function<String, Integer> trimmedParser =
        (String text) -> Integer.parseInt(text.strip());
~~~

The line above is **not equivalent** to `Integer::parseInt` for all inputs: for `" 42 "`, `strip` removes whitespace before parsing. `String.strip()` is from Java 11; when targeting Java 8, choose an appropriate API and whitespace contract. Never replace a lambda doing extra work with a method reference while assuming behavior stays unchanged.

**Not every overload ambiguity is solved by writing parameter types.** A lambda might still fit multiple overloads taking SAMs of matching shape; in that case, a typed variable or cast to a specific interface is usually clearer and more reliable.

## 8. Standalone Java 17+ Example: Ambiguity Errors and Three Ways to Clarify the Target

Save the program as **`MethodReferenceOverloadDemo.java`**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntBinaryOperator;
import java.util.function.IntFunction;
import java.util.function.LongBinaryOperator;

public class MethodReferenceOverloadDemo {

    @FunctionalInterface
    interface TextRenderer {
        String render(String value);
    }

    @FunctionalInterface
    interface NumberRenderer {
        String render(Integer value);
    }

    static String label(String value) {
        return "text:" + value;
    }

    static String label(Integer value) {
        return "number:" + value;
    }

    static void report(TextRenderer renderer) {
        System.out.println("text-target=" + renderer.render("Java"));
    }

    static void report(NumberRenderer renderer) {
        System.out.println("number-target=" + renderer.render(7));
    }

    static <T> T echo(T value) {
        return value;
    }

    public static void main(String[] args) {
        // Target type selects the overload of label.
        Function<String, String> text =
                MethodReferenceOverloadDemo::label;
        Function<Integer, String> number =
                MethodReferenceOverloadDemo::label;

        System.out.println("text=" + text.apply("Java"));
        System.out.println("number=" + number.apply(7));

        // Approach 1: explicitly typed functional interface variables.
        TextRenderer textRenderer =
                MethodReferenceOverloadDemo::label;
        NumberRenderer numberRenderer =
                MethodReferenceOverloadDemo::label;

        report(textRenderer);
        report(numberRenderer);

        // Approach 2: cast at the overload call site.
        report((TextRenderer) MethodReferenceOverloadDemo::label);
        report((NumberRenderer) MethodReferenceOverloadDemo::label);

        // Approach 3: lambda with explicit parameter types.
        report((String value) -> label(value));
        report((Integer value) -> label(value));

        // Same name parseInt, two overloads with different parameter counts.
        Function<String, Integer> decimal = Integer::parseInt;
        BiFunction<String, Integer, Integer> radix = Integer::parseInt;

        System.out.println("decimal=" + decimal.apply("42"));
        System.out.println("radix=" + radix.apply("ff", 16));

        // Same name max, different primitive target types.
        IntBinaryOperator intMax = Math::max;
        LongBinaryOperator longMax = Math::max;
        System.out.println("int-max=" + intMax.applyAsInt(4, 9));
        System.out.println("long-max=" + longMax.applyAsLong(5L, 3L));

        // Generic method with explicit type witness.
        Function<String, String> same =
                MethodReferenceOverloadDemo::<String>echo;
        System.out.println("echo=" + same.apply("ok"));

        // Instance method reference: receiver is the first parameter.
        BiFunction<String, Integer, String> substring =
                String::substring;
        System.out.println("substring=" +
                substring.apply("lambda", 2));

        // Instance method reference with a pre-bound receiver.
        IntFunction<String> suffix = "reference"::substring;
        System.out.println("suffix=" + suffix.apply(3));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 MethodReferenceOverloadDemo.java
java MethodReferenceOverloadDemo
~~~

**Exact stdout:**

~~~text
text=text:Java
number=number:7
text-target=text:Java
number-target=number:7
text-target=text:Java
number-target=number:7
text-target=text:Java
number-target=number:7
decimal=42
radix=255
int-max=9
long-max=5
echo=ok
substring=mbda
suffix=erence
~~~

The program uses core syntax and APIs available since Java 8. Choosing JDK 17+ provides a modern learning/compilation environment; deploying new applications on an outdated Java 8 runtime is not recommended.

### Invalid Lines — Do *Not* Put Into the Runnable Program

The following snippets are **intentional compile-error illustrations**:

~~~java
// 1) Missing target type:
// var f = MethodReferenceOverloadDemo::label;

// 2) Object has no SAM:
// Object f = MethodReferenceOverloadDemo::label;

// 3) Both report overloads can accept a matching label form:
// report(MethodReferenceOverloadDemo::label);

// 4) No label(Object) overload exists, since Object cannot automatically
// turn into String/Integer in parameter position:
// Function<Object, String> impossible =
//         MethodReferenceOverloadDemo::label;
~~~

You do not need to memorize exact `javac` message wording across versions. Read **which candidates the compiler considers applicable**, then specify the target type at the usage site.

## 9. Overloads by Parameter Count and Types

The table illustrates how the compiler selects overloads:

| Method reference | Target type | Overload used |
| --- | --- | --- |
| `Integer::parseInt` | `Function<String,Integer>` | `parseInt(String)` |
| `Integer::parseInt` | `BiFunction<String,Integer,Integer>` | `parseInt(String,int)` |
| `Math::max` | `IntBinaryOperator` | `max(int,int)` |
| `Math::max` | `LongBinaryOperator` | `max(long,long)` |
| `Math::max` | `DoubleBinaryOperator` | `max(double,double)` |
| `String::substring` | `BiFunction<String,Integer,String>` | Instance `substring(int)`, with `String` taken from first parameter |
| `"abc"::substring` | `IntFunction<String>` | Instance `substring(int)` on fixed receiver `"abc"` |

Key points to remember:

- **Parameter count** can eliminate certain overloads.
- **SAM parameter types** help identify applicable overloads, including valid type conversions.
- **Return type** must be compatible with the SAM after a method is selected; do not treat return type as an unlimited inference mechanism for arbitrary overloading.
- For `TypeName::instanceMethod`, the compiler can treat **the first SAM parameter as the receiver**. So do not see `String::substring` and assume it is static.
- **Having the same parameter count** does not necessarily fail; Java has rules for finding the *most specific* overload. Conversely, **different parameter counts** are an obvious differentiator, though not the entire algorithm.

## 10. Distinguishing Two Kinds of Overloads When Investigating Errors

### A. Overloads *Inside the Referenced Class*

~~~java
Function<String, Integer> parser = Integer::parseInt;
BiFunction<String, Integer, Integer> parserWithRadix =
        Integer::parseInt;
~~~

Both **compile** because the target types are clear, even though `parseInt` is an overloaded name. Usual solution: declare the exact `Function` or `BiFunction`.

### B. Overloads *of the Calling Method*

~~~java
// Assume the same scope has:
// void handle(TextRenderer r);
// void handle(NumberRenderer r);

// Can be ambiguous, since the two handle overloads have no subtype relation.
// handle(MyClass::label);

// Disambiguate:
// handle((TextRenderer) MyClass::label);
~~~

Usual solution: cast the reference argument, use a typed variable, or write a lambda with explicit parameter types. If an API you own has multiple overloads accepting unrelated SAMs and callers frequently hit ambiguity, consider **giving the methods distinct names** like `handleText` / `handleNumber`. An easy-to-use API is worth more than clever but unpredictable overloads.

### C. Overloads at Both Levels

In `report(MethodReferenceOverloadDemo::label)`, both `report` and `label` are overloaded. This is where extracting a typed variable clearly expresses intent:

~~~java
TextRenderer forText =
        MethodReferenceOverloadDemo::label;

report(forText);
~~~

The compiler no longer has to resolve **two interdependent selection levels** inside a single expression.

## 11. Exact vs. Inexact Method References: Why Are Some Errors Confusing?

Per the Java Language Specification, there is a distinction between an **exact method reference** and an **inexact method reference**:

- A reference having **a single target method determined independently of the target function type** under specific spec conditions can be *exact*.
- A reference with **multiple overloads of the same name**, a generic method without fixed type arguments, varargs, or certain other factors is usually *inexact*.
- In an overloaded method call, an **inexact method reference may not be used to test applicability of the receiving overload** in early phases. The compiler needs to determine the target type first before fully analyzing the reference.

That is the deeper cause behind the example:

~~~java
// report(...) overloaded for TextRenderer and NumberRenderer.
// label(...) overloaded for String and Integer.
// report(MethodReferenceOverloadDemo::label); // ambiguous
~~~

**Do not use the exact/inexact distinction as a trick to guess outcomes.** The practical rules remain JLS §15.12.2.2 (pertinent to applicability), §15.12.2.5 (most specific), and §15.13.1 (compile-time declaration of a method reference). In application code, adding an explicit target type is almost always better than relying on obscure corners of overload resolution.

### Explicit Lambdas Sometimes Provide More Information

Example:

~~~java
report((String value) -> label(value));
~~~

The `String` parameter is written explicitly, which eliminates the `NumberRenderer` target whose parameter is `Integer`. By contrast, an **untyped** lambda `value -> label(value)` may still leave the compiler facing two structurally identical target types. Explicit typing or casting should be chosen based on **actual SAM signatures**, not guesswork.

## 12. Generic Method References and Type Witnesses

A method reference to a **generic method** typically infers type parameters from the target type:

~~~java
static <T> T echo(T value) {
    return value;
}

// Assume code is inside class MyClass.
Function<String, String> a = MyClass::echo;
Function<Integer, Integer> b = MyClass::echo;
~~~

If you want to specify type arguments explicitly, Java supports a **type witness after `::`**:

~~~java
Function<String, String> explicit =
        MyClass::<String>echo;
~~~

Notice the syntactic order: **`MyClass::<String>echo`**, not `MyClass<String>::echo`, for a generic static method on a non-generic class.

A standard library example:

~~~java
java.util.function.Supplier<java.util.List<String>> strings =
        java.util.Collections::<String>emptyList;
~~~

`Collections.emptyList()` is a longstanding generic static factory that remains in modern Java. The compiler can also infer `String` from `Supplier<List<String>>` if you write `Collections::emptyList`.

**A type witness is not equivalent to casting the functional interface.**

| Technique | What does it clarify? |
| --- | --- |
| `Function<String,String> f = MyClass::echo` | Target functional interface and SAM |
| `MyClass::<String>echo` | Type parameter `T` of the generic method |
| `(Function<String,String>) MyClass::echo` | Target functional interface in a casting context |
| `(String x) -> MyClass.echo(x)` | Lambda parameter type and inner invocation |

A type witness helps certain inference problems, yet **does not automatically cure all overload ambiguities at the callback-receiving method level**. If the call still has multiple overloads accepting unrelated SAMs, you still need to clarify the **target type**.

## 13. Constructor References Can Also Be Overloaded

A constructor reference like `ArrayList<String>::new` uses `new` instead of a method name, yet **constructors can be overloaded**:

~~~java
java.util.function.Supplier<java.util.ArrayList<String>> empty =
        java.util.ArrayList<String>::new;

java.util.function.IntFunction<java.util.ArrayList<String>> sized =
        java.util.ArrayList<String>::new;
~~~

- `Supplier<ArrayList<String>>` has SAM `ArrayList<String> get()`, matching the no-argument constructor.
- `IntFunction<ArrayList<String>>` has SAM `ArrayList<String> apply(int size)`, matching the constructor taking an `int` capacity.

~~~java
java.util.ArrayList<String> a = empty.get();
java.util.ArrayList<String> b = sized.apply(10);
~~~

Both create empty modifiable lists; `sized.apply(10)` only sets the **initial internal capacity** rather than creating a list of 10 elements. Therefore both `a.size()` and `b.size()` equal `0`.

Target typing helps pick the right constructor here too, though the main focus of this lesson remains **overloaded methods** and cases requiring explicit target interfaces.

## 14. Checked Exceptions, Boxing, and Return Compatibility

A reference is valid only when the selected method's contract is compatible with the **SAM**:

### Boxing/Unboxing

~~~java
java.util.function.BinaryOperator<Integer> boxedSum =
        Integer::sum;

java.util.function.IntBinaryOperator primitiveSum =
        Integer::sum;
~~~

`Integer.sum(int,int)` takes and returns `int`; with `BinaryOperator<Integer>` the compiler applies appropriate unboxing/boxing. With `IntBinaryOperator`, the SAM parameters and result are all `int`. The two functional interfaces differ in boxing overhead despite calling the same operation.

### Checked Exceptions

Suppose:

~~~java
static String readFile(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.readString(path);
}
~~~

`Files.readString(Path)` is from Java 11. The following assignment is **invalid**:

~~~java
// Function.apply does not declare IOException.
// Function<java.nio.file.Path, String> reader = MyClass::readFile;
~~~

Solution when a contract genuinely needs to allow checked exceptions:

~~~java
@FunctionalInterface
interface ThrowingReader {
    String read(java.nio.file.Path path) throws java.io.IOException;
}

// Valid if MyClass has readFile as above:
ThrowingReader reader = MyClass::readFile;
~~~

These are **illustrative snippets**, not a standalone file. `::` does not catch exceptions on its own. Distinguish *incompatible checked exception* errors from *ambiguous overload* errors, because their fixes differ.

### Return Types

`Function<String,Integer> f = Integer::parseInt` is valid (boxing). Conversely:

~~~java
// Invalid: SAM expects String, parseInt returns int.
// Function<String, String> bad = Integer::parseInt;
~~~

Do not try runtime casts to turn `int` into `String`. Write an explicit conversion if business logic requires one:

~~~java
Function<String, String> canonical =
        s -> Integer.toString(Integer.parseInt(s));
~~~

The compiler selects the `Integer.parseInt` overload via the `String` type of `s`; then the result is converted to a string. This is **new logic**, not a pure static method reference.

## 15. Method References with Overloaded Instance Methods

Static methods are not the only ones overloaded. `String.substring` has both `substring(int)` and `substring(int,int)`, while `String::substring` is an **unbound instance method reference**.

Example:

~~~java
java.util.function.BiFunction<String, Integer, String> oneIndex =
        String::substring;

// oneIndex.apply("lambda", 2) -> "mbda"
~~~

The SAM's first `String` parameter serves as the **receiver**, and the second `Integer` parameter acts as `beginIndex` after unboxing. To reference the two-index form, Java has no built-in `TriFunction` in `java.util.function`, though you can declare your own functional interface:

~~~java
@FunctionalInterface
interface Substring3 {
    String slice(String source, int begin, int end);
}

Substring3 range = String::substring;
// range.slice("lambda", 1, 4) -> "amb"
~~~

This is **illustrative code** placed in a suitable class/method. A three-parameter SAM corresponds to the receiver `source` plus the two parameters of `substring(int,int)`.

With a **pre-bound receiver**:

~~~java
java.util.function.IntFunction<String> suffix =
        "reference"::substring;

// suffix.apply(3) -> "erence"
~~~

Here `IntFunction<String>` takes one `int` parameter; the fixed receiver is `"reference"`. When an instance method is overloaded, **the target type still matters**, yet parameter counting must account for **whether the receiver is already provided or not**.

## 16. Designing APIs to Reduce Ambiguity

When you own an API, do not rely solely on callers "knowing how to cast." Several design choices make APIs easier to use:

- Choose descriptive names reflecting responsibilities, such as `renderText` and `renderNumber`, instead of overloading `report` with two unrelated SAMs.
- Use a single functional interface with clear generics when sharing a genuine contract, rather than creating multiple overloads differing only in callback type name.
- Avoid combining "overloaded method accepting functional interface" + "overloaded referenced method" if most callers will use `::`.
- When providing factory methods taking lambdas, document the exact target functional interface and behavioral constraints in Javadoc.
- Run compile tests on common usage patterns when adding new overloads; adding an overload can break *source compatibility* even while all old methods remain intact.

Conversely, if you are only a **consumer** of an external API, the clearest fix is usually **declaring a typed variable** or **casting directly at the ambiguous site**. Do not alter third-party APIs just to hide a compiler error cleanly solved via typing.

## 17. Workflow for Diagnosing `javac` Errors

When encountering `reference to ... is ambiguous` or `invalid method reference`, walk through this checklist:

1. **Pinpoint the exact failing line**: is the overloaded method the **referenced** method or the **called** method?
2. **List candidate overloads** in the relevant class, including parameter counts/types, modifiers, generics, and accessibility.
3. **Identify the target type** at the method reference site. If it is `var` or `Object`, replace it with a concrete functional interface first.
4. **Inspect the SAM signature** after substituting generics; for `TypeName::instanceMethod`, remember an initial receiver parameter may be needed.
5. **Verify result/throws/boxing** and conversions actually allowed by Java.
6. **If the callback-accepting method is overloaded**, declare a typed variable `MyInterface f = Type::method` and pass `f`.
7. If needed, write a cast `(MyInterface) Type::method` or a lambda with explicit parameter types.
8. For generic methods, consider `Type::<ConcreteType>method` when the compiler does not infer what you expect.
9. **Compile against the project's actual `--release` level**, rather than relying on an API present only on newer JDKs.
10. **Test behavior** after fixing the compile error; a cast that compiles an overload yet **selects the wrong business semantics** is still a bug.

**Do not "fix" errors using raw types**, stripping all generics, or adding casts to `Object`. Those changes discard type checking and do not solve the lack of a target type.

## 18. Self-Check Exercises

**Exercise 1.** Given `Integer::parseInt`, write two declarations: one using `Function<String,Integer>` and one using `BiFunction<String,Integer,Integer>`. Predict the results for `"100"` and for `("100", 2)`.

**Exercise 2.** Given two overloads `label(String)`/`label(Integer)`, explain why:

~~~java
Function<String, String> f = MyClass::label;
Function<Integer, String> g = MyClass::label;
~~~

can be valid, yet `report(MyClass::label)` can be ambiguous if `report` also has two overloads accepting `TextRenderer` and `NumberRenderer`.

**Exercise 3.** Fix the ambiguous call in **three ways**: a typed variable, a cast to `TextRenderer`, and a lambda `(String x) -> label(x)`. Compare readability.

**Exercise 4.** Why does `var f = Math::max;` fail to compile? Write alternatives using `IntBinaryOperator` and `LongBinaryOperator`, and explain which overload is selected.

**Exercise 5.** Write `Function<String,String> f = MyClass::<String>echo;` when `echo` is a generic method. Does a type witness resolve every overload ambiguity of a method accepting a callback?

**Exercise 6.** For `String::substring`, write `BiFunction<String,Integer,String>` and a custom functional interface for the two-index version. Explain the role of the receiver.

**Exercise 7.** If a method reference to a static method throws `IOException`, why can it not be assigned directly to `Function<Path,String>`? Design a matching SAM with `throws IOException`.

**Exercise 8.** If `ArrayList<String>::new` is assigned to `IntFunction<ArrayList<String>>`, what does the `int` parameter correspond to? How many elements does the new list have when calling `apply(10)`?

## 19. Summary

- Method references **depend on a target type**. Overloads of the referenced method are usually selected based on **the functional interface's SAM**.
- When **the callback-receiving method itself is overloaded**, ambiguity can arise; the compiler cannot always infer both levels of selection simultaneously.
- Safe ways to disambiguate include **explicitly typed functional interface variables**, **casts to a functional interface**, **lambdas with explicit parameter types**, and **type witnesses** when supplying type arguments to generic methods.
- Rules for **most specific, exact/inexact method references, boxing, checked exceptions, instance receivers, and generics** explain why seemingly similar examples compile differently.
- **Not every overload is ambiguous**; nor does converting every method reference to a lambda preserve identical behavior in all contexts. The final choice must be right in *both types and business logic*.
- These mechanisms date from Java 8 and remain in use in current Java. Read the specification and Javadoc for your target JDK rather than applying outdated assumptions.

## 20. Official References

1. Java Language Specification (Java SE 26), **§15.13 Method Reference Expressions**, §15.13.1 and §15.13.2: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.13
2. Java Language Specification (Java SE 26), **§15.12.2 Method Invocation — Overload Resolution**, including §15.12.2.2 and §15.12.2.5: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.12.2
3. Java Language Specification (Java SE 26), **§18.5 Type Inference**: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-18.html
4. Java SE 17 API, **Integer.parseInt**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Integer.html
5. Java SE 17 API, **Math.max**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html
6. Java SE 17 API, **java.util.function**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html
7. Java SE 17 API, **ArrayList**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ArrayList.html

To troubleshoot errors in real code, start with the **functional interface that needs to receive the behavior**; from there determine the SAM signature and explicitly specify the target type where needed. This approach remains effective across modern Java versions.