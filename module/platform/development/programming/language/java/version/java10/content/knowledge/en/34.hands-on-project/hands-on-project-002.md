# Testing var with Diamond, Generics, and Overloaded Methods — Java 10+ Hands-on Project

## 1. Objectives and Real-World Scenario

Java 10 added **local-variable type inference**, allowing local variables to be declared with `var` (JEP 286). This feature reduces type repetition, but it can change the generic type inferred by the compiler if you simultaneously replace the **left-hand type** with `var` and the **right-hand type arguments** with the diamond `<>`.

Consider two declarations that look quite similar:

```java
List<String> names = new ArrayList<>();
var names2 = new ArrayList<>();
```

In Java, their types are **not equivalent**:

- `names` has static type `List<String>`.
- `names2` has static type `ArrayList<Object>` in this example.

If the following overloads exist:

```java
static String classify(List<String> values) { return "List<String>"; }
static String classify(Object value) { return "Object"; }
```

then `classify(names)` and `classify(names2)` can invoke **two different methods**, even though both point to an `ArrayList` object at runtime.

**This is the central issue:** `var` is **compile-time static type inference**, not dynamic typing; diamond and generic method inference depend on context; overload resolution also uses static types. A "syntax-shortening" refactor can change which overload is selected **without any compile error**.

After this lesson, you will be able to:

1. Correctly infer the type of `var` in cases with and without generic type information.
2. Understand how the diamond `<>` differs from raw types and from generic method inference.
3. Understand **target typing** in `List<String> names = new ArrayList<>();` and why it disappears when writing `var names = new ArrayList<>();`.
4. Recognize that `ArrayList<Object>` cannot be passed to `List<String>`.
5. Test overload calls with `List<String>` or `Object` parameters.
6. Test `int`, `long`, `Integer`, and reference-type overloads.
7. Use generic methods `Collections.emptyList()`, `List.of()`, type witnesses, and custom generic methods.
8. Distinguish generic erasure errors, overload ambiguity, and insufficiently typed initializers.
9. Compile/run a **Java 10** program on a modern JDK and match stdout.
10. Write regression tests to guard against risks when refactoring code to use `var`.

The content focuses on **mechanisms that still apply on modern JDKs** and does not recommend raw types, unchecked casts, or legacy compiler configurations.

## 2. `var`: Type Fixed at the Declaration Site

**JEP 286 — Local-Variable Type Inference** allows the compiler to use the type of the initializer expression to determine the static type of a local variable.

```java
var integer = 1;                 // int
var bigger = 1L;                 // long
var text = "java";               // String
var boxed = Integer.valueOf(1);  // Integer
var values = new int[] {1, 2};  // int[]
```

Once the compiler finishes inference, the program is type-checked as if an explicit declaration of the inferred type were present.

```java
var value = "hello"; // String
value = "world";     // valid
// value = 42;       // error: cannot assign int to String
```

**The compiler does not look at later statements using the variable to change the already-inferred type.**

### Not Dynamic Typing

Two variables can reference an object whose runtime class is `String` while having different static types:

```java
var narrow = "hello";          // String
var broad = (Object) "hello";  // Object
```

When overloads `print(String)` and `print(Object)` exist, a call with `narrow` chooses the method taking `String`, while a call with `broad` chooses the method taking `Object`. The fact that `broad`'s object is actually a `String` **does not make the compiler change the selected overload**.

### Remaining Limitations

- Use `var` for local variables **with a suitable initializer**; it can be used in `for`/enhanced-`for`/try-with-resources where the grammar permits.
- Do not use `var` as a field type or method return type.
- Do not use `var x;` without an initializer.
- `var x = null;` has no valid inferred type.
- `var f = () -> 42;` is invalid if the lambda lacks a functional-interface target.
- `var` is a contextually reserved type name, not an "any type" declaration.

**Version distinction:** JDK 11 added the `(var x) -> ...` syntax for **lambda parameters** (JEP 323). It **does not** make `var f = () -> ...` valid in Java 10 or newer Java versions.

## 3. Diamond `<>` and Target Typing

The diamond operator appears in generic constructor expressions:

```java
List<String> names = new ArrayList<>();
Map<String, Integer> counts = new HashMap<>();
```

When the left-hand side has an explicit type, the compiler has a **target type**. For the first declaration, the target type `List<String>` provides the information needed to infer the generic argument `E` of `ArrayList<E>` as `String`.

**Note:** the diamond `<>` **is not a raw type**. `new ArrayList<>()` participates in generic inference and preserves type safety. `new ArrayList()` omits generic arguments, creates a **raw type**, and can cause unchecked warnings; it is not recommended in new code.

### When Replacing Both Sides with `var` + Diamond

```java
var items = new ArrayList<>();
```

Here there is no longer a target type stating `E=String`, and the constructor has no arguments constraining `E`. The typical result in this case is:

```java
ArrayList<Object> items = new ArrayList<>();
```

Therefore:

```java
items.add("java");
items.add(42);
```

are both valid. **Do not assume the variable becomes `ArrayList<String>` just because the first `add` is a `String`.**

Conversely:

```java
var names = new ArrayList<String>();
```

yields static type `ArrayList<String>` because the right-hand side provides the generic argument.

### Choosing Syntax That Matches Intent

| Syntax | Static type | Remarks |
| --- | --- | --- |
| `List<String> a = new ArrayList<>();` | `List<String>` | Clear element type and interface abstraction |
| `ArrayList<String> a = new ArrayList<>();` | `ArrayList<String>` | Clear element type and implementation |
| `var a = new ArrayList<String>();` | `ArrayList<String>` | Shortens left-hand side without losing `String` |
| `var a = new ArrayList<>();` | `ArrayList<Object>` | Often unintended when `List<String>` is needed |
| `var a = new ArrayList<>(List.of("java"));` | `ArrayList<String>` | Constructor argument provides type evidence |

**When programming to an interface**, keeping `List<String> a = new ArrayList<>();` often makes more sense, because the static type of `var a = new ArrayList<String>();` is the concrete implementation `ArrayList<String>`.

## 4. Constructor Arguments Can Aid Inference

The case:

```java
var names = new ArrayList<>(List.of("java"));
```

differs from `var names = new ArrayList<>()`. `List.of("java")` creates a `List<String>` thanks to its `String` argument. `ArrayList`'s constructor accepts `Collection<? extends E>`, giving the compiler a constraint to infer `E=String`.

In the test compiled with `javac --release 10`, the variable `names` can be passed to a method expecting `List<String>`.

**Do not generalize a single formula to every generic constructor.** The result depends on constructor signatures, bounds, nested expressions, and target typing. What matters is checking the **source of type information** actually present in the initializer.

### Do Not Rely on Subsequent Statements

```java
var names = new ArrayList<>();  // ArrayList<Object>
names.add("first");
names.add("second");
```

The two `add` calls do not cause the compiler to infer `String` backward into the constructor. It already locked in `ArrayList<Object>` at the declaration.

## 5. Invariant Generics: Why Isn't `List<Object>` a `List<String>`?

`String extends Object` is true. However:

```text
List<String> is not a subtype of List<Object>.
List<Object> is not a subtype of List<String>.
```

Generic parameterization is **invariant** by default in Java. If `List<Object>` were freely assignable to `List<String>`, someone could add an `Integer` to a list that other code assumes contains only `String`s.

An example that **intentionally fails to compile**:

```java
import java.util.ArrayList;
import java.util.List;

class InvalidDiamond {
    static void onlyStrings(List<String> xs) {}

    void test() {
        var xs = new ArrayList<>();
        onlyStrings(xs); // error: ArrayList<Object> != List<String>
    }
}
```

The compiler inferred `xs` with type `ArrayList<Object>`, so the call is invalid.

**Correct fix:**

```java
List<String> xs = new ArrayList<>();
// or:
var xs2 = new ArrayList<String>();
```

Do not use unchecked casts through `List<?>` or raw `List` to mask the problem. The safe fix is to **restore appropriate type arguments**.

### Wildcards Are a Different API Design

A method that only needs to read elements as `Object` can accept `List<?>`. However, it does not allow arbitrarily adding non-null elements to the list. Do not change a method taking `List<String>` to `List<?>` merely to make a broken `var + <>` declaration compile.

## 6. Generic Method Inference Also Depends on Context

Consider a standard generic method:

```java
Collections.emptyList()
```

In the declaration:

```java
List<String> a = Collections.emptyList();
```

the left-hand side provides target type `List<String>`, so the generic method invocation is inferred to be compatible with `String`.

But:

```java
var a = Collections.emptyList();
```

provides no target type from the left-hand side. In this context, the inferred result is `List<Object>`.

Similarly:

```java
var a = List.of();          // List<Object>
var b = List.of("java");    // List<String>
```

The zero-argument call lacks evidence of the element type; the call with a `String` argument lets the compiler infer `String`.

**Separate note:** `List.of(...)` produces an unmodifiable list. Do not confuse unmodifiability with the inferred generic type: those are two distinct properties.

### How to Keep `String` with Zero-Argument Factories

```java
List<String> a = Collections.emptyList();
var b = Collections.<String>emptyList();
var c = List.<String>of();
```

All three declarations give element type `String`. The latter two use an **explicit method type witness** `<String>`.

### A Custom Generic Method

```java
static <T> List<T> singleton(T element) {
    return List.of(element);
}
```

When calling `var words = singleton("hello");`, the compiler has type evidence from the `String` argument, infers `T=String`, and gives the variable type `List<String>`. **Combining `var` with generic methods does not always fall back to `Object`**: it depends on whether the initializer has enough constraints.

## 7. Method Overloading: The Compiler Decides Before Runtime

Consider two methods:

```java
static String classify(List<String> values) { return "List<String>"; }
static String classify(Object value) { return "Object"; }
```

These are two **valid** overloads: their erased signatures use parameter types `List` and `Object`.

Now write:

```java
var broad = new ArrayList<>();       // ArrayList<Object>
var narrow = new ArrayList<String>(); // ArrayList<String>
```

For `classify(broad)`:

- `List<String>` is not applicable because `ArrayList<Object>` is invariant in its generic type argument.
- `Object` is applicable.
- The compiler selects `classify(Object)`.

For `classify(narrow)`:

- Both `List<String>` and `Object` can accept the argument.
- `List<String>` is more specific for this argument.
- The compiler selects `classify(List<String>)`.

**Practical consequence:** changing `List<String> names = new ArrayList<>();` to `var names = new ArrayList<>();` may leave the code compiling while selecting a **different overload**, altering behavior.

### Overloading Is Not Overriding

- **Overloading:** same name, multiple signatures; the applicable method is selected using static types and JLS overload resolution.
- **Overriding:** a subclass replaces the implementation of an instance method; the implementation is dispatched according to the runtime object type when dynamic dispatch applies.

Do not use runtime `getClass()` to guess which overload is chosen for a generic caller. The generic type arguments of `ArrayList<String>` and `ArrayList<Object>` do not produce different runtime classes.

## 8. Overload Prediction Table with `var` and Generics

Given `classify(List<String>)` and `classify(Object)`:

| Expression | Variable type | Selected method |
| --- | --- | --- |
| `var xs = new ArrayList<>();` | `ArrayList<Object>` | `Object` |
| `var xs = new ArrayList<String>();` | `ArrayList<String>` | `List<String>` |
| `List<String> xs = new ArrayList<>();` | `List<String>` | `List<String>` |
| `var xs = new ArrayList<>(List.of("java"));` | `ArrayList<String>` | `List<String>` |
| `var xs = Collections.emptyList();` | `List<Object>` | `Object` |
| `List<String> xs = Collections.emptyList();` | `List<String>` | `List<String>` |
| `var xs = Collections.<String>emptyList();` | `List<String>` | `List<String>` |
| `var xs = singleton("hello");` | `List<String>` | `List<String>` |

This table is verified by the complete program in Section 9. This reflects **Java static typing**, not runtime collection structure.

## 9. Complete Java 10+ Program: `VarDiamondGenericOverloadDemo`

Create the file **`VarDiamondGenericOverloadDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class VarDiamondGenericOverloadDemo {
    private VarDiamondGenericOverloadDemo() {}

    static String classify(List<String> values) { return "List<String>"; }
    static String classify(Object value) { return "Object"; }

    static String numeric(int value) { return "int"; }
    static String numeric(long value) { return "long"; }
    static String numeric(Integer value) { return "Integer"; }
    static String numeric(Object value) { return "Object"; }

    static String reference(String value) { return "String"; }
    static String reference(CharSequence value) { return "CharSequence"; }
    static String reference(Object value) { return "Object"; }

    static <T> List<T> singleton(T element) {
        return List.of(element);
    }

    static <T> T identity(T element) {
        return element;
    }

    public static void main(String[] args) {
        var diamond = new ArrayList<>();
        diamond.add("java");
        diamond.add(42);
        System.out.println("diamondContents=" + diamond);
        System.out.println("diamondOverload=" + classify(diamond));

        var explicitRight = new ArrayList<String>();
        explicitRight.add("java");
        System.out.println("explicitRightOverload=" + classify(explicitRight));

        List<String> typedLeft = new ArrayList<>();
        typedLeft.add("java");
        System.out.println("typedLeftOverload=" + classify(typedLeft));

        var evidenceInCtor = new ArrayList<>(List.of("java"));
        System.out.println("ctorEvidenceOverload=" + classify(evidenceInCtor));

        var noTargetEmpty = Collections.emptyList();
        System.out.println("noTargetEmptyOverload=" + classify(noTargetEmpty));

        List<String> targetEmpty = Collections.emptyList();
        System.out.println("targetEmptyOverload=" + classify(targetEmpty));

        var explicitWitness = Collections.<String>emptyList();
        System.out.println("witnessEmptyOverload=" + classify(explicitWitness));

        var genericFromArg = singleton("hello");
        System.out.println("genericArgumentOverload=" + classify(genericFromArg));

        var primitive = 1;
        var boxed = Integer.valueOf(1);
        var wide = 1L;
        var objectNumber = (Object) Integer.valueOf(1);
        System.out.println("numericPrimitive=" + numeric(primitive));
        System.out.println("numericBoxed=" + numeric(boxed));
        System.out.println("numericWide=" + numeric(wide));
        System.out.println("numericObject=" + numeric(objectNumber));

        var asString = identity("hello");
        var asSequence = (CharSequence) "hello";
        var asObject = (Object) "hello";
        System.out.println("refString=" + reference(asString));
        System.out.println("refSequence=" + reference(asSequence));
        System.out.println("refObject=" + reference(asObject));
    }
}
```

Run with a modern JDK that still supports targeting Java 10:

```bash
javac --release 10 -Xlint:all -encoding UTF-8 VarDiamondGenericOverloadDemo.java
java VarDiamondGenericOverloadDemo
```

**Exact verified stdout:**

```text
diamondContents=[java, 42]
diamondOverload=Object
explicitRightOverload=List<String>
typedLeftOverload=List<String>
ctorEvidenceOverload=List<String>
noTargetEmptyOverload=Object
targetEmptyOverload=List<String>
witnessEmptyOverload=List<String>
genericArgumentOverload=List<String>
numericPrimitive=int
numericBoxed=Integer
numericWide=long
numericObject=Object
refString=String
refSequence=CharSequence
refObject=Object
```

`javac --release 10 -Xlint:all` succeeded with no generics warnings for this class, and `java` printed the exact 16 lines above.

### Explanation of Each Output Group

**Diamond group:** `diamondContents=[java, 42]` and `diamondOverload=Object` confirm the variable is `ArrayList<Object>`. Had it been `ArrayList<String>`, `add(42)` would have been rejected by the compiler.

**Explicitly typed generic group:** `explicitRightOverload` and `typedLeftOverload` invoke the `List<String>` overload because `String` is supplied on the right or left side. `ctorEvidenceOverload` does so via the constructor argument `List.of("java")`.

**Generic factory group:** `noTargetEmptyOverload=Object` because `Collections.emptyList()` has no specific target type. `targetEmptyOverload` uses the left-hand `List<String>`, while `witnessEmptyOverload` uses an explicit type witness. `singleton("hello")` obtains type information from its argument.

**Numeric group:** the variables have static types `int`, `Integer`, `long`, and `Object` respectively, so they select exact-match overloads.

**Reference group:** `identity("hello")` infers `String`, whereas casts to `CharSequence` and `Object` determine the respective overloads, even though the runtime object is `String` in every case.

**Do not treat a static type of `List<Object>` as merely an IDE warning.** It has real consequences for type checking and overload resolution.

## 10. Overloading with `int`, `long`, `Integer`, and `Object`

The main class contains:

```java
static String numeric(int value) { return "int"; }
static String numeric(long value) { return "long"; }
static String numeric(Integer value) { return "Integer"; }
static String numeric(Object value) { return "Object"; }
```

Distinguish:

| Initialization | Static type | Selected call |
| --- | --- | --- |
| `var x = 1;` | `int` | `numeric(int)` |
| `var x = 1L;` | `long` | `numeric(long)` |
| `var x = Integer.valueOf(1);` | `Integer` | `numeric(Integer)` |
| `var x = (Object) Integer.valueOf(1);` | `Object` | `numeric(Object)` |

`var` **does not automatically box `int` to `Integer`** when the initializer is an `int` literal. Likewise, casting an `Integer` to `Object` gives the variable static type `Object` for overload resolution.

Per **JLS §15.12.2**, overload applicability is determined in phases: strict invocation (no boxing/unboxing/variable arity), loose invocation (allowing boxing/unboxing), and then variable-arity invocation if earlier phases find no applicable method. When multiple candidates match, the compiler selects the most specific method according to language rules.

**Do not assume** "Java always picks `Integer` before `long`" or "fewer parameters always win" as universal rules. The outcome depends on the actual overload set and the static types of the arguments.

## 11. Generic Type Erasure Does Not Mean Static Generic Checking Vanishes

Java generics use **type erasure**. For example, the two variables:

```java
var a = new ArrayList<>();
var b = new ArrayList<String>();
```

both have runtime class `java.util.ArrayList`. Calling `a.getClass()` or `b.getClass()` does not yield separate runtime classes named `ArrayList<Object>` or `ArrayList<String>`.

Yet the compiler still uses **parameterized types** for safety checks:

- `a` is `ArrayList<Object>`.
- `b` is `ArrayList<String>`.
- `a` cannot be passed to a call requiring `List<String>`.
- `b` can.

Therefore, distinguish:

1. **Compile-time generic checking**: enforces type arguments, subtype compatibility, and overload applicability.
2. **Runtime erasure**: most type argument information does not create distinct runtime classes.

Do not rely on `getClass()` to inspect generic inference. Use the compiler or calls verified by the type checker.

## 12. Compiler Error Lab: Missing Generic Type Information

**Intentionally erroneous** examples, kept in files separate from the main program.

**File `InvalidDiamond.java`:**

```java
import java.util.*;
class InvalidDiamond {
    static void onlyStrings(List<String> xs) {}
    void test() {
        var xs = new ArrayList<>();
        onlyStrings(xs); // compile error
    }
}
```

Compile:

```bash
javac --release 10 InvalidDiamond.java
```

**Result:** the compiler rejects passing `ArrayList<Object>` to `List<String>`. Testing on a modern JDK with `-XDrawDiagnostics` yields diagnostic key `compiler.err.cant.apply.symbol` and exit code 1.

**Fix:** `List<String> xs = new ArrayList<>();` or `var xs = new ArrayList<String>();`.

### Generic Method Missing Target Type

**File `InvalidEmpty.java`:**

```java
import java.util.*;
class InvalidEmpty {
    void test() {
        var xs = Collections.emptyList();
        List<String> expected = xs; // compile error
    }
}
```

Command:

```bash
javac --release 10 InvalidEmpty.java
```

**Result:** `xs` has type `List<Object>`, which cannot be assigned to `List<String>`. The test returns exit code 1, diagnostic group `compiler.err.prob.found.req`.

**Fix:** `List<String> xs = Collections.emptyList();` or `var xs = Collections.<String>emptyList();`.

**Do not use unchecked casts or raw types to hide this error.**

## 13. Compiler Error Lab: `null`, Lambda, and Field

The following examples are also **negative compile tests**; do not place them in the main runnable program.

**`InvalidNull.java`:**

```java
class InvalidNull {
    void test() {
        var value = null; // cannot infer local variable type
    }
}
```

**`InvalidLambda.java`:**

```java
class InvalidLambda {
    void test() {
        var f = () -> 42; // lambda needs a functional interface target type
    }
}
```

**`InvalidField.java`:**

```java
class InvalidField {
    private var state = 1; // var is not valid for fields
}
```

Compile each file:

```bash
javac --release 10 InvalidNull.java
javac --release 10 InvalidLambda.java
javac --release 10 InvalidField.java
```

These examples were tested, and **all three return exit code 1**. Diagnostic code groups:

| File | Observed error group |
| --- | --- |
| `InvalidNull.java` | `compiler.err.cant.infer.local.var.type` |
| `InvalidLambda.java` | `compiler.err.cant.infer.local.var.type` |
| `InvalidField.java` | `compiler.err.restricted.type.not.allowed.here` |

To fix:

```java
String value = null;
java.util.function.Supplier<Integer> f = () -> 42;
```

Fields must have explicit types, such as `private int state = 1;`. If you genuinely want a local `var value = (String) null;`, the cast provides the type, though it is usually less clear than `String value = null;`.

**Do not confuse with Java 11**: the `(var x) -> ...` syntax for lambda parameters is not a workaround to assign a targetless lambda to `var`.

## 14. Compiler Error Lab: Erasure Causes Overload Signature Clash

The following two methods **cannot** coexist in the same class:

**`InvalidOverloadsByGeneric.java`:**

```java
import java.util.*;
class InvalidOverloadsByGeneric {
    void handle(List<String> a) {}
    void handle(List<Integer> a) {} // name clash, same erasure
}
```

Compile:

```bash
javac --release 10 InvalidOverloadsByGeneric.java
```

**Result:** the compiler returns exit code 1, diagnostic group `compiler.err.name.clash.same.erasure`.

Reason: both parameter types erase to `List`, resulting in two methods with the same name and same parameter erasure. **This is not a `var` issue** at the call site.

If the two methods genuinely perform different tasks, give them distinct business names. If their behavior is identical, a single generic method may be appropriate:

```java
static <T> int count(List<T> values) {
    return values.size();
}
```

One generic `count` method serves both `List<String>` and `List<Integer>` without creating clashing overloads.

## 15. Compiler Error Lab: Calling an Overload with `null` Is Ambiguous

You can declare two overloads:

```java
static String choose(String value) { return "String"; }
static String choose(Integer value) { return "Integer"; }
```

However, calling `choose(null)` has no single most-specific overload, because `String` and `Integer` have no subtype relationship with each other.

**`InvalidNullOverload.java`:**

```java
class InvalidNullOverload {
    static String choose(String x) { return "String"; }
    static String choose(Integer x) { return "Integer"; }
    void test() {
        choose(null); // ambiguous overload
    }
}
```

Compile:

```bash
javac --release 10 InvalidNullOverload.java
```

**Verified result:** exit code 1, diagnostic group `compiler.err.ref.ambiguous`.

If the actual intent is to invoke a specific overload, the parameter type can be disambiguated using a cast or an explicitly typed variable:

```java
choose((String) null);  // choose(String)
choose((Integer) null); // choose(Integer)
```

This example is only meant to explain overload resolution. Passing `null` into a method can still cause a `NullPointerException` inside the implementation; **do not assume `null` is a valid input**.

`var x = null` cannot fix the ambiguity error because it does not compile on its own.

## 16. Refactoring: A Small Change Can Cause a Silent Regression

Suppose an API has:

```java
static String process(List<String> values) { return "string-data"; }
static String process(Object values) { return "generic-data"; }
```

**Before refactoring:**

```java
List<String> names = new ArrayList<>();
String route = process(names); // "string-data"
```

**After an unverified refactor:**

```java
var names = new ArrayList<>();
String route = process(names); // "generic-data"
```

The concerning part is not a compile error. It **still compiles**, yet the overload branch changed. Unit tests can catch discrepancies that compile checks miss.

### Two Intentional Refactors

Keep the interface type:

```java
List<String> names = new ArrayList<>();
```

Or keep the generic type argument in the initializer:

```java
var names = new ArrayList<String>();
```

Which choice fits depends on API design. If you want an abstract static type `List<String>` to avoid coupling to the implementation, keep the explicit type declaration.

### Code Review Checklist When Switching to `var`

- Is there a diamond `<>` in the initializer without a remaining target type?
- Does a generic method invocation lack arguments to infer the element type?
- Do all `add` operations match the generic type the compiler just inferred?
- Are there overloads taking `List<String>`, `List<?>`, or `Object`?
- Are there overloads between primitives and wrappers?
- Is there a cast to `Object` discarding a specific static type?
- Are there generic erasure clashes in any new API being added?
- Which regression tests are needed to confirm the selected branch?
- Should an explicit interface type be preferred somewhere over syntax shortening?

## 17. Distinguishing Inference Mechanisms to Avoid Misconceptions

| Mechanism | What does it decide? | Primary inputs |
| --- | --- | --- |
| **Local-variable type inference** | Static type of a local variable using `var` | Initializer |
| **Diamond generic inference** | Type arguments when instantiating a generic class | Target type, constructor arguments, constraints |
| **Generic method inference** | Type arguments for a generic method invocation | Method arguments, target context, bounds |
| **Overload resolution** | Method signature to invoke | Static types, applicability, specificity |
| **Overriding dispatch** | Implementation of an overridden instance method | Runtime receiver type when dynamic dispatch applies |
| **Type erasure** | Runtime representation of generic types | Erasure per JLS |

These mechanisms interact, but **do not replace one another**. A statement like `var xs = new ArrayList<>();` can simultaneously involve local-variable type inference and diamond inference; a subsequent call `classify(xs)` then uses overload resolution.

### Why Doesn't `var` with Generic Methods Always Fall Back to `Object`?

Because sometimes the initializer has sufficient information from arguments:

```java
var values = List.of("A", "B"); // List<String>
```

Whereas a factory without arguments:

```java
var values = List.of(); // List<Object> in this context
```

If type inference requires a target type that the code does not supply, you must add a type witness or write an explicit type declaration.

### Why Doesn't the Compiler Guess from the Variable Name?

Variable names like `stringList` or `customers` are hints for humans, not type constraints in the Java Language Specification. The compiler does not turn `var stringList = new ArrayList<>();` into `ArrayList<String>` based on the name.

## 18. Step-by-Step Practice Guide

**Step 1 — Predict without running.** For each row in the table in Section 8, write down the static type and overload you expect to be chosen.

**Step 2 — Compile the main program.** Use `javac --release 10 -Xlint:all`; the program must compile with zero unchecked/raw warnings.

**Step 3 — Compare stdout.** Check all 16 lines, especially `diamondOverload=Object` and `noTargetEmptyOverload=Object`.

**Step 4 — Change one declaration.** In a copy of the lab, change `var diamond = new ArrayList<>();` to `var diamond = new ArrayList<String>();`. Now `diamond.add(42)` must be rejected by the compiler; that proves the element type is locked down.

**Step 5 — Try a generic witness.** Change `Collections.emptyList()` to `Collections.<String>emptyList()`; the overload must switch from `Object` to `List<String>`.

**Step 6 — Try a target type.** Keep `List<String> targetEmpty = Collections.emptyList();` to see the left-hand side provide `String` information.

**Step 7 — Try numeric overloads.** Replace `Integer.valueOf(1)` with `1` in the boxed variable's initializer and observe the overload change.

**Step 8 — Run the negative compile tests separately.** Each file in Sections 12–15 must fail to compile for the explained reason.

**Step 9 — Summarize the takeaway.** Write it in one sentence: "the static type of `var` comes from the initializer; generic target typing differs; overloads are chosen by static type."

**Step 10 — Apply in code review.** When an IDE suggests "replace explicit type with var," check generic arguments and overloads before accepting in bulk.

## 19. Two Logic Errors to Distinguish During Practice

### Obvious Compile-Time Error

```java
var xs = new ArrayList<>();
acceptStrings(xs); // method requires List<String>
```

The compiler detects the incompatible type. The fix is to restore type information.

### Overload-Changing Bug That Still Compiles

```java
var xs = new ArrayList<>();
classify(xs); // Object overload is valid
```

The compiler has no reason to report an error: the program resolved a valid overload. Yet if the business intent was to process `List<String>`, this is a **design/refactor bug**, not a type-checker failure.

**This is why behavioral testing is just as important as compiling cleanly.**

## 20. Anti-Patterns to Avoid

**Myth 1.** "`var a = new ArrayList<>()` will become `ArrayList<String>` because subsequent `add` calls are all `String`." No: the type is locked at the initializer.

**Myth 2.** "Diamond `<>` is the same as raw constructor `new ArrayList()`." No: diamond participates in generic inference; raw types bypass necessary generic checks.

**Myth 3.** "`ArrayList<Object>` can be passed to `List<String>` because `String extends Object`." No: generic invariance.

**Myth 4.** "`var xs = Collections.emptyList()` will look at a method receiving `xs` on the next line to infer `String`." No: local `var` inference is not retroactive like that.

**Myth 5.** "Because Java has type erasure, compile-time generic types don't matter." No: the compiler still checks parameterized types.

**Myth 6.** "You can overload `handle(List<String>)` and `handle(List<Integer>)`." No: same erasure causes a name clash.

**Myth 7.** "Overload calls look at the runtime class of the argument." No: overload selection is at compile time.

**Myth 8.** "`var n = 1` infers `Integer` by default." No: the initializer is primitive `int`.

**Myth 9.** "`var n = Integer.valueOf(1)` infers `int` by default." No: the initializer has reference type `Integer`.

**Myth 10.** "`var f = () -> 42` infers `Supplier<Integer>`." No: a lambda needs a functional interface target type.

**Myth 11.** "`var x = null` infers `Object`." No: the compiler rejects a null-only initializer.

**Myth 12.** "You can write `private var state` in a class." No: local `var` inference does not apply to fields.

**Myth 13.** "An overload taking `Object` always beats `List<String>` when the runtime object is `ArrayList`." No: the static parameterized type decides.

**Myth 14.** "You can fix generic errors with an unchecked cast without risk." No: casts can hide type mismatches and defer failures to runtime.

**Myth 15.** "If a refactor to `var` still compiles, behavior hasn't changed." No: overload selection can change and only surface through tests.

**Myth 16.** "The more `var` you write, the clearer the code." No: sometimes `List<String>` or an explicit interface type is valuable contract documentation.

**Myth 17.** "Java 11 `var` lambda parameters mean `var` is a dynamic-type keyword." No: both syntactic contexts perform static type checking.

**Myth 18.** "You can verify `ArrayList<String>` using `getClass()`." No: the runtime class is `ArrayList` for all parameterizations.

**Myth 19.** "`List.of()` and `new ArrayList<>()` have the same mutability." No: `List.of()` is unmodifiable, while `ArrayList` is mutable.

**Myth 20.** "You only need to learn `var`, not target typing or overload resolution." No: all three mechanisms interact directly in this lesson.

## 21. Checklist Before Shipping `var` Code to Production

- [ ] Know the static type the compiler infers for every local `var`.
- [ ] Do not rely on variables or arguments used **after** the declaration for backward inference.
- [ ] Check `new ArrayList<>()` whenever there is no target type.
- [ ] When `List<String>` is needed, declare explicit type arguments.
- [ ] Do not confuse `<>` with raw generic usage.
- [ ] Do not use unchecked casts to mask generic type errors.
- [ ] Provide a type witness when using a zero-argument generic factory that needs a specific type.
- [ ] Write unit tests for overloads sensitive to static types.
- [ ] Know that Java selects method overloads at compile time.
- [ ] Do not confuse overloading with runtime override dispatch.
- [ ] Check primitive vs. boxed wrapper inference.
- [ ] Do not use `var` for fields, method return types, null-only, or lambda-only initializers.
- [ ] Do not overload solely by generic type arguments resulting in the same erasure.
- [ ] When `null` is involved, check overload ambiguity and the API's null contract.
- [ ] Use compiler warnings and negative compile tests when learning new cases.
- [ ] Review whether an explicit interface type is clearer than `var`.
- [ ] Ensure `List.of` is treated as unmodifiable and callers do not mutate outside the contract.
- [ ] Run the same target toolchain/JDK features in CI.
- [ ] Do not rely on runtime classes as a substitute for compile-time generics.
- [ ] Do not bring raw/unchecked legacy techniques into new code.

## 22. Self-Check Questions and Answers

**1.** What is the type of `var names = new ArrayList<>()` if there are no other constraints? — **`ArrayList<Object>`**.

**2.** How does `List<String> names = new ArrayList<>()` differ? — The left-hand side provides target type `String`, keeping type `List<String>`.

**3.** What type does `var names = new ArrayList<String>()` infer? — `ArrayList<String>`.

**4.** Why don't two calls `add("A")` and `add("B")` change `ArrayList<Object>` to `String`? — The type is fixed from the initializer, not inferred from later statements.

**5.** What type does `var names = new ArrayList<>(List.of("A"))` have in the example? — `ArrayList<String>` thanks to the constructor argument.

**6.** What does `var xs = Collections.emptyList()` infer? — `List<Object>` in this context.

**7.** How do you use `var` and still get `List<String>` from `emptyList`? — `var xs = Collections.<String>emptyList();`.

**8.** What is the type of `var xs = singleton("hello")`? — `List<String>`.

**9.** When passing `ArrayList<Object>` to overloads accepting `List<String>` and `Object`, which overload is chosen? — `Object`.

**10.** When passing `ArrayList<String>` to those two overloads, which overload is chosen? — `List<String>`.

**11.** Does `var n = 1` choose an `int` or `Integer` overload if both exist? — `int`.

**12.** Which overload does `var n = Integer.valueOf(1)` choose? — `Integer`.

**13.** Cast a `String` to `Object` and store it in `var`; does the compiler choose the `String` or `Object` overload? — `Object`.

**14.** Is overloading based on static type or runtime class? — Static type; overriding is a different mechanism.

**15.** Can two overloads differ only by `List<String>` and `List<Integer>`? — No; same erasure.

**16.** Is `var x = null` valid? — No, lacks an inferred type.

**17.** Is `var fn = () -> 42` valid? — No, a lambda requires a functional-interface target.

**18.** Can `var` be used for a class field? — No.

**19.** Why can't `getClass()` verify generic element types? — Type erasure does not create separate runtime classes for parameterizations.

**20.** If a refactor to `var` still compiles, are regression tests needed? — Yes, because the selected overload can change even when compilation passes.

## 23. Official Sources and Current Knowledge

1. [OpenJDK — JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286): syntax and scope of Java 10 local-variable type inference.
2. [OpenJDK — Local Variable Type Inference FAQ](https://openjdk.org/projects/amber/guides/lvti-faq): Java remains statically typed; inference is based on the initializer.
3. [OpenJDK — Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): risks of combining `var` with diamond and generic methods, and writing clear intent.
4. [Oracle Java SE 25 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/25/language/local-variable-type-inference.html): `var` remains present in modern JDKs.
5. [Java Language Specification 25 — §14.4 Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): rules for local variable declarations.
6. [Java Language Specification 25 — §15.12 Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): applicability, overload resolution, and most-specific method selection.
7. [Java Language Specification 25 — §18 Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): generic method inference and constraints.
8. [Java Language Specification 25 — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): why differing only in generic type arguments is insufficient for overloading.
9. [dev.java — Type Inference](https://dev.java/learn/generics/type-inference/): diamond, generic constructor/method type inference, and target types.
10. [Java SE 25 API — Collections.emptyList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#emptyList()): generic empty-list factory.
11. [Java SE 25 API — List.of](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#of()): generic factories and unmodifiable collections.
12. [OpenJDK — JEP 323: Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): Java 11, not to be confused with Java 10 `var` declarations.

**Conclusion:** `var` only infers the **static type from the initializer**. When combining `var` with the diamond `<>` or generic factories lacking sufficient type evidence, the compiler can infer a broad `Object` type argument. That affects both generic assignability and **overload resolution**. Use a target type or explicit type arguments when it matters, avoid raw/unchecked casts, and test for behavioral regressions whenever shortening declarations in code with overloads.
