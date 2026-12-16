# Declared Type, Expression Type, and Runtime Object Class

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **declared type**, **compile-time expression type**, and **runtime object class**.
- Explain why a variable declared as `Animal` can reference a `Dog` object, and why overloaded method calls differ from overridden ones.
- Analyze assignments, casts, `instanceof`, `null`, primitive types, `var`, generics, and arrays using Java's type system.
- Relate type information to source/bytecode static analysis: call resolution, dataflow analysis, detecting `ClassCastException`, `NullPointerException`, and false warnings.

This lesson is part of the **Types and Semantics** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module studies how Java source code and bytecode are statically analyzed—from control flow, data flow, and abstract interpretation to bug-detection rules, security risks, and integrating tools into IDEs, builds, and CI. Understanding the three levels of type information helps you interpret analysis results without mistaking a compile-time possibility for a runtime certainty.

## 1. Three Questions About Types, Three Kinds of Information

Consider the Java program:

```java
Number number = Integer.valueOf(42);
System.out.println(number.intValue());
```

There are **three distinct questions**:

| Question | Answer in this example | How it is determined |
|---|---|---|
| What **type is the variable `number` declared as**? | `Number` | Read the declaration `Number number`; this type is fixed by the declaration. |
| What **type does the compiler assign to the expression `number`**? | `Number` | Resolve the variable name and the type of the variable-reference expression. |
| What **static type** does the initializer expression `Integer.valueOf(42)` have? | `Integer` | The method signature `Integer.valueOf(int)` returns `Integer`. |
| What **class does the object `number` points to have at runtime**? | `java.lang.Integer` | The object returned from `Integer.valueOf(42)` is an `Integer`. |

Thus, **declared type** and **expression type** both belong to the world of static information, yet they are not the same question. **Runtime object class** depends on the actual reference value held at a given moment during execution.

A concise representation:

```text
Source:    Number number = Integer.valueOf(42);
                    |                |
                    |                +-- Initializer expression: static type Integer
                    +------------------- Declared type of number: Number

Runtime:   number --------> [ java.lang.Integer object ]
                  reference        actual class: Integer
```

No second object is created just because of the assignment to a `Number` variable. Assignment copies a **reference** to the object, provided types are compatible according to language rules.

### Precise Definitions

**Declared type** is the type written in the declaration of an entity such as a variable, parameter, field, method return type, or other member. For local variable declarations using `var`, the compiler **infers the type at compile time**, after which the variable still has a fixed static type.

**Expression type** is the type the compiler assigns to **a specific expression** while checking code. A single computation may contain multiple subexpressions with different types. Expression type is computed from grammar, declarations, operators, method calls, and, in certain cases, **target typing**.

**Runtime object class** is the actual class of the Java object a reference points to; it can be queried via `obj.getClass()` if `obj` is non-`null`. It is usually the same as, or a compatible subclass/implementation of, the static reference type, but **cannot always be inferred solely from the declared type**.

In Java terminology, it is precise to say **runtime class of the object** when referring to `getClass()`. Objects can satisfy multiple compatible types simultaneously: an `Integer` is simultaneously an `Integer`, a `Number`, an `Object`, and implements certain interfaces.

## 2. Which Operations Does the Declared Type Restrict?

A variable of a parent class or interface type can hold a reference to a subclass object:

```java
interface Worker {
    void work();
}

class Engineer implements Worker {
    @Override
    public void work() {
        System.out.println("Implement feature");
    }

    public void writeCode() {
        System.out.println("Writing Java");
    }
}

class Example {
    static void demo() {
        Worker staff = new Engineer();
        staff.work();       // Valid: Worker declares work()
        // staff.writeCode(); // Does not compile: Worker does not declare writeCode()
    }
}
```

For `staff`:

- Declared type: `Worker`.
- Static type of the expression `staff`: `Worker`.
- Actual class of the created object: `Engineer`.

The compiler checks permission to call `staff.work()` using the **static type `Worker`**. At runtime, **dynamic dispatch** selects the `Engineer.work()` implementation based on the actual object.

The object having a `writeCode()` method **does not automatically make calling it via a `Worker` variable valid**. To access specialized functionality, the code needs a reference of an appropriate type, for example after an `instanceof` check:

```java
if (staff instanceof Engineer engineer) {
    engineer.writeCode();
}
```

This is *pattern matching for `instanceof`*, officially supported in Java since Java 16. On older Java versions, use `instanceof` followed by a manual cast.

### One Variable Can Reference Different Runtime Classes

```java
Object value = "Hello";
System.out.println(value.getClass().getSimpleName()); // String

value = Integer.valueOf(7);
System.out.println(value.getClass().getSimpleName()); // Integer
```

The **declared type and static expression type of `value` remain `Object`** after the second assignment. Only the referenced object changes. This is a manifestation of **polymorphism**.

When a static analyzer inspects `value` without knowing the actual control-flow path, it may have to keep a set of possibilities (`String` or `Integer`). A single concrete run observes only one value at a time, whereas static analysis must consider paths relevant to the program.

## 3. Expression Type Can Differ from the Receiving Variable's Type

Do not infer the right-hand side's type solely from the left-hand side's declaration.

```java
Object result = "hello";
Number amount = Integer.valueOf(10);
double sum = 1 + 2.5;
```

| Component | Static type | Explanation |
|---|---|---|
| Expression `"hello"` | `String` | A string literal has type `String`. |
| Variable/expression `result` | `Object` | Variable name is looked up in its declaration. |
| Call `Integer.valueOf(10)` | `Integer` | The method returns `Integer`. |
| Variable/expression `amount` | `Number` | Variable is declared as `Number`. |
| Expression `1 + 2.5` | `double` | **Binary numeric promotion** is applied. |
| Variable `sum` | `double` | Declared type on the left-hand side. |

Assignments are valid because Java allows appropriate conversions, such as **widening reference conversion** or numeric promotion. **Conversion in an assignment context does not erase the difference between the static type of the source expression and the type of the receiving variable.**

### Not Every Type Change Means the Expression Changed Type by Itself

```java
byte small = 100;          // Valid
// byte invalid = 200;     // Compilation error

long count = 1 + 2;        // 1 + 2 has type int; then converted to long
double ratio = 3 / 2;      // 3 / 2 has type int, value 1; assigned as 1.0
double correct = 3.0 / 2;  // double division, result 1.5
```

In `byte small = 100`, the literal `100` has type `int`; Java allows a special narrowing conversion for **compile-time constant expressions** whose value fits in the target type. If you only remember "variable declared `byte`, so expression `100` has type `byte`," you will misunderstand the rule.

In `double ratio = 3 / 2`, integer division happens **before** the `int` result is converted to `double`. Consequently, `ratio == 1.0`, not `1.5`. Inspecting expression types often explains this kind of logic bug even when the program compiles cleanly.

### Expression Type Sometimes Depends on Context

Not every Java expression has a completely standalone type before considering where it appears. Some expressions are **poly expressions**, checked against a target type.

```java
import java.util.function.Function;
import java.util.function.Predicate;

class TargetTyping {
    static void demo() {
        Function<String, Integer> length = s -> s.length();
        Predicate<String> nonEmpty = s -> !s.isEmpty();
    }
}
```

The same lambda syntax `s -> ...` does not declare a runtime class or an arbitrary function type on its own; the compiler uses the **target functional interface** to check parameters and results. Similarly, `new ArrayList<>()` can infer type arguments from context:

```java
java.util.List<String> names = new java.util.ArrayList<>();
```

When explaining the type of an expression involving generics, lambdas, method references, or conditional expressions, **you must inspect both the usage site and contextual type expectations**.

## 4. `var` Infers Only the Declared Type, Not Dynamic Typing

Since Java 10, `var` can be used in certain local variable declarations with an initializer. `var` **is not the name of a runtime type** and does not make a variable change type based on later assignments.

```java
var value = Integer.valueOf(12);
// Inferred type of value is Integer.
// value = Double.valueOf(3.5); // Compilation error: Double is not Integer.

var number = (Number) Integer.valueOf(12);
number = Double.valueOf(3.5);    // Valid: number has static type Number.
```

Points to distinguish:

- With `var value = Integer.valueOf(12)`, the variable's type is **inferred as `Integer`**; it does not "automatically switch" to `Double`.
- With `var number = (Number) Integer.valueOf(12)`, the **cast expression** has type `Number`, so the variable's inferred type is also `Number`. The initial object is still an `Integer`.
- `var unknown = null;` is invalid because the compiler cannot infer an appropriate declared type from the `null` literal alone.

This distinction matters when a static analysis tool displays a "variable's type": the inferred type still belongs to **Java's static type system**.

## 5. Overloading Selects by Static Type; Overriding Dispatches by Object

These two mechanisms are frequently mixed up when analyzing method calls.

```java
class Animal {
    String sound() {
        return "Animal sound";
    }
}

class Dog extends Animal {
    @Override
    String sound() {
        return "Woof";
    }
}

class DispatchDemo {
    static String describe(Animal animal) {
        return "Animal overload";
    }

    static String describe(Dog dog) {
        return "Dog overload";
    }

    public static void main(String[] args) {
        Animal pet = new Dog();
        System.out.println(pet.sound());      // Woof
        System.out.println(describe(pet));     // Animal overload
        System.out.println(describe(new Dog())); // Dog overload
    }
}
```

In `pet.sound()`, the compiler verifies that `sound()` is available on the static type `Animal`. At runtime, because the object is a `Dog`, `Dog`'s override is invoked.

In `describe(pet)`, **choosing among overloads** is based on the static type of argument `pet`, which is `Animal`. It cannot pick `describe(Dog)` simply because the referenced object happens to be a `Dog`. With `describe(new Dog())`, the argument expression has static type `Dog`, so the specialized overload is chosen.

| Mechanism | When the main decision happens | Key type information |
|---|---|---|
| **Overloading**: multiple methods with the same name, different parameters | At compile time, during call resolution | Static types of arguments, scope, applicability, generics, etc. |
| **Overriding**: subclass re-implements an instance method | At runtime, for instance calls with dynamic dispatch | Actual class of the receiver object |

Exceptions to remember: `static` methods are not overridden via dynamic dispatch like instance methods; `private` methods do not participate in overriding that way either. Do not apply the "runtime object always chooses every method" rule to all calls.

### Implications for Static Analysis

If a rule wants to know which implementations `pet.sound()` could invoke, it must combine:

1. Static type `Animal` and accessible methods.
2. Inheritance hierarchy and classes implementing the corresponding method.
3. Information about which objects can reach that site (*points-to analysis*, dataflow analysis, control flow).

Analyses lacking points-to information often must consider **multiple possible runtime classes** to avoid missing error paths.

## 6. Casting and `instanceof`: When You Know Less Than You Need

Reference casting lets a developer ask to view a value under a more specific type:

```java
Object raw = "Hello";
String text = (String) raw;
System.out.println(text.length()); // 5
```

- Declared type of `raw`: `Object`.
- Static type of the expression `(String) raw`: `String`.
- Runtime class of the referenced object: `String`.

If the value is incompatible with a **downcast**, Java checks it at runtime and may throw `ClassCastException`:

```java
Object raw = Integer.valueOf(9);
String text = (String) raw; // Compiles, throws ClassCastException at runtime.
```

Conditions sufficient for **a cast to be accepted by the compiler** do not guarantee the cast will succeed for every runtime value.

A safer approach when the object's class is not guaranteed:

```java
static int lengthIfString(Object raw) {
    if (raw instanceof String text) {
        return text.length();
    }
    return 0;
}
```

In the true branch, the pattern variable `text` has static type `String`, and the check has excluded `null` and non-`String` objects. The method still needs a clear contract for non-string inputs: "returning 0" is just one business choice.

Notably, **casting `null` to a reference type does not by itself throw `ClassCastException`**:

```java
Object raw = null;
String text = (String) raw; // Valid; text is still null.
// text.length();           // Will throw NullPointerException.
```

Good static analysis must distinguish **the risk of an incompatible object class** from **the risk of a `null` reference** because the two conditions and exception types differ.

## 7. `null` Has No Runtime Object Class

```java
String name = null;
Object thing = null;
```

Here, `name` has declared type `String`; when used as an expression, its static type is `String`. Similarly, expression `thing` has static type `Object`. However, **no object is referenced**, so asking "what is the runtime class of `name`'s object?" has no answer.

In Java, the `null` literal has the **null type** per the language specification and can convert to compatible reference types. It is not an instance of `Object` or `String`:

```java
String name = null;
System.out.println(name instanceof String); // false
// name.getClass(); // Throws NullPointerException.
```

`obj.getClass()` only returns the `Class<?>` object describing the **exact runtime class** when `obj` is non-`null`. With `null`, the call cannot succeed.

Static type tells you **which methods can be called if a valid object exists**, whereas **nullness analysis** checks whether any path leaves a reference with no object. Therefore, passing type checking does not mean a program is free of `NullPointerException`.

### Control-Flow Analysis Enriches Type Knowledge

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

The compiler knows `input` has static type `String` in both branches. A dataflow analyzer can additionally know:

- In the `input == null` branch: the value is `null`.
- After that branch returns: `input` is non-`null` on the remaining path.

This is **path-refined value information**, distinct from changing the declared type. Abstract interpretation can model nullness with states such as `NULL`, `NON_NULL`, and `MAYBE_NULL` to decide whether to emit a warning.

## 8. Primitives and Boxing: Not Every Value Is an Object

Java distinguishes **primitive types** like `int`, `long`, `double`, and `boolean` from **reference types** like `Integer`, `String`, and arrays.

```java
int count = 12;
Integer boxed = count;
Number number = boxed;
```

| Expression/variable | Static type | Is a Java object referenced? |
|---|---|---|
| `count` | `int` | No; this is a primitive value. |
| `boxed` | `Integer` | Yes in this example; `Integer` is a wrapper object. |
| `number` | `Number` | Yes; references the same `Integer` object. |

In `Integer boxed = count`, Java performs a **boxing conversion** from `int` to `Integer`. With `Number number = boxed`, reference assignment does not allocate an extra `Number` object.

When **unboxing** a `null` wrapper, code can throw `NullPointerException`:

```java
Integer optionalCount = null;
// int total = optionalCount + 1; // Unboxes null, throws NullPointerException.
```

The compiler allows the addition expression from a type standpoint because `Integer` can unbox to `int`; the error happens because the **runtime value is `null`**. Static analysis tools must track nullness and implicit conversions, not only explicit method calls in source.

## 9. Generics: Static Types Are Richer Than Runtime Information

Generics let you express type constraints at compile time:

```java
import java.util.ArrayList;
import java.util.List;

class GenericsDemo {
    static void demo() {
        List<String> names = new ArrayList<>();
        names.add("Lan");
        String first = names.get(0);
        // names.add(Integer.valueOf(1)); // Compilation error.
    }
}
```

In `names.get(0)`, the expression's static type is `String` due to `List<String>`'s type argument. However, most generic type argument information in Java undergoes **type erasure** during compilation. The runtime object's concrete class is `ArrayList`, and there is no distinct `ArrayList<String>` class separate from `ArrayList<Integer>`:

```java
System.out.println(
    new java.util.ArrayList<String>().getClass()
        == new java.util.ArrayList<Integer>().getClass()
); // true
```

**Do not conclude that runtime can directly inspect every generic type argument** solely from `getClass()`. Attributes/signatures can retain generic metadata for tools or reflection, but that does not mean an `ArrayList` instance remembers the `String` parameter for every element at runtime.

### Generic Types Are Not Covariant Like Arrays

```java
List<String> texts = new ArrayList<>();
// List<Object> objects = texts; // Compilation error.

List<? extends Object> readable = texts; // Valid for reading as Object.
Object item = readable.get(0);
// readable.add(new Object()); // Invalid with this wildcard type.
```

Even though `String` is a subtype of `Object`, `List<String>` is **not** a subtype of `List<Object>`. This **invariance** rule prevents inserting a non-`String` `Object` into a list promised to hold strings.

By contrast, **Java arrays are covariant** (**array covariance**) and perform element type checks at runtime:

```java
Object[] values = new String[2]; // Valid at compile time.
values[0] = "ok";
// values[1] = Integer.valueOf(3); // Throws ArrayStoreException at runtime.
```

The declared type of `values` is `Object[]`, and `values[1]` is checked against static component type `Object`, yet the runtime array object is `String[]`. Runtime checks the actual array component type before storing the reference.

This point is very helpful when classifying warnings: an array store can be **statically type-valid** and still cause `ArrayStoreException` on an execution path.

### Raw Types and Unchecked Warnings

Mixing generic code with *raw types* can weaken compiler guarantees:

```java
import java.util.ArrayList;
import java.util.List;

class RawTypeExample {
    @SuppressWarnings({"rawtypes", "unchecked"})
    static void demo() {
        List<String> names = new ArrayList<>();
        List raw = names;          // Uses raw type.
        raw.add(Integer.valueOf(9)); // Inserts a non-String element.
        String first = names.get(0); // May throw ClassCastException.
    }
}
```

`@SuppressWarnings` in this example **is only to illustrate the runtime path**; it is not a recommended fix. Ignoring an "unchecked operation" warning does not prove code safe; breaking generic rules can turn into an exception at a distant read site.

## 10. What Type Information Does Java Bytecode Retain?

During compilation, Java translates source code into bytecode alongside metadata describing classes and members. Type information in bytecode is crucial for analyzers such as SpotBugs and other bytecode-based tools.

Example:

```java
Number number = Integer.valueOf(42);
int answer = number.intValue();
```

Conceptually:

- The method signature `Integer.valueOf(int)` describes return type `Integer`; the static call corresponds to an operation like `invokestatic`.
- The call `number.intValue()` has a **receiver type** checked against `Number`; an instance call may use `invokevirtual`, while the executed implementation depends on the runtime object.
- Bytecode includes instructions such as `checkcast` for checking certain reference casts and `instanceof` for checking runtime type compatibility.
- Arithmetic instructions, field accesses, method descriptors, and class structures carry type information needed by the bytecode verifier and analysis tools.

**Do not assume bytecode preserves every source type, variable name, and generic parameter exactly as written.** Java usually erases generic arguments in execution descriptors, while attributes such as `Signature` may store extra info; debug local-variable tables may also be absent. A tool must consider what data is actually present in `.class` files.

Source analysis typically has an AST and close ties to the code being edited; bytecode analysis has the compiled representation and can inspect compiled libraries. Both approaches have different strengths, yet **both must distinguish a value's static type from its possible runtime classes** when analyzing behavior.

## 11. Synthesis Example: Why Type Information Alone Is Not Enough to Confirm a Bug

```java
class ValueReader {
    static String read(Object input) {
        return ((String) input).trim();
    }
}
```

The parser sees a call to `trim()` on a cast expression. Type checking confirms `(String) input` is `String`, so `trim()` exists. The code compiles.

At runtime, however:

| Input `input` | What happens | Outcome |
|---|---|---|
| `"  ok  "` | Cast to `String` succeeds, `trim()` called | `"ok"` |
| `Integer.valueOf(3)` | Object is not a `String` | `ClassCastException` |
| `null` | Cast of `null` to `String` yields `null`, then `trim()` called | `NullPointerException` |

A static analysis tool might warn about *unsafe cast* or *possible null dereference*. To evaluate it accurately:

1. **Declared type:** parameter `input` is `Object`, so the type system allows many reference classes.
2. **Expression type:** after the cast, calling `trim()` is valid in syntax and static type.
3. **Runtime class:** only `String` if the input contract or data path guarantees it.
4. **Data flow:** identify callers and which values can flow into `input`.
5. **Contract:** if the method must receive a string, a better API design is usually declaring `read(String input)` and defining an explicit policy for `null`.

A version expressing a stricter contract:

```java
import java.util.Objects;

class ValueReader {
    static String read(String input) {
        return Objects.requireNonNull(input, "input").trim();
    }
}
```

Replacing `Object` with `String` blocks `Integer` inputs at compile time for normal callers. `requireNonNull` turns "must not be `null`" into an **explicit precondition**; it still throws `NullPointerException` by design if violated. Tools should not blindly treat every exception thrown by an intentional precondition check as a bug inside the method body.

### Warnings, False Positives, and Inference Certainty

Suppose an analyzer sees:

```java
static int safeLength(Object input) {
    if (!(input instanceof String text)) {
        return 0;
    }
    return text.length();
}
```

In the remaining branch, `text` is a pattern variable created only when `instanceof String` succeeds; therefore it has type `String` and cannot be `null`. A warning saying "possible `ClassCastException` when using `text`" has no basis here. If a tool emits that warning because it does not understand pattern matching, that is a **false positive for that specific warning**.

Conversely, having no warnings does not prove every runtime case is safe: a tool may lack information about reflection, aliasing, library models, or input data.

## 12. Comprehension Check Exercises

For each case, state the **declared type**, **static type of the asked expression**, and **runtime class** if applicable. Assume every snippet is placed in a valid compilation context except lines intentionally commented as errors.

### Scenario A: Supertype Reference

```java
Number n = Double.valueOf(2.5);
```

Asked: type of `n`; type of expression `Double.valueOf(2.5)`; runtime class that `n` currently points to.

### Scenario B: Reassigning the Object

```java
Object value = "a";
value = Long.valueOf(10L);
```

Asked: after line two, static type of `value` and runtime class of the current object.

### Scenario C: Division

```java
double result = 5 / 2;
```

Asked: static type of `5 / 2` and value of `result`.

### Scenario D: Casting Null

```java
Object input = null;
String s = (String) input;
```

Asked: does the cast throw `ClassCastException`? Does `s` point to any runtime object?

### Scenario E: Generic List

```java
java.util.List<String> items = new java.util.ArrayList<>();
String first = items.get(0);
```

Asked: static type of `items.get(0)`, runtime class of the `items` object itself, and which error occurs if the list is empty?

### Scenario F: Covariant Array

```java
Object[] values = new String[1];
values[0] = Integer.valueOf(2);
```

Asked: does the code pass compile-time type checking, and what happens at runtime?

### Scenario G: `var`

```java
var x = (Number) Integer.valueOf(5);
x = Double.valueOf(8.0);
```

Asked: does the inferred type of `x` change after the second assignment? What are the runtime classes at the two points?

### Answers with Explanations

| Case | Outcome |
|---|---|
| **A** | Variable and expression `n` have static type `Number`; the initializer expression has static type `Double`; runtime object is of class `Double`. |
| **B** | Variable `value` still has static type `Object`; after assignment it references a `Long` object. |
| **C** | `5 / 2` has type `int` and evaluates to `2`; when assigned to `double` it becomes `2.0`. |
| **D** | Casting `null` to `String` is valid and does not throw `ClassCastException`; `s == null` and there is no runtime object class. |
| **E** | `items.get(0)` has static type `String`; the list object is an `ArrayList`; calling on an empty list throws `IndexOutOfBoundsException` before obtaining `first`. |
| **F** | Compiles cleanly because `String[]` is a subtype of `Object[]`; storing an `Integer` into an actual `String[]` throws `ArrayStoreException` at runtime. |
| **G** | `x` is inferred with static type `Number` and keeps that type; initially the object is `Integer`, then later `Double`. |

## 13. Checklist for Reading Type-Related Warnings

When you see a warning about casts, method calls, boxing, or supertype access, ask in order:

1. **What type is the entity declared as?** Distinguish fields, parameters, local variables, and types inferred by `var`.
2. **What static type does the expression right at the warning site have?** Check method signatures, operators, casts, generics, and target typing if applicable.
3. **Which object classes can actually reach this point?** Track assignments, branches, factories, inheritance, call paths, and uncertain sources.
4. **Is there a path where the value is `null`?** Never assign a "runtime class" to `null`.
5. **Is the method chosen at compile time or dispatched at runtime?** Distinguish overloading from overriding.
6. **Are there implicit conversions or lost generic information?** Check boxing/unboxing, numeric promotion, raw types, type erasure, and arrays.
7. **What is the tool proving?** Distinguish a plausible risk, a proven bug, and a false positive caused by an imprecise type/dataflow model.

**Takeaway:** declared type expresses the **static constraint of a variable or member**, expression type expresses **type-checking results at the use site**, and runtime class describes **the actual object referenced in a given execution**. A program can be completely valid in Java's type system while still containing data, control-flow, or security defects. Static analysis is valuable because it combines these layers of information to surface risky paths and help teams evaluate warnings with evidence.
